import json
from decouple import config
from anthropic import Anthropic
from .fallback_scoring import score_interview

_api_key = config('ANTHROPIC_API_KEY', default='')
client = Anthropic(api_key=_api_key) if _api_key else None


def _fallback_feedback(responses, reason):
    """
    Used when the API key is missing, invalid, or the call fails for any
    reason (e.g. out of credit). Uses a keyword/rubric-based scorer
    (fallback_scoring.py) that actually checks answer relevance instead
    of a flat completion-rate number, so feedback stays meaningful even
    with zero API cost.
    """
    result = score_interview(responses)
    result['feedback'] = result['feedback'] + f" (Reason AI scoring was skipped: {reason})"
    return result


def generate_ai_feedback(interview):
    """
    Sends the interview's question+answer pairs to Claude and asks for
    real, content-aware scoring (correctness, clarity, depth) instead of
    a word-count heuristic. Falls back gracefully if no API key is set
    or the call fails for any reason.
    """
    responses = list(interview.responses.all().order_by('order'))

    if client is None:
        return _fallback_feedback(responses, 'no ANTHROPIC_API_KEY set')

    qa_pairs = "\n\n".join(
        f"Q{i + 1}: {r.question_text}\nAnswer: {r.answer_text.strip() or '(no answer given)'}"
        for i, r in enumerate(responses)
    )

    prompt = f"""You are an expert interview coach evaluating a candidate's {interview.interview_type} interview.

Here are the questions and the candidate's answers:

{qa_pairs}

Evaluate the candidate honestly and return ONLY a JSON object (no markdown, no preamble, no code fences) with exactly this structure:
{{
  "communication_score": <0-100 integer, based on clarity and structure of answers>,
  "technical_score": <0-100 integer, based on correctness and depth of answers>,
  "confidence_score": <0-100 integer, based on how sure and complete the answers sound>,
  "overall_score": <0-100 integer, weighted average>,
  "strengths": "<2-3 sentences on what the candidate did well>",
  "weaknesses": "<2-3 sentences on what was missing or wrong>",
  "suggestions": "<2-3 sentences of concrete actionable advice>",
  "feedback": "<a short overall summary paragraph>"
}}

Be honest and specific. If an answer is empty, wrong, or off-topic, reflect that clearly in the scores. Do not inflate scores."""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        text = message.content[0].text.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        data = json.loads(text)

        return {
            'communication_score': float(data['communication_score']),
            'technical_score': float(data['technical_score']),
            'confidence_score': float(data['confidence_score']),
            'overall_score': float(data['overall_score']),
            'strengths': data['strengths'],
            'weaknesses': data['weaknesses'],
            'suggestions': data['suggestions'],
            'feedback': data['feedback'],
        }
    except Exception as e:
        return _fallback_feedback(responses, str(e)[:150])
