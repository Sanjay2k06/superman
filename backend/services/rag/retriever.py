"""Genuine hybrid RAG retriever with strict student isolation, company/role filters, and logging."""

import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from platform_core.models import RAGRetrievalLog
from services.llm import sanitize_untrusted_text
from .embeddings import embed_query
from .vector_store import query_collection

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: str
    text: str
    score: float
    document_type: str
    source_type: str
    topic: str
    metadata: Dict[str, Any]


def _keyword_overlap_score(query: str, text: str) -> float:
    q_tokens = set(re.findall(r"[a-z0-9_+#.-]{2,}", query.lower()))
    if not q_tokens:
        return 0.0
    t_tokens = set(re.findall(r"[a-z0-9_+#.-]{2,}", text.lower()))
    return len(q_tokens & t_tokens) / max(len(q_tokens), 1)


def _run_slice_query(
    *,
    query: str,
    query_vec: List[float],
    where: Dict[str, Any],
    n_results: int,
    persist_dir: Optional[str],
) -> List[RetrievedChunk]:
    res = query_collection(
        query_embedding=query_vec,
        where=where,
        n_results=n_results,
        persist_dir=persist_dir,
    )
    ids = res.get("ids", [[]])[0]
    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    distances = res.get("distances", [[]])[0]

    items: List[RetrievedChunk] = []
    for cid, doc_text, meta, dist in zip(ids, docs, metas, distances):
        cosine_sim = max(0.0, 1.0 - float(dist))
        kw_score = _keyword_overlap_score(query, doc_text)
        combined = round(0.82 * cosine_sim + 0.18 * kw_score, 4)
        items.append(
            RetrievedChunk(
                chunk_id=cid,
                text=doc_text,
                score=combined,
                document_type=str(meta.get("document_type", "")),
                source_type=str(meta.get("source_type", "")),
                topic=str(meta.get("topic", "")),
                metadata=meta,
            )
        )
    return items


def retrieve_context(
    *,
    query: str,
    user=None,
    session_id: str = "",
    resume_id: Optional[int] = None,
    company_id: Optional[int] = None,
    role_id: Optional[int] = None,
    document_types: Optional[List[str]] = None,
    include_student_resume: bool = True,
    include_public_kb: bool = True,
    top_k: int = 5,
    min_score: float = 0.22,
    persist_dir: Optional[str] = None,
) -> List[RetrievedChunk]:
    """
    Retrieve relevant context chunks with:
    - Strict student-level isolation (only chunks where student_id == str(user.id)).
    - Optional resume_id scoping when a specific resume is selected for interview/preview.
    - Optional company_id / role_id / document_type metadata filters on public KB.
    - Relevance threshold filtering so unrelated queries do not leak noisy chunks.
    - Persistent RAGRetrievalLog entry for admin monitoring.
    """
    start = time.monotonic()
    filters_logged: Dict[str, Any] = {
        "student_id": str(user.id) if user and getattr(user, "is_authenticated", False) else None,
        "resume_id": str(resume_id) if resume_id else None,
        "company_id": str(company_id) if company_id else None,
        "role_id": str(role_id) if role_id else None,
        "document_types": document_types or [],
        "min_score": min_score,
    }

    if not query or not query.strip():
        return []

    try:
        query_vec = embed_query(query.strip())
        candidates: List[RetrievedChunk] = []

        # 1. Student-private slice (strictly filtered by student_id and optional resume_id)
        if include_student_resume and user and getattr(user, "is_authenticated", False):
            student_clauses: List[Dict[str, Any]] = [{"student_id": str(user.id)}]
            if resume_id:
                student_clauses.append({"resume_id": str(resume_id)})
            if document_types:
                student_clauses.append({"document_type": {"$in": document_types}})
            student_where = student_clauses[0] if len(student_clauses) == 1 else {"$and": student_clauses}
            candidates.extend(
                _run_slice_query(
                    query=query,
                    query_vec=query_vec,
                    where=student_where,
                    n_results=max(top_k, 4),
                    persist_dir=persist_dir,
                )
            )

        # 2. Public knowledge base slice (never includes any student's private resume)
        if include_public_kb:
            public_clauses: List[Dict[str, Any]] = [{"is_public": True}]
            if document_types:
                public_clauses.append({"document_type": {"$in": document_types}})
            if company_id:
                candidates.extend(
                    _run_slice_query(
                        query=query,
                        query_vec=query_vec,
                        where={"$and": public_clauses + [{"company_id": str(company_id)}]},
                        n_results=3,
                        persist_dir=persist_dir,
                    )
                )
            if role_id:
                candidates.extend(
                    _run_slice_query(
                        query=query,
                        query_vec=query_vec,
                        where={"$and": public_clauses + [{"role_id": str(role_id)}]},
                        n_results=3,
                        persist_dir=persist_dir,
                    )
                )
            public_where = public_clauses[0] if len(public_clauses) == 1 else {"$and": public_clauses}
            candidates.extend(
                _run_slice_query(
                    query=query,
                    query_vec=query_vec,
                    where=public_where,
                    n_results=max(top_k, 4),
                    persist_dir=persist_dir,
                )
            )

        # Deduplicate, enforce student ownership & resume isolation defense-in-depth, threshold & sort
        user_id_str = str(user.id) if user and getattr(user, "is_authenticated", False) else ""
        resume_id_str = str(resume_id) if resume_id else ""
        seen = set()
        filtered: List[RetrievedChunk] = []
        for item in candidates:
            if item.chunk_id in seen:
                continue
            seen.add(item.chunk_id)
            chunk_owner = str(item.metadata.get("student_id", "") or "")
            if chunk_owner and chunk_owner != user_id_str:
                continue
            chunk_resume = str(item.metadata.get("resume_id", "") or "")
            if resume_id_str and chunk_resume and chunk_resume != resume_id_str:
                continue
            if item.score >= min_score:
                filtered.append(item)

        filtered.sort(key=lambda c: c.score, reverse=True)
        results = filtered[:top_k]

        latency_ms = int((time.monotonic() - start) * 1000)
        try:
            RAGRetrievalLog.objects.create(
                user=user if user and getattr(user, "is_authenticated", False) else None,
                session_id=str(session_id or ""),
                query_text=query[:500],
                filters_used=filters_logged,
                retrieved_count=len(results),
                top_score=results[0].score if results else 0.0,
                chunk_ids=[r.chunk_id for r in results],
                latency_ms=latency_ms,
            )
        except Exception as log_exc:
            logger.warning("Failed to persist RAGRetrievalLog: %s", log_exc)
        return results
    except Exception as exc:
        logger.exception("RAG retrieval failed")
        latency_ms = int((time.monotonic() - start) * 1000)
        try:
            RAGRetrievalLog.objects.create(
                user=user if user and getattr(user, "is_authenticated", False) else None,
                session_id=str(session_id or ""),
                query_text=query[:500],
                filters_used=filters_logged,
                retrieved_count=0,
                top_score=0.0,
                chunk_ids=[],
                latency_ms=latency_ms,
                error_message=str(exc)[:400],
            )
        except Exception:
            pass
        return []


def format_chunks_for_prompt(chunks: List[RetrievedChunk]) -> str:
    """Format retrieved chunks safely as untrusted context blocks for Groq prompts."""
    if not chunks:
        return "No relevant knowledge-base or resume context retrieved."
    lines = []
    for i, c in enumerate(chunks, 1):
        safe_txt = sanitize_untrusted_text(c.text, max_chars=900)
        lines.append(
            f"[Context {i} | type={c.document_type} | topic={c.topic or 'general'} | relevance={c.score:.2f}]\n{safe_txt}"
        )
    return "\n\n".join(lines)
