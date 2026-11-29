from django.conf import settings
from django.db import models

CATEGORY_CHOICES = [
    ("aptitude", "Aptitude"),
    ("technical", "Technical"),
    ("hr", "HR"),
    ("coding", "Coding"),
]

APTITUDE_SECTION_CHOICES = [
    ("quantitative", "Quantitative Aptitude"),
    ("logical", "Logical Reasoning"),
    ("verbal", "Verbal / English"),
    ("data_interpretation", "Data Interpretation"),
    ("general", "General"),
]


class TestCategory(models.Model):
    name = models.CharField(max_length=20, choices=CATEGORY_CHOICES, unique=True)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.get_name_display()


class Question(models.Model):
    category = models.ForeignKey(TestCategory, on_delete=models.CASCADE, related_name="questions")
    section = models.CharField(max_length=30, choices=APTITUDE_SECTION_CHOICES, default="general")
    topic = models.CharField(max_length=120, blank=True)
    text = models.TextField()
    option_a = models.CharField(max_length=255, blank=True)
    option_b = models.CharField(max_length=255, blank=True)
    option_c = models.CharField(max_length=255, blank=True)
    option_d = models.CharField(max_length=255, blank=True)
    correct_option = models.CharField(
        max_length=1, choices=[("a", "A"), ("b", "B"), ("c", "C"), ("d", "D")], blank=True
    )
    explanation = models.TextField(blank=True)
    supporting_data = models.JSONField(default=dict, blank=True)
    is_coding = models.BooleanField(default=False)
    difficulty = models.CharField(max_length=10, default="medium")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.text[:60]


class TestAttempt(models.Model):
    STATUS_CHOICES = [
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("auto_submitted", "Auto Submitted"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="test_attempts")
    category = models.ForeignKey(TestCategory, on_delete=models.CASCADE, related_name="attempts")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed")
    company = models.ForeignKey("platform_core.Company", on_delete=models.SET_NULL, null=True, blank=True)
    role = models.ForeignKey("platform_core.JobRole", on_delete=models.SET_NULL, null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.IntegerField(default=20)
    duration_seconds = models.IntegerField(default=0)
    negative_marking = models.BooleanField(default=False)
    negative_mark_value = models.FloatField(default=0.25)

    score = models.FloatField(default=0)
    raw_marks = models.FloatField(default=0)
    max_marks = models.FloatField(default=0)
    accuracy = models.FloatField(default=0)
    total_questions = models.IntegerField(default=0)
    correct_answers = models.IntegerField(default=0)

    question_ids = models.JSONField(default=list, blank=True)
    sections = models.JSONField(default=list, blank=True)
    difficulty = models.CharField(max_length=20, default="all")
    autosave_state = models.JSONField(default=dict, blank=True)
    section_scores = models.JSONField(default=dict, blank=True)
    difficulty_scores = models.JSONField(default=dict, blank=True)
    weak_topics = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.category.name} - {self.score}"


class TestAnswer(models.Model):
    attempt = models.ForeignKey(TestAttempt, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_option = models.CharField(max_length=1, blank=True)
    answer_text = models.TextField(blank=True)
    is_correct = models.BooleanField(default=False)
    marked_for_review = models.BooleanField(default=False)
    time_spent_seconds = models.IntegerField(default=0)
    marks_awarded = models.FloatField(default=0.0)
