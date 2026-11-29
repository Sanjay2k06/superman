from rest_framework import serializers
from .models import Interview, InterviewQuestionBank, InterviewReport, InterviewResponse, SessionMessage


class InterviewQuestionBankSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewQuestionBank
        fields = ["id", "interview_type", "text", "difficulty", "topic", "is_active"]


class InterviewResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewResponse
        fields = [
            "id",
            "question_text",
            "answer_text",
            "answer_duration_seconds",
            "order",
            "stage",
            "is_follow_up",
            "difficulty",
        ]


class SessionMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = SessionMessage
        fields = ["id", "role", "content", "stage", "is_follow_up", "retrieved_chunk_ids", "created_at"]


class InterviewReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = InterviewReport
        fields = [
            "id",
            "rubric_version",
            "prompt_version",
            "overall_score",
            "rating_band",
            "dimension_scores",
            "strengths",
            "weaknesses",
            "question_breakdown",
            "improvement_plan",
            "recommended_topics",
            "resource_links",
            "summary_statement",
            "previous_attempt_score",
            "score_delta",
            "is_partial",
            "created_at",
        ]


class InterviewSerializer(serializers.ModelSerializer):
    responses = InterviewResponseSerializer(many=True, read_only=True)
    messages = SessionMessageSerializer(many=True, read_only=True)
    report = InterviewReportSerializer(read_only=True)
    company_name = serializers.CharField(source="target_company_name", read_only=True)
    role_title = serializers.CharField(source="target_role_title", read_only=True)

    class Meta:
        model = Interview
        fields = [
            "id",
            "user",
            "interview_type",
            "status",
            "company",
            "custom_company",
            "company_name",
            "role",
            "custom_role",
            "role_title",
            "resume",
            "experience_level",
            "difficulty",
            "max_questions",
            "duration_minutes",
            "current_stage",
            "is_interactive",
            "started_at",
            "last_activity_at",
            "expires_at",
            "completed_at",
            "duration_seconds",
            "overall_score",
            "communication_score",
            "technical_score",
            "confidence_score",
            "feedback",
            "strengths",
            "weaknesses",
            "suggestions",
            "is_flagged",
            "flag_reason",
            "responses",
            "messages",
            "report",
        ]
        read_only_fields = ["user"]
