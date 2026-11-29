"""Cross-cutting platform models: companies, roles, AI config, subscriptions, usage, and RAG tracking."""

from django.conf import settings
from django.db import models


class Company(models.Model):
    name = models.CharField(max_length=120, unique=True)
    industry = models.CharField(max_length=120, blank=True)
    description = models.TextField(blank=True)
    interview_style = models.TextField(blank=True, help_text="Hiring process, focus areas, and interview notes.")
    is_active = models.BooleanField(default=True)
    is_custom = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Companies"

    def __str__(self):
        return self.name


class JobRole(models.Model):
    title = models.CharField(max_length=120)
    companies = models.ManyToManyField(Company, blank=True, related_name="roles")
    description = models.TextField(blank=True)
    key_skills = models.TextField(blank=True, help_text="Comma-separated core skills for this role.")
    experience_levels = models.CharField(max_length=120, default="fresher,junior,mid,senior")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class TestTemplate(models.Model):
    name = models.CharField(max_length=120)
    round_type = models.CharField(max_length=30, default="aptitude")
    question_count = models.IntegerField(default=15)
    duration_minutes = models.IntegerField(default=20)
    difficulty = models.CharField(max_length=20, default="medium")
    sections = models.JSONField(default=list, blank=True)
    negative_marking = models.BooleanField(default=False)
    negative_mark_value = models.FloatField(default=0.25)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.round_type})"


class AIConfig(models.Model):
    provider = models.CharField(max_length=40, default="groq")
    model = models.CharField(max_length=120, default="openai/gpt-oss-20b")
    max_questions = models.IntegerField(default=6)
    session_duration_minutes = models.IntegerField(default=25)
    max_tokens_per_call = models.IntegerField(default=2400)
    session_recovery_hours = models.IntegerField(default=24)
    rubric_version = models.CharField(max_length=20, default="rubric_v1")
    prompt_versions = models.JSONField(default=dict, blank=True)
    prompt_templates = models.JSONField(default=dict, blank=True)
    technical_rubric_weights = models.JSONField(default=dict, blank=True)
    hr_rubric_weights = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_active(cls):
        cfg = cls.objects.filter(is_active=True).order_by("-updated_at").first()
        if not cfg:
            cfg = cls.objects.create(
                provider="groq",
                model="openai/gpt-oss-20b",
                technical_rubric_weights={
                    "technical_knowledge": 0.30,
                    "depth_of_understanding": 0.20,
                    "problem_solving": 0.20,
                    "communication_clarity": 0.15,
                    "resume_project_ownership": 0.15,
                },
                hr_rubric_weights={
                    "communication": 0.20,
                    "confidence_and_tone": 0.15,
                    "star_structure": 0.25,
                    "self_awareness": 0.15,
                    "role_company_fit": 0.15,
                    "professionalism": 0.10,
                },
            )
        return cfg

    def __str__(self):
        return f"{self.provider}:{self.model}"


class Subscription(models.Model):
    PLAN_CHOICES = [("free", "Free"), ("pro", "Pro"), ("enterprise", "Enterprise")]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscription")
    plan_name = models.CharField(max_length=20, choices=PLAN_CHOICES, default="free")
    monthly_interview_limit = models.IntegerField(default=15)
    daily_session_limit = models.IntegerField(default=5)
    daily_ai_request_limit = models.IntegerField(default=60)
    monthly_token_limit = models.IntegerField(default=250000)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_or_create_for_user(cls, user):
        sub, _ = cls.objects.get_or_create(user=user)
        return sub

    def __str__(self):
        return f"{self.user.username} ({self.plan_name})"


class UsageRecord(models.Model):
    STATUS_CHOICES = [("success", "Success"), ("failed", "Failed")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_usage_records",
    )
    session_id = models.CharField(max_length=64, blank=True, db_index=True)
    feature = models.CharField(max_length=64, default="general", db_index=True)
    provider = models.CharField(max_length=40, default="groq")
    model = models.CharField(max_length=120)
    input_tokens = models.IntegerField(default=0)
    output_tokens = models.IntegerField(default=0)
    total_tokens = models.IntegerField(default=0)
    estimated_cost_usd = models.FloatField(default=0.0)
    latency_ms = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="success")
    error_details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.feature} ({self.model}) - {self.status}"


class InterviewSetupPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="setup_preference")
    round_type = models.CharField(max_length=30, default="technical")
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True)
    custom_company = models.CharField(max_length=120, blank=True)
    role = models.ForeignKey(JobRole, on_delete=models.SET_NULL, null=True, blank=True)
    custom_role = models.CharField(max_length=120, blank=True)
    experience_level = models.CharField(max_length=30, default="fresher")
    difficulty = models.CharField(max_length=20, default="medium")
    question_count = models.IntegerField(default=5)
    duration_minutes = models.IntegerField(default=20)
    updated_at = models.DateTimeField(auto_now=True)


class PlatformResource(models.Model):
    ROUND_CHOICES = [
        ("aptitude", "Aptitude"),
        ("coding", "Coding"),
        ("technical", "Technical"),
        ("hr", "HR / Behavioural"),
        ("general", "General"),
    ]
    title = models.CharField(max_length=200)
    topic = models.CharField(max_length=120, db_index=True)
    round_type = models.CharField(max_length=30, choices=ROUND_CHOICES, default="technical")
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True)
    role = models.ForeignKey(JobRole, on_delete=models.SET_NULL, null=True, blank=True)
    url = models.URLField(blank=True)
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class RAGDocument(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("indexed", "Indexed"),
        ("failed", "Failed"),
    ]

    title = models.CharField(max_length=255)
    document_type = models.CharField(max_length=50, db_index=True)
    source_type = models.CharField(max_length=50, default="platform")
    source_ref_id = models.CharField(max_length=64, blank=True, db_index=True)
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="rag_documents",
    )
    resume_id = models.IntegerField(null=True, blank=True, db_index=True)
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True)
    role = models.ForeignKey(JobRole, on_delete=models.SET_NULL, null=True, blank=True)
    topic = models.CharField(max_length=120, blank=True)
    content_hash = models.CharField(max_length=64, db_index=True)
    chunk_count = models.IntegerField(default=0)
    embedding_model = models.CharField(max_length=120, default="all-MiniLM-L6-v2")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    error_message = models.TextField(blank=True)
    indexed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"{self.title} ({self.document_type}:{self.status})"


class RAGChunk(models.Model):
    document = models.ForeignKey(RAGDocument, on_delete=models.CASCADE, related_name="chunks")
    chroma_id = models.CharField(max_length=128, unique=True)
    chunk_index = models.IntegerField(default=0)
    text = models.TextField()
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["chunk_index"]


class RAGRetrievalLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rag_retrievals",
    )
    session_id = models.CharField(max_length=64, blank=True, db_index=True)
    query_text = models.TextField()
    filters_used = models.JSONField(default=dict)
    retrieved_count = models.IntegerField(default=0)
    top_score = models.FloatField(default=0.0)
    chunk_ids = models.JSONField(default=list)
    latency_ms = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
