from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from coding.models import CodingSession
from interviews.models import Interview
from tests_module.models import TestAttempt


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def history_list(request):
    """
    Combined history across Tests, Interviews, and Coding Sessions with filters:
    ?type=test|interview|coding
    ?round=aptitude|coding|technical|hr|behavioral
    ?company_id=
    ?role_id=
    ?status=completed|partial|in_progress|auto_submitted
    ?date_from=YYYY-MM-DD
    ?date_to=YYYY-MM-DD
    ?search=
    """
    type_filter = request.GET.get("type")
    round_filter = request.GET.get("round")
    company_id = request.GET.get("company_id")
    role_id = request.GET.get("role_id")
    status_filter = request.GET.get("status")
    date_from = request.GET.get("date_from")
    date_to = request.GET.get("date_to")
    search = request.GET.get("search", "").lower().strip()

    items = []

    if type_filter in (None, "", "all", "test"):
        qs = TestAttempt.objects.filter(user=request.user).select_related("category", "company", "role").order_by("-started_at")
        if round_filter and round_filter != "all":
            qs = qs.filter(category__name=round_filter)
        if company_id:
            qs = qs.filter(company_id=company_id)
        if role_id:
            qs = qs.filter(role_id=role_id)
        if status_filter and status_filter != "all":
            qs = qs.filter(status=status_filter)
        for t in qs:
            label = t.category.get_name_display()
            comp_name = t.company.name if t.company else ""
            role_title = t.role.title if t.role else ""
            if search and search not in f"{label} {comp_name} {role_title}".lower():
                continue
            can_resume = t.status == "in_progress" and (not t.expires_at or timezone.now() <= t.expires_at)
            items.append({
                "id": t.id,
                "type": "test",
                "round": t.category.name,
                "category": label,
                "company_name": comp_name,
                "role_title": role_title,
                "date": t.started_at,
                "score": t.score,
                "status": t.status,
                "can_resume": can_resume,
            })

    if type_filter in (None, "", "all", "interview"):
        qs = Interview.objects.filter(user=request.user).select_related("company", "role").order_by("-started_at")
        if round_filter and round_filter != "all":
            qs = qs.filter(interview_type=round_filter)
        if company_id:
            qs = qs.filter(company_id=company_id)
        if role_id:
            qs = qs.filter(role_id=role_id)
        if status_filter and status_filter != "all":
            qs = qs.filter(status=status_filter)
        for i in qs:
            label = i.get_interview_type_display()
            comp_name = i.target_company_name
            role_title = i.target_role_title
            if search and search not in f"{label} {comp_name} {role_title}".lower():
                continue
            can_resume = i.status == "in_progress" and (not i.expires_at or timezone.now() <= i.expires_at)
            items.append({
                "id": i.id,
                "type": "interview",
                "round": i.interview_type,
                "category": label,
                "company_name": comp_name,
                "role_title": role_title,
                "date": i.started_at,
                "score": i.overall_score,
                "status": i.status,
                "can_resume": can_resume,
            })

    if type_filter in (None, "", "all", "coding"):
        qs = CodingSession.objects.filter(user=request.user).select_related("company", "role").order_by("-started_at")
        if round_filter and round_filter not in ("all", "coding"):
            qs = qs.none()
        if company_id:
            qs = qs.filter(company_id=company_id)
        if role_id:
            qs = qs.filter(role_id=role_id)
        if status_filter and status_filter != "all":
            qs = qs.filter(status=status_filter)
        for c in qs:
            comp_name = c.company.name if c.company else ""
            role_title = c.role.title if c.role else ""
            if search and search not in f"coding {comp_name} {role_title}".lower():
                continue
            can_resume = c.status == "in_progress" and (not c.expires_at or timezone.now() <= c.expires_at)
            items.append({
                "id": c.id,
                "type": "coding",
                "round": "coding",
                "category": "Coding",
                "company_name": comp_name,
                "role_title": role_title,
                "date": c.started_at,
                "score": c.total_score,
                "status": c.status,
                "can_resume": can_resume,
            })

    if date_from:
        items = [x for x in items if x["date"].strftime("%Y-%m-%d") >= date_from]
    if date_to:
        items = [x for x in items if x["date"].strftime("%Y-%m-%d") <= date_to]

    items.sort(key=lambda x: x["date"], reverse=True)
    return Response(items)
