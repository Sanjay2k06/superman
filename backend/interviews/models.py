from django.db import models
from django.conf import settings

INTERVIEW_TYPES = [
    ('technical', 'Technical'),
    ('hr', 'HR'),
    ('behavioral', 'Behavioral'),
    ('coding', 'Coding'),
]


class InterviewQuestionBank(models.Model):
    interview_type = models.CharField(max_length=20, choices=INTERVIEW_TYPES)
    text = models.TextField()

    def __str__(self):
        return self.text[:60]


class Interview(models.Model):
    STATUS_CHOICES = [('in_progress', 'In Progress'), ('completed', 'Completed')]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='interviews')
    interview_type = models.CharField(max_length=20, choices=INTERVIEW_TYPES, default='technical')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='in_progress')
    started_at = models.DateTimeField(auto_now_add=True)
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

    def __str__(self):
        return f"{self.user.username} - {self.interview_type} - {self.status}"


class InterviewResponse(models.Model):
    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name='responses')
    question_text = models.TextField()
    answer_text = models.TextField(blank=True)
    answer_duration_seconds = models.IntegerField(default=0)
    order = models.IntegerField(default=0)
