"""Factory and high-level execution facade for central LLM operations."""

import logging
from typing import Optional, Type, TypeVar

from decouple import config
from pydantic import BaseModel

from .base_provider import BaseLLMProvider, LLMProviderError, LLMRequest, LLMResponse
from .groq_provider import GroqProvider
from .openai_compat_provider import OpenAICompatibleProvider
from .response_validator import generate_validated_json
from .usage_tracker import check_user_quota, record_usage

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class LLMFactory:
    """Creates configured LLM provider instances based on AIConfig or environment variables."""

    @staticmethod
    def get_active_settings() -> dict:
        provider_name = config("AI_PROVIDER", default="groq")
        model = config("GROQ_MODEL", default="openai/gpt-oss-20b")
        max_tokens = 2400
        try:
            from platform_core.models import AIConfig

            cfg = AIConfig.get_active()
            if cfg:
                provider_name = cfg.provider or provider_name
                model = cfg.model or model
                max_tokens = cfg.max_tokens_per_call or max_tokens
        except Exception:
            pass
        return {
            "provider": provider_name,
            "model": model,
            "max_tokens": max_tokens,
        }

    @classmethod
    def get_provider(
        cls,
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
    ) -> BaseLLMProvider:
        active = cls.get_active_settings()
        chosen_provider = (provider_name or active["provider"] or "groq").lower()
        chosen_model = model or active["model"]

        if chosen_provider == "groq":
            return GroqProvider(default_model=chosen_model)
        if chosen_provider in ("openai_compatible", "openai", "custom"):
            return OpenAICompatibleProvider(default_model=chosen_model)
        raise LLMProviderError(
            f"Unsupported LLM provider '{chosen_provider}'.",
            code="configuration_error",
            status_code=500,
            retryable=False,
        )


def call_llm_json(
    *,
    messages: list[dict[str, str]],
    schema_model: Type[T],
    user=None,
    session_id: str = "",
    feature: str = "general",
    temperature: float = 0.25,
    max_tokens: Optional[int] = None,
    model: Optional[str] = None,
    provider_name: Optional[str] = None,
    max_validation_retries: int = 2,
) -> tuple[T, LLMResponse]:
    """
    Central entry point for structured JSON LLM calls:
    1. Checks per-user quota/rate limit.
    2. Invokes active provider via LLMFactory.
    3. Validates output against Pydantic `schema_model` (up to 2 repair retries).
    4. Records usage on success (or failure without deducting quota).
    """
    check_user_quota(user, feature=feature)
    active = LLMFactory.get_active_settings()
    provider = LLMFactory.get_provider(provider_name=provider_name, model=model or active["model"])
    effective_max_tokens = max_tokens or active["max_tokens"]

    req = LLMRequest(
        messages=messages,
        model=model or active["model"],
        temperature=temperature,
        max_tokens=effective_max_tokens,
        schema_name=schema_model.__name__,
        json_mode=True,
    )

    try:
        validated, resp = generate_validated_json(
            provider=provider,
            request=req,
            schema_model=schema_model,
            max_validation_retries=max_validation_retries,
        )
        record_usage(
            user=user,
            session_id=session_id,
            feature=feature,
            provider=resp.provider,
            model=resp.model,
            response=resp,
            status="success",
        )
        return validated, resp
    except LLMProviderError as err:
        record_usage(
            user=user,
            session_id=session_id,
            feature=feature,
            provider=provider.provider_name,
            model=req.model or active["model"],
            response=None,
            status="failed",
            error_details=err.message,
        )
        raise


def call_llm_text(
    *,
    messages: list[dict[str, str]],
    user=None,
    session_id: str = "",
    feature: str = "general",
    temperature: float = 0.4,
    max_tokens: Optional[int] = None,
    model: Optional[str] = None,
    provider_name: Optional[str] = None,
) -> LLMResponse:
    """Central entry point for plain-text LLM calls with quota check and usage tracking."""
    check_user_quota(user, feature=feature)
    active = LLMFactory.get_active_settings()
    provider = LLMFactory.get_provider(provider_name=provider_name, model=model or active["model"])
    req = LLMRequest(
        messages=messages,
        model=model or active["model"],
        temperature=temperature,
        max_tokens=max_tokens or active["max_tokens"],
        json_mode=False,
    )
    try:
        resp = provider.generate(req)
        record_usage(
            user=user,
            session_id=session_id,
            feature=feature,
            provider=resp.provider,
            model=resp.model,
            response=resp,
            status="success",
        )
        return resp
    except LLMProviderError as err:
        record_usage(
            user=user,
            session_id=session_id,
            feature=feature,
            provider=provider.provider_name,
            model=req.model or active["model"],
            response=None,
            status="failed",
            error_details=err.message,
        )
        raise
