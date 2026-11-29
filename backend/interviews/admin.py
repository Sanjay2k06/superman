from django.contrib import admin

from .models import Interview, InterviewQuestionBank, InterviewResponse


class InterviewResponseInline(admin.TabularInline):
    model = InterviewResponse
    extra = 0
    fields = ("order", "stage", "difficulty", "question_text", "answer_text")


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "interview_type",
        "target_company_name",
        "target_role_title",
        "status",
        "overall_score",
        "technical_score",
        "communication_score",
        "started_at",
        "completed_at",
    )
    list_filter = ("interview_type", "status", "difficulty", "is_flagged", "started_at")
    search_fields = ("user__username", "user__email", "custom_company", "custom_role")
    ordering = ("-started_at",)
    inlines = [InterviewResponseInline]


@admin.register(InterviewResponse)
class InterviewResponseAdmin(admin.ModelAdmin):
    list_display = ("id", "interview", "order", "stage", "difficulty")
    list_filter = ("stage", "difficulty")


@admin.register(InterviewQuestionBank)
class InterviewQuestionBankAdmin(admin.ModelAdmin):
    list_display = ("id", "interview_type", "difficulty", "topic", "is_active")
    list_filter = ("interview_type", "difficulty", "is_active")
    search_fields = ("text", "topic")
