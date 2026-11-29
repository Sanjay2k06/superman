"""Entitlement checks, token usage logging, model-specific pricing, and safe caching."""

import hashlib
import logging
from typing import Any, Dict, Optional

from django.core.cache import cache
from django.utils import timezone

from .base_provider import LLMProviderError, LLMResponse

logger = logging.getLogger(__name__)

# Approximate USD cost per 1M tokens by model name
MODEL_PRICING_PER_1M: Dict[str, Dict[str, float]] = {
    "openai/gpt-oss-20b": {"input": 0.10, "output": 0.50},
    "openai/gpt-oss-120b": {"input": 0.15, "output": 0.75},
    "llama-3.3-70b-versatile": {"input": 0.59, "output": 0.79},
    "llama-3.1-8b-instant": {"input": 0.05, "output": 0.08},
    "mixtral-8x7b-32768": {"input": 0.24, "output": 0.24},
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pricing = MODEL_PRICING_PER_1M.get(model, {"input": 0.15, "output": 0.60})
    cost = (input_tokens / 1_000_000.0) * pricing["input"] + (output_tokens / 1_000_000.0) * pricing["output"]
    return round(cost, 6)


def check_user_quota(user, feature: str = "general") -> None:
    """
    Verify user entitlements and AI rate/token limits before calling an external LLM.
    Raises LLMProviderError(code='quota_exceeded') if limits are reached.
    """
    if not user or not getattr(user, "is_authenticated", False):
        return
    if getattr(user, "is_staff", False) or getattr(user, "is_superuser", False):
        return

    try:
        from platform_core.models import Subscription, UsageRecord
    except Exception:
        return

    sub = Subscription.get_or_create_for_user(user)
    if not sub.is_active:
        raise LLMProviderError(
            "Your subscription is inactive. Please contact an administrator.",
            code="quota_exceeded",
            status_code=403,
            retryable=False,
        )

    now = timezone.now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    daily_calls = UsageRecord.objects.filter(
        user=user,
        status="success",
        created_at__gte=day_start,
    ).count()
    if daily_calls >= sub.daily_ai_request_limit:
        raise LLMProviderError(
            f"Daily AI request limit ({sub.daily_ai_request_limit}) reached for your {sub.plan_name} plan.",
            code="quota_exceeded",
            status_code=429,
            retryable=False,
        )

    monthly_tokens_qs = UsageRecord.objects.filter(
        user=user,
        status="success",
        created_at__gte=month_start,
    )
    monthly_tokens = sum(r.total_tokens for r in monthly_tokens_qs)
    if monthly_tokens >= sub.monthly_token_limit:
        raise LLMProviderError(
            f"Monthly AI token limit ({sub.monthly_token_limit}) reached for your {sub.plan_name} plan.",
            code="quota_exceeded",
            status_code=429,
            retryable=False,
        )


def record_usage(
    *,
    user=None,
    session_id: str = "",
    feature: str = "general",
    provider: str = "groq",
    model: str = "",
    response: Optional[LLMResponse] = None,
    status: str = "success",
    error_details: str = "",
) -> None:
    """
    Persist an AI usage record. Failed requests never count against successful quota checks
    (status='failed' is excluded by check_user_quota).
    """
    try:
        from platform_core.models import UsageRecord

        input_tokens = response.input_tokens if response else 0
        output_tokens = response.output_tokens if response else 0
        total_tokens = response.total_tokens if response else 0
        actual_model = (response.model if response else model) or model
        cost = estimate_cost_usd(actual_model, input_tokens, output_tokens) if status == "success" else 0.0

        UsageRecord.objects.create(
            user=user if (user and getattr(user, "is_authenticated", False)) else None,
            session_id=str(session_id or ""),
            feature=feature,
            provider=provider,
            model=actual_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=cost,
            latency_ms=response.latency_ms if response else 0,
            status=status,
            error_details=(error_details or "")[:500],
        )
    except Exception as exc:
        logger.warning("Failed to record LLM usage: %s", exc)


def make_public_cache_key(namespace: str, payload: str) -> str:
    """Generate a cache key ONLY for non-private, shared educational content (never student data)."""
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]
    return f"llm_public:{namespace}:{digest}"


def get_cached_public_response(key: str) -> Optional[Dict[str, Any]]:
    return cache.get(key)


def set_cached_public_response(key: str, data: Dict[str, Any], ttl_seconds: int = 86400) -> None:
    cache.set(key, data, timeout=ttl_seconds)
