from django.conf import settings
from django.db import models


class CodingProblem(models.Model):
    DIFFICULTY_CHOICES = [("easy", "Easy"), ("medium", "Medium"), ("hard", "Hard")]

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default="medium")
    topic = models.CharField(max_length=120, default="Algorithms")
    statement = models.TextField()
    constraints = models.TextField(blank=True)
    input_format = models.TextField(blank=True)
    output_format = models.TextField(blank=True)
    sample_input = models.TextField(blank=True)
    sample_output = models.TextField(blank=True)
    starter_code = models.JSONField(default=dict, blank=True)
    hint_1 = models.TextField(blank=True, default="")
    hint_2 = models.TextField(blank=True, default="")
    hint_3 = models.TextField(blank=True, default="")
    reference_solution = models.JSONField(default=dict, blank=True)
    time_limit_seconds = models.FloatField(default=2.0)
    memory_limit_kb = models.IntegerField(default=262144)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.title} ({self.difficulty})"


class CodingTestCase(models.Model):
    problem = models.ForeignKey(CodingProblem, on_delete=models.CASCADE, related_name="test_cases")
    input_data = models.TextField(blank=True)
    expected_output = models.TextField()
    is_sample = models.BooleanField(default=False)
    points = models.IntegerField(default=10)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]


class CodingSession(models.Model):
    STATUS_CHOICES = [
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("auto_submitted", "Auto Submitted"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coding_sessions")
    company = models.ForeignKey("platform_core.Company", on_delete=models.SET_NULL, null=True, blank=True)
    role = models.ForeignKey("platform_core.JobRole", on_delete=models.SET_NULL, null=True, blank=True)
    difficulty = models.CharField(max_length=20, default="medium")
    duration_minutes = models.IntegerField(default=45)
    problems = models.ManyToManyField(CodingProblem, related_name="sessions")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="in_progress")
    total_score = models.FloatField(default=0.0)
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)


class CodingSubmission(models.Model):
    LANGUAGE_CHOICES = [
        ("python", "Python"),
        ("java", "Java"),
        ("cpp", "C++"),
        ("javascript", "JavaScript"),
    ]

    session = models.ForeignKey(
        CodingSession, on_delete=models.SET_NULL, null=True, blank=True, related_name="submissions"
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coding_submissions")
    problem = models.ForeignKey(CodingProblem, on_delete=models.CASCADE, related_name="submissions")
    language = models.CharField(max_length=20, choices=LANGUAGE_CHOICES, default="python")
    source_code = models.TextField()
    is_final_submit = models.BooleanField(default=False)
    verdict = models.CharField(max_length=40, default="Pending")
    passed_cases = models.IntegerField(default=0)
    total_cases = models.IntegerField(default=0)
    score = models.FloatField(default=0.0)
    runtime_ms = models.FloatField(default=0.0)
    memory_kb = models.IntegerField(default=0)
    results_detail = models.JSONField(default=list, blank=True)
    ai_feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class CodingProblemProgress(models.Model):
    """Per-user draft code, revealed hints, and solved state for each coding problem."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coding_progress")
    problem = models.ForeignKey(CodingProblem, on_delete=models.CASCADE, related_name="user_progress")
    language = models.CharField(max_length=20, default="python")
    saved_code = models.JSONField(default=dict, blank=True)
    revealed_hints = models.JSONField(default=list, blank=True)
    is_solved = models.BooleanField(default=False)
    last_verdict = models.CharField(max_length=40, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "problem")
