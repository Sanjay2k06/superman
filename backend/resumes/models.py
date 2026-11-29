from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models


class PrivateResumeStorage(FileSystemStorage):
    @property
    def location(self):
        return str(settings.PRIVATE_STORAGE_ROOT)

    @location.setter
    def location(self, value):
        pass

    @property
    def base_location(self):
        return str(settings.PRIVATE_STORAGE_ROOT)


def get_private_resume_storage():
    return PrivateResumeStorage()


class Resume(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="resumes")
    file = models.FileField(upload_to="resumes/", storage=get_private_resume_storage, blank=True, null=True)
    original_filename = models.CharField(max_length=255, blank=True)
    file_type = models.CharField(max_length=20, blank=True)
    file_size_bytes = models.IntegerField(default=0)
    extraction_method = models.CharField(max_length=30, default="pymupdf")
    ai_consent = models.BooleanField(default=False)
    is_confirmed = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    extracted_name = models.CharField(max_length=150, blank=True)
    extracted_email = models.CharField(max_length=150, blank=True)
    extracted_phone = models.CharField(max_length=50, blank=True)
    extracted_skills = models.TextField(blank=True)
    extracted_education = models.TextField(blank=True)
    extracted_projects = models.TextField(blank=True)
    raw_text = models.TextField(blank=True)

    resume_score = models.FloatField(default=0)
    suggestions = models.TextField(blank=True)

    def __str__(self):
        return f"{self.user.username} resume ({self.uploaded_at.date()})"


class ResumeParsedData(models.Model):
    resume = models.OneToOneField(Resume, on_delete=models.CASCADE, related_name="parsed_data")
    full_name = models.CharField(max_length=150, blank=True)
    email = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=50, blank=True)
    location = models.CharField(max_length=150, blank=True)
    professional_summary = models.TextField(blank=True)

    education = models.TextField(blank=True)
    college_university = models.CharField(max_length=200, blank=True)
    degree = models.CharField(max_length=150, blank=True)
    graduation_year = models.CharField(max_length=30, blank=True)

    technical_skills = models.TextField(blank=True)
    programming_languages = models.TextField(blank=True)
    frameworks = models.TextField(blank=True)
    technologies = models.TextField(blank=True)

    projects = models.TextField(blank=True)
    work_experience = models.TextField(blank=True)
    internships = models.TextField(blank=True)
    certifications = models.TextField(blank=True)
    achievements = models.TextField(blank=True)
    positions_of_responsibility = models.TextField(blank=True)

    structured_json = models.JSONField(default=dict, blank=True)
    ats_analysis = models.JSONField(default=dict, blank=True)
    jd_analysis = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"ParsedData for Resume #{self.resume_id}"
