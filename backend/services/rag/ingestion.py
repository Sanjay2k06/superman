"""Document ingestion pipeline: cleaning, chunking, metadata tagging, indexing, updating, deletion."""

import hashlib
import logging
import re
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.utils import timezone

from platform_core.models import RAGChunk, RAGDocument
from .embeddings import embed_texts
from .vector_store import delete_by_document_id, delete_by_resume_id, upsert_chunks

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> List[str]:
    """Split text into overlapping, semantically coherent chunks."""
    cleaned = clean_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: List[str] = []
    start = 0
    length = len(cleaned)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer breaking on newline or sentence boundary
            boundary = max(
                cleaned.rfind("\n", start + chunk_size // 2, end),
                cleaned.rfind(". ", start + chunk_size // 2, end),
                cleaned.rfind(" ", start + chunk_size // 2, end),
            )
            if boundary > start:
                end = boundary + 1
        chunk = cleaned[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= length:
            break
        start = max(end - overlap, start + 1)
    return chunks


def compute_hash(text: str) -> str:
    return hashlib.sha256(clean_text(text).encode("utf-8")).hexdigest()


def index_document(
    *,
    title: str,
    content: str,
    document_type: str,
    source_type: str = "platform",
    source_ref_id: str = "",
    student=None,
    resume_id: Optional[int] = None,
    company=None,
    role=None,
    topic: str = "",
    force_reindex: bool = False,
    persist_dir: Optional[str] = None,
) -> RAGDocument:
    """
    Ingest, chunk, embed, and persist a document into ChromaDB + RAGDocument/RAGChunk tables.
    Handles duplicate detection via content_hash and updates stale chunks cleanly.
    """
    cleaned = clean_text(content)
    content_hash = compute_hash(cleaned)
    embedding_model_name = getattr(settings, "EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    lookup: Dict[str, Any] = {
        "document_type": document_type,
        "source_type": source_type,
        "source_ref_id": str(source_ref_id or ""),
        "student": student,
    }
    doc, created = RAGDocument.objects.get_or_create(
        **lookup,
        defaults={
            "title": title[:255],
            "resume_id": resume_id,
            "company": company,
            "role": role,
            "topic": topic[:120],
            "content_hash": content_hash,
            "embedding_model": embedding_model_name,
            "status": "pending",
        },
    )

    if not created and not force_reindex and doc.status == "indexed" and doc.content_hash == content_hash:
        return doc

    doc.title = title[:255]
    doc.resume_id = resume_id
    doc.company = company
    doc.role = role
    doc.topic = topic[:120]
    doc.content_hash = content_hash
    doc.embedding_model = embedding_model_name
    doc.error_message = ""

    if not cleaned:
        doc.status = "failed"
        doc.error_message = "Document contains no indexable text."
        doc.chunk_count = 0
        doc.save()
        return doc

    try:
        chunks = chunk_text(cleaned)
        # Remove previous vectors/chunks if updating an existing document
        delete_by_document_id(doc.id, persist_dir=persist_dir)
        doc.chunks.all().delete()

        embeddings = embed_texts(chunks)
        now_iso = timezone.now().isoformat()
        is_public = student is None

        chroma_ids: List[str] = []
        metadatas: List[Dict[str, Any]] = []
        chunk_rows: List[RAGChunk] = []

        for idx, chunk in enumerate(chunks):
            cid = f"doc_{doc.id}_chunk_{idx}"
            meta = {
                "document_id": str(doc.id),
                "document_type": document_type,
                "source_type": source_type,
                "source_ref_id": str(source_ref_id or ""),
                "student_id": str(student.id) if student else "",
                "resume_id": str(resume_id) if resume_id else "",
                "company_id": str(company.id) if company else "",
                "role_id": str(role.id) if role else "",
                "topic": topic or "",
                "is_public": is_public,
                "created_at": now_iso,
            }
            chroma_ids.append(cid)
            metadatas.append(meta)
            chunk_rows.append(
                RAGChunk(
                    document=doc,
                    chroma_id=cid,
                    chunk_index=idx,
                    text=chunk,
                    metadata=meta,
                )
            )

        upsert_chunks(
            ids=chroma_ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas,
            persist_dir=persist_dir,
        )
        RAGChunk.objects.bulk_create(chunk_rows)

        doc.chunk_count = len(chunks)
        doc.status = "indexed"
        doc.indexed_at = timezone.now()
        doc.save()
        return doc
    except Exception as exc:
        logger.exception("RAG indexing failed for document %s", doc.id)
        doc.status = "failed"
        doc.error_message = str(exc)[:500]
        doc.save()
        return doc


def index_resume_for_rag(resume, parsed_data=None, persist_dir: Optional[str] = None) -> List[RAGDocument]:
    """
    Index a student's resume, projects, and technical skills as separate,
    strictly student-scoped RAG documents.
    """
    docs: List[RAGDocument] = []
    student = resume.user

    # 1. Core resume summary/experience document
    parts = []
    if parsed_data:
        if parsed_data.professional_summary:
            parts.append(f"Professional Summary: {parsed_data.professional_summary}")
        if parsed_data.education:
            parts.append(f"Education: {parsed_data.education}")
        if parsed_data.work_experience:
            parts.append(f"Work Experience: {parsed_data.work_experience}")
        if parsed_data.internships:
            parts.append(f"Internships: {parsed_data.internships}")
        if parsed_data.certifications:
            parts.append(f"Certifications: {parsed_data.certifications}")
        if parsed_data.achievements:
            parts.append(f"Achievements & Hackathons: {parsed_data.achievements}")
        if parsed_data.positions_of_responsibility:
            parts.append(f"Positions of Responsibility: {parsed_data.positions_of_responsibility}")
    resume_overview = "\n\n".join(parts) or resume.raw_text
    if resume_overview:
        docs.append(
            index_document(
                title=f"Resume Overview - {student.username}",
                content=resume_overview,
                document_type="resume",
                source_type="student_resume",
                source_ref_id=f"resume:{resume.id}",
                student=student,
                resume_id=resume.id,
                topic="resume_overview",
                force_reindex=True,
                persist_dir=persist_dir,
            )
        )

    # 2. Student projects document
    projects_text = ""
    if parsed_data and parsed_data.projects:
        projects_text = f"Student Projects:\n{parsed_data.projects}"
    elif resume.extracted_projects:
        projects_text = f"Student Projects:\n{resume.extracted_projects}"
    if projects_text.strip():
        docs.append(
            index_document(
                title=f"Projects - {student.username}",
                content=projects_text,
                document_type="student_project",
                source_type="student_resume",
                source_ref_id=f"resume:{resume.id}:projects",
                student=student,
                resume_id=resume.id,
                topic="projects",
                force_reindex=True,
                persist_dir=persist_dir,
            )
        )

    # 3. Student technical skills document
    skills_parts = []
    if parsed_data:
        for label, val in [
            ("Technical Skills", parsed_data.technical_skills),
            ("Programming Languages", parsed_data.programming_languages),
            ("Frameworks", parsed_data.frameworks),
            ("Technologies", parsed_data.technologies),
        ]:
            if val:
                skills_parts.append(f"{label}: {val}")
    elif resume.extracted_skills:
        skills_parts.append(f"Technical Skills: {resume.extracted_skills}")
    skills_text = "\n".join(skills_parts)
    if skills_text.strip():
        docs.append(
            index_document(
                title=f"Skills - {student.username}",
                content=skills_text,
                document_type="student_skill",
                source_type="student_resume",
                source_ref_id=f"resume:{resume.id}:skills",
                student=student,
                resume_id=resume.id,
                topic="skills",
                force_reindex=True,
                persist_dir=persist_dir,
            )
        )

    return docs


def delete_resume_vectors(resume_id: int, persist_dir: Optional[str] = None) -> None:
    """Delete all Chroma vectors and RAGDocument rows associated with a resume."""
    delete_by_resume_id(resume_id, persist_dir=persist_dir)
    RAGDocument.objects.filter(resume_id=resume_id).delete()


def delete_rag_document(document: RAGDocument, persist_dir: Optional[str] = None) -> None:
    delete_by_document_id(document.id, persist_dir=persist_dir)
    document.delete()
