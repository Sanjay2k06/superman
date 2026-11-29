from django.conf import settings
from django.db import models

INTERVIEW_TYPES = [
    ("technical", "Technical"),
    ("hr", "HR"),
    ("behavioral", "Behavioral"),
    ("coding", "Coding"),
]


class InterviewQuestionBank(models.Model):
    interview_type = models.CharField(max_length=20, choices=INTERVIEW_TYPES)
    text = models.TextField()
    difficulty = models.CharField(max_length=20, default="medium")
    topic = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.text[:60]


class Interview(models.Model):
    STATUS_CHOICES = [
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("partial", "Partial"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interviews")
    interview_type = models.CharField(max_length=20, choices=INTERVIEW_TYPES, default="technical")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="in_progress")

    company = models.ForeignKey("platform_core.Company", on_delete=models.SET_NULL, null=True, blank=True)
    custom_company = models.CharField(max_length=120, blank=True)
    role = models.ForeignKey("platform_core.JobRole", on_delete=models.SET_NULL, null=True, blank=True)
    custom_role = models.CharField(max_length=120, blank=True)
    resume = models.ForeignKey("resumes.Resume", on_delete=models.SET_NULL, null=True, blank=True)

    experience_level = models.CharField(max_length=30, default="fresher")
    difficulty = models.CharField(max_length=20, default="medium")
    max_questions = models.IntegerField(default=5)
    duration_minutes = models.IntegerField(default=20)
    current_stage = models.CharField(max_length=40, default="introduction")
    is_interactive = models.BooleanField(default=True)

    started_at = models.DateTimeField(auto_now_add=True)
    last_activity_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.IntegerField(default=0)

    overall_score = models.FloatField(default=0)
    communication_score = models.FloatField(default=0)
    technical_score = models.FloatField(default=0)
    confidence_score = models.FloatField(default=0)
    feedback = models.TextField(blank=True)
    strengths = models.TextField(blank=True)
    weaknesses = models.TextField(blank=True)
    suggestions = models.TextField(blank=True)

    is_flagged = models.BooleanField(default=False)
    flag_reason = models.TextField(blank=True)

    @property
    def target_company_name(self):
        if self.company:
            return self.company.name
        return self.custom_company or "General"

    @property
    def target_role_title(self):
        if self.role:
            return self.role.title
        return self.custom_role or "Software Engineer"

    def __str__(self):
        return f"{self.user.username} - {self.interview_type} - {self.status}"


class InterviewResponse(models.Model):
    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name="responses")
    question_text = models.TextField()
    answer_text = models.TextField(blank=True)
    answer_duration_seconds = models.IntegerField(default=0)
    order = models.IntegerField(default=0)
    stage = models.CharField(max_length=40, default="technical")
    is_follow_up = models.BooleanField(default=False)
    difficulty = models.CharField(max_length=20, default="medium")
    retrieved_context_summary = models.TextField(blank=True)


class SessionMessage(models.Model):
    ROLE_CHOICES = [
        ("interviewer", "Interviewer"),
        ("student", "Student"),
        ("system", "System"),
    ]
    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()
    stage = models.CharField(max_length=40, blank=True)
    is_follow_up = models.BooleanField(default=False)
    retrieved_chunk_ids = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class InterviewReport(models.Model):
    interview = models.OneToOneField(Interview, on_delete=models.CASCADE, related_name="report")
    rubric_version = models.CharField(max_length=30, default="rubric_v1")
    prompt_version = models.CharField(max_length=30, default="v2.0")
    overall_score = models.FloatField(default=0)
    rating_band = models.CharField(max_length=40, default="Developing")
    dimension_scores = models.JSONField(default=dict)
    strengths = models.JSONField(default=list)
    weaknesses = models.JSONField(default=list)
    question_breakdown = models.JSONField(default=list)
    improvement_plan = models.JSONField(default=list)
    recommended_topics = models.JSONField(default=list)
    resource_links = models.JSONField(default=list)
    summary_statement = models.TextField(blank=True)
    previous_attempt_score = models.FloatField(null=True, blank=True)
    score_delta = models.FloatField(null=True, blank=True)
    is_partial = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Report for Interview #{self.interview_id} ({self.overall_score})"
