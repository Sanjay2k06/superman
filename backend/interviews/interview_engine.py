"""RAG-grounded adaptive Technical & HR interview question generation engine."""

import logging
from typing import List, Optional

from pydantic import BaseModel

from services.llm import (
    LLMProviderError,
    PROMPT_VERSIONS,
    SECURITY_PREAMBLE,
    call_llm_json,
    wrap_untrusted_data,
)
from services.rag import format_chunks_for_prompt, retrieve_context
from .models import Interview, InterviewQuestionBank

logger = logging.getLogger(__name__)

TECHNICAL_STAGES = [
    "introduction",
    "resume_projects",
    "skills_fundamentals",
    "role_company",
    "real_world_scenario",
]

HR_STAGES = [
    "introduction",
    "strengths_weaknesses",
    "star_experience",
    "teamwork_conflict",
    "company_role_fit",
    "situational_judgement",
]


class NextQuestionSchema(BaseModel):
    internal_assessment: str
    is_follow_up: bool
    adapted_difficulty: str
    next_stage: str
    question_text: str


def _stages_for_type(interview_type: str) -> List[str]:
    if interview_type in ("hr", "behavioral"):
        return HR_STAGES
    return TECHNICAL_STAGES


def _next_stage(interview: Interview, current_index: int) -> str:
    stages = _stages_for_type(interview.interview_type)
    idx = min(current_index, len(stages) - 1)
    return stages[idx]


def _fallback_question(interview: Interview, stage: str, asked_questions: set[str]) -> dict:
    bank = list(
        InterviewQuestionBank.objects.filter(
            interview_type=interview.interview_type,
            is_active=True,
        ).values_list("text", flat=True)
    )
    for q in bank:
        if q not in asked_questions:
            return {
                "question_text": q,
                "stage": stage,
                "is_follow_up": False,
                "adapted_difficulty": interview.difficulty,
                "retrieved_chunk_ids": [],
                "context_summary": "",
            }

    if interview.interview_type in ("hr", "behavioral"):
        defaults = [
            f"Tell me about yourself and what draws you to the {interview.target_role_title} role at {interview.target_company_name}.",
            "Describe a team project or hackathon where you had to overcome disagreement or tight deadlines. What did you personally do?",
            "Tell me about a time a technical or project approach failed. How did you respond and what did you learn?",
            "What are your key strengths and one area you are actively improving right now?",
            f"Why {interview.target_company_name}, and how do you see yourself growing here?",
        ]
    else:
        defaults = [
            f"Walk me through your background and the most challenging technical project you built for a {interview.target_role_title} role.",
            "How did you architect the core components and handle failures or bottlenecks in your main project?",
            "Explain the trade-offs between SQL and NoSQL databases and when you would choose one over the other.",
            f"For a {interview.target_role_title} at {interview.target_company_name}, how would you design a scalable, fault-tolerant service?",
            "If latency suddenly tripled in production after a release, how would you systematically diagnose and resolve it?",
        ]
    for q in defaults:
        if q not in asked_questions:
            return {
                "question_text": q,
                "stage": stage,
                "is_follow_up": False,
                "adapted_difficulty": interview.difficulty,
                "retrieved_chunk_ids": [],
                "context_summary": "",
            }
    return {
        "question_text": "Is there anything else from your projects or experience you would like to highlight before we wrap up?",
        "stage": stage,
        "is_follow_up": False,
        "adapted_difficulty": interview.difficulty,
        "retrieved_chunk_ids": [],
        "context_summary": "",
    }


def generate_next_interview_turn(interview: Interview) -> dict:
    """
    Generate the next adaptive interview question grounded in:
    - Real ChromaDB RAG retrieval (student's private resume/projects/skills + company/role KB)
    - Prior conversation transcript
    - Current interview stage & difficulty
    """
    existing_responses = list(interview.responses.all().order_by("order"))
    answered_count = len([r for r in existing_responses if r.answer_text.strip()])
    asked_questions = {r.question_text for r in existing_responses}
    target_stage = _next_stage(interview, len(existing_responses))

    last_qa = existing_responses[-1] if existing_responses else None
    if last_qa and last_qa.answer_text.strip():
        rag_query = (
            f"{interview.interview_type} {interview.target_role_title} {interview.target_company_name} "
            f"{target_stage} {last_qa.question_text} {last_qa.answer_text[:300]}"
        )
    else:
        rag_query = (
            f"{interview.interview_type} {interview.target_role_title} {interview.target_company_name} "
            "student projects technical skills achievements hackathons experience"
        )

    chunks = retrieve_context(
        query=rag_query,
        user=interview.user,
        session_id=f"interview_{interview.id}",
        resume_id=interview.resume_id,
        company_id=interview.company_id,
        role_id=interview.role_id,
        include_student_resume=bool(interview.resume_id),
        include_public_kb=True,
        top_k=5,
        min_score=0.18,
    )
    context_block = format_chunks_for_prompt(chunks)
    chunk_ids = [c.chunk_id for c in chunks]

    transcript_lines = []
    for idx, r in enumerate(existing_responses, 1):
        safe_ans = wrap_untrusted_data("untrusted_answer", r.answer_text or "(no answer)", max_chars=1200)
        transcript_lines.append(f"Turn {idx} [{r.stage}]:\nInterviewer: {r.question_text}\nCandidate: {safe_ans}")
    transcript_block = "\n\n".join(transcript_lines) or "No prior turns yet. This is Turn 1."

    is_hr = interview.interview_type in ("hr", "behavioral")
    prompt_key = "hr_question" if is_hr else "technical_question"
    prompt_ver = PROMPT_VERSIONS[prompt_key]

    if is_hr:
        persona_rules = (
            "You are conducting a personalised HR / Behavioural interview.\n"
            "Focus areas: self-introduction, strengths/weaknesses, career goals, why this company/role, "
            "teamwork, leadership, conflict handling, failure & learning, pressure/deadlines, situational judgement.\n"
            "If the retrieved candidate resume mentions hackathons, internships, leadership roles, or projects, "
            "ask specifically about their personal contribution, collaboration, conflicts, and learning outcomes.\n"
            "If the candidate already answered a question, evaluate it internally using STAR and decide whether "
            "a probing follow-up question is needed before moving to the next stage."
        )
    else:
        persona_rules = (
            "You are conducting a personalised Technical Discussion interview.\n"
            "Progress naturally across: introduction -> resume projects -> technical skills -> CS fundamentals -> "
            "role/company architecture -> real-world scenario.\n"
            "If the retrieved resume mentions specific projects, hardware (e.g., ESP32, sensors), frameworks, or "
            "technologies, ask deep technical questions about design choices, protocols, challenges, and scaling.\n"
            "If the candidate already answered a question, evaluate technical depth internally and ask a targeted "
            "follow-up if shallow/incomplete, or advance to the next stage."
        )

    messages = [
        {
            "role": "system",
            "content": (
                f"{SECURITY_PREAMBLE}\n"
                f"Prompt version: {prompt_ver}.\n"
                f"{persona_rules}\n\n"
                "CRITICAL RULES:\n"
                "1. Ask ONLY ONE clear question in `question_text`.\n"
                "2. NEVER reveal ideal answers or give coaching feedback during the active interview.\n"
                "3. Do NOT repeat any previously asked question.\n"
                "4. Ground your question in the retrieved <untrusted_context> resume/project/company facts when present.\n"
                "5. Keep `adapted_difficulty` one of: easy, medium, hard.\n"
                "6. Return strictly valid JSON matching the schema."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Interview Type: {interview.interview_type}\n"
                f"Target Company: {interview.target_company_name}\n"
                f"Target Role: {interview.target_role_title}\n"
                f"Experience Level: {interview.experience_level}\n"
                f"Current Difficulty: {interview.difficulty}\n"
                f"Turn Number: {len(existing_responses) + 1} of {interview.max_questions}\n"
                f"Suggested Stage: {target_stage}\n\n"
                f"<untrusted_context>\n{context_block}\n</untrusted_context>\n\n"
                f"Conversation So Far:\n{transcript_block}"
            ),
        },
    ]

    try:
        validated, _ = call_llm_json(
            messages=messages,
            schema_model=NextQuestionSchema,
            user=interview.user,
            session_id=f"interview_{interview.id}",
            feature=prompt_key,
            temperature=0.35,
            max_tokens=1600,
        )
        question_text = validated.question_text.strip()
        if not question_text or question_text in asked_questions:
            return _fallback_question(interview, target_stage, asked_questions)
        return {
            "question_text": question_text,
            "stage": validated.next_stage or target_stage,
            "is_follow_up": bool(validated.is_follow_up) if answered_count > 0 else False,
            "adapted_difficulty": validated.adapted_difficulty if validated.adapted_difficulty in ("easy", "medium", "hard") else interview.difficulty,
            "retrieved_chunk_ids": chunk_ids,
            "context_summary": context_block[:400],
        }
    except Exception as exc:
        logger.warning("Groq question generation fallback for interview %s: %s", interview.id, exc)
        fb = _fallback_question(interview, target_stage, asked_questions)
        fb["retrieved_chunk_ids"] = chunk_ids
        fb["context_summary"] = context_block[:400]
        return fb
