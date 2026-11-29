"""Template context processor adding live user, document, and task summaries to Django Admin."""

from django.contrib.auth import get_user_model
from django.urls import reverse

from coding.models import CodingSession, CodingSubmission
from interviews.models import Interview
from resumes.models import Resume
from tests_module.models import TestAttempt


def admin_overview_stats(request):
    path = getattr(request, "path", "") or ""
    user = getattr(request, "user", None)
    if not (path.startswith("/admin/") and user and user.is_authenticated and user.is_staff):
        return {}

    User = get_user_model()
    users = list(User.objects.all().order_by("-date_joined"))
    resumes = list(Resume.objects.all().order_by("-uploaded_at"))
    attempts = list(TestAttempt.objects.all().order_by("-started_at"))
    coding_sessions = list(CodingSession.objects.all().order_by("-started_at"))
    coding_subs = list(CodingSubmission.objects.all().order_by("-created_at"))
    interviews = list(Interview.objects.all().order_by("-started_at"))

    resumes_by_user = {}
    for r in resumes:
        resumes_by_user.setdefault(r.user_id, []).append(r)

    tests_by_user = {}
    for a in attempts:
        tests_by_user.setdefault(a.user_id, []).append(a)

    coding_by_user = {}
    for cs in coding_sessions:
        coding_by_user.setdefault(cs.user_id, []).append(cs)

    subs_by_user = {}
    for s in coding_subs:
        subs_by_user.setdefault(s.user_id, []).append(s)

    interviews_by_user = {}
    for iv in interviews:
        interviews_by_user.setdefault(iv.user_id, []).append(iv)

    student_rows = []
    for u in users:
        u_resumes = resumes_by_user.get(u.id, [])
        u_tests = tests_by_user.get(u.id, [])
        u_done_tests = [t for t in u_tests if t.status in ("completed", "auto_submitted")]
        u_coding = coding_by_user.get(u.id, [])
        u_subs = subs_by_user.get(u.id, [])
        u_interviews = interviews_by_user.get(u.id, [])

        resume_links = []
        for r in u_resumes:
            dl_base = reverse("admin:resumes_resume_download", args=[r.id])
            resume_links.append({
                "id": r.id,
                "filename": r.original_filename or f"Resume #{r.id}",
                "score": round(r.resume_score, 1),
                "has_file": bool(r.file),
                "view_url": f"{dl_base}?inline=1",
                "download_url": dl_base,
                "change_url": reverse("admin:resumes_resume_change", args=[r.id]),
            })

        student_rows.append({
            "id": u.id,
            "username": u.username,
            "email": u.email,
            "full_name": f"{u.first_name} {u.last_name}".strip() or u.username,
            "role": "Admin" if u.is_admin_user else "Student",
            "date_joined": u.date_joined,
            "change_url": reverse("admin:accounts_user_change", args=[u.id]),
            "resumes": resume_links,
            "tests_completed": len(u_done_tests),
            "tests_total": len(u_tests),
            "latest_test_score": round(u_done_tests[0].score, 1) if u_done_tests else None,
            "tests_url": f"{reverse('admin:tests_module_testattempt_changelist')}?user__id__exact={u.id}",
            "coding_sessions": len(u_coding),
            "coding_submissions": len(u_subs),
            "coding_url": f"{reverse('admin:coding_codingsession_changelist')}?user__id__exact={u.id}",
            "interviews_completed": len([iv for iv in u_interviews if iv.status in ("completed", "partial")]),
            "interviews_total": len(u_interviews),
            "interviews_url": f"{reverse('admin:interviews_interview_changelist')}?user__id__exact={u.id}",
        })

    return {
        "prepforge_admin_stats": {
            "total_users": len(users),
            "total_students": sum(1 for u in users if not u.is_admin_user),
            "total_admins": sum(1 for u in users if u.is_admin_user),
            "total_documents": len(resumes),
            "total_completed_tests": sum(1 for t in attempts if t.status in ("completed", "auto_submitted")),
            "total_coding_sessions": len(coding_sessions),
            "total_coding_submissions": len(coding_subs),
            "total_interviews": len(interviews),
            "student_rows": student_rows,
        }
    }
