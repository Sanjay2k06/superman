from rest_framework import serializers
from platform_core.models import RAGDocument, RAGRetrievalLog
from services.rag.vector_store import count_resume_vectors
from .models import Resume, ResumeParsedData


class ResumeParsedDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResumeParsedData
        fields = [
            "full_name",
            "email",
            "phone",
            "location",
            "professional_summary",
            "education",
            "college_university",
            "degree",
            "graduation_year",
            "technical_skills",
            "programming_languages",
            "frameworks",
            "technologies",
            "projects",
            "work_experience",
            "internships",
            "certifications",
            "achievements",
            "positions_of_responsibility",
            "structured_json",
            "ats_analysis",
            "jd_analysis",
            "updated_at",
        ]


class ResumeSerializer(serializers.ModelSerializer):
    # Never expose a public file URL; serve only through authenticated download endpoint
    has_file = serializers.SerializerMethodField()
    parsed_data = ResumeParsedDataSerializer(read_only=True)
    rag_indexing = serializers.SerializerMethodField()
    pipeline = serializers.SerializerMethodField()

    class Meta:
        model = Resume
        fields = [
            "id",
            "original_filename",
            "file_type",
            "file_size_bytes",
            "extraction_method",
            "ai_consent",
            "is_confirmed",
            "has_file",
            "uploaded_at",
            "extracted_name",
            "extracted_email",
            "extracted_phone",
            "extracted_skills",
            "extracted_education",
            "extracted_projects",
            "raw_text",
            "resume_score",
            "suggestions",
            "parsed_data",
            "rag_indexing",
            "pipeline",
        ]

    def get_has_file(self, obj):
        return bool(obj.file)

    def _compute_rag_snapshot(self, obj):
        cached = getattr(obj, "_rag_snapshot_cache", None)
        if cached is not None:
            return cached

        docs = list(RAGDocument.objects.filter(resume_id=obj.id))
        verified_vectors = count_resume_vectors(obj.id)
        failed = [d for d in docs if d.status == "failed"]
        indexed = [d for d in docs if d.status == "indexed"]
        if verified_vectors > 0 and indexed:
            status = "indexed"
        elif failed:
            status = "failed"
        else:
            status = "not_indexed"
        latest_doc = max(docs, key=lambda d: d.updated_at) if docs else None

        # Find latest retrieval log touching this resume or user
        last_log = (
            RAGRetrievalLog.objects.filter(user=obj.user)
            .order_by("-created_at")
            .first()
        )
        matching_logs = [
            l for l in RAGRetrievalLog.objects.filter(user=obj.user).order_by("-created_at")[:15]
            if str((l.filters_used or {}).get("resume_id") or "") == str(obj.id)
            or l.session_id == f"resume_preview_{obj.id}"
        ]
        chosen_log = matching_logs[0] if matching_logs else last_log
        last_retrieval = None
        if chosen_log:
            last_retrieval = {
                "status": "error" if chosen_log.error_message else ("hit" if chosen_log.retrieved_count > 0 else "miss"),
                "retrieved_count": chosen_log.retrieved_count,
                "top_score": chosen_log.top_score,
                "latency_ms": chosen_log.latency_ms,
                "session_id": chosen_log.session_id,
                "created_at": chosen_log.created_at.isoformat() if chosen_log.created_at else None,
                "error_message": chosen_log.error_message,
            }

        snap = {
            "status": status,
            "verified_in_chroma": verified_vectors > 0,
            "retrieval_ready": verified_vectors > 0 and len(indexed) > 0,
            "vector_count": verified_vectors,
            "document_count": len(docs),
            "document_ids": [d.id for d in docs],
            "source_refs": [d.source_ref_id for d in docs if d.source_ref_id],
            "embedding_model": latest_doc.embedding_model if latest_doc else "all-MiniLM-L6-v2",
            "last_indexed_at": latest_doc.indexed_at.isoformat() if latest_doc and latest_doc.indexed_at else None,
            "error_message": failed[0].error_message if failed else "",
            "last_retrieval": last_retrieval,
            "_indexed_docs": indexed,
            "_failed_docs": failed,
        }
        obj._rag_snapshot_cache = snap
        return snap

    def get_rag_indexing(self, obj):
        snap = dict(self._compute_rag_snapshot(obj))
        snap.pop("_indexed_docs", None)
        snap.pop("_failed_docs", None)
        return snap

    def get_pipeline(self, obj):
        snap = self._compute_rag_snapshot(obj)
        pd = getattr(obj, "parsed_data", None)
        has_structured = bool(
            pd
            and any([
                pd.full_name,
                pd.technical_skills,
                pd.programming_languages,
                pd.projects,
                pd.education,
                pd.work_experience,
                pd.internships,
            ])
        )
        ats = (pd.ats_analysis if pd else None) or {}
        has_ats = bool(ats.get("breakdown") and ats.get("ats_score") is not None)
        indexed_docs = snap["_indexed_docs"]
        failed_docs = snap["_failed_docs"]

        upload_ok = bool(obj.file) or obj.file_type == "manual" or bool(obj.original_filename)
        parse_ok = bool((obj.raw_text or "").strip()) or obj.extraction_method == "manual"
        embed_ok = bool(indexed_docs and sum(d.chunk_count for d in indexed_docs) > 0)
        chroma_ok = snap["verified_in_chroma"]
        rag_ok = snap["retrieval_ready"]

        return [
            {
                "key": "upload",
                "label": "Upload",
                "status": "completed" if upload_ok else "pending",
                "detail": obj.original_filename or "Stored privately",
            },
            {
                "key": "parsing",
                "label": "Document Parsing",
                "status": "completed" if parse_ok else "failed",
                "detail": f"Via {obj.extraction_method.upper()}" if parse_ok else "No text extracted",
            },
            {
                "key": "extraction",
                "label": "Structured Extraction",
                "status": "completed" if has_structured else "pending",
                "detail": "Groq JSON schema" if (has_structured and obj.ai_consent) else ("Pattern parser" if has_structured else "Awaiting fields"),
            },
            {
                "key": "ats_analysis",
                "label": "ATS Analysis",
                "status": "completed" if has_ats else "pending",
                "detail": f"{int(round(ats.get('ats_score', obj.resume_score or 0)))}/100 score" if has_ats else "Pending ATS evaluation",
            },
            {
                "key": "embedding",
                "label": "Embedding Generation",
                "status": "completed" if embed_ok else ("failed" if failed_docs else "pending"),
                "detail": snap["embedding_model"] if embed_ok else (failed_docs[0].error_message[:60] if failed_docs else "Not generated"),
            },
            {
                "key": "chromadb_indexing",
                "label": "ChromaDB Indexing",
                "status": "completed" if chroma_ok else ("failed" if failed_docs else "pending"),
                "detail": f"{snap['vector_count']} vectors" if chroma_ok else "0 vectors in ChromaDB",
            },
            {
                "key": "rag_readiness",
                "label": "RAG Retrieval Ready",
                "status": "completed" if rag_ok else ("failed" if failed_docs else "pending"),
                "detail": "Student-isolated & searchable" if rag_ok else "Requires verified vectors",
            },
        ]
