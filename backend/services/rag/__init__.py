"""RAG service exports."""

from .embeddings import embed_query, embed_texts, get_embedding_model
from .ingestion import (
    chunk_text,
    clean_text,
    delete_rag_document,
    delete_resume_vectors,
    index_document,
    index_resume_for_rag,
)
from .retriever import RetrievedChunk, format_chunks_for_prompt, retrieve_context
from .seed_knowledge import seed_companies_and_roles
from .vector_store import count_resume_vectors, get_resume_chunks

__all__ = [
    "embed_query",
    "embed_texts",
    "get_embedding_model",
    "chunk_text",
    "clean_text",
    "index_document",
    "index_resume_for_rag",
    "delete_resume_vectors",
    "delete_rag_document",
    "retrieve_context",
    "format_chunks_for_prompt",
    "RetrievedChunk",
    "seed_companies_and_roles",
    "count_resume_vectors",
    "get_resume_chunks",
]
