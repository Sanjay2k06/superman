"""Phase 8 tests: Coding round via mocked Judge0 sandbox (correct, wrong, compile, runtime, hidden, timeout)."""

from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from coding.models import CodingProblem, CodingTestCase

User = get_user_model()


class CodingPhase8Tests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="coder", email="coder@example.com", password="Password123!"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)

        self.problem = CodingProblem.objects.create(
            title="Sum Two Numbers",
            slug="sum-two-numbers",
            difficulty="easy",
            topic="Basics",
            statement="Read a and b, print a + b.",
            sample_input="2 3",
            sample_output="5",
        )
        self.sample_tc = CodingTestCase.objects.create(
            problem=self.problem, input_data="2 3", expected_output="5", is_sample=True, points=50, order=0
        )
        self.hidden_tc = CodingTestCase.objects.create(
            problem=self.problem, input_data="10 20", expected_output="30", is_sample=False, points=50, order=1
        )

    def test_hidden_test_cases_are_not_exposed_in_problem_detail(self):
        res = self.client.get(f"/api/coding/problems/{self.problem.id}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["sample_test_cases"]), 1)
        self.assertNotIn("10 20", str(res.data))

    def _mock_judge0(self, payloads):
        responses = []
        for p in payloads:
            m = MagicMock()
            m.status_code = 200
            m.json.return_value = p
            responses.append(m)
        return responses

    def test_run_sample_and_submit_verdicts(self):
        # 1. Accepted across sample + hidden
        accepted_payloads = [
            {"status": {"id": 3, "description": "Accepted"}, "stdout": "5\n", "time": "0.02", "memory": 3200},
            {"status": {"id": 3, "description": "Accepted"}, "stdout": "30\n", "time": "0.03", "memory": 3300},
        ]
        with patch("coding.judge0_client.requests.post", side_effect=self._mock_judge0(accepted_payloads)):
            res = self.client.post(
                "/api/coding/submit/",
                {
                    "problem_id": self.problem.id,
                    "language": "python",
                    "source_code": "a,b=map(int,input().split());print(a+b)",
                    "include_ai_feedback": False,
                },
                format="json",
            )
            self.assertEqual(res.status_code, 201)
            self.assertEqual(res.data["verdict"], "Accepted")
            self.assertEqual(res.data["passed_cases"], 2)
            self.assertEqual(res.data["score"], 100.0)
            # Hidden input/expected_output must NOT be revealed
            self.assertNotIn("input", res.data["results_detail"][1])

        # 2. Wrong Answer on hidden test case
        wrong_payloads = [
            {"status": {"id": 3, "description": "Accepted"}, "stdout": "5\n", "time": "0.01", "memory": 3000},
            {"status": {"id": 4, "description": "Wrong Answer"}, "stdout": "99\n", "time": "0.01", "memory": 3000},
        ]
        with patch("coding.judge0_client.requests.post", side_effect=self._mock_judge0(wrong_payloads)):
            res = self.client.post(
                "/api/coding/submit/",
                {"problem_id": self.problem.id, "language": "python", "source_code": "print(5)", "include_ai_feedback": False},
                format="json",
            )
            self.assertEqual(res.data["verdict"], "Wrong Answer")
            self.assertEqual(res.data["score"], 50.0)

        # 3. Compilation Error
        compile_payloads = [
            {"status": {"id": 6, "description": "Compilation Error"}, "compile_output": "syntax error", "time": "0", "memory": 0}
        ]
        with patch("coding.judge0_client.requests.post", side_effect=self._mock_judge0(compile_payloads)):
            res = self.client.post(
                "/api/coding/run/",
                {"problem_id": self.problem.id, "language": "cpp", "source_code": "int main(){bad"},
                format="json",
            )
            self.assertEqual(res.data["verdict"], "Compilation Error")

        # 4. Runtime Error
        runtime_payloads = [
            {"status": {"id": 11, "description": "Runtime Error (NZEC)"}, "stderr": "ZeroDivisionError", "time": "0.01", "memory": 3000}
        ]
        with patch("coding.judge0_client.requests.post", side_effect=self._mock_judge0(runtime_payloads)):
            res = self.client.post(
                "/api/coding/run/",
                {"problem_id": self.problem.id, "language": "python", "source_code": "print(1/0)"},
                format="json",
            )
            self.assertEqual(res.data["verdict"], "Runtime Error")

        # 5. Time Limit Exceeded
        tle_payloads = [
            {"status": {"id": 5, "description": "Time Limit Exceeded"}, "time": "2.01", "memory": 3000}
        ]
        with patch("coding.judge0_client.requests.post", side_effect=self._mock_judge0(tle_payloads)):
            res = self.client.post(
                "/api/coding/run/",
                {"problem_id": self.problem.id, "language": "python", "source_code": "while True: pass"},
                format="json",
            )
            self.assertEqual(res.data["verdict"], "Time Limit Exceeded")
