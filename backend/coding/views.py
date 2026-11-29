"""Coding round endpoints: level selection, problem bank, progressive hints, drafts, Judge0 run/submit."""

from datetime import timedelta
import random

from django.db.models import Q
from django.utils import timezone
from pydantic import BaseModel
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from services.llm import LLMProviderError, SECURITY_PREAMBLE, call_llm_json, wrap_untrusted_data
from .judge0_client import SandboxExecutionError, execute_against_test_cases
from .models import CodingProblem, CodingProblemProgress, CodingSession, CodingSubmission
from .serializers import CodingProblemSerializer, CodingSessionSerializer, CodingSubmissionSerializer

LEVEL_META = {
    "easy": {
        "level_number": 1,
        "label": "Level 1 – Easy",
        "subtitle": "Foundational Arrays, Strings, Hashing & Linear Patterns",
        "description": "Build confidence on core traversal, two-pointer, stack, queue, linked-list, and basic recursion interview questions.",
    },
    "medium": {
        "level_number": 2,
        "label": "Level 2 – Medium",
        "subtitle": "Intermediate DSA, Trees, Graphs & Dynamic Programming",
        "description": "Tackle multi-step algorithms including sliding window, monotonic stack, BFS/DFS, binary search on answer, heaps, backtracking, and DP.",
    },
    "hard": {
        "level_number": 3,
        "label": "Level 3 – Hard",
        "subtitle": "Advanced Optimization, Shortest Paths, Tries & Complex Edge Cases",
        "description": "Master high-bar system & algorithmic challenges covering interval DP, Dijkstra, Kruskal MST, tries, LRU cache, and divide-and-conquer.",
    },
}


class CodingFeedbackSchema(BaseModel):
    feedback: str


def _generate_coding_feedback(problem: CodingProblem, language: str, code: str, verdict: str, user) -> str:
    try:
        wrapped = wrap_untrusted_data("untrusted_answer", code, max_chars=4000)
        validated, _ = call_llm_json(
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"{SECURITY_PREAMBLE}\n"
                        "You are a coding interviewer giving concise (2-3 sentences) complexity and code quality feedback without pasting full solutions."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Problem: {problem.title}\nLanguage: {language}\nVerdict: {verdict}\n"
                        f"Code:\n{wrapped}"
                    ),
                },
            ],
            schema_model=CodingFeedbackSchema,
            user=user,
            feature="coding_feedback",
            temperature=0.2,
            max_tokens=600,
        )
        return validated.feedback.strip()
    except LLMProviderError:
        return ""


def _progress_map_for_user(user, problem_ids=None):
    qs = CodingProblemProgress.objects.filter(user=user)
    if problem_ids is not None:
        qs = qs.filter(problem_id__in=problem_ids)
    return {p.problem_id: p for p in qs}


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def coding_levels_summary(request):
    """Return real DB counts, topic coverage, and candidate solved/attempted stats per difficulty level."""
    all_problems = list(CodingProblem.objects.filter(is_active=True))
    progress_map = _progress_map_for_user(request.user, [p.id for p in all_problems])

    levels = []
    for diff in ("easy", "medium", "hard"):
        meta = LEVEL_META[diff]
        bucket = [p for p in all_problems if p.difficulty == diff]
        solved = sum(1 for p in bucket if progress_map.get(p.id) and progress_map[p.id].is_solved)
        attempted = sum(1 for p in bucket if progress_map.get(p.id) and progress_map[p.id].last_verdict)
        topics = sorted({p.topic for p in bucket if p.topic})
        levels.append(
            {
                "difficulty": diff,
                **meta,
                "total_problems": len(bucket),
                "solved_count": solved,
                "attempted_count": attempted,
                "topics": topics,
            }
        )
    return Response({"levels": levels, "total_problems": len(all_problems)})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_problems(request):
    qs = CodingProblem.objects.filter(is_active=True)
    diff = (request.GET.get("difficulty") or "").strip().lower()
    topic = (request.GET.get("topic") or "").strip()
    search = (request.GET.get("search") or "").strip()
    status_filter = (request.GET.get("status") or "").strip().lower()

    if diff and diff != "all":
        qs = qs.filter(difficulty=diff)
    if topic and topic != "all":
        qs = qs.filter(topic__icontains=topic)
    if search:
        qs = qs.filter(Q(title__icontains=search) | Q(topic__icontains=search) | Q(statement__icontains=search))

    problems = list(qs)
    progress_map = _progress_map_for_user(request.user, [p.id for p in problems])

    if status_filter == "solved":
        problems = [p for p in problems if progress_map.get(p.id) and progress_map[p.id].is_solved]
    elif status_filter == "unsolved":
        problems = [p for p in problems if not (progress_map.get(p.id) and progress_map[p.id].is_solved)]
    elif status_filter == "attempted":
        problems = [p for p in problems if progress_map.get(p.id) and progress_map[p.id].last_verdict]

    serializer = CodingProblemSerializer(problems, many=True, context={"progress_map": progress_map})
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def problem_detail(request, problem_id):
    try:
        prob = CodingProblem.objects.get(id=problem_id, is_active=True)
    except CodingProblem.DoesNotExist:
        return Response({"detail": "Problem not found."}, status=404)
    pmap = _progress_map_for_user(request.user, [prob.id])
    return Response(CodingProblemSerializer(prob, context={"progress_map": pmap}).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reveal_problem_hint(request, problem_id):
    """Individually reveal progressive hint 1, 2, or 3 and persist hint usage for this user."""
    try:
        prob = CodingProblem.objects.get(id=problem_id, is_active=True)
    except CodingProblem.DoesNotExist:
        return Response({"detail": "Problem not found."}, status=404)

    try:
        hint_num = int(request.data.get("hint_number"))
    except (TypeError, ValueError):
        return Response({"detail": "hint_number must be 1, 2, or 3."}, status=400)

    if hint_num not in (1, 2, 3):
        return Response({"detail": "hint_number must be 1, 2, or 3."}, status=400)

    hints_map = {1: prob.hint_1, 2: prob.hint_2, 3: prob.hint_3}
    hint_text = (hints_map.get(hint_num) or "").strip()
    if not hint_text:
        return Response({"detail": f"Hint {hint_num} is not available for this problem."}, status=404)

    prog, _ = CodingProblemProgress.objects.get_or_create(user=request.user, problem=prob)
    revealed = list(prog.revealed_hints or [])
    if hint_num not in revealed:
        revealed.append(hint_num)
        revealed.sort()
        prog.revealed_hints = revealed
        prog.save(update_fields=["revealed_hints", "updated_at"])

    return Response({
        "problem_id": prob.id,
        "hint_number": hint_num,
        "hint_text": hint_text,
        "revealed_hint_numbers": revealed,
    })


@api_view(["PATCH", "POST"])
@permission_classes([IsAuthenticated])
def save_problem_draft(request, problem_id):
    """Persist user's code draft per language so switching problems preserves progress."""
    try:
        prob = CodingProblem.objects.get(id=problem_id, is_active=True)
    except CodingProblem.DoesNotExist:
        return Response({"detail": "Problem not found."}, status=404)

    language = str(request.data.get("language") or "python").strip().lower()
    source_code = request.data.get("source_code")
    if language not in ("python", "javascript", "java", "cpp"):
        return Response({"detail": "Unsupported programming language."}, status=400)

    prog, _ = CodingProblemProgress.objects.get_or_create(user=request.user, problem=prob)
    drafts = dict(prog.saved_code or {})
    if source_code is not None:
        drafts[language] = str(source_code)
    prog.language = language
    prog.saved_code = drafts
    prog.save(update_fields=["language", "saved_code", "updated_at"])
    return Response({"saved": True, "language": prog.language})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def start_coding_session(request):
    difficulty = (request.data.get("difficulty") or "all").strip().lower()
    topic = (request.data.get("topic") or "").strip()
    problem_ids = request.data.get("problem_ids")
    count = max(1, min(int(request.data.get("question_count") or 3), 10))
    duration_minutes = max(10, min(int(request.data.get("duration_minutes") or 45), 180))

    qs = CodingProblem.objects.filter(is_active=True)
    if isinstance(problem_ids, list) and problem_ids:
        chosen = list(qs.filter(id__in=problem_ids))[:10]
    else:
        if difficulty and difficulty != "all":
            qs = qs.filter(difficulty=difficulty)
        if topic and topic != "all":
            qs = qs.filter(topic__icontains=topic)
        pool = list(qs)
        if not pool:
            return Response({"detail": "No active coding problems match the chosen difficulty/topic."}, status=400)
        random.shuffle(pool)
        chosen = pool[:count]

    session = CodingSession.objects.create(
        user=request.user,
        company_id=request.data.get("company_id") or None,
        role_id=request.data.get("role_id") or None,
        difficulty=difficulty,
        duration_minutes=duration_minutes,
        expires_at=timezone.now() + timedelta(minutes=duration_minutes),
    )
    session.problems.set(chosen)
    pmap = _progress_map_for_user(request.user, [p.id for p in chosen])
    return Response(CodingSessionSerializer(session, context={"progress_map": pmap}).data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def coding_session_detail(request, session_id):
    try:
        session = CodingSession.objects.get(id=session_id, user=request.user)
    except CodingSession.DoesNotExist:
        return Response({"detail": "Coding session not found."}, status=404)
    pmap = _progress_map_for_user(request.user, list(session.problems.values_list("id", flat=True)))
    data = CodingSessionSerializer(session, context={"progress_map": pmap}).data
    if session.expires_at and session.status == "in_progress":
        data["remaining_seconds"] = max(0, int((session.expires_at - timezone.now()).total_seconds()))
    return Response(data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def complete_coding_session(request, session_id):
    try:
        session = CodingSession.objects.get(id=session_id, user=request.user)
    except CodingSession.DoesNotExist:
        return Response({"detail": "Coding session not found."}, status=404)

    if session.status == "in_progress":
        problem_ids = list(session.problems.values_list("id", flat=True))
        best_scores = []
        for pid in problem_ids:
            best = (
                CodingSubmission.objects.filter(session=session, problem_id=pid, is_final_submit=True)
                .order_by("-score")
                .first()
            )
            best_scores.append(best.score if best else 0.0)
        session.total_score = round(sum(best_scores) / len(best_scores), 2) if best_scores else 0.0
        session.submitted_at = timezone.now()
        session.status = "auto_submitted" if request.data.get("auto_submitted") else "completed"
        session.save()

    pmap = _progress_map_for_user(request.user, list(session.problems.values_list("id", flat=True)))
    return Response(CodingSessionSerializer(session, context={"progress_map": pmap}).data)


def _handle_execution(request, is_final_submit: bool):
    problem_id = request.data.get("problem_id")
    language = str(request.data.get("language") or "python").strip().lower()
    source_code = request.data.get("source_code", "")
    session_id = request.data.get("session_id")
    include_ai_feedback = bool(request.data.get("include_ai_feedback", is_final_submit))

    if language not in ("python", "javascript", "java", "cpp"):
        return Response({"detail": f"Unsupported programming language '{language}'."}, status=400)
    if not str(source_code).strip():
        return Response({"detail": "Source code cannot be empty."}, status=400)

    try:
        problem = CodingProblem.objects.get(id=problem_id, is_active=True)
    except CodingProblem.DoesNotExist:
        return Response({"detail": "Coding problem not found."}, status=404)

    session = None
    if session_id:
        session = CodingSession.objects.filter(id=session_id, user=request.user).first()

    # Save latest draft automatically before execution
    prog, _ = CodingProblemProgress.objects.get_or_create(user=request.user, problem=problem)
    drafts = dict(prog.saved_code or {})
    drafts[language] = source_code
    prog.language = language
    prog.saved_code = drafts
    prog.save(update_fields=["language", "saved_code", "updated_at"])

    if is_final_submit:
        hidden_cases = list(problem.test_cases.filter(is_sample=False).order_by("order", "id"))
        test_cases = hidden_cases if hidden_cases else list(problem.test_cases.all().order_by("order", "id"))
    else:
        test_cases = list(problem.test_cases.filter(is_sample=True).order_by("order", "id"))

    if not test_cases:
        return Response({"detail": "No test cases configured for this problem."}, status=400)

    try:
        exec_res = execute_against_test_cases(
            language=language,
            source_code=source_code,
            test_cases=test_cases,
            time_limit_seconds=problem.time_limit_seconds,
            memory_limit_kb=problem.memory_limit_kb,
            reveal_hidden=False,
        )
    except SandboxExecutionError as exc:
        return Response({"detail": str(exc)}, status=503)

    ai_feedback = ""
    if include_ai_feedback and is_final_submit:
        ai_feedback = _generate_coding_feedback(problem, language, source_code, exec_res["verdict"], request.user)

    sub = CodingSubmission.objects.create(
        session=session,
        user=request.user,
        problem=problem,
        language=language,
        source_code=source_code,
        is_final_submit=is_final_submit,
        verdict=exec_res["verdict"],
        passed_cases=exec_res["passed_cases"],
        total_cases=exec_res["total_cases"],
        score=exec_res["score"],
        runtime_ms=exec_res["runtime_ms"],
        memory_kb=exec_res["memory_kb"],
        results_detail=exec_res["results_detail"],
        ai_feedback=ai_feedback,
    )

    prog.last_verdict = exec_res["verdict"]
    if is_final_submit and exec_res["verdict"] == "Accepted":
        prog.is_solved = True
    prog.save(update_fields=["last_verdict", "is_solved", "updated_at"])

    if session and is_final_submit:
        problem_ids = list(session.problems.values_list("id", flat=True))
        best_scores = []
        for pid in problem_ids:
            best = (
                CodingSubmission.objects.filter(session=session, problem_id=pid, is_final_submit=True)
                .order_by("-score")
                .first()
            )
            best_scores.append(best.score if best else 0.0)
        session.total_score = round(sum(best_scores) / len(best_scores), 2) if best_scores else 0.0
        session.save(update_fields=["total_score"])

    return Response(CodingSubmissionSerializer(sub).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def run_sample_tests(request):
    return _handle_execution(request, is_final_submit=False)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_solution(request):
    return _handle_execution(request, is_final_submit=True)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_submissions(request):
    qs = CodingSubmission.objects.filter(user=request.user).select_related("problem")
    pid = request.GET.get("problem_id")
    if pid:
        qs = qs.filter(problem_id=pid)
    return Response(CodingSubmissionSerializer(qs[:50], many=True).data)
