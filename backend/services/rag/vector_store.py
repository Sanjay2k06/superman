"""Persistent ChromaDB client and collection wrapper."""

import logging
import os
import threading
from typing import Any, Dict, List, Optional

from django.conf import settings

logger = logging.getLogger(__name__)

_client_lock = threading.Lock()
_client_cache: Dict[str, Any] = {}

COLLECTION_NAME = "interview_knowledge_base"


def get_chroma_client(persist_dir: Optional[str] = None):
    """Return a persistent ChromaDB client for the configured directory."""
    target_dir = str(persist_dir or getattr(settings, "CHROMA_PERSIST_DIR", "chroma_data"))
    os.makedirs(target_dir, exist_ok=True)
    with _client_lock:
        if target_dir not in _client_cache:
            import chromadb

            _client_cache[target_dir] = chromadb.PersistentClient(path=target_dir)
        return _client_cache[target_dir]


def reset_chroma_client_cache():
    with _client_lock:
        _client_cache.clear()


def get_collection(persist_dir: Optional[str] = None):
    client = get_chroma_client(persist_dir=persist_dir)
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def upsert_chunks(
    *,
    ids: List[str],
    documents: List[str],
    embeddings: List[List[float]],
    metadatas: List[Dict[str, Any]],
    persist_dir: Optional[str] = None,
) -> None:
    if not ids:
        return
    collection = get_collection(persist_dir=persist_dir)
    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )


def delete_by_document_id(document_id: int, persist_dir: Optional[str] = None) -> None:
    collection = get_collection(persist_dir=persist_dir)
    collection.delete(where={"document_id": str(document_id)})


def delete_by_resume_id(resume_id: int, persist_dir: Optional[str] = None) -> None:
    collection = get_collection(persist_dir=persist_dir)
    collection.delete(where={"resume_id": str(resume_id)})


def count_resume_vectors(resume_id: int, persist_dir: Optional[str] = None) -> int:
    """Return actual number of vector chunks stored in ChromaDB for a resume_id."""
    try:
        collection = get_collection(persist_dir=persist_dir)
        res = collection.get(where={"resume_id": str(resume_id)}, include=[])
        return len(res.get("ids") or [])
    except Exception as exc:
        logger.warning("Failed to count Chroma vectors for resume %s: %s", resume_id, exc)
        return 0


def get_resume_chunks(resume_id: int, student_id: int, persist_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return stored ChromaDB chunks and metadata strictly scoped to resume_id and student_id."""
    try:
        collection = get_collection(persist_dir=persist_dir)
        res = collection.get(
            where={"$and": [{"resume_id": str(resume_id)}, {"student_id": str(student_id)}]},
            include=["documents", "metadatas"],
        )
        ids = res.get("ids") or []
        docs = res.get("documents") or []
        metas = res.get("metadatas") or []
        return [
            {"chunk_id": cid, "text": doc, "metadata": meta or {}}
            for cid, doc, meta in zip(ids, docs, metas)
        ]
    except Exception as exc:
        logger.warning("Failed to fetch Chroma chunks for resume %s: %s", resume_id, exc)
        return []


def query_collection(
    *,
    query_embedding: List[float],
    where: Optional[Dict[str, Any]] = None,
    n_results: int = 6,
    persist_dir: Optional[str] = None,
) -> Dict[str, Any]:
    collection = get_collection(persist_dir=persist_dir)
    total = collection.count()
    if total == 0:
        return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
    kwargs: Dict[str, Any] = {
        "query_embeddings": [query_embedding],
        "n_results": min(n_results, total),
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where
    return collection.query(**kwargs)
