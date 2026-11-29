from rest_framework import serializers
from .models import Question, TestAnswer, TestAttempt, TestCategory


class QuestionSerializer(serializers.ModelSerializer):
    """Public question serializer (hides correct_option/explanation during active test)."""

    class Meta:
        model = Question
        fields = [
            "id",
            "section",
            "topic",
            "text",
            "supporting_data",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "is_coding",
            "difficulty",
        ]


class QuestionReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = [
            "id",
            "section",
            "topic",
            "text",
            "supporting_data",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
            "explanation",
            "difficulty",
        ]


class TestCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCategory
        fields = ["id", "name", "description"]


class TestAnswerSerializer(serializers.ModelSerializer):
    question_detail = QuestionReviewSerializer(source="question", read_only=True)

    class Meta:
        model = TestAnswer
        fields = [
            "id",
            "question",
            "selected_option",
            "answer_text",
            "is_correct",
            "marked_for_review",
            "time_spent_seconds",
            "marks_awarded",
            "question_detail",
        ]


class TestAttemptSerializer(serializers.ModelSerializer):
    answers = TestAnswerSerializer(many=True, read_only=True)
    category_name = serializers.CharField(source="category.get_name_display", read_only=True)

    class Meta:
        model = TestAttempt
        fields = [
            "id",
            "user",
            "category",
            "category_name",
            "status",
            "company",
            "role",
            "started_at",
            "expires_at",
            "submitted_at",
            "duration_minutes",
            "duration_seconds",
            "negative_marking",
            "negative_mark_value",
            "score",
            "raw_marks",
            "max_marks",
            "accuracy",
            "total_questions",
            "correct_answers",
            "question_ids",
            "sections",
            "difficulty",
            "autosave_state",
            "section_scores",
            "difficulty_scores",
            "weak_topics",
            "answers",
        ]
        read_only_fields = ["user", "score", "total_questions", "correct_answers"]
