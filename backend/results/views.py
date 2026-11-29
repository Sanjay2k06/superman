from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from coding.models import CodingSession, CodingSubmission
from coding.serializers import CodingSessionSerializer
from interviews.models import Interview
from interviews.serializers import InterviewSerializer
from platform_core.models import PlatformResource
from platform_core.serializers import PlatformResourceSerializer
from tests_module.models import TestAttempt
from tests_module.serializers import TestAttemptSerializer


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def all_results(request):
    test_attempts = TestAttempt.objects.filter(user=request.user).exclude(status="in_progress").order_by("-started_at")
    interviews = Interview.objects.filter(user=request.user, status__in=("completed", "partial")).select_related("report").order_by("-started_at")
    coding_sessions = CodingSession.objects.filter(user=request.user).exclude(status="in_progress").order_by("-started_at")

    return Response({
        "test_results": TestAttemptSerializer(test_attempts, many=True).data,
        "interview_results": InterviewSerializer(interviews, many=True).data,
        "coding_results": CodingSessionSerializer(coding_sessions, many=True).data,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def result_summary(request):
    test_attempts = TestAttempt.objects.filter(user=request.user).exclude(status="in_progress")
    interviews_done = Interview.objects.filter(user=request.user, status__in=("completed", "partial"))
    interviews_partial = Interview.objects.filter(user=request.user, status="partial")
    coding_done = CodingSession.objects.filter(user=request.user).exclude(status="in_progress")

    avg_test = round(sum(t.score for t in test_attempts) / test_attempts.count(), 2) if test_attempts.exists() else 0
    avg_interview = round(sum(i.overall_score for i in interviews_done) / interviews_done.count(), 2) if interviews_done.exists() else 0
    highest_test = round(max((t.score for t in test_attempts), default=0), 2)
    highest_interview = round(max((i.overall_score for i in interviews_done), default=0), 2)
    highest_coding = round(max((c.total_score for c in coding_done), default=0), 2)

    weak_topics = []
    for t in test_attempts.order_by("-started_at")[:5]:
        for wt in t.weak_topics or []:
            if wt not in weak_topics:
                weak_topics.append(wt)
    for iv in interviews_done.select_related("report").order_by("-started_at")[:5]:
        rep = getattr(iv, "report", None)
        if rep:
            for rt in rep.recommended_topics or []:
                if rt not in weak_topics:
                    weak_topics.append(rt)

    round_progress = {
        "aptitude": {
            "attempts": test_attempts.filter(category__name="aptitude").count(),
            "avg_score": round(sum(t.score for t in test_attempts.filter(category__name="aptitude")) / max(test_attempts.filter(category__name="aptitude").count(), 1), 2) if test_attempts.filter(category__name="aptitude").exists() else 0,
        },
        "coding": {
            "attempts": coding_done.count(),
            "avg_score": round(sum(c.total_score for c in coding_done) / max(coding_done.count(), 1), 2) if coding_done.exists() else 0,
        },
        "technical": {
            "attempts": interviews_done.filter(interview_type="technical").count(),
            "avg_score": round(sum(i.overall_score for i in interviews_done.filter(interview_type="technical")) / max(interviews_done.filter(interview_type="technical").count(), 1), 2) if interviews_done.filter(interview_type="technical").exists() else 0,
        },
        "hr": {
            "attempts": interviews_done.filter(interview_type__in=("hr", "behavioral")).count(),
            "avg_score": round(sum(i.overall_score for i in interviews_done.filter(interview_type__in=("hr", "behavioral"))) / max(interviews_done.filter(interview_type__in=("hr", "behavioral")).count(), 1), 2) if interviews_done.filter(interview_type__in=("hr", "behavioral")).exists() else 0,
        },
    }

    resources = PlatformResource.objects.filter(is_active=True)[:6]

    return Response({
        "total_tests_taken": test_attempts.count(),
        "total_interviews_completed": interviews_done.count(),
        "total_partial_attempts": interviews_partial.count(),
        "total_coding_sessions": coding_done.count(),
        "total_attempts": test_attempts.count() + Interview.objects.filter(user=request.user).count() + coding_done.count(),
        "average_test_score": avg_test,
        "average_interview_score": avg_interview,
        "highest_test_score": highest_test,
        "highest_interview_score": highest_interview,
        "highest_coding_score": highest_coding,
        "round_progress": round_progress,
        "weak_topics": weak_topics[:6],
        "recommended_study_topics": weak_topics[:6],
        "recommended_resources": PlatformResourceSerializer(resources, many=True).data,
    })
