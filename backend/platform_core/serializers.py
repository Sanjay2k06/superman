from rest_framework import serializers
from .models import (
    AIConfig,
    Company,
    InterviewSetupPreference,
    JobRole,
    PlatformResource,
    RAGDocument,
    RAGRetrievalLog,
    Subscription,
    TestTemplate,
    UsageRecord,
)


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ["id", "name", "industry", "description", "interview_style", "is_active", "is_custom", "created_at"]


class JobRoleSerializer(serializers.ModelSerializer):
    company_ids = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Company.objects.all(), source="companies", required=False
    )

    class Meta:
        model = JobRole
        fields = ["id", "title", "company_ids", "description", "key_skills", "experience_levels", "is_active", "created_at"]


class TestTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestTemplate
        fields = [
            "id", "name", "round_type", "question_count", "duration_minutes",
            "difficulty", "sections", "negative_marking", "negative_mark_value", "is_active",
        ]


class AIConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIConfig
        fields = [
            "id", "provider", "model", "max_questions", "session_duration_minutes",
            "max_tokens_per_call", "session_recovery_hours", "rubric_version",
            "prompt_versions", "prompt_templates", "technical_rubric_weights",
            "hr_rubric_weights", "is_active", "updated_at",
        ]


class SubscriptionSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Subscription
        fields = [
            "id", "user", "username", "plan_name", "monthly_interview_limit",
            "daily_session_limit", "daily_ai_request_limit", "monthly_token_limit",
            "is_active", "updated_at",
        ]


class UsageRecordSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True, default="")

    class Meta:
        model = UsageRecord
        fields = [
            "id", "user", "username", "session_id", "feature", "provider", "model",
            "input_tokens", "output_tokens", "total_tokens", "estimated_cost_usd",
            "latency_ms", "status", "error_details", "created_at",
        ]


class InterviewSetupPreferenceSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", read_only=True, default="")
    role_title = serializers.CharField(source="role.title", read_only=True, default="")

    class Meta:
        model = InterviewSetupPreference
        fields = [
            "round_type", "company", "company_name", "custom_company",
            "role", "role_title", "custom_role", "experience_level",
            "difficulty", "question_count", "duration_minutes", "updated_at",
        ]


class PlatformResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformResource
        fields = ["id", "title", "topic", "round_type", "company", "role", "url", "content", "is_active", "created_at"]


class RAGDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = RAGDocument
        fields = [
            "id", "title", "document_type", "source_type", "source_ref_id",
            "student", "resume_id", "company", "role", "topic",
            "chunk_count", "embedding_model", "status", "error_message",
            "indexed_at", "created_at", "updated_at",
        ]


class RAGRetrievalLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = RAGRetrievalLog
        fields = [
            "id", "user", "session_id", "query_text", "filters_used",
            "retrieved_count", "top_score", "chunk_ids", "latency_ms",
            "error_message", "created_at",
        ]
