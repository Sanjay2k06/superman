"""Admin-only management endpoints: companies, roles, questions, bulk CSV/XLSX, coding, AI config, RAG monitoring, analytics."""

import csv
import io
import os

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Q, Sum
from django.http import FileResponse
from django.utils.text import slugify
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from coding.models import CodingProblem, CodingSession, CodingSubmission, CodingTestCase
from coding.serializers import CodingProblemAdminSerializer, CodingProblemSerializer
from interviews.models import Interview, InterviewQuestionBank
from interviews.serializers import InterviewQuestionBankSerializer, InterviewSerializer
from resumes.models import Resume
from resumes.serializers import ResumeSerializer
from services.rag import delete_rag_document, index_document
from tests_module.models import Question, TestAnswer, TestAttempt, TestCategory
from .models import (
    AIConfig,
    Company,
    JobRole,
    PlatformResource,
    RAGChunk,
    RAGDocument,
    RAGRetrievalLog,
    Subscription,
    TestTemplate,
    UsageRecord,
)
from .permissions import IsPlatformAdmin
from .serializers import (
    AIConfigSerializer,
    CompanySerializer,
    JobRoleSerializer,
    RAGDocumentSerializer,
    RAGRetrievalLogSerializer,
    SubscriptionSerializer,
    TestTemplateSerializer,
    UsageRecordSerializer,
)


def _index_company(comp: Company):
    if comp.is_active:
        index_document(
            title=f"Company Prep: {comp.name}",
            content=f"Company: {comp.name}\nIndustry: {comp.industry}\nOverview: {comp.description}\nInterview Style: {comp.interview_style}",
            document_type="company_prep",
            source_type="company",
            source_ref_id=f"company:{comp.id}",
            company=comp,
            topic=comp.name,
            force_reindex=True,
        )


def _index_role(role: JobRole):
    if role.is_active:
        index_document(
            title=f"Role Guide: {role.title}",
            content=f"Role: {role.title}\nCore Skills: {role.key_skills}\nDescription: {role.description}",
            document_type="role_description",
            source_type="role",
            source_ref_id=f"role:{role.id}",
            role=role,
            topic=role.title,
            force_reindex=True,
        )


# --- Companies ---
@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_companies(request):
    if request.method == "GET":
        return Response(CompanySerializer(Company.objects.all(), many=True).data)
    serializer = CompanySerializer(data=request.data)
    if serializer.is_valid():
        comp = serializer.save()
        _index_company(comp)
        return Response(CompanySerializer(comp).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(["PATCH", "PUT", "DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_company_detail(request, pk):
    comp = Company.objects.filter(id=pk).first()
    if not comp:
        return Response({"detail": "Company not found."}, status=404)
    if request.method == "DELETE":
        for doc in RAGDocument.objects.filter(company=comp):
            delete_rag_document(doc)
        comp.delete()
        return Response({"detail": "Deleted."})
    serializer = CompanySerializer(comp, data=request.data, partial=True)
    if serializer.is_valid():
        comp = serializer.save()
        _index_company(comp)
        return Response(CompanySerializer(comp).data)
    return Response(serializer.errors, status=400)


# --- Roles ---
@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_roles(request):
    if request.method == "GET":
        return Response(JobRoleSerializer(JobRole.objects.all(), many=True).data)
    serializer = JobRoleSerializer(data=request.data)
    if serializer.is_valid():
        role = serializer.save()
        _index_role(role)
        return Response(JobRoleSerializer(role).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(["PATCH", "PUT", "DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_role_detail(request, pk):
    role = JobRole.objects.filter(id=pk).first()
    if not role:
        return Response({"detail": "Role not found."}, status=404)
    if request.method == "DELETE":
        for doc in RAGDocument.objects.filter(role=role):
            delete_rag_document(doc)
        role.delete()
        return Response({"detail": "Deleted."})
    serializer = JobRoleSerializer(role, data=request.data, partial=True)
    if serializer.is_valid():
        role = serializer.save()
        _index_role(role)
        return Response(JobRoleSerializer(role).data)
    return Response(serializer.errors, status=400)


# --- MCQ / Aptitude Questions ---
@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_questions(request):
    if request.method == "GET":
        qs = Question.objects.select_related("category").all().order_by("-id")
        cat = request.GET.get("category")
        sec = request.GET.get("section")
        diff = request.GET.get("difficulty")
        search = (request.GET.get("search") or "").strip()
        if cat and cat != "all":
            qs = qs.filter(category__name=cat)
        if sec and sec != "all":
            qs = qs.filter(section=sec)
        if diff and diff != "all":
            qs = qs.filter(difficulty=diff)
        if search:
            qs = qs.filter(text__icontains=search)
        data = [
            {
                "id": q.id,
                "category": q.category.name,
                "section": q.section,
                "topic": q.topic,
                "text": q.text,
                "supporting_data": q.supporting_data or {},
                "option_a": q.option_a,
                "option_b": q.option_b,
                "option_c": q.option_c,
                "option_d": q.option_d,
                "correct_option": q.correct_option,
                "explanation": q.explanation,
                "difficulty": q.difficulty,
                "is_active": q.is_active,
            }
            for q in qs[:400]
        ]
        return Response(data)

    cat_name = request.data.get("category", "aptitude")
    cat, _ = TestCategory.objects.get_or_create(name=cat_name)
    q = Question.objects.create(
        category=cat,
        section=request.data.get("section", "general"),
        topic=request.data.get("topic", ""),
        text=request.data.get("text", ""),
        supporting_data=request.data.get("supporting_data") or {},
        option_a=request.data.get("option_a", ""),
        option_b=request.data.get("option_b", ""),
        option_c=request.data.get("option_c", ""),
        option_d=request.data.get("option_d", ""),
        correct_option=(request.data.get("correct_option", "a") or "a").lower()[:1],
        explanation=request.data.get("explanation", ""),
        difficulty=request.data.get("difficulty", "medium"),
        is_active=bool(request.data.get("is_active", True)),
    )
    return Response({
        "id": q.id, "text": q.text, "category": cat.name, "section": q.section,
        "difficulty": q.difficulty, "is_active": q.is_active,
    }, status=201)


@api_view(["PATCH", "PUT", "DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_question_detail(request, pk):
    q = Question.objects.filter(id=pk).first()
    if not q:
        return Response({"detail": "Question not found."}, status=404)
    if request.method == "DELETE":
        q.delete()
        return Response({"detail": "Deleted."})
    for field in [
        "section", "topic", "text", "supporting_data",
        "option_a", "option_b", "option_c", "option_d",
        "correct_option", "explanation", "difficulty", "is_active",
    ]:
        if field in request.data:
            setattr(q, field, request.data[field])
    q.save()
    return Response({"id": q.id, "text": q.text, "section": q.section, "difficulty": q.difficulty, "is_active": q.is_active})


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def admin_questions_bulk_upload(request):
    """Bulk upload questions from CSV or Excel (.xlsx)."""
    uploaded = request.FILES.get("file")
    if not uploaded:
        return Response({"detail": "No file uploaded."}, status=400)

    filename = uploaded.name.lower()
    rows = []
    try:
        if filename.endswith(".csv"):
            decoded = uploaded.read().decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(decoded))
            rows = list(reader)
        elif filename.endswith(".xlsx"):
            import openpyxl

            wb = openpyxl.load_workbook(uploaded, data_only=True)
            ws = wb.active
            headers = [str(cell.value or "").strip().lower() for cell in next(ws.iter_rows(min_row=1, max_row=1))]
            for r in ws.iter_rows(min_row=2, values_only=True):
                if not any(r):
                    continue
                rows.append({headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))})
        else:
            return Response({"detail": "Only .csv and .xlsx files are supported."}, status=400)
    except Exception as exc:
        return Response({"detail": f"Failed to parse file: {str(exc)[:150]}"}, status=400)

    created = 0
    for row in rows:
        norm = {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in row.items()}
        text = norm.get("text") or norm.get("question") or ""
        if not text:
            continue
        cat_name = (norm.get("category") or "aptitude").lower()
        cat, _ = TestCategory.objects.get_or_create(name=cat_name)
        Question.objects.create(
            category=cat,
            section=(norm.get("section") or "quantitative").lower(),
            topic=norm.get("topic") or "",
            text=text,
            option_a=norm.get("option_a") or "",
            option_b=norm.get("option_b") or "",
            option_c=norm.get("option_c") or "",
            option_d=norm.get("option_d") or "",
            correct_option=(norm.get("correct_option") or "a").lower()[:1],
            explanation=norm.get("explanation") or "",
            difficulty=(norm.get("difficulty") or "medium").lower(),
        )
        created += 1

    return Response({"created": created}, status=201)


# --- Interview Question Bank (Technical / HR topics) ---
@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_interview_questions(request):
    if request.method == "GET":
        qs = InterviewQuestionBank.objects.all().order_by("-id")
        return Response(InterviewQuestionBankSerializer(qs, many=True).data)
    serializer = InterviewQuestionBankSerializer(data=request.data)
    if serializer.is_valid():
        obj = serializer.save()
        return Response(InterviewQuestionBankSerializer(obj).data, status=201)
    return Response(serializer.errors, status=400)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_interview_question_detail(request, pk):
    obj = InterviewQuestionBank.objects.filter(id=pk).first()
    if not obj:
        return Response({"detail": "Not found."}, status=404)
    if request.method == "DELETE":
        obj.delete()
        return Response({"detail": "Deleted."})
    serializer = InterviewQuestionBankSerializer(obj, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


# --- Coding Problems & Test Cases ---
@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_coding_problems(request):
    if request.method == "GET":
        qs = CodingProblem.objects.prefetch_related("test_cases").all().order_by("difficulty", "id")
        diff = request.GET.get("difficulty")
        search = (request.GET.get("search") or "").strip()
        if diff and diff != "all":
            qs = qs.filter(difficulty=diff)
        if search:
            qs = qs.filter(title__icontains=search)
        return Response(CodingProblemAdminSerializer(qs, many=True).data)

    title = (request.data.get("title") or "").strip()
    if not title:
        return Response({"detail": "Title is required."}, status=400)
    base_slug = slugify(request.data.get("slug") or title)
    slug = base_slug
    counter = 1
    while CodingProblem.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1

    prob = CodingProblem.objects.create(
        title=title,
        slug=slug,
        difficulty=request.data.get("difficulty", "medium"),
        topic=request.data.get("topic", "Algorithms"),
        statement=request.data.get("statement", ""),
        constraints=request.data.get("constraints", ""),
        input_format=request.data.get("input_format", ""),
        output_format=request.data.get("output_format", ""),
        sample_input=request.data.get("sample_input", ""),
        sample_output=request.data.get("sample_output", ""),
        starter_code=request.data.get("starter_code") or {},
        hint_1=request.data.get("hint_1", ""),
        hint_2=request.data.get("hint_2", ""),
        hint_3=request.data.get("hint_3", ""),
        reference_solution=request.data.get("reference_solution") or {},
        time_limit_seconds=float(request.data.get("time_limit_seconds") or 2.0),
        is_active=bool(request.data.get("is_active", True)),
    )
    for idx, tc in enumerate(request.data.get("test_cases") or []):
        CodingTestCase.objects.create(
            problem=prob,
            input_data=tc.get("input_data", ""),
            expected_output=tc.get("expected_output", ""),
            is_sample=bool(tc.get("is_sample", False)),
            points=int(tc.get("points") or 25),
            order=idx,
        )
    return Response(CodingProblemAdminSerializer(prob).data, status=201)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_coding_problem_detail(request, pk):
    prob = CodingProblem.objects.filter(id=pk).first()
    if not prob:
        return Response({"detail": "Problem not found."}, status=404)
    if request.method == "DELETE":
        prob.delete()
        return Response({"detail": "Deleted."})
    for field in [
        "title", "difficulty", "topic", "statement", "constraints",
        "input_format", "output_format", "sample_input", "sample_output",
        "starter_code", "hint_1", "hint_2", "hint_3", "reference_solution", "is_active",
    ]:
        if field in request.data:
            setattr(prob, field, request.data[field])
    prob.save()
    if "test_cases" in request.data:
        prob.test_cases.all().delete()
        for idx, tc in enumerate(request.data["test_cases"]):
            CodingTestCase.objects.create(
                problem=prob,
                input_data=tc.get("input_data", ""),
                expected_output=tc.get("expected_output", ""),
                is_sample=bool(tc.get("is_sample", False)),
                points=int(tc.get("points") or 25),
                order=idx,
            )
    return Response(CodingProblemAdminSerializer(prob).data)


# --- Test Templates & AI Config & Subscriptions ---
@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_test_templates(request):
    if request.method == "GET":
        return Response(TestTemplateSerializer(TestTemplate.objects.all(), many=True).data)
    serializer = TestTemplateSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=201)
    return Response(serializer.errors, status=400)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_test_template_detail(request, pk):
    obj = TestTemplate.objects.filter(id=pk).first()
    if not obj:
        return Response({"detail": "Not found."}, status=404)
    if request.method == "DELETE":
        obj.delete()
        return Response({"detail": "Deleted."})
    serializer = TestTemplateSerializer(obj, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(["GET", "PUT", "PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_ai_config(request):
    cfg = AIConfig.get_active()
    if request.method == "GET":
        return Response(AIConfigSerializer(cfg).data)
    serializer = AIConfigSerializer(cfg, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscriptions(request):
    subs = Subscription.objects.select_related("user").all().order_by("-updated_at")
    return Response(SubscriptionSerializer(subs, many=True).data)


@api_view(["PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_detail(request, pk):
    sub = Subscription.objects.filter(id=pk).first()
    if not sub:
        return Response({"detail": "Subscription not found."}, status=404)
    serializer = SubscriptionSerializer(sub, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


# --- RAG Monitoring & Knowledge Base ---
@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_rag_monitoring(request):
    docs = RAGDocument.objects.all()
    retrievals = RAGRetrievalLog.objects.all()[:30]
    total_docs = docs.count()
    indexed_docs = docs.filter(status="indexed").count()
    failed_docs = docs.filter(status="failed").count()
    total_chunks = RAGChunk.objects.count()
    avg_top_score = RAGRetrievalLog.objects.aggregate(avg=Avg("top_score"))["avg"] or 0.0

    return Response({
        "summary": {
            "total_documents": total_docs,
            "indexed_documents": indexed_docs,
            "failed_documents": failed_docs,
            "total_chunks": total_chunks,
            "total_retrievals": RAGRetrievalLog.objects.count(),
            "average_top_relevance": round(avg_top_score, 4),
        },
        "documents": RAGDocumentSerializer(docs[:50], many=True).data,
        "retrievals": RAGRetrievalLogSerializer(retrievals, many=True).data,
        "errors": RAGDocumentSerializer(docs.filter(status="failed")[:20], many=True).data,
    })


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def admin_rag_upload_document(request):
    title = (request.data.get("title") or "").strip()
    content = (request.data.get("content") or "").strip()
    doc_type = request.data.get("document_type", "platform_resource")
    topic = request.data.get("topic", "General")
    company_id = request.data.get("company")
    role_id = request.data.get("role")
    if not title or not content:
        return Response({"detail": "Title and content are required."}, status=400)

    comp = Company.objects.filter(id=company_id).first() if company_id else None
    role = JobRole.objects.filter(id=role_id).first() if role_id else None

    PlatformResource.objects.create(
        title=title,
        topic=topic,
        round_type=request.data.get("round_type", "technical"),
        company=comp,
        role=role,
        url=request.data.get("url", ""),
        content=content,
    )
    doc = index_document(
        title=title,
        content=content,
        document_type=doc_type,
        source_type="admin_kb",
        source_ref_id=f"admin:{slugify(title)[:40]}",
        company=comp,
        role=role,
        topic=topic,
        force_reindex=True,
    )
    return Response(RAGDocumentSerializer(doc).data, status=201)


@api_view(["DELETE"])
@permission_classes([IsPlatformAdmin])
def admin_rag_delete_document(request, pk):
    doc = RAGDocument.objects.filter(id=pk).first()
    if not doc:
        return Response({"detail": "Document not found."}, status=404)
    delete_rag_document(doc)
    return Response({"detail": "Document and vectors deleted."})


# --- Admin Analytics & Flagged Interviews ---
@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_analytics(request):
    interviews = Interview.objects.all()
    tests = TestAttempt.objects.all()
    coding = CodingSession.objects.all()

    total_interviews = interviews.count()
    completed_interviews = interviews.filter(status="completed").count()
    partial_interviews = interviews.filter(status="partial").count()
    in_progress_interviews = interviews.filter(status="in_progress").count()

    sessions_per_round = {
        "aptitude": tests.filter(category__name="aptitude").count(),
        "coding": coding.count() + tests.filter(category__name="coding").count(),
        "technical": interviews.filter(interview_type="technical").count(),
        "hr": interviews.filter(interview_type__in=("hr", "behavioral")).count(),
    }

    drop_offs = list(
        interviews.filter(status__in=("in_progress", "partial"))
        .values("current_stage")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    usage_agg = UsageRecord.objects.filter(status="success").aggregate(
        total_requests=Count("id"),
        total_tokens=Sum("total_tokens"),
        total_cost=Sum("estimated_cost_usd"),
    )
    failed_ai = UsageRecord.objects.filter(status="failed")

    return Response({
        "sessions_per_round": sessions_per_round,
        "average_scores": {
            "interview": round(interviews.filter(status__in=("completed", "partial")).aggregate(avg=Avg("overall_score"))["avg"] or 0, 2),
            "test": round(tests.filter(status__in=("completed", "auto_submitted")).aggregate(avg=Avg("score"))["avg"] or 0, 2),
            "coding": round(coding.filter(status__in=("completed", "auto_submitted")).aggregate(avg=Avg("total_score"))["avg"] or 0, 2),
        },
        "completion_rate_pct": round((completed_interviews / total_interviews) * 100, 2) if total_interviews else 0.0,
        "interview_status_counts": {
            "completed": completed_interviews,
            "partial": partial_interviews,
            "in_progress": in_progress_interviews,
        },
        "drop_off_points": drop_offs,
        "ai_usage": {
            "successful_requests": usage_agg["total_requests"] or 0,
            "failed_requests": failed_ai.count(),
            "total_tokens": usage_agg["total_tokens"] or 0,
            "estimated_cost_usd": round(float(usage_agg["total_cost"] or 0.0), 4),
        },
        "recent_ai_errors": UsageRecordSerializer(failed_ai[:15], many=True).data,
    })


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_flagged_interviews(request):
    show_all = request.GET.get("all") == "true"
    qs = Interview.objects.select_related("user", "company", "role", "report").order_by("-started_at")
    if not show_all:
        qs = qs.filter(is_flagged=True)
    return Response(InterviewSerializer(qs[:50], many=True).data)


@api_view(["PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_flag_interview(request, interview_id):
    interview = Interview.objects.filter(id=interview_id).first()
    if not interview:
        return Response({"detail": "Interview not found."}, status=404)
    interview.is_flagged = bool(request.data.get("is_flagged", True))
    if "flag_reason" in request.data:
        interview.flag_reason = request.data["flag_reason"]
    interview.save(update_fields=["is_flagged", "flag_reason"])
    return Response(InterviewSerializer(interview).data)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_question_bank_summary(request):
    """Monitor question counts and target thresholds across all Coding levels and Aptitude categories/levels."""
    coding_rows = []
    coding_total = 0
    for diff, label in (("easy", "Level 1 – Easy"), ("medium", "Level 2 – Medium"), ("hard", "Level 3 – Hard")):
        cnt = CodingProblem.objects.filter(is_active=True, difficulty=diff).count()
        missing_hints = CodingProblem.objects.filter(is_active=True, difficulty=diff).filter(hint_1="").count()
        missing_hidden = sum(
            1 for p in CodingProblem.objects.filter(is_active=True, difficulty=diff)
            if not p.test_cases.filter(is_sample=False).exists()
        )
        coding_total += cnt
        coding_rows.append({
            "difficulty": diff,
            "label": label,
            "count": cnt,
            "min_target": 25,
            "max_target": 30,
            "status": "ok" if 25 <= cnt <= 30 else ("below_minimum" if cnt < 25 else "above_target"),
            "missing_hints": missing_hints,
            "missing_hidden_cases": missing_hidden,
        })

    apt_cat, _ = TestCategory.objects.get_or_create(name="aptitude")
    aptitude_rows = []
    apt_total = 0
    for sec in ("quantitative", "logical", "verbal", "data_interpretation"):
        for diff in ("easy", "medium", "hard"):
            cnt = Question.objects.filter(category=apt_cat, is_active=True, section=sec, difficulty=diff).count()
            apt_total += cnt
            aptitude_rows.append({
                "section": sec,
                "difficulty": diff,
                "count": cnt,
                "min_target": 10,
                "max_target": 15,
                "status": "ok" if 10 <= cnt <= 15 else ("below_minimum" if cnt < 10 else "above_target"),
            })

    return Response({
        "coding": {"total": coding_total, "levels": coding_rows},
        "aptitude": {"total": apt_total, "cells": aptitude_rows},
    })


# --- Admin Users, Students, Uploaded Documents & Completed Tests ---
def _serialize_admin_user_summary(user_obj):
    profile = getattr(user_obj, "profile", None)
    full_name = f"{user_obj.first_name or ''} {user_obj.last_name or ''}".strip() or user_obj.username
    return {
        "id": user_obj.id,
        "username": user_obj.username,
        "email": user_obj.email,
        "first_name": user_obj.first_name,
        "last_name": user_obj.last_name,
        "full_name": full_name,
        "phone": user_obj.phone,
        "role": user_obj.role,
        "is_staff": user_obj.is_staff,
        "is_superuser": user_obj.is_superuser,
        "is_admin": user_obj.is_admin_user,
        "is_active": user_obj.is_active,
        "date_joined": user_obj.date_joined.isoformat() if user_obj.date_joined else None,
        "last_login": user_obj.last_login.isoformat() if user_obj.last_login else None,
        "profile": {
            "designation": profile.designation if profile else "",
            "location": profile.location if profile else "",
            "education": profile.education if profile else "",
            "skills": profile.skills if profile else "",
            "bio": profile.bio if profile else "",
            "updated_at": profile.updated_at.isoformat() if profile and profile.updated_at else None,
        },
    }


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_users_directory(request):
    """List all users/students with uploaded document counts and completed assessment stats."""
    User = get_user_model()
    all_users_qs = User.objects.select_related("profile").order_by("-date_joined")

    role_filter = (request.GET.get("role") or "all").strip().lower()
    search = (request.GET.get("search") or "").strip()
    has_documents = (request.GET.get("has_documents") or "all").strip().lower()
    has_completed_tests = (request.GET.get("has_completed_tests") or "all").strip().lower()

    resumes_by_user = {}
    for res in Resume.objects.select_related("parsed_data").order_by("-uploaded_at"):
        resumes_by_user.setdefault(res.user_id, []).append(res)

    tests_by_user = {}
    for att in TestAttempt.objects.select_related("category", "company", "role").order_by("-started_at"):
        tests_by_user.setdefault(att.user_id, []).append(att)

    coding_by_user = {}
    for cs in CodingSession.objects.select_related("company", "role").order_by("-started_at"):
        coding_by_user.setdefault(cs.user_id, []).append(cs)

    interviews_by_user = {}
    for iv in Interview.objects.select_related("company", "role").order_by("-started_at"):
        interviews_by_user.setdefault(iv.user_id, []).append(iv)

    rows = []
    summary = {
        "total_users": 0,
        "total_students": 0,
        "total_admins": 0,
        "active_users": 0,
        "total_resumes": 0,
        "total_completed_tests": 0,
        "total_coding_sessions": 0,
        "total_completed_interviews": 0,
    }

    for u in all_users_qs:
        summary["total_users"] += 1
        if u.is_admin_user:
            summary["total_admins"] += 1
        else:
            summary["total_students"] += 1
        if u.is_active:
            summary["active_users"] += 1

        u_resumes = resumes_by_user.get(u.id, [])
        u_tests = tests_by_user.get(u.id, [])
        u_completed_tests = [t for t in u_tests if t.status in ("completed", "auto_submitted")]
        u_coding = coding_by_user.get(u.id, [])
        u_completed_coding = [c for c in u_coding if c.status in ("completed", "auto_submitted")]
        u_interviews = interviews_by_user.get(u.id, [])
        u_completed_interviews = [iv for iv in u_interviews if iv.status in ("completed", "partial")]

        summary["total_resumes"] += len(u_resumes)
        summary["total_completed_tests"] += len(u_completed_tests)
        summary["total_coding_sessions"] += len(u_completed_coding)
        summary["total_completed_interviews"] += len(u_completed_interviews)

        if role_filter == "student" and u.is_admin_user:
            continue
        if role_filter == "admin" and not u.is_admin_user:
            continue
        if has_documents == "yes" and not u_resumes:
            continue
        if has_documents == "no" and u_resumes:
            continue
        if has_completed_tests == "yes" and not (u_completed_tests or u_completed_coding or u_completed_interviews):
            continue
        if has_completed_tests == "no" and (u_completed_tests or u_completed_coding or u_completed_interviews):
            continue

        base = _serialize_admin_user_summary(u)
        if search:
            q_low = search.lower()
            haystack = " ".join([
                base["username"],
                base["email"],
                base["full_name"],
                base["phone"],
                base["profile"]["designation"],
                base["profile"]["location"],
                base["profile"]["skills"],
                " ".join(r.original_filename for r in u_resumes),
            ]).lower()
            if q_low not in haystack:
                continue

        avg_test = (
            round(sum(t.score for t in u_completed_tests) / len(u_completed_tests), 1)
            if u_completed_tests
            else None
        )
        avg_coding = (
            round(sum(c.total_score for c in u_completed_coding) / len(u_completed_coding), 1)
            if u_completed_coding
            else None
        )
        avg_iv = (
            round(sum(iv.overall_score for iv in u_completed_interviews) / len(u_completed_interviews), 1)
            if u_completed_interviews
            else None
        )
        latest_resume = u_resumes[0] if u_resumes else None
        latest_test = u_completed_tests[0] if u_completed_tests else (u_tests[0] if u_tests else None)

        rows.append({
            **base,
            "stats": {
                "resumes_count": len(u_resumes),
                "latest_resume_score": round(latest_resume.resume_score, 1) if latest_resume else None,
                "completed_tests_count": len(u_completed_tests),
                "total_tests_count": len(u_tests),
                "avg_test_score": avg_test,
                "completed_coding_count": len(u_completed_coding),
                "total_coding_count": len(u_coding),
                "avg_coding_score": avg_coding,
                "completed_interviews_count": len(u_completed_interviews),
                "total_interviews_count": len(u_interviews),
                "avg_interview_score": avg_iv,
            },
            "resumes_preview": [
                {
                    "id": r.id,
                    "original_filename": r.original_filename or f"Resume #{r.id}",
                    "file_type": r.file_type,
                    "resume_score": round(r.resume_score, 1),
                    "uploaded_at": r.uploaded_at.isoformat() if r.uploaded_at else None,
                    "has_file": bool(r.file),
                }
                for r in u_resumes[:3]
            ],
            "latest_test": {
                "id": latest_test.id,
                "category": latest_test.category.name if latest_test.category else "aptitude",
                "status": latest_test.status,
                "score": round(latest_test.score, 1),
                "accuracy": round(latest_test.accuracy, 1),
                "difficulty": latest_test.difficulty,
                "submitted_at": latest_test.submitted_at.isoformat() if latest_test.submitted_at else None,
            } if latest_test else None,
        })

    return Response({"summary": summary, "users": rows})


@api_view(["GET", "PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_user_detail(request, user_id):
    """Full student/user dossier: profile, uploaded resumes/documents, completed tests, coding & interviews."""
    User = get_user_model()
    target = User.objects.select_related("profile").filter(id=user_id).first()
    if not target:
        return Response({"detail": "User not found."}, status=404)

    if request.method == "PATCH":
        if "is_active" in request.data:
            new_active = bool(request.data.get("is_active"))
            if target.id == request.user.id and not new_active:
                return Response({"detail": "You cannot deactivate your own admin account."}, status=400)
            target.is_active = new_active
        if "role" in request.data:
            new_role = str(request.data.get("role") or "").strip().lower()
            if new_role not in ("student", "admin"):
                return Response({"detail": "Invalid role. Choose 'student' or 'admin'."}, status=400)
            if target.id == request.user.id and new_role != "admin":
                return Response({"detail": "You cannot remove your own admin role."}, status=400)
            target.role = new_role
            target.is_staff = new_role == "admin"
        target.save()

    resumes = Resume.objects.filter(user=target).select_related("parsed_data").order_by("-uploaded_at")
    tests = TestAttempt.objects.filter(user=target).select_related("category", "company", "role").order_by("-started_at")
    coding_sessions = CodingSession.objects.filter(user=target).select_related("company", "role").prefetch_related("problems").order_by("-started_at")
    coding_subs = CodingSubmission.objects.filter(user=target).select_related("problem").order_by("-created_at")[:30]
    interviews = Interview.objects.filter(user=target).select_related("company", "role", "resume").order_by("-started_at")

    tests_payload = []
    for att in tests:
        tests_payload.append({
            "id": att.id,
            "category": att.category.name if att.category else "aptitude",
            "status": att.status,
            "sections": att.sections,
            "difficulty": att.difficulty,
            "score": round(att.score, 1),
            "raw_marks": att.raw_marks,
            "max_marks": att.max_marks,
            "accuracy": round(att.accuracy, 1),
            "correct_answers": att.correct_answers,
            "total_questions": att.total_questions,
            "duration_minutes": att.duration_minutes,
            "duration_seconds": att.duration_seconds,
            "section_scores": att.section_scores,
            "difficulty_scores": att.difficulty_scores,
            "weak_topics": att.weak_topics,
            "company_name": att.company.name if att.company else "",
            "role_title": att.role.title if att.role else "",
            "started_at": att.started_at.isoformat() if att.started_at else None,
            "submitted_at": att.submitted_at.isoformat() if att.submitted_at else None,
        })

    coding_sessions_payload = [
        {
            "id": cs.id,
            "difficulty": cs.difficulty,
            "status": cs.status,
            "total_score": round(cs.total_score, 1),
            "duration_minutes": cs.duration_minutes,
            "company_name": cs.company.name if cs.company else "",
            "role_title": cs.role.title if cs.role else "",
            "started_at": cs.started_at.isoformat() if cs.started_at else None,
            "submitted_at": cs.submitted_at.isoformat() if cs.submitted_at else None,
            "problems": [
                {"id": p.id, "title": p.title, "difficulty": p.difficulty, "topic": p.topic}
                for p in cs.problems.all()
            ],
        }
        for cs in coding_sessions
    ]

    coding_subs_payload = [
        {
            "id": sub.id,
            "problem_id": sub.problem_id,
            "problem_title": sub.problem.title if sub.problem else f"Problem #{sub.problem_id}",
            "problem_difficulty": sub.problem.difficulty if sub.problem else "",
            "language": sub.language,
            "verdict": sub.verdict,
            "passed_cases": sub.passed_cases,
            "total_cases": sub.total_cases,
            "score": round(sub.score, 1),
            "runtime_ms": round(sub.runtime_ms, 1),
            "is_final_submit": sub.is_final_submit,
            "created_at": sub.created_at.isoformat() if sub.created_at else None,
        }
        for sub in coding_subs
    ]

    interviews_payload = [
        {
            "id": iv.id,
            "interview_type": iv.interview_type,
            "status": iv.status,
            "target_company": iv.target_company_name,
            "target_role": iv.target_role_title,
            "difficulty": iv.difficulty,
            "overall_score": round(iv.overall_score, 1),
            "technical_score": round(iv.technical_score, 1),
            "communication_score": round(iv.communication_score, 1),
            "confidence_score": round(iv.confidence_score, 1),
            "feedback": iv.feedback,
            "is_flagged": iv.is_flagged,
            "flag_reason": iv.flag_reason,
            "resume_id": iv.resume_id,
            "resume_filename": iv.resume.original_filename if iv.resume else "",
            "started_at": iv.started_at.isoformat() if iv.started_at else None,
            "completed_at": iv.completed_at.isoformat() if iv.completed_at else None,
        }
        for iv in interviews
    ]

    return Response({
        "user": _serialize_admin_user_summary(target),
        "resumes": ResumeSerializer(resumes, many=True).data,
        "completed_tests": tests_payload,
        "coding_sessions": coding_sessions_payload,
        "coding_submissions": coding_subs_payload,
        "interviews": interviews_payload,
    })


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_download_user_resume(request, resume_id):
    """Allow platform admin to view or download any user's uploaded resume file."""
    resume = Resume.objects.filter(id=resume_id).first()
    if not resume:
        return Response({"detail": "Resume not found."}, status=404)
    if not resume.file or not os.path.exists(resume.file.path):
        return Response({"detail": "No uploaded file attached to this resume record."}, status=404)

    inline = str(request.GET.get("inline") or "").strip().lower() in ("1", "true", "yes")
    return FileResponse(
        open(resume.file.path, "rb"),
        as_attachment=not inline,
        filename=resume.original_filename or os.path.basename(resume.file.name),
    )


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_test_attempt_detail(request, attempt_id):
    """Allow platform admin to audit a completed test attempt question-by-question."""
    attempt = TestAttempt.objects.select_related("user", "category", "company", "role").filter(id=attempt_id).first()
    if not attempt:
        return Response({"detail": "Test attempt not found."}, status=404)

    answers = TestAnswer.objects.filter(attempt=attempt).select_related("question").order_by("id")
    return Response({
        "attempt": {
            "id": attempt.id,
            "username": attempt.user.username,
            "category": attempt.category.name if attempt.category else "aptitude",
            "status": attempt.status,
            "sections": attempt.sections,
            "difficulty": attempt.difficulty,
            "score": round(attempt.score, 1),
            "raw_marks": attempt.raw_marks,
            "max_marks": attempt.max_marks,
            "accuracy": round(attempt.accuracy, 1),
            "correct_answers": attempt.correct_answers,
            "total_questions": attempt.total_questions,
            "duration_seconds": attempt.duration_seconds,
            "section_scores": attempt.section_scores,
            "difficulty_scores": attempt.difficulty_scores,
            "weak_topics": attempt.weak_topics,
            "started_at": attempt.started_at.isoformat() if attempt.started_at else None,
            "submitted_at": attempt.submitted_at.isoformat() if attempt.submitted_at else None,
        },
        "answers": [
            {
                "id": ans.id,
                "question_id": ans.question_id,
                "section": ans.question.section if ans.question else "",
                "topic": ans.question.topic if ans.question else "",
                "difficulty": ans.question.difficulty if ans.question else "",
                "question_text": ans.question.text if ans.question else "",
                "selected_option": ans.selected_option,
                "correct_option": ans.question.correct_option if ans.question else "",
                "is_correct": ans.is_correct,
                "marks_awarded": ans.marks_awarded,
                "time_spent_seconds": ans.time_spent_seconds,
            }
            for ans in answers
        ],
    })
