"""Interview lifecycle endpoints: setup, interactive RAG+Groq turns, early termination, PDF reports, deletion."""

from datetime import timedelta
import random

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from platform_core.models import AIConfig, Company, InterviewSetupPreference, JobRole, Subscription
from resumes.models import Resume
from .ai_feedback import generate_ai_feedback
from .interview_engine import generate_next_interview_turn
from .models import Interview, InterviewQuestionBank, InterviewResponse, SessionMessage
from .pdf_report import generate_interview_pdf
from .serializers import InterviewSerializer

DEFAULT_QUESTIONS = {
    "technical": [
        "Explain the difference between SQL and NoSQL databases.",
        "What is the time complexity of binary search?",
        "Describe REST API principles.",
        "What is the difference between synchronous and asynchronous programming?",
        "How does garbage collection work in most programming languages?",
    ],
    "hr": [
        "Tell me about yourself.",
        "Why do you want to work with us?",
        "Describe a time you handled conflict at work.",
        "What are your greatest strengths and weaknesses?",
        "Where do you see yourself in 5 years?",
    ],
    "behavioral": [
        "Describe a challenging project and how you overcame obstacles.",
        "Tell me about a time you failed and what you learned.",
        "How do you handle tight deadlines?",
        "Describe a time you worked in a team to achieve a goal.",
    ],
    "coding": [
        "Explain how you would reverse a linked list.",
        "How would you find duplicate elements in an array efficiently?",
        "Explain the concept of recursion with an example.",
        "How do you optimize a slow database query?",
    ],
}


def _check_session_limits(user):
    if getattr(user, "is_staff", False) or getattr(user, "is_superuser", False):
        return None
    sub = Subscription.get_or_create_for_user(user)
    if not sub.is_active:
        return "Your subscription is inactive."

    now = timezone.now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    daily_count = Interview.objects.filter(user=user, started_at__gte=day_start).count()
    if daily_count >= sub.daily_session_limit:
        return f"Daily session limit ({sub.daily_session_limit}) reached for your {sub.plan_name} plan."

    monthly_count = Interview.objects.filter(user=user, started_at__gte=month_start).count()
    if monthly_count >= sub.monthly_interview_limit:
        return f"Monthly interview limit ({sub.monthly_interview_limit}) reached for your {sub.plan_name} plan."
    return None


def _safe_int(val, default: int, min_val: int, max_val: int) -> int:
    try:
        parsed = int(val)
    except (TypeError, ValueError):
        parsed = default
    return max(min_val, min(parsed, max_val))


def _safe_id(val):
    if val in (None, "", "null", "undefined", 0, "0"):
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def start_interview(request):
    limit_error = _check_session_limits(request.user)
    if limit_error:
        return Response({"detail": limit_error}, status=429)

    allowed_types = {"technical", "hr", "behavioral", "coding"}
    raw_type = str(request.data.get("interview_type") or "technical").strip().lower()
    interview_type = raw_type if raw_type in allowed_types else "technical"

    company_id = _safe_id(request.data.get("company_id"))
    custom_company = (request.data.get("custom_company") or "").strip()[:120]
    role_id = _safe_id(request.data.get("role_id"))
    custom_role = (request.data.get("custom_role") or "").strip()[:120]
    resume_id = _safe_id(request.data.get("resume_id"))
    experience_level = (request.data.get("experience_level") or "fresher").strip()[:30]
    difficulty = (request.data.get("difficulty") or "medium").strip()[:20]
    cfg = AIConfig.get_active()
    question_count = _safe_int(request.data.get("question_count") or cfg.max_questions, 5, 1, 15)
    duration_minutes = _safe_int(request.data.get("duration_minutes") or cfg.session_duration_minutes, 20, 5, 120)
    is_interactive = bool(request.data.get("interactive", True))

    company = Company.objects.filter(id=company_id, is_active=True).first() if company_id else None
    if company:
        custom_company = ""
    role = JobRole.objects.filter(id=role_id, is_active=True).first() if role_id else None
    if role:
        custom_role = ""

    resume = None
    if resume_id:
        resume = Resume.objects.filter(id=resume_id, user=request.user).first()
    elif "resume_id" not in request.data:
        resume = Resume.objects.filter(user=request.user).order_by("-uploaded_at").first()

    # Save setup preferences for future sessions
    InterviewSetupPreference.objects.update_or_create(
        user=request.user,
        defaults={
            "round_type": interview_type,
            "company": company,
            "custom_company": custom_company,
            "role": role,
            "custom_role": custom_role,
            "experience_level": experience_level,
            "difficulty": difficulty,
            "question_count": question_count,
            "duration_minutes": duration_minutes,
        },
    )

    expires_at = timezone.now() + timedelta(hours=cfg.session_recovery_hours or 24)
    interview = Interview.objects.create(
        user=request.user,
        interview_type=interview_type,
        company=company,
        custom_company=custom_company,
        role=role,
        custom_role=custom_role,
        resume=resume,
        experience_level=experience_level,
        difficulty=difficulty,
        max_questions=question_count,
        duration_minutes=duration_minutes,
        is_interactive=is_interactive,
        expires_at=expires_at,
    )

    if is_interactive:
        try:
            turn = generate_next_interview_turn(interview)
        except Exception:
            turn = {
                "question_text": DEFAULT_QUESTIONS.get(interview_type, DEFAULT_QUESTIONS["technical"])[0],
                "stage": "introduction",
                "is_follow_up": False,
                "adapted_difficulty": difficulty,
                "retrieved_chunk_ids": [],
                "context_summary": "",
            }
        interview.current_stage = turn["stage"]
        interview.difficulty = turn["adapted_difficulty"]
        interview.save(update_fields=["current_stage", "difficulty"])

        InterviewResponse.objects.create(
            interview=interview,
            question_text=turn["question_text"],
            order=0,
            stage=turn["stage"],
            is_follow_up=False,
            difficulty=turn["adapted_difficulty"],
            retrieved_context_summary=turn.get("context_summary", ""),
        )
        SessionMessage.objects.create(
            interview=interview,
            role="interviewer",
            content=turn["question_text"],
            stage=turn["stage"],
            is_follow_up=False,
            retrieved_chunk_ids=turn.get("retrieved_chunk_ids", []),
        )
    else:
        bank_questions = list(
            InterviewQuestionBank.objects.filter(interview_type=interview_type, is_active=True).values_list("text", flat=True)
        )
        questions = bank_questions if bank_questions else DEFAULT_QUESTIONS.get(interview_type, DEFAULT_QUESTIONS["technical"])
        questions = list(questions)
        random.shuffle(questions)
        for i, q in enumerate(questions[:question_count]):
            InterviewResponse.objects.create(interview=interview, question_text=q, order=i, stage="bank", difficulty=difficulty)
            SessionMessage.objects.create(interview=interview, role="interviewer", content=q, stage="bank")

    return Response(InterviewSerializer(interview).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_turn(request, interview_id):
    """
    Interactive interview turn:
    1. Immediately persists the student's answer so transcripts are never lost on LLM error.
    2. If more questions remain in max_questions budget, generates dynamic RAG-grounded follow-up or next question.
    """
    try:
        interview = Interview.objects.get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)

    if interview.status != "in_progress":
        return Response({"detail": "This interview has already ended."}, status=400)

    answer_text = (request.data.get("answer_text") or "").strip()
    duration = int(request.data.get("duration_seconds") or 0)
    response_id = request.data.get("response_id")

    if response_id:
        resp = interview.responses.filter(id=response_id).first()
    else:
        resp = interview.responses.order_by("-order").first()

    if not resp:
        return Response({"detail": "No active question found."}, status=404)

    resp.answer_text = answer_text
    resp.answer_duration_seconds = duration
    resp.save()

    SessionMessage.objects.create(
        interview=interview,
        role="student",
        content=answer_text or "(no answer provided)",
        stage=resp.stage,
    )

    total_asked = interview.responses.count()
    if total_asked >= interview.max_questions:
        return Response({
            "interview": InterviewSerializer(interview).data,
            "ready_to_complete": True,
        })

    turn = generate_next_interview_turn(interview)
    interview.current_stage = turn["stage"]
    interview.difficulty = turn["adapted_difficulty"]
    interview.save(update_fields=["current_stage", "difficulty"])

    InterviewResponse.objects.create(
        interview=interview,
        question_text=turn["question_text"],
        order=total_asked,
        stage=turn["stage"],
        is_follow_up=turn["is_follow_up"],
        difficulty=turn["adapted_difficulty"],
        retrieved_context_summary=turn.get("context_summary", ""),
    )
    SessionMessage.objects.create(
        interview=interview,
        role="interviewer",
        content=turn["question_text"],
        stage=turn["stage"],
        is_follow_up=turn["is_follow_up"],
        retrieved_chunk_ids=turn.get("retrieved_chunk_ids", []),
    )

    return Response({
        "interview": InterviewSerializer(interview).data,
        "ready_to_complete": False,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def submit_response(request, interview_id):
    """Legacy compatible endpoint to save an answer for a specific response_id."""
    try:
        interview = Interview.objects.get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)

    response_id = request.data.get("response_id")
    answer_text = request.data.get("answer_text", "")
    duration = request.data.get("duration_seconds", 0)
    try:
        resp = interview.responses.get(id=response_id)
    except InterviewResponse.DoesNotExist:
        return Response({"detail": "Response not found."}, status=404)

    resp.answer_text = answer_text
    resp.answer_duration_seconds = duration
    resp.save()
    return Response(InterviewSerializer(interview).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def complete_interview(request, interview_id):
    try:
        interview = Interview.objects.get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)

    early_termination = bool(request.data.get("early_termination", False))
    answered_count = interview.responses.exclude(answer_text="").count()
    is_partial = early_termination or answered_count < interview.max_questions

    interview.duration_seconds = int(request.data.get("duration_seconds") or interview.duration_seconds or 0)
    feedback = generate_ai_feedback(interview, is_partial=is_partial)
    for key, value in feedback.items():
        setattr(interview, key, value)
    interview.status = "partial" if early_termination else "completed"
    interview.completed_at = timezone.now()
    interview.save()

    return Response(InterviewSerializer(interview).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_interviews(request):
    interviews = Interview.objects.filter(user=request.user).select_related("company", "role", "report").order_by("-started_at")
    return Response(InterviewSerializer(interviews, many=True).data)


@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
def interview_detail(request, interview_id):
    try:
        interview = Interview.objects.select_related("company", "role", "report").get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)

    if request.method == "DELETE":
        interview.delete()
        return Response({"detail": "Interview and transcript deleted."}, status=200)

    # Check 24h recovery window if still in_progress
    can_resume = True
    if interview.status == "in_progress" and interview.expires_at and timezone.now() > interview.expires_at:
        can_resume = False

    data = InterviewSerializer(interview).data
    data["can_resume"] = can_resume
    return Response(data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_report_pdf(request, interview_id):
    try:
        interview = Interview.objects.select_related("company", "role", "report").get(id=interview_id, user=request.user)
    except Interview.DoesNotExist:
        return Response({"detail": "Not found."}, status=404)

    pdf_bytes = generate_interview_pdf(interview)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="interview_report_{interview.id}.pdf"'
    return response
