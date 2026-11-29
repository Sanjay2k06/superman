"""Phase 1 tests: Central Groq LLM provider, structured JSON, usage logging, quotas, and admin endpoint."""

from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from pydantic import BaseModel, Field
from rest_framework.test import APIClient

from platform_core.models import Subscription, UsageRecord
from services.llm import (
    GroqProvider,
    LLMFactory,
    LLMProviderError,
    LLMRequest,
    call_llm_json,
    call_llm_text,
)

User = get_user_model()


class SampleEvaluationSchema(BaseModel):
    topic: str
    score: int = Field(ge=0, le=10)
    summary: str


class CentralLLMPhase1Tests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="student1",
            email="student1@example.com",
            password="Password123!",
            role="student",
        )
        self.admin = User.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password="Password123!",
            role="admin",
            is_staff=True,
        )

    def test_invalid_api_key_does_not_retry_and_raises_auth_error(self):
        provider = GroqProvider(api_key="gsk_invalid_test_key", max_retries=3, base_backoff=0.01)
        mock_client = MagicMock()

        class FakeAuthError(Exception):
            status_code = 401

        mock_client.chat.completions.create.side_effect = FakeAuthError("Invalid API Key")
        with patch.object(provider, "_get_client", return_value=mock_client):
            with self.assertRaises(LLMProviderError) as ctx:
                provider.generate(LLMRequest(messages=[{"role": "user", "content": "hi"}]))
            self.assertEqual(ctx.exception.code, "auth_error")
            self.assertEqual(mock_client.chat.completions.create.call_count, 1)

    def test_rate_limit_retries_and_recovers(self):
        provider = GroqProvider(api_key="gsk_fake", max_retries=2, base_backoff=0.001)
        mock_client = MagicMock()

        class FakeRateLimit(Exception):
            status_code = 429

        fake_completion = MagicMock()
        fake_completion.choices = [MagicMock(message=MagicMock(content="ok"))]
        fake_completion.model = "openai/gpt-oss-20b"
        fake_completion.usage = MagicMock(prompt_tokens=10, completion_tokens=5, total_tokens=15)

        mock_client.chat.completions.create.side_effect = [FakeRateLimit("429"), fake_completion]
        with patch.object(provider, "_get_client", return_value=mock_client):
            resp = provider.generate(LLMRequest(messages=[{"role": "user", "content": "hi"}]))
            self.assertEqual(resp.content, "ok")
            self.assertEqual(mock_client.chat.completions.create.call_count, 2)

    def test_quota_check_and_failed_calls_do_not_consume_quota(self):
        sub = Subscription.get_or_create_for_user(self.student)
        sub.daily_ai_request_limit = 1
        sub.save()

        # A failed record should NOT consume the 1-call quota
        UsageRecord.objects.create(
            user=self.student,
            feature="test",
            model="openai/gpt-oss-20b",
            status="failed",
            error_details="timeout",
        )

        mock_provider = MagicMock()
        mock_provider.provider_name = "groq"
        from services.llm import LLMResponse

        mock_provider.generate.return_value = LLMResponse(
            content="hello",
            model="openai/gpt-oss-20b",
            provider="groq",
            input_tokens=10,
            output_tokens=4,
            total_tokens=14,
            latency_ms=50,
        )

        with patch.object(LLMFactory, "get_provider", return_value=mock_provider):
            resp = call_llm_text(
                messages=[{"role": "user", "content": "hi"}],
                user=self.student,
                feature="unit_test",
            )
            self.assertEqual(resp.total_tokens, 14)

            # Second call should now be blocked by daily_ai_request_limit=1
            with self.assertRaises(LLMProviderError) as ctx:
                call_llm_text(
                    messages=[{"role": "user", "content": "hi again"}],
                    user=self.student,
                    feature="unit_test",
                )
            self.assertEqual(ctx.exception.code, "quota_exceeded")

    def test_admin_only_groq_endpoint_permissions_and_key_redaction(self):
        client = APIClient()
        # Unauthenticated -> 401
        res = client.get("/api/platform/admin/groq-test/")
        self.assertEqual(res.status_code, 401)

        # Student -> 403
        client.force_authenticate(user=self.student)
        res = client.post("/api/platform/admin/groq-test/")
        self.assertEqual(res.status_code, 403)

        # Admin -> allowed and never exposes API key
        client.force_authenticate(user=self.admin)
        with patch.object(GroqProvider, "health_check", return_value={"ok": True, "provider": "groq", "model": "openai/gpt-oss-20b", "configured": True}):
            res = client.post("/api/platform/admin/groq-test/")
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.data["ok"])
            self.assertNotIn("gsk_", str(res.data))

    def test_live_groq_connection_and_structured_json(self):
        provider = LLMFactory.get_provider(provider_name="groq")
        if not provider.is_configured():
            self.skipTest("GROQ_API_KEY not configured.")

        health = provider.health_check()
        self.assertTrue(health.get("ok"), f"Live Groq health check failed: {health}")

        validated, resp = call_llm_json(
            messages=[
                {"role": "system", "content": "Return a valid JSON evaluation object for the given answer."},
                {"role": "user", "content": "Topic: Binary Search. Answer: Binary search divides a sorted array in half each step, running in O(log n)."},
            ],
            schema_model=SampleEvaluationSchema,
            user=self.student,
            session_id="phase1-live-test",
            feature="phase1_live_json",
        )
        self.assertGreaterEqual(validated.score, 0)
        self.assertLessEqual(validated.score, 10)
        self.assertGreater(resp.total_tokens, 0)
        self.assertTrue(
            UsageRecord.objects.filter(user=self.student, session_id="phase1-live-test", status="success").exists()
        )
