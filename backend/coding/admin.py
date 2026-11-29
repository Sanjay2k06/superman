from django.contrib import admin

from .models import CodingProblem, CodingProblemProgress, CodingSession, CodingSubmission, CodingTestCase


class CodingTestCaseInline(admin.TabularInline):
    model = CodingTestCase
    extra = 0


@admin.register(CodingProblem)
class CodingProblemAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "difficulty", "topic", "is_active", "created_at")
    list_filter = ("difficulty", "topic", "is_active")
    search_fields = ("title", "topic", "statement")
    inlines = [CodingTestCaseInline]


@admin.register(CodingTestCase)
class CodingTestCaseAdmin(admin.ModelAdmin):
    list_display = ("id", "problem", "is_sample", "points", "order")
    list_filter = ("is_sample",)
    search_fields = ("problem__title",)


@admin.register(CodingSession)
class CodingSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "difficulty", "status", "total_score", "duration_minutes", "started_at", "submitted_at")
    list_filter = ("difficulty", "status", "started_at")
    search_fields = ("user__username", "user__email")
    ordering = ("-started_at",)


@admin.register(CodingSubmission)
class CodingSubmissionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "problem", "language", "verdict", "passed_cases", "total_cases", "score", "created_at")
    list_filter = ("language", "verdict", "is_final_submit", "created_at")
    search_fields = ("user__username", "problem__title")
    ordering = ("-created_at",)


@admin.register(CodingProblemProgress)
class CodingProblemProgressAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "problem", "language", "is_solved", "last_verdict", "updated_at")
    list_filter = ("is_solved", "language")
    search_fields = ("user__username", "problem__title")
