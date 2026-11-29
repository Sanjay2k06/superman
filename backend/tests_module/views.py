"""Aptitude & test endpoints: category/level banks, mixed tests, timed session, autosave, difficulty-wise scoring."""

from datetime import timedelta
import random

from django.utils import timezone
from pydantic import BaseModel
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from services.llm import LLMProviderError, call_llm_json
from services.llm.usage_tracker import (
    get_cached_public_response,
    make_public_cache_key,
    set_cached_public_response,
)
from .models import Question, TestAnswer, TestAttempt, TestCategory
from .serializers import QuestionSerializer, TestAttemptSerializer, TestCategorySerializer

APTITUDE_SECTIONS = [
    {
        "key": "quantitative",
        "label": "Quantitative Aptitude",
        "description": "Arithmetic, percentages, profit & loss, probability, permutations, speed/distance, and progressions.",
    },
    {
        "key": "logical",
        "label": "Logical Reasoning",
        "description": "Number/letter series, syllogisms, blood relations, seating puzzles, clocks, calendars, and critical reasoning.",
    },
    {
        "key": "verbal",
        "label": "Verbal / English",
        "description": "Vocabulary, grammar correction, sentence structure, reading comprehension, para-jumbles, and critical tone.",
    },
    {
        "key": "data_interpretation",
        "label": "Data Interpretation",
        "description": "Structured business tables, funnel conversions, weighted averages, ratios, and multi-stage financial metrics.",
    },
]

DIFFICULTY_DESCRIPTIONS = {
    "easy": "Level 1 – Easy: Fundamental formulas, direct calculations, and core concept checks.",
    "medium": "Level 2 – Medium: Multi-step reasoning, compound scenarios, and applied problem solving.",
    "hard": "Level 3 – Hard: Advanced analytical puzzles, multi-variable constraints, and tight accuracy traps.",
}


class ExplanationSchema(BaseModel):
    explanation: str


def _ensure_explanation(question: Question, user=None) -> str:
    if question.explanation and question.explanation.strip():
        return question.explanation

    cache_key = make_public_cache_key("aptitude_explanation", f"{question.id}:{question.text}:{question.correct_option}")
    cached = get_cached_public_response(cache_key)
    if cached and cached.get("explanation"):
        question.explanation = cached["explanation"]
        question.save(update_fields=["explanation"])
        return question.explanation

    correct_text = getattr(question, f"option_{question.correct_option}", "") if question.correct_option else ""
    try:
        validated, _ = call_llm_json(
            messages=[
                {
                    "role": "system",
                    "content": "You are an aptitude tutor. Provide a concise, step-by-step explanation (2-4 sentences) for the MCQ.",
                },
                {
                    "role": "user",
                    "content": (
                        f"Question: {question.text}\n"
                        f"Options: A) {question.option_a} | B) {question.option_b} | C) {question.option_c} | D) {question.option_d}\n"
                        f"Correct Option: {question.correct_option.upper()} ({correct_text})"
                    ),
                },
            ],
            schema_model=ExplanationSchema,
            user=user,
            feature="aptitude_explanation",
            temperature=0.2,
            max_tokens=500,
        )
        question.explanation = validated.explanation.strip()
        question.save(update_fields=["explanation"])
        set_cached_public_response(cache_key, {"explanation": question.explanation})
        return question.explanation
    except LLMProviderError:
        return f"The correct option is {question.correct_option.upper()} ({correct_text})."


def _score_attempt(attempt: TestAttempt, answers_map: dict, marked_map: dict, time_map: dict, duration_seconds: int, auto_submitted: bool, user):
    questions = list(Question.objects.filter(id__in=attempt.question_ids))
    q_by_id = {q.id: q for q in questions}
    ordered_questions = [q_by_id[qid] for qid in attempt.question_ids if qid in q_by_id]

    attempt.answers.all().delete()
    correct_count = 0
    attempted_count = 0
    raw_marks = 0.0
    neg_val = float(attempt.negative_mark_value or 0.25) if attempt.negative_marking else 0.0

    section_stats = {}
    difficulty_stats = {}
    topic_misses = {}

    for q in ordered_questions:
        qid_str = str(q.id)
        selected = (answers_map.get(qid_str) or answers_map.get(q.id) or "").strip().lower()
        is_marked = bool(marked_map.get(qid_str) or marked_map.get(q.id) or False)
        t_spent = int(time_map.get(qid_str) or time_map.get(q.id) or 0)

        is_correct = False
        marks = 0.0
        if selected:
            attempted_count += 1
            is_correct = bool(q.correct_option) and selected == q.correct_option.lower()
            if is_correct:
                correct_count += 1
                marks = 1.0
            elif attempt.negative_marking:
                marks = -neg_val

        raw_marks += marks
        sec_key = q.section or "general"
        sec = section_stats.setdefault(sec_key, {"total": 0, "attempted": 0, "correct": 0, "marks": 0.0})
        sec["total"] += 1
        if selected:
            sec["attempted"] += 1
        if is_correct:
            sec["correct"] += 1
        else:
            topic_label = q.topic or sec_key.replace("_", " ").title()
            topic_misses[topic_label] = topic_misses.get(topic_label, 0) + 1
        sec["marks"] = round(sec["marks"] + marks, 2)

        diff_key = (q.difficulty or "medium").lower()
        diff = difficulty_stats.setdefault(diff_key, {"total": 0, "attempted": 0, "correct": 0, "marks": 0.0})
        diff["total"] += 1
        if selected:
            diff["attempted"] += 1
        if is_correct:
            diff["correct"] += 1
        diff["marks"] = round(diff["marks"] + marks, 2)

        if not is_correct and not q.explanation and attempted_count <= 25:
            _ensure_explanation(q, user=user)

        TestAnswer.objects.create(
            attempt=attempt,
            question=q,
            selected_option=selected,
            is_correct=is_correct,
            marked_for_review=is_marked,
            time_spent_seconds=t_spent,
            marks_awarded=round(marks, 2),
        )

    for sec_key, sec in section_stats.items():
        sec["accuracy"] = round((sec["correct"] / sec["total"]) * 100, 2) if sec["total"] else 0.0
    for diff_key, diff in difficulty_stats.items():
        diff["accuracy"] = round((diff["correct"] / diff["total"]) * 100, 2) if diff["total"] else 0.0

    total_q = len(ordered_questions)
    max_marks = float(total_q)
    raw_marks = round(max(0.0, raw_marks), 2) if not attempt.negative_marking else round(raw_marks, 2)
    pct_score = round(max(0.0, (raw_marks / max_marks) * 100), 2) if max_marks else 0.0
    accuracy = round((correct_count / attempted_count) * 100, 2) if attempted_count else 0.0
    weak_topics = [t for t, _ in sorted(topic_misses.items(), key=lambda kv: kv[1], reverse=True)[:5]]

    attempt.total_questions = total_q
    attempt.correct_answers = correct_count
    attempt.raw_marks = raw_marks
    attempt.max_marks = max_marks
    attempt.score = pct_score
    attempt.accuracy = accuracy
    attempt.section_scores = section_stats
    attempt.difficulty_scores = difficulty_stats
    attempt.weak_topics = weak_topics
    attempt.duration_seconds = duration_seconds
    attempt.submitted_at = timezone.now()
    attempt.status = "auto_submitted" if auto_submitted else "completed"
    attempt.save()
    return attempt


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def categories(request):
    cats = TestCategory.objects.all()
    return Response(TestCategorySerializer(cats, many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def aptitude_bank_overview(request):
    """Return real DB question counts & user completion progress for each Aptitude category x 3 difficulty levels."""
    apt_cat, _ = TestCategory.objects.get_or_create(name="aptitude")
    questions = list(Question.objects.filter(category=apt_cat, is_active=True).only("id", "section", "difficulty"))
    user_attempts = list(
        TestAttempt.objects.filter(user=request.user, category=apt_cat).exclude(status="in_progress")
    )

    sections_payload = []
    for sec_meta in APTITUDE_SECTIONS:
        sec_key = sec_meta["key"]
        sec_qs = [q for q in questions if q.section == sec_key]

        # Real user attempts covering this section
        matching_attempts = [
            a for a in user_attempts
            if sec_key in (a.section_scores or {}) or sec_key in (a.sections or [])
        ]
        best_pct = max(
            ((a.section_scores or {}).get(sec_key, {}).get("accuracy", a.score) for a in matching_attempts),
            default=0.0,
        )

        levels = {}
        for diff in ("easy", "medium", "hard"):
            cnt = sum(1 for q in sec_qs if q.difficulty == diff)
            diff_attempts = [
                a for a in matching_attempts
                if a.difficulty == diff or diff in (a.difficulty_scores or {})
            ]
            best_lvl = max(
                ((a.difficulty_scores or {}).get(diff, {}).get("accuracy", a.score) for a in diff_attempts),
                default=0.0,
            )
            levels[diff] = {
                "difficulty": diff,
                "description": DIFFICULTY_DESCRIPTIONS[diff],
                "available_questions": cnt,
                "recommended_duration_minutes": max(8, min(30, max(cnt, 5) * (1 if diff == "easy" else 2))),
                "attempts": len(diff_attempts),
                "best_score": round(best_lvl, 1),
            }

        sections_payload.append(
            {
                **sec_meta,
                "total_questions": len(sec_qs),
                "attempts": len(matching_attempts),
                "best_score": round(best_pct, 1),
                "levels": levels,
            }
        )

    return Response({
        "sections": sections_payload,
        "total_aptitude_questions": len(questions),
        "difficulty_descriptions": DIFFICULTY_DESCRIPTIONS,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def questions_by_category(request, category_name):
    cat, _ = TestCategory.objects.get_or_create(name=category_name)
    qs = Question.objects.filter(category=cat, is_active=True)
    section = request.GET.get("section")
    difficulty = request.GET.get("difficulty")
    if section and section != "all":
        qs = qs.filter(section=section)
    if difficulty and difficulty != "all":
        qs = qs.filter(difficulty=difficulty)
    return Response(QuestionSerializer(qs, many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def start_timed_test(request):
    """Start a timed, recoverable test attempt strictly respecting selected sections and difficulty levels."""
    category_name = request.data.get("category", "aptitude")
    section = request.data.get("section", "all")
    sections_list = request.data.get("sections")
    difficulty = (request.data.get("difficulty") or "all").strip().lower()
    difficulties_list = request.data.get("difficulties")

    try:
        question_count = max(1, min(int(request.data.get("question_count") or 12), 60))
    except (TypeError, ValueError):
        question_count = 12
    try:
        duration_minutes = max(1, min(int(request.data.get("duration_minutes") or 20), 120))
    except (TypeError, ValueError):
        duration_minutes = 20

    negative_marking = bool(request.data.get("negative_marking", False))
    negative_mark_value = float(request.data.get("negative_mark_value") or 0.25)

    cat, _ = TestCategory.objects.get_or_create(name=category_name)
    qs = Question.objects.filter(category=cat, is_active=True)

    valid_sections = []
    if isinstance(sections_list, list) and sections_list:
        valid_sections = [s for s in sections_list if s and s != "all"]
        if valid_sections:
            qs = qs.filter(section__in=valid_sections)
    elif section and section != "all":
        valid_sections = [section]
        qs = qs.filter(section=section)

    if isinstance(difficulties_list, list) and difficulties_list:
        valid_diffs = [d for d in difficulties_list if d in ("easy", "medium", "hard")]
        if valid_diffs:
            qs = qs.filter(difficulty__in=valid_diffs)
            difficulty = valid_diffs[0] if len(valid_diffs) == 1 else "mixed"
    elif difficulty and difficulty != "all":
        qs = qs.filter(difficulty=difficulty)

    pool = list(qs)
    if not pool:
        return Response(
            {"detail": "No active questions available for the selected category and difficulty level."},
            status=400,
        )

    random.shuffle(pool)
    actual_count = min(question_count, len(pool))
    selected = pool[:actual_count]

    attempt = TestAttempt.objects.create(
        user=request.user,
        category=cat,
        status="in_progress",
        company_id=request.data.get("company_id") or None,
        role_id=request.data.get("role_id") or None,
        expires_at=timezone.now() + timedelta(minutes=duration_minutes),
        duration_minutes=duration_minutes,
        negative_marking=negative_marking,
        negative_mark_value=negative_mark_value,
        total_questions=len(selected),
        question_ids=[q.id for q in selected],
        sections=valid_sections,
        difficulty=difficulty,
        autosave_state={"answers": {}, "marked_for_review": [], "time_spent": {}, "current_index": 0},
    )

    return Response(
        {
            "attempt": TestAttemptSerializer(attempt).data,
            "questions": QuestionSerializer(selected, many=True).data,
        },
        status=201,
    )


@api_view(["PATCH", "POST"])
@permission_classes([IsAuthenticated])
def autosave_attempt(request, attempt_id):
    try:
        attempt = TestAttempt.objects.get(id=attempt_id, user=request.user)
    except TestAttempt.DoesNotExist:
        return Response({"detail": "Attempt not found."}, status=404)

    if attempt.status != "in_progress":
        return Response({"detail": "Attempt already submitted."}, status=400)

    state = attempt.autosave_state or {}
    if "answers" in request.data:
        state["answers"] = request.data["answers"]
    if "marked_for_review" in request.data:
        state["marked_for_review"] = request.data["marked_for_review"]
    if "time_spent" in request.data:
        state["time_spent"] = request.data["time_spent"]
    if "current_index" in request.data:
        state["current_index"] = int(request.data["current_index"] or 0)

    attempt.autosave_state = state
    if "duration_seconds" in request.data:
        attempt.duration_seconds = int(request.data["duration_seconds"] or 0)
    attempt.save(update_fields=["autosave_state", "duration_seconds"])
    return Response({"saved": True, "autosave_state": attempt.autosave_state})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_timed_attempt(request, attempt_id):
    try:
        attempt = TestAttempt.objects.get(id=attempt_id, user=request.user)
    except TestAttempt.DoesNotExist:
        return Response({"detail": "Attempt not found."}, status=404)

    if attempt.status != "in_progress":
        return Response(TestAttemptSerializer(attempt).data)

    state = attempt.autosave_state or {}
    answers_map = request.data.get("answers", state.get("answers", {}))
    marked_list = request.data.get("marked_for_review", state.get("marked_for_review", []))
    marked_map = {str(qid): True for qid in marked_list} if isinstance(marked_list, list) else (marked_list or {})
    time_map = request.data.get("time_spent", state.get("time_spent", {}))
    duration_seconds = int(request.data.get("duration_seconds") or attempt.duration_seconds or 0)
    auto_submitted = bool(request.data.get("auto_submitted", False))

    if attempt.expires_at and timezone.now() > attempt.expires_at:
        auto_submitted = True

    _score_attempt(attempt, answers_map, marked_map, time_map, duration_seconds, auto_submitted, request.user)
    return Response(TestAttemptSerializer(attempt).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_test(request):
    """Legacy-compatible one-shot test submission endpoint."""
    category_name = request.data.get("category")
    answers_payload = request.data.get("answers", [])
    negative_marking = bool(request.data.get("negative_marking", False))
    negative_mark_value = float(request.data.get("negative_mark_value") or 0.25)
    cat, _ = TestCategory.objects.get_or_create(name=category_name)

    q_ids = [ans.get("question_id") for ans in answers_payload if ans.get("question_id")]
    attempt = TestAttempt.objects.create(
        user=request.user,
        category=cat,
        status="in_progress",
        negative_marking=negative_marking,
        negative_mark_value=negative_mark_value,
        question_ids=q_ids,
    )
    answers_map = {str(ans.get("question_id")): ans.get("selected_option", "") for ans in answers_payload}
    marked_map = {str(ans.get("question_id")): bool(ans.get("marked_for_review", False)) for ans in answers_payload}
    time_map = {str(ans.get("question_id")): int(ans.get("time_spent_seconds", 0)) for ans in answers_payload}

    _score_attempt(
        attempt,
        answers_map,
        marked_map,
        time_map,
        int(request.data.get("duration_seconds") or 0),
        bool(request.data.get("auto_submitted", False)),
        request.user,
    )
    return Response(TestAttemptSerializer(attempt).data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_attempts(request):
    attempts = TestAttempt.objects.filter(user=request.user).order_by("-started_at")
    return Response(TestAttemptSerializer(attempts, many=True).data)


@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
def attempt_detail(request, attempt_id):
    try:
        attempt = TestAttempt.objects.get(id=attempt_id, user=request.user)
    except TestAttempt.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)

    if request.method == "DELETE":
        attempt.delete()
        return Response({"detail": "Attempt deleted."})

    data = TestAttemptSerializer(attempt).data
    if attempt.status == "in_progress":
        questions = list(Question.objects.filter(id__in=attempt.question_ids))
        q_by_id = {q.id: q for q in questions}
        ordered = [q_by_id[qid] for qid in attempt.question_ids if qid in q_by_id]
        data["questions"] = QuestionSerializer(ordered, many=True).data
        if attempt.expires_at:
            remaining = int((attempt.expires_at - timezone.now()).total_seconds())
            data["remaining_seconds"] = max(0, remaining)
    return Response(data)
