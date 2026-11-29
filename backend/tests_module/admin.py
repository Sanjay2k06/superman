from django.contrib import admin

from .models import Question, TestAnswer, TestAttempt, TestCategory


class TestAnswerInline(admin.TabularInline):
    model = TestAnswer
    extra = 0
    fields = ("question", "selected_option", "is_correct", "marks_awarded", "time_spent_seconds")
    raw_id_fields = ("question",)


@admin.register(TestCategory)
class TestCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "description")


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "category", "section", "difficulty", "topic", "correct_option", "is_active")
    list_filter = ("category", "section", "difficulty", "is_active")
    search_fields = ("text", "topic")


@admin.register(TestAttempt)
class TestAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "category",
        "status",
        "difficulty",
        "score",
        "accuracy",
        "correct_answers",
        "total_questions",
        "started_at",
        "submitted_at",
    )
    list_filter = ("status", "category", "difficulty", "started_at")
    search_fields = ("user__username", "user__email")
    ordering = ("-started_at",)
    inlines = [TestAnswerInline]


@admin.register(TestAnswer)
class TestAnswerAdmin(admin.ModelAdmin):
    list_display = ("id", "attempt", "question", "selected_option", "is_correct", "marks_awarded")
    list_filter = ("is_correct",)
    raw_id_fields = ("attempt", "question")
