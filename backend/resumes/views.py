"""Resume upload, parsing, confirmation, replacement, deletion, and private download views."""

import os

from django.http import FileResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from services.rag import delete_resume_vectors, get_resume_chunks, index_resume_for_rag, retrieve_context
from .models import Resume, ResumeParsedData
from .parser import (
    ResumeExtractionError,
    build_fallback_ats_analysis,
    build_fallback_jd_comparison,
    build_resume_suggestions,
    compare_resume_with_jd_with_groq,
    compute_resume_score,
    extract_structured_with_groq,
    extract_text_from_document,
    extract_text_from_jd_file,
    generate_ats_insights_with_groq,
    parse_resume_text,
    validate_resume_file,
)
from .serializers import ResumeParsedDataSerializer, ResumeSerializer


def _truthy(val) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in ("1", "true", "yes", "on")


def _upsert_parsed_data(resume: Resume, parsed: dict, ats_analysis: dict | None = None) -> ResumeParsedData:
    if ats_analysis is None:
        ats_analysis = parsed.get("ats_analysis") or build_fallback_ats_analysis(parsed, raw_text=resume.raw_text)

    resume.extracted_name = (parsed.get("full_name") or parsed.get("name") or "")[:150]
    resume.extracted_email = (parsed.get("email") or "")[:150]
    resume.extracted_phone = (parsed.get("phone") or "")[:50]
    resume.extracted_skills = parsed.get("skills") or parsed.get("technical_skills") or ""
    resume.extracted_education = parsed.get("education") or ""
    resume.extracted_projects = parsed.get("projects") or ""
    resume.resume_score = float(ats_analysis.get("ats_score") or parsed.get("score") or 0)
    resume.suggestions = " ".join(ats_analysis.get("improvement_suggestions") or []) or (parsed.get("suggestions") or "")
    resume.save()

    parsed_obj, _ = ResumeParsedData.objects.update_or_create(
        resume=resume,
        defaults={
            "full_name": resume.extracted_name,
            "email": resume.extracted_email,
            "phone": resume.extracted_phone,
            "location": (parsed.get("location") or "")[:150],
            "professional_summary": parsed.get("professional_summary") or "",
            "education": resume.extracted_education,
            "college_university": (parsed.get("college_university") or "")[:200],
            "degree": (parsed.get("degree") or "")[:150],
            "graduation_year": (parsed.get("graduation_year") or "")[:30],
            "technical_skills": parsed.get("technical_skills") or resume.extracted_skills,
            "programming_languages": parsed.get("programming_languages") or "",
            "frameworks": parsed.get("frameworks") or "",
            "technologies": parsed.get("technologies") or "",
            "projects": resume.extracted_projects,
            "work_experience": parsed.get("work_experience") or "",
            "internships": parsed.get("internships") or "",
            "certifications": parsed.get("certifications") or "",
            "achievements": parsed.get("achievements") or "",
            "positions_of_responsibility": parsed.get("positions_of_responsibility") or "",
            "structured_json": parsed.get("structured_json") or {},
            "ats_analysis": ats_analysis,
        },
    )
    return parsed_obj


def _process_uploaded_file(resume: Resume, uploaded_file, ext: str, ai_consent: bool, user):
    text, method = extract_text_from_document(resume.file.path, ext)
    resume.raw_text = text
    resume.extraction_method = method
    resume.ai_consent = ai_consent

    if ai_consent:
        parsed = extract_structured_with_groq(text, user=user)
        ats = generate_ats_insights_with_groq(text, parsed, user=user)
    else:
        parsed = parse_resume_text(text)
        ats = build_fallback_ats_analysis(parsed, raw_text=text)

    parsed_obj = _upsert_parsed_data(resume, parsed, ats_analysis=ats)
    index_resume_for_rag(resume, parsed_data=parsed_obj)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def upload_resume(request):
    uploaded = request.FILES.get("file")
    try:
        ext = validate_resume_file(uploaded)
    except ResumeExtractionError as exc:
        return Response({"detail": str(exc)}, status=400)

    ai_consent = _truthy(request.data.get("ai_consent", True))
    resume = Resume.objects.create(
        user=request.user,
        file=uploaded,
        original_filename=uploaded.name[:255],
        file_type=ext.lstrip("."),
        file_size_bytes=uploaded.size,
        ai_consent=ai_consent,
    )

    try:
        _process_uploaded_file(resume, uploaded, ext, ai_consent, request.user)
    except ResumeExtractionError as exc:
        # Clean up invalid file & empty record
        try:
            if resume.file:
                resume.file.close()
                resume.file.delete(save=False)
        except OSError:
            pass
        resume.delete()
        return Response({"detail": str(exc), "allow_manual": True}, status=400)

    return Response(ResumeSerializer(resume).data, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_manual_resume(request):
    """Allow students to enter resume details manually if upload/OCR fails or is skipped."""
    data = request.data
    skills = [
        s.strip()
        for s in (
            f"{data.get('technical_skills', '')},{data.get('programming_languages', '')},"
            f"{data.get('frameworks', '')},{data.get('technologies', '')}"
        ).split(",")
        if s.strip()
    ]
    email = data.get("email", "")
    phone = data.get("phone", "")
    education = data.get("education", "")
    projects = data.get("projects", "")
    experience = data.get("work_experience", "") or data.get("internships", "")
    ai_consent = _truthy(data.get("ai_consent", True))
    title = (data.get("original_filename") or data.get("title") or "").strip()[:255]
    if not title:
        full_name = (data.get("full_name") or "").strip()
        title = f"{full_name} (Manual Entry)"[:255] if full_name else "Manual Resume Entry"

    score = compute_resume_score(
        email=email, phone=phone, skills=skills, education=education, projects=projects, experience=experience
    )
    suggestions = " ".join(build_resume_suggestions(email, phone, skills, education, projects))

    raw_snapshot = "\n".join(
        part
        for part in [
            data.get("full_name", ""),
            data.get("professional_summary", ""),
            education,
            ", ".join(dict.fromkeys(skills)),
            projects,
            experience,
            data.get("certifications", ""),
            data.get("achievements", ""),
        ]
        if part
    )

    resume = Resume.objects.create(
        user=request.user,
        original_filename=title,
        file_type="manual",
        extraction_method="manual",
        ai_consent=ai_consent,
        is_confirmed=True,
        raw_text=raw_snapshot,
    )
    parsed = {
        **data,
        "skills": ", ".join(dict.fromkeys(skills)),
        "score": score,
        "suggestions": suggestions,
    }
    ats = (
        generate_ats_insights_with_groq(raw_snapshot, parsed, user=request.user)
        if ai_consent
        else build_fallback_ats_analysis(parsed, raw_text=raw_snapshot)
    )
    parsed_obj = _upsert_parsed_data(resume, parsed, ats_analysis=ats)
    index_resume_for_rag(resume, parsed_data=parsed_obj)
    return Response(ResumeSerializer(resume).data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_resumes(request):
    resumes = Resume.objects.filter(user=request.user).select_related("parsed_data").order_by("-uploaded_at")
    return Response(ResumeSerializer(resumes, many=True).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def latest_resume(request):
    resume = Resume.objects.filter(user=request.user).select_related("parsed_data").order_by("-uploaded_at").first()
    if not resume:
        return Response({"detail": "No resume uploaded yet."}, status=404)
    return Response(ResumeSerializer(resume).data)


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def resume_detail(request, resume_id):
    try:
        resume = Resume.objects.select_related("parsed_data").get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    if request.method == "GET":
        return Response(ResumeSerializer(resume).data)

    if request.method == "PATCH":
        updated = False
        new_name = request.data.get("original_filename")
        if new_name is not None:
            cleaned_name = str(new_name).strip()[:255]
            if not cleaned_name:
                return Response({"detail": "Resume name cannot be empty."}, status=400)
            resume.original_filename = cleaned_name
            updated = True
        if "ai_consent" in request.data:
            resume.ai_consent = _truthy(request.data.get("ai_consent"))
            updated = True
        if updated:
            resume.save()
        return Response(ResumeSerializer(resume).data)

    # DELETE: remove RAG vectors, private file, parsed data, and resume record
    delete_resume_vectors(resume.id)
    if resume.file:
        resume.file.delete(save=False)
    resume.delete()
    return Response({"detail": "Resume and associated RAG vectors deleted."}, status=200)


@api_view(["PATCH", "PUT"])
@permission_classes([IsAuthenticated])
def confirm_resume(request, resume_id):
    try:
        resume = Resume.objects.select_related("parsed_data").get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    parsed_obj, _ = ResumeParsedData.objects.get_or_create(resume=resume)
    serializer = ResumeParsedDataSerializer(parsed_obj, data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=400)
    parsed_obj = serializer.save()

    combined_skills = list(
        dict.fromkeys(
            [
                s.strip()
                for s in (
                    f"{parsed_obj.technical_skills},{parsed_obj.programming_languages},"
                    f"{parsed_obj.frameworks},{parsed_obj.technologies}"
                ).split(",")
                if s.strip()
            ]
        )
    )
    resume.extracted_name = parsed_obj.full_name[:150]
    resume.extracted_email = parsed_obj.email[:150]
    resume.extracted_phone = parsed_obj.phone[:50]
    resume.extracted_skills = ", ".join(combined_skills)
    resume.extracted_education = parsed_obj.education
    resume.extracted_projects = parsed_obj.projects
    resume.resume_score = compute_resume_score(
        email=parsed_obj.email,
        phone=parsed_obj.phone,
        skills=combined_skills,
        education=parsed_obj.education,
        projects=parsed_obj.projects,
        experience=parsed_obj.work_experience or parsed_obj.internships,
    )
    resume.suggestions = " ".join(
        build_resume_suggestions(
            parsed_obj.email, parsed_obj.phone, combined_skills, parsed_obj.education, parsed_obj.projects
        )
    )
    resume.is_confirmed = True

    parsed_snapshot = {
        "full_name": parsed_obj.full_name,
        "email": parsed_obj.email,
        "phone": parsed_obj.phone,
        "location": parsed_obj.location,
        "professional_summary": parsed_obj.professional_summary,
        "education": parsed_obj.education,
        "graduation_year": parsed_obj.graduation_year,
        "skills": resume.extracted_skills,
        "projects": parsed_obj.projects,
        "work_experience": parsed_obj.work_experience,
        "internships": parsed_obj.internships,
        "certifications": parsed_obj.certifications,
        "achievements": parsed_obj.achievements,
        "positions_of_responsibility": parsed_obj.positions_of_responsibility,
    }
    ats = (
        generate_ats_insights_with_groq(resume.raw_text, parsed_snapshot, user=request.user)
        if resume.ai_consent
        else build_fallback_ats_analysis(parsed_snapshot, raw_text=resume.raw_text)
    )
    parsed_obj.ats_analysis = ats
    parsed_obj.save(update_fields=["ats_analysis"])
    resume.resume_score = float(ats.get("ats_score") or resume.resume_score)
    resume.suggestions = " ".join(ats.get("improvement_suggestions") or []) or resume.suggestions
    resume.save()

    # Re-index confirmed resume in ChromaDB
    index_resume_for_rag(resume, parsed_data=parsed_obj)
    resume = Resume.objects.select_related("parsed_data").get(id=resume.id)
    return Response(ResumeSerializer(resume).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def analyze_resume_ats(request, resume_id):
    """Run or refresh Groq ATS Score, Missing Items, and Recommended Roles analysis on an existing resume."""
    try:
        resume = Resume.objects.select_related("parsed_data").get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    parsed_obj, _ = ResumeParsedData.objects.get_or_create(resume=resume)
    parsed_snapshot = {
        "full_name": parsed_obj.full_name or resume.extracted_name,
        "email": parsed_obj.email or resume.extracted_email,
        "phone": parsed_obj.phone or resume.extracted_phone,
        "location": parsed_obj.location,
        "professional_summary": parsed_obj.professional_summary,
        "education": parsed_obj.education or resume.extracted_education,
        "graduation_year": parsed_obj.graduation_year,
        "skills": resume.extracted_skills or parsed_obj.technical_skills,
        "projects": parsed_obj.projects or resume.extracted_projects,
        "work_experience": parsed_obj.work_experience,
        "internships": parsed_obj.internships,
        "certifications": parsed_obj.certifications,
        "achievements": parsed_obj.achievements,
        "positions_of_responsibility": parsed_obj.positions_of_responsibility,
    }
    ats = (
        generate_ats_insights_with_groq(resume.raw_text, parsed_snapshot, user=request.user)
        if resume.ai_consent
        else build_fallback_ats_analysis(parsed_snapshot, raw_text=resume.raw_text)
    )
    parsed_obj.ats_analysis = ats
    parsed_obj.save(update_fields=["ats_analysis"])
    resume.resume_score = float(ats.get("ats_score") or 0)
    resume.suggestions = " ".join(ats.get("improvement_suggestions") or [])
    resume.save(update_fields=["resume_score", "suggestions"])
    resume = Resume.objects.select_related("parsed_data").get(id=resume.id)
    return Response(ResumeSerializer(resume).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reindex_resume_rag(request, resume_id):
    """Explicitly re-index a resume's parsed content into persistent ChromaDB and verify storage."""
    try:
        resume = Resume.objects.select_related("parsed_data").get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    parsed_obj = getattr(resume, "parsed_data", None)
    docs = index_resume_for_rag(resume, parsed_data=parsed_obj)
    failed = [d for d in docs if d.status == "failed"]
    data = ResumeSerializer(resume).data
    if failed or not data["rag_indexing"]["verified_in_chroma"]:
        return Response(
            {
                **data,
                "detail": failed[0].error_message if failed else "Embeddings were not stored in ChromaDB.",
            },
            status=500,
        )
    return Response(data)


@api_view(["POST", "GET"])
@permission_classes([IsAuthenticated])
def preview_resume_rag(request, resume_id):
    """Retrieve and inspect user-isolated RAG chunks stored in ChromaDB for a specific resume."""
    try:
        resume = Resume.objects.select_related("parsed_data").get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    raw_query = (
        request.data.get("query")
        if request.method == "POST"
        else request.GET.get("query")
    )
    query = str(raw_query or "technical skills projects internships experience certifications").strip()

    retrieved = retrieve_context(
        query=query,
        user=request.user,
        session_id=f"resume_preview_{resume.id}",
        resume_id=resume.id,
        include_student_resume=True,
        include_public_kb=False,
        top_k=6,
        min_score=0.0,
    )
    stored_chunks = get_resume_chunks(resume.id, request.user.id)

    chunks_payload = [
        {
            "chunk_id": c.chunk_id,
            "score": round(float(c.score), 4),
            "document_type": c.document_type,
            "topic": c.topic,
            "text": c.text,
            "metadata": {
                "document_id": c.metadata.get("document_id"),
                "resume_id": c.metadata.get("resume_id"),
                "document_type": c.metadata.get("document_type"),
                "topic": c.metadata.get("topic"),
                "source_ref_id": c.metadata.get("source_ref_id"),
                "created_at": c.metadata.get("created_at"),
            },
        }
        for c in retrieved
    ]

    if not chunks_payload and stored_chunks:
        chunks_payload = [
            {
                "chunk_id": sc["chunk_id"],
                "score": None,
                "document_type": sc["metadata"].get("document_type", ""),
                "topic": sc["metadata"].get("topic", ""),
                "text": sc["text"],
                "metadata": {
                    "document_id": sc["metadata"].get("document_id"),
                    "resume_id": sc["metadata"].get("resume_id"),
                    "document_type": sc["metadata"].get("document_type"),
                    "topic": sc["metadata"].get("topic"),
                    "source_ref_id": sc["metadata"].get("source_ref_id"),
                    "created_at": sc["metadata"].get("created_at"),
                },
            }
            for sc in stored_chunks[:6]
        ]

    return Response(
        {
            "resume_id": resume.id,
            "query": query,
            "stored_chunk_count": len(stored_chunks),
            "retrieved_chunks": chunks_payload,
            "resume": ResumeSerializer(resume).data,
        }
    )


@api_view(["POST", "PUT"])
@permission_classes([IsAuthenticated])
def replace_resume(request, resume_id):
    try:
        resume = Resume.objects.get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    uploaded = request.FILES.get("file")
    try:
        ext = validate_resume_file(uploaded)
    except ResumeExtractionError as exc:
        return Response({"detail": str(exc)}, status=400)

    old_file = resume.file
    ai_consent = _truthy(request.data.get("ai_consent", resume.ai_consent or True))

    resume.file = uploaded
    resume.original_filename = uploaded.name[:255]
    resume.file_type = ext.lstrip(".")
    resume.file_size_bytes = uploaded.size
    resume.is_confirmed = False
    resume.save()

    try:
        _process_uploaded_file(resume, uploaded, ext, ai_consent, request.user)
        if old_file and old_file.name != resume.file.name:
            old_file.delete(save=False)
    except ResumeExtractionError as exc:
        return Response({"detail": str(exc), "allow_manual": True}, status=400)

    return Response(ResumeSerializer(resume).data)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def download_resume(request, resume_id):
    try:
        resume = Resume.objects.get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)
    if not resume.file or not os.path.exists(resume.file.path):
        return Response({"detail": "No file attached to this resume."}, status=404)
    return FileResponse(
        open(resume.file.path, "rb"),
        as_attachment=True,
        filename=resume.original_filename or os.path.basename(resume.file.name),
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def parse_jd_file_view(request):
    """Extract readable text from an uploaded job description file (.pdf, .docx, .txt)."""
    uploaded = request.FILES.get("file") or request.FILES.get("jd_file")
    try:
        text, filename = extract_text_from_jd_file(uploaded)
    except ResumeExtractionError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"filename": filename, "text": text})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def compare_resume_jd(request, resume_id):
    """Compare a student's resume against a pasted or uploaded Job Description using RAG + Groq."""
    try:
        resume = Resume.objects.select_related("parsed_data").get(id=resume_id, user=request.user)
    except Resume.DoesNotExist:
        return Response({"detail": "Resume not found."}, status=404)

    jd_text = (request.data.get("job_description") or "").strip()
    jd_source = (request.data.get("jd_source") or "pasted").strip()
    uploaded = request.FILES.get("file") or request.FILES.get("jd_file")
    if uploaded:
        try:
            extracted_jd, filename = extract_text_from_jd_file(uploaded)
            jd_text = extracted_jd if not jd_text else f"{jd_text}\n\n{extracted_jd}"
            jd_source = filename
        except ResumeExtractionError as exc:
            return Response({"detail": str(exc)}, status=400)

    if len(jd_text) < 20:
        return Response(
            {"detail": "Please paste a job description or upload a PDF, DOCX, or TXT job description file (at least 20 characters)."},
            status=400,
        )

    target_role = (request.data.get("target_role") or "").strip()[:120]
    parsed_obj, _ = ResumeParsedData.objects.get_or_create(resume=resume)
    parsed_snapshot = {
        "full_name": parsed_obj.full_name or resume.extracted_name,
        "email": parsed_obj.email or resume.extracted_email,
        "phone": parsed_obj.phone or resume.extracted_phone,
        "location": parsed_obj.location,
        "professional_summary": parsed_obj.professional_summary,
        "education": parsed_obj.education or resume.extracted_education,
        "graduation_year": parsed_obj.graduation_year,
        "skills": resume.extracted_skills or parsed_obj.technical_skills,
        "programming_languages": parsed_obj.programming_languages,
        "frameworks": parsed_obj.frameworks,
        "technologies": parsed_obj.technologies,
        "projects": parsed_obj.projects or resume.extracted_projects,
        "work_experience": parsed_obj.work_experience,
        "internships": parsed_obj.internships,
        "certifications": parsed_obj.certifications,
        "achievements": parsed_obj.achievements,
        "positions_of_responsibility": parsed_obj.positions_of_responsibility,
    }

    retrieved = retrieve_context(
        query=f"{target_role} {jd_text[:500]}".strip(),
        user=request.user,
        session_id=f"jd_compare_{resume.id}",
        resume_id=resume.id,
        include_student_resume=True,
        include_public_kb=False,
        top_k=5,
        min_score=0.0,
    )
    rag_context_text = "\n\n".join(c.text for c in retrieved)

    if resume.ai_consent:
        comparison, ai_mode = compare_resume_with_jd_with_groq(
            raw_text=resume.raw_text,
            parsed=parsed_snapshot,
            jd_text=jd_text,
            target_role=target_role,
            rag_context_text=rag_context_text,
            user=request.user,
        )
    else:
        comparison = build_fallback_jd_comparison(
            raw_text=resume.raw_text,
            parsed=parsed_snapshot,
            jd_text=jd_text,
            target_role=target_role,
        )
        ai_mode = "ai_consent_disabled"

    jd_payload = {
        **comparison,
        "job_description": jd_text,
        "target_role": target_role or comparison.get("target_role_title", ""),
        "jd_source": jd_source,
        "ai_mode": ai_mode,
        "rag_chunks_used": len(retrieved),
        "analyzed_at": timezone.now().isoformat(),
    }
    parsed_obj.jd_analysis = jd_payload
    parsed_obj.save(update_fields=["jd_analysis"])

    resume = Resume.objects.select_related("parsed_data").get(id=resume.id)
    return Response({"resume": ResumeSerializer(resume).data, "jd_analysis": jd_payload})
