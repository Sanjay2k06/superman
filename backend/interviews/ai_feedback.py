"""Fixed-rubric evidence-based AI evaluation engine using central Groq LLM service."""

import logging
from typing import Dict, List

from pydantic import BaseModel, Field

from platform_core.models import AIConfig, PlatformResource
from services.llm import (
    LLMProviderError,
    PROMPT_VERSIONS,
    SECURITY_PREAMBLE,
    call_llm_json,
    wrap_untrusted_data,
)
from .fallback_scoring import score_interview
from .models import Interview, InterviewReport

logger = logging.getLogger(__name__)

DEFAULT_TECH_WEIGHTS: Dict[str, float] = {
    "technical_knowledge": 0.30,
    "depth_of_understanding": 0.20,
    "problem_solving": 0.20,
    "communication_clarity": 0.15,
    "resume_project_ownership": 0.15,
}

DEFAULT_HR_WEIGHTS: Dict[str, float] = {
    "communication": 0.20,
    "confidence_and_tone": 0.15,
    "star_structure": 0.25,
    "self_awareness": 0.15,
    "role_company_fit": 0.15,
    "professionalism": 0.10,
}


class QuestionBreakdownItem(BaseModel):
    question: str
    student_answer: str
    evidence_feedback: str
    what_to_improve: str
    ideal_answer: str
    score: float = Field(ge=0, le=10)


class TechnicalDimensionScores(BaseModel):
    technical_knowledge: float = Field(ge=0, le=10)
    depth_of_understanding: float = Field(ge=0, le=10)
    problem_solving: float = Field(ge=0, le=10)
    communication_clarity: float = Field(ge=0, le=10)
    resume_project_ownership: float = Field(ge=0, le=10)


class HRDimensionScores(BaseModel):
    communication: float = Field(ge=0, le=10)
    confidence_and_tone: float = Field(ge=0, le=10)
    star_structure: float = Field(ge=0, le=10)
    self_awareness: float = Field(ge=0, le=10)
    role_company_fit: float = Field(ge=0, le=10)
    professionalism: float = Field(ge=0, le=10)


class TechnicalEvaluationSchema(BaseModel):
    dimensions: TechnicalDimensionScores
    strengths: List[str] = Field(min_length=3, max_length=5)
    weaknesses: List[str] = Field(min_length=3, max_length=5)
    question_breakdown: List[QuestionBreakdownItem]
    improvement_plan: List[str] = Field(min_length=2, max_length=6)
    recommended_topics: List[str] = Field(min_length=2, max_length=6)
    summary_statement: str


class HREvaluationSchema(BaseModel):
    dimensions: HRDimensionScores
    strengths: List[str] = Field(min_length=3, max_length=5)
    weaknesses: List[str] = Field(min_length=3, max_length=5)
    question_breakdown: List[QuestionBreakdownItem]
    improvement_plan: List[str] = Field(min_length=2, max_length=6)
    recommended_topics: List[str] = Field(min_length=2, max_length=6)
    summary_statement: str


def compute_weighted_overall_score(dimensions: Dict[str, float], weights: Dict[str, float]) -> float:
    """Deterministic backend score calculation on 0-100 scale using fixed rubric weights."""
    total_weight = sum(weights.values()) or 1.0
    weighted_sum = 0.0
    for key, w in weights.items():
        val = max(0.0, min(10.0, float(dimensions.get(key, 0.0))))
        weighted_sum += (val / 10.0) * 100.0 * (w / total_weight)
    return round(weighted_sum, 2)


def rating_band_for_score(score: float) -> str:
    if score >= 85:
        return "Strong Hire"
    if score >= 70:
        return "Hire"
    if score >= 50:
        return "Developing"
    return "Needs Improvement"


def _match_platform_resources(topics: List[str], round_type: str) -> List[dict]:
    resources = list(PlatformResource.objects.filter(is_active=True))
    matched: List[dict] = []
    seen_ids = set()
    lower_topics = [t.lower() for t in topics]

    for res in resources:
        haystack = f"{res.title} {res.topic} {res.content}".lower()
        if any(any(word in haystack for word in t.split() if len(word) > 2) for t in lower_topics):
            matched.append({"id": res.id, "title": res.title, "topic": res.topic, "url": res.url})
            seen_ids.add(res.id)

    if not matched:
        for res in resources:
            if res.round_type == round_type and res.id not in seen_ids:
                matched.append({"id": res.id, "title": res.title, "topic": res.topic, "url": res.url})
    return matched[:5]


def _previous_attempt_comparison(interview: Interview, current_score: float) -> tuple[float | None, float | None]:
    prev = (
        Interview.objects.filter(
            user=interview.user,
            interview_type=interview.interview_type,
            status__in=("completed", "partial"),
        )
        .exclude(id=interview.id)
        .order_by("-completed_at", "-started_at")
        .first()
    )
    if not prev:
        return None, None
    return round(prev.overall_score, 2), round(current_score - prev.overall_score, 2)


def _fallback_report_data(interview: Interview, responses: list, reason: str, is_hr: bool, weights: dict) -> dict:
    fb = score_interview(responses)
    if is_hr:
        dims = {
            "communication": round(fb["communication_score"] / 10.0, 1),
            "confidence_and_tone": round(fb["confidence_score"] / 10.0, 1),
            "star_structure": round(fb["technical_score"] / 10.0, 1),
            "self_awareness": round(fb["confidence_score"] / 10.0, 1),
            "role_company_fit": round(fb["technical_score"] / 10.0, 1),
            "professionalism": round(fb["communication_score"] / 10.0, 1),
        }
    else:
        dims = {
            "technical_knowledge": round(fb["technical_score"] / 10.0, 1),
            "depth_of_understanding": round(fb["technical_score"] / 10.0, 1),
            "problem_solving": round(fb["confidence_score"] / 10.0, 1),
            "communication_clarity": round(fb["communication_score"] / 10.0, 1),
            "resume_project_ownership": round(fb["confidence_score"] / 10.0, 1),
        }
    overall = compute_weighted_overall_score(dims, weights)
    breakdown = [
        {
            "question": r.question_text,
            "student_answer": r.answer_text or "(no answer provided)",
            "evidence_feedback": "Evaluated with deterministic fallback scorer due to AI unavailability.",
            "what_to_improve": "Provide concrete technical details, trade-offs, and examples.",
            "ideal_answer": "Structure your answer clearly with core concepts, concrete examples, and measurable impact.",
            "score": round(overall / 10.0, 1),
        }
        for r in responses
    ]
    return {
        "dimensions": dims,
        "overall_score": overall,
        "communication_score": round(dims.get("communication_clarity", dims.get("communication", 5.0)) * 10, 2),
        "technical_score": round(dims.get("technical_knowledge", dims.get("star_structure", 5.0)) * 10, 2),
        "confidence_score": round(dims.get("problem_solving", dims.get("confidence_and_tone", 5.0)) * 10, 2),
        "strengths": [fb["strengths"], "Participated in the interview session.", "Provided responses for evaluation."],
        "weaknesses": [fb["weaknesses"], f"AI evaluation skipped: {reason}", "Review core concepts for deeper answers."],
        "question_breakdown": breakdown,
        "improvement_plan": [fb["suggestions"], "Practice answering with concrete project metrics.", "Review weak topic areas."],
        "recommended_topics": [interview.target_role_title, interview.interview_type.title() + " Fundamentals"],
        "summary_statement": f"{fb['feedback']} (Fallback reason: {reason})",
    }


def generate_ai_feedback(interview: Interview, is_partial: bool = False) -> dict:
    """
    Evaluate an interview against a fixed backend rubric using central Groq LLM service,
    validate with Pydantic, calculate deterministic weighted score, and persist InterviewReport.
    """
    responses = list(interview.responses.all().order_by("order"))
    cfg = AIConfig.get_active()
    is_hr = interview.interview_type in ("hr", "behavioral")
    weights = (cfg.hr_rubric_weights if is_hr else cfg.technical_rubric_weights) or (
        DEFAULT_HR_WEIGHTS if is_hr else DEFAULT_TECH_WEIGHTS
    )
    rubric_version = cfg.rubric_version or "rubric_v1"
    prompt_key = "hr_evaluation" if is_hr else "technical_evaluation"
    prompt_version = PROMPT_VERSIONS[prompt_key]

    qa_pairs = "\n\n".join(
        f"Q{i + 1} [{r.stage}]: {r.question_text}\n"
        f"Candidate Answer: {wrap_untrusted_data('untrusted_answer', r.answer_text.strip() or '(no answer given)', max_chars=1500)}"
        for i, r in enumerate(responses)
    )

    if is_hr:
        rubric_desc = (
            "Score each fixed HR dimension strictly from 0 to 10 (do NOT invent new criteria):\n"
            "- communication (0-10)\n"
            "- confidence_and_tone (0-10)\n"
            "- star_structure (0-10): Situation, Task, Action, Result clarity\n"
            "- self_awareness (0-10)\n"
            "- role_company_fit (0-10)\n"
            "- professionalism (0-10)\n"
        )
        schema_cls = HREvaluationSchema
    else:
        rubric_desc = (
            "Score each fixed Technical dimension strictly from 0 to 10 (do NOT invent new criteria):\n"
            "- technical_knowledge (0-10): technical accuracy & fundamentals\n"
            "- depth_of_understanding (0-10): architecture, edge cases, trade-offs\n"
            "- problem_solving (0-10): structured reasoning\n"
            "- communication_clarity (0-10): clear, concise explanation\n"
            "- resume_project_ownership (0-10): concrete ownership of projects/skills\n"
        )
        schema_cls = TechnicalEvaluationSchema

    messages = [
        {
            "role": "system",
            "content": (
                f"{SECURITY_PREAMBLE}\n"
                f"Rubric version: {rubric_version} | Prompt version: {prompt_version}.\n"
                "You are an impartial senior interviewer performing evidence-based evaluation.\n"
                f"{rubric_desc}\n"
                "Rules:\n"
                "- Base every score and critique on concrete evidence from the candidate's actual answers.\n"
                "- Do NOT inflate scores for empty, vague, or off-topic answers (empty answer => 0-2).\n"
                "- Provide 3 to 5 specific strengths and 3 to 5 specific weaknesses.\n"
                "- Include a question_breakdown entry for EVERY question asked, quoting/summarizing the student's actual answer, "
                "evidence_feedback, what_to_improve, and a concise ideal_answer.\n"
                "- Provide a prioritised improvement_plan (2-6 items) and recommended_topics (2-6 items)."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Interview Type: {interview.interview_type} ({'Partial / Early Termination' if is_partial else 'Completed'})\n"
                f"Target Company: {interview.target_company_name}\n"
                f"Target Role: {interview.target_role_title}\n"
                f"Experience Level: {interview.experience_level}\n\n"
                f"Transcript:\n{qa_pairs}"
            ),
        },
    ]

    try:
        validated, _ = call_llm_json(
            messages=messages,
            schema_model=schema_cls,
            user=interview.user,
            session_id=f"interview_{interview.id}",
            feature=prompt_key,
            temperature=0.2,
            max_tokens=3200,
            max_validation_retries=2,
        )
        dims = validated.dimensions.model_dump()
        overall = compute_weighted_overall_score(dims, weights)
        comm_score = round((dims.get("communication_clarity", dims.get("communication", 0.0))) * 10.0, 2)
        tech_score = round((dims.get("technical_knowledge", dims.get("star_structure", 0.0))) * 10.0, 2)
        conf_score = round((dims.get("problem_solving", dims.get("confidence_and_tone", 0.0))) * 10.0, 2)

        eval_payload = {
            "dimensions": dims,
            "overall_score": overall,
            "communication_score": comm_score,
            "technical_score": tech_score,
            "confidence_score": conf_score,
            "strengths": validated.strengths,
            "weaknesses": validated.weaknesses,
            "question_breakdown": [item.model_dump() for item in validated.question_breakdown],
            "improvement_plan": validated.improvement_plan,
            "recommended_topics": validated.recommended_topics,
            "summary_statement": validated.summary_statement,
        }
    except LLMProviderError as exc:
        logger.warning("Using fallback scoring for interview %s: %s", interview.id, exc.message)
        eval_payload = _fallback_report_data(interview, responses, exc.message, is_hr, weights)

    band = rating_band_for_score(eval_payload["overall_score"])
    resources = _match_platform_resources(eval_payload["recommended_topics"], "hr" if is_hr else "technical")
    prev_score, delta = _previous_attempt_comparison(interview, eval_payload["overall_score"])

    InterviewReport.objects.update_or_create(
        interview=interview,
        defaults={
            "rubric_version": rubric_version,
            "prompt_version": prompt_version,
            "overall_score": eval_payload["overall_score"],
            "rating_band": band,
            "dimension_scores": eval_payload["dimensions"],
            "strengths": eval_payload["strengths"],
            "weaknesses": eval_payload["weaknesses"],
            "question_breakdown": eval_payload["question_breakdown"],
            "improvement_plan": eval_payload["improvement_plan"],
            "recommended_topics": eval_payload["recommended_topics"],
            "resource_links": resources,
            "summary_statement": eval_payload["summary_statement"],
            "previous_attempt_score": prev_score,
            "score_delta": delta,
            "is_partial": is_partial,
        },
    )

    return {
        "communication_score": eval_payload["communication_score"],
        "technical_score": eval_payload["technical_score"],
        "confidence_score": eval_payload["confidence_score"],
        "overall_score": eval_payload["overall_score"],
        "strengths": " | ".join(eval_payload["strengths"]),
        "weaknesses": " | ".join(eval_payload["weaknesses"]),
        "suggestions": " | ".join(eval_payload["improvement_plan"]),
        "feedback": eval_payload["summary_statement"],
    }
