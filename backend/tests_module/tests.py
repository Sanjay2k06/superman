"""Phase 7 tests: Timed Aptitude round, negative marking, autosave, recovery, and auto-submit."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from tests_module.models import Question, TestAttempt, TestCategory

User = get_user_model()


class AptitudePhase7Tests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="apt_student", email="apt@example.com", password="Password123!"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.student)

        self.cat, _ = TestCategory.objects.get_or_create(name="aptitude")
        self.q1 = Question.objects.create(
            category=self.cat,
            section="quantitative",
            topic="Speed",
            text="Speed for 60km in 2h?",
            option_a="20",
            option_b="30",
            option_c="40",
            option_d="50",
            correct_option="b",
            explanation="60 / 2 = 30 km/h.",
        )
        self.q2 = Question.objects.create(
            category=self.cat,
            section="logical",
            topic="Series",
            text="Next in 2, 4, 8, ?",
            option_a="12",
            option_b="14",
            option_c="16",
            option_d="18",
            correct_option="c",
            explanation="Each term doubles.",
        )
        self.q3 = Question.objects.create(
            category=self.cat,
            section="verbal",
            topic="Grammar",
            text="Correct verb?",
            option_a="has",
            option_b="have",
            option_c="are",
            option_d="were",
            correct_option="a",
            explanation="Singular subject takes 'has'.",
        )

    def test_timed_test_autosave_recovery_negative_marking_and_auto_submit(self):
        # 1. Start timed aptitude test with negative marking enabled
        start = self.client.post(
            "/api/tests/start/",
            {
                "category": "aptitude",
                "question_count": 3,
                "duration_minutes": 10,
                "negative_marking": True,
                "negative_mark_value": 0.25,
            },
            format="json",
        )
        self.assertEqual(start.status_code, 201)
        attempt_id = start.data["attempt"]["id"]
        # Ensure answers are hidden during active test
        for q in start.data["questions"]:
            self.assertNotIn("correct_option", q)

        # 2. Autosave partial progress + mark for review
        save = self.client.patch(
            f"/api/tests/attempt/{attempt_id}/autosave/",
            {
                "answers": {str(self.q1.id): "b", str(self.q2.id): "a"},
                "marked_for_review": [self.q2.id],
                "time_spent": {str(self.q1.id): 12, str(self.q2.id): 20},
                "current_index": 2,
                "duration_seconds": 32,
            },
            format="json",
        )
        self.assertEqual(save.status_code, 200)

        # 3. Simulate page refresh / recovery -> GET attempt returns autosave_state and remaining_seconds
        recover = self.client.get(f"/api/tests/attempt/{attempt_id}/")
        self.assertEqual(recover.status_code, 200)
        self.assertEqual(recover.data["autosave_state"]["current_index"], 2)
        self.assertIn("remaining_seconds", recover.data)

        # 4. Simulate timer expiry -> auto_submitted when expires_at passed
        TestAttempt.objects.filter(id=attempt_id).update(expires_at=timezone.now() - timedelta(seconds=5))
        submit = self.client.post(f"/api/tests/attempt/{attempt_id}/submit/", {}, format="json")
        self.assertEqual(submit.status_code, 200)
        self.assertEqual(submit.data["status"], "auto_submitted")
        # q1 correct (+1.0), q2 wrong (-0.25), q3 unanswered (0) => 0.75 / 3 = 25%
        self.assertEqual(submit.data["raw_marks"], 0.75)
        self.assertEqual(submit.data["score"], 25.0)
        self.assertEqual(submit.data["accuracy"], 50.0)
        self.assertIn("quantitative", submit.data["section_scores"])
        self.assertIn("logical", submit.data["section_scores"])
        self.assertIn("Series", submit.data["weak_topics"])
