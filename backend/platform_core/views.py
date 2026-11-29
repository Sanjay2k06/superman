"""Core platform endpoints: setup options, preferences, usage summary, and admin Groq test."""

from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from services.llm import LLMFactory
from .models import (
    AIConfig,
    Company,
    InterviewSetupPreference,
    JobRole,
    PlatformResource,
    Subscription,
    TestTemplate,
    UsageRecord,
)
from .permissions import IsPlatformAdmin
from .serializers import (
    CompanySerializer,
    InterviewSetupPreferenceSerializer,
    JobRoleSerializer,
    PlatformResourceSerializer,
    SubscriptionSerializer,
    TestTemplateSerializer,
)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def setup_options(request):
    """Return active companies, roles, test templates, and saved setup preferences."""
    companies = Company.objects.filter(is_active=True, is_custom=False)
    roles = JobRole.objects.filter(is_active=True)
    templates = TestTemplate.objects.filter(is_active=True)
    pref, _ = InterviewSetupPreference.objects.get_or_create(user=request.user)
    ai_cfg = AIConfig.get_active()

    return Response({
        "companies": CompanySerializer(companies, many=True).data,
        "roles": JobRoleSerializer(roles, many=True).data,
        "templates": TestTemplateSerializer(templates, many=True).data,
        "preferences": InterviewSetupPreferenceSerializer(pref).data,
        "defaults": {
            "max_questions": ai_cfg.max_questions,
            "session_duration_minutes": ai_cfg.session_duration_minutes,
        },
    })


@api_view(["GET", "PUT", "PATCH"])
@permission_classes([IsAuthenticated])
def setup_preferences(request):
    pref, _ = InterviewSetupPreference.objects.get_or_create(user=request.user)
    if request.method == "GET":
        return Response(InterviewSetupPreferenceSerializer(pref).data)
    serializer = InterviewSetupPreferenceSerializer(pref, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=400)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_usage_summary(request):
    """Return current user's subscription limits and daily/monthly AI usage."""
    sub = Subscription.get_or_create_for_user(request.user)
    now = timezone.now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    daily_calls = UsageRecord.objects.filter(user=request.user, status="success", created_at__gte=day_start).count()
    month_records = UsageRecord.objects.filter(user=request.user, status="success", created_at__gte=month_start)
    monthly_tokens = sum(r.total_tokens for r in month_records)

    from interviews.models import Interview
    monthly_interviews = Interview.objects.filter(user=request.user, started_at__gte=month_start).count()
    daily_sessions = Interview.objects.filter(user=request.user, started_at__gte=day_start).count()

    return Response({
        "subscription": SubscriptionSerializer(sub).data,
        "usage": {
            "daily_ai_requests": daily_calls,
            "monthly_tokens": monthly_tokens,
            "monthly_interviews": monthly_interviews,
            "daily_sessions": daily_sessions,
        },
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def platform_resources_list(request):
    qs = PlatformResource.objects.filter(is_active=True)
    topic = request.GET.get("topic")
    round_type = request.GET.get("round_type")
    if topic:
        qs = qs.filter(topic__icontains=topic)
    if round_type:
        qs = qs.filter(round_type=round_type)
    return Response(PlatformResourceSerializer(qs[:30], many=True).data)


@api_view(["POST", "GET"])
@permission_classes([IsPlatformAdmin])
def admin_groq_connection_test(request):
    """
    Admin-only GroqCloud connectivity check.
    Never exposes API keys or sensitive headers.
    """
    active = LLMFactory.get_active_settings()
    model = request.data.get("model") if request.method == "POST" else request.GET.get("model")
    target_model = model or active["model"]
    provider = LLMFactory.get_provider(provider_name="groq", model=target_model)

    if request.method == "GET":
        return Response({
            "provider": "groq",
            "model": target_model,
            "configured": provider.is_configured(),
        })

    result = provider.health_check(model=target_model)
    status_code = 200 if result.get("ok") else (400 if not result.get("configured") else 502)
    return Response(result, status=status_code)
