from rest_framework import serializers
from .models import CodingProblem, CodingSession, CodingSubmission, CodingTestCase


class SampleTestCaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = CodingTestCase
        fields = ["id", "input_data", "expected_output", "is_sample", "points", "order"]


class AdminTestCaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = CodingTestCase
        fields = ["id", "input_data", "expected_output", "is_sample", "points", "order"]


class CodingProblemSerializer(serializers.ModelSerializer):
    """Candidate-facing serializer: NEVER exposes reference_solution, hidden cases, or unrevealed hints."""

    sample_test_cases = serializers.SerializerMethodField()
    hidden_test_count = serializers.SerializerMethodField()
    hint_count = serializers.SerializerMethodField()
    revealed_hints = serializers.SerializerMethodField()
    user_progress = serializers.SerializerMethodField()

    class Meta:
        model = CodingProblem
        fields = [
            "id",
            "title",
            "slug",
            "difficulty",
            "topic",
            "statement",
            "constraints",
            "input_format",
            "output_format",
            "sample_input",
            "sample_output",
            "starter_code",
            "time_limit_seconds",
            "memory_limit_kb",
            "is_active",
            "sample_test_cases",
            "hidden_test_count",
            "hint_count",
            "revealed_hints",
            "user_progress",
        ]

    def get_sample_test_cases(self, obj):
        samples = obj.test_cases.filter(is_sample=True)
        return SampleTestCaseSerializer(samples, many=True).data

    def get_hidden_test_count(self, obj):
        return obj.test_cases.filter(is_sample=False).count()

    def get_hint_count(self, obj):
        return sum(1 for h in (obj.hint_1, obj.hint_2, obj.hint_3) if (h or "").strip())

    def _progress_for(self, obj):
        pmap = self.context.get("progress_map") or {}
        return pmap.get(obj.id)

    def get_revealed_hints(self, obj):
        prog = self._progress_for(obj)
        revealed_nums = set(prog.revealed_hints or []) if prog else set()
        result = {}
        mapping = {1: obj.hint_1, 2: obj.hint_2, 3: obj.hint_3}
        for num in (1, 2, 3):
            if num in revealed_nums and (mapping[num] or "").strip():
                result[str(num)] = mapping[num]
        return result

    def get_user_progress(self, obj):
        prog = self._progress_for(obj)
        if not prog:
            return {
                "is_solved": False,
                "attempted": False,
                "last_verdict": "",
                "language": "python",
                "saved_code": {},
                "revealed_hint_numbers": [],
            }
        return {
            "is_solved": bool(prog.is_solved),
            "attempted": bool(prog.last_verdict),
            "last_verdict": prog.last_verdict or "",
            "language": prog.language or "python",
            "saved_code": prog.saved_code or {},
            "revealed_hint_numbers": list(prog.revealed_hints or []),
        }


class CodingProblemAdminSerializer(serializers.ModelSerializer):
    """Admin-only serializer including hints, backend reference_solution, and sample + hidden test cases."""

    test_cases = AdminTestCaseSerializer(many=True, read_only=True)

    class Meta:
        model = CodingProblem
        fields = [
            "id",
            "title",
            "slug",
            "difficulty",
            "topic",
            "statement",
            "constraints",
            "input_format",
            "output_format",
            "sample_input",
            "sample_output",
            "starter_code",
            "hint_1",
            "hint_2",
            "hint_3",
            "reference_solution",
            "time_limit_seconds",
            "memory_limit_kb",
            "is_active",
            "test_cases",
        ]


class CodingSubmissionSerializer(serializers.ModelSerializer):
    problem_title = serializers.CharField(source="problem.title", read_only=True)

    class Meta:
        model = CodingSubmission
        fields = [
            "id",
            "session",
            "problem",
            "problem_title",
            "language",
            "source_code",
            "is_final_submit",
            "verdict",
            "passed_cases",
            "total_cases",
            "score",
            "runtime_ms",
            "memory_kb",
            "results_detail",
            "ai_feedback",
            "created_at",
        ]


class CodingSessionSerializer(serializers.ModelSerializer):
    problems = CodingProblemSerializer(many=True, read_only=True)
    submissions = CodingSubmissionSerializer(many=True, read_only=True)

    class Meta:
        model = CodingSession
        fields = [
            "id",
            "user",
            "company",
            "role",
            "difficulty",
            "duration_minutes",
            "status",
            "total_score",
            "started_at",
            "expires_at",
            "submitted_at",
            "problems",
            "submissions",
        ]
        read_only_fields = ["user"]
