"""
Free, offline fallback scorer for interview answers.

This is used automatically when ANTHROPIC_API_KEY is missing, invalid, or
out of credit, so the app still gives meaningful feedback instead of a flat
"AI unavailable" message. It's not as nuanced as Claude, but it actually
checks whether the answer contains the concepts the question is looking
for, instead of just counting words.

How it works:
1. Each known interview question (from seed_data.py) has a short list of
   expected keywords/concepts a good answer should mention.
2. The candidate's answer is checked for how many of those keywords it
   covers (case-insensitive, substring match).
3. Combined with basic structure signals (length, sentence count) to
   produce communication / technical / confidence scores.
4. Unknown questions (e.g. custom ones added later) fall back to a
   generic relevance check: how much the answer's vocabulary overlaps
   with the question's own key terms.
"""

import re

STOPWORDS = {
    'the', 'a', 'an', 'is', 'are', 'was', 'were', 'in', 'on', 'at', 'of',
    'to', 'and', 'or', 'for', 'with', 'how', 'what', 'why', 'do', 'you',
    'your', 'it', 'this', 'that', 'be', 'as', 'when', 'which', 'would',
    'describe', 'explain', 'tell', 'me', 'about', 'a', 'i', 'if',
}

# Maps a distinctive substring of a known question to the concepts a
# strong answer should touch on. Matching is fuzzy (substring, lowercase)
# so minor wording differences still hit.
KEYWORD_MAP = {
    "sql and nosql": ["schema", "relational", "structured", "flexible", "scale", "table", "document", "acid"],
    "binary search": ["log n", "logarithmic", "sorted", "divide", "half", "o(log"],
    "rest api": ["stateless", "http", "resource", "endpoint", "get", "post", "json", "client-server"],
    "synchronous and asynchronous": ["blocking", "non-blocking", "callback", "await", "thread", "wait"],
    "garbage collection": ["memory", "reference", "unused", "heap", "allocate", "free"],
    "process and a thread": ["memory space", "lightweight", "shared", "independent", "context switch"],
    "normalization": ["redundancy", "table", "duplicate", "relation", "normal form"],
    "authentication and authorization": ["identity", "login", "permission", "access", "who", "what"],
    "url shortening": ["hash", "database", "redirect", "unique", "encode", "collision"],
    "sql joins": ["inner", "left", "right", "full", "match", "table", "combine"],

    "tell me about yourself": ["experience", "skill", "background", "project", "study", "interest"],
    "why do you want to work": ["growth", "company", "role", "opportunity", "mission", "learn"],
    "handled conflict": ["communicate", "resolve", "listen", "compromise", "discuss", "calm"],
    "greatest strengths and weaknesses": ["strength", "weakness", "improve", "skill", "learn"],
    "5 years": ["growth", "learn", "career", "goal", "skill", "role"],
    "hire you over": ["skill", "experience", "unique", "value", "contribute"],
    "difficult teammate": ["communicate", "understand", "resolve", "patience", "collaborate"],
    "criticism from a manager": ["listen", "improve", "feedback", "learn", "accept"],

    "challenging project": ["obstacle", "solve", "team", "learn", "overcome", "plan"],
    "time you failed": ["mistake", "learn", "improve", "responsibility", "growth"],
    "tight deadlines": ["prioritize", "plan", "focus", "time", "manage", "organize"],
    "worked in a team": ["collaborate", "communicate", "role", "together", "goal"],
    "took initiative": ["proactive", "own", "started", "responsibility", "lead"],
    "learn something new quickly": ["research", "practice", "adapt", "focus", "resource"],

    "reverse a linked list": ["pointer", "node", "next", "iterative", "recursive", "traverse"],
    "duplicate elements": ["hash", "set", "sort", "o(n)", "array", "map"],
    "recursion": ["base case", "call itself", "stack", "function", "recursive"],
    "optimize a slow database query": ["index", "explain", "query plan", "join", "select", "cache"],
    "stack and a queue": ["lifo", "fifo", "push", "pop", "enqueue", "dequeue"],
    "cycle in a linked list": ["fast", "slow", "pointer", "floyd", "visited", "hash"],
    "hash map": ["bucket", "key", "value", "collision", "hash function", "index"],
    "two sum": ["hash map", "complement", "target", "index", "o(n)"],
}


def _match_keywords(question_text, answer_text):
    q_lower = question_text.lower()
    a_lower = answer_text.lower()

    for key, keywords in KEYWORD_MAP.items():
        if key in q_lower:
            hits = sum(1 for kw in keywords if kw in a_lower)
            coverage = hits / len(keywords) if keywords else 0
            return coverage

    # Unknown question: fall back to generic relevance — how much of the
    # question's own key terms show up in the answer.
    q_words = set(re.findall(r"[a-z']+", q_lower)) - STOPWORDS
    a_words = set(re.findall(r"[a-z']+", a_lower)) - STOPWORDS
    if not q_words:
        return 0.4
    overlap = len(q_words & a_words) / len(q_words)
    return min(1.0, overlap + 0.2)  # small baseline so a relevant-but-short answer isn't zeroed out


def score_interview(responses):
    """
    responses: iterable of InterviewResponse objects (question_text, answer_text)
    Returns the same dict shape as the AI scorer.
    """
    responses = list(responses)
    answered = [r for r in responses if r.answer_text.strip()]

    if not responses:
        return {
            'communication_score': 0, 'technical_score': 0, 'confidence_score': 0, 'overall_score': 0,
            'strengths': 'No questions were recorded.', 'weaknesses': 'N/A', 'suggestions': 'N/A',
            'feedback': 'No interview data to score.',
        }

    completion_ratio = len(answered) / len(responses)

    relevance_scores = [_match_keywords(r.question_text, r.answer_text) for r in answered] if answered else [0]
    avg_relevance = sum(relevance_scores) / len(relevance_scores)

    lengths = [len(r.answer_text.split()) for r in answered] if answered else [0]
    avg_len = sum(lengths) / len(lengths)
    # Reward answers that are reasonably developed (roughly 15-120 words is a healthy spoken-answer range)
    length_score = min(1.0, avg_len / 40) if avg_len < 40 else min(1.0, 1.2 - (avg_len - 40) / 300)
    length_score = max(0.15, length_score)

    technical = round(min(100, max(15, avg_relevance * 100)), 2)
    communication = round(min(100, max(15, (length_score * 60 + completion_ratio * 40))), 2)
    confidence = round(min(100, max(15, (technical + communication) / 2)), 2)
    overall = round((technical + communication + confidence) / 3, 2)

    strengths, weaknesses, suggestions = [], [], []

    if completion_ratio == 1:
        strengths.append("Answered every question in the session.")
    else:
        weaknesses.append(f"Only {len(answered)}/{len(responses)} questions were answered.")
        suggestions.append("Try to attempt every question, even briefly, within the time limit.")

    if avg_relevance >= 0.5:
        strengths.append("Answers covered the key concepts the questions were looking for.")
    else:
        weaknesses.append("Several answers missed the core concepts the question was testing.")
        suggestions.append("Review the underlying topic before answering — aim to name the specific terms/technique the question is testing.")

    if avg_len < 15:
        weaknesses.append("Answers were quite short and could use more detail.")
        suggestions.append("Expand answers with a brief example or step-by-step reasoning.")
    elif avg_len > 150:
        weaknesses.append("Answers ran long — aim for a more concise, structured response.")
        suggestions.append("Practice trimming answers to the most relevant points using the STAR method.")
    else:
        strengths.append("Answer length was well-balanced — detailed without rambling.")

    return {
        'communication_score': communication,
        'technical_score': technical,
        'confidence_score': confidence,
        'overall_score': overall,
        'strengths': ' '.join(strengths) or 'Completed the interview session.',
        'weaknesses': ' '.join(weaknesses) or 'No major weaknesses detected.',
        'suggestions': ' '.join(suggestions) or 'Keep practicing regularly to maintain consistency.',
        'feedback': (
            f"Scored {overall}/100 using offline keyword-based evaluation (no AI credit used). "
            f"{' '.join(strengths + weaknesses)}"
        ),
    }
