from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.urls import reverse
from django.utils.html import format_html

from coding.models import CodingSession
from interviews.models import Interview
from resumes.models import Resume
from tests_module.models import TestAttempt
from .models import PasswordResetOTP, User


class ResumeInline(admin.TabularInline):
    model = Resume
    extra = 0
    fields = ("original_filename", "file_type", "resume_score", "is_confirmed", "uploaded_at", "document_link")
    readonly_fields = ("uploaded_at", "document_link")
    show_change_link = True

    @admin.display(description="File")
    def document_link(self, obj):
        if not obj.id or not obj.file:
            return "Manual / None"
        view_url = reverse("admin:resumes_resume_download", args=[obj.id]) + "?inline=1"
        return format_html('<a href="{}" target="_blank">Open Document</a>', view_url)


class TestAttemptInline(admin.TabularInline):
    model = TestAttempt
    extra = 0
    fields = ("category", "status", "difficulty", "score", "accuracy", "correct_answers", "total_questions", "submitted_at")
    readonly_fields = ("submitted_at",)
    show_change_link = True


class CodingSessionInline(admin.TabularInline):
    model = CodingSession
    extra = 0
    fields = ("difficulty", "status", "total_score", "duration_minutes", "started_at", "submitted_at")
    readonly_fields = ("started_at",)
    show_change_link = True


class InterviewInline(admin.TabularInline):
    model = Interview
    extra = 0
    fields = ("interview_type", "custom_company", "custom_role", "status", "overall_score", "started_at")
    readonly_fields = ("started_at",)
    show_change_link = True


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_display = (
        "username",
        "email",
        "full_name_display",
        "role",
        "is_active",
        "is_staff",
        "documents_count",
        "completed_tests_count",
        "coding_count",
        "interviews_count",
        "date_joined",
    )
    list_filter = ("role", "is_active", "is_staff", "is_superuser", "date_joined")
    search_fields = ("username", "email", "first_name", "last_name", "phone")
    ordering = ("-date_joined",)
    inlines = [ResumeInline, TestAttemptInline, CodingSessionInline, InterviewInline]

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Platform Role & Contact", {"fields": ("role", "phone")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Platform Role & Contact", {"fields": ("email", "role", "phone")}),
    )

    @admin.display(description="Name")
    def full_name_display(self, obj):
        return f"{obj.first_name} {obj.last_name}".strip() or "—"

    @admin.display(description="Documents")
    def documents_count(self, obj):
        return obj.resumes.count()

    @admin.display(description="Completed Tests")
    def completed_tests_count(self, obj):
        return obj.test_attempts.filter(status__in=("completed", "auto_submitted")).count()

    @admin.display(description="Coding Sessions")
    def coding_count(self, obj):
        return obj.coding_sessions.count()

    @admin.display(description="Interviews")
    def interviews_count(self, obj):
        return obj.interviews.count()


@admin.register(PasswordResetOTP)
class PasswordResetOTPAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "code", "used", "created_at")
    list_filter = ("used", "created_at")
    search_fields = ("user__username", "user__email")
