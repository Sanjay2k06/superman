"""Generic OpenAI-compatible HTTP provider for provider switching/fallback."""

import time
from typing import Any, Dict, Optional

import requests
from decouple import config

from .base_provider import BaseLLMProvider, LLMProviderError, LLMRequest, LLMResponse


class OpenAICompatibleProvider(BaseLLMProvider):
    """Provider for any OpenAI-compatible chat/completions endpoint."""

    provider_name = "openai_compatible"

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
    ):
        self.base_url = (base_url or config("OPENAI_COMPAT_BASE_URL", default="")).rstrip("/")
        self._api_key = api_key if api_key is not None else config("OPENAI_COMPAT_API_KEY", default="")
        self.default_model = default_model or config("OPENAI_COMPAT_MODEL", default="gpt-4o-mini")

    def is_configured(self) -> bool:
        return bool(self.base_url and self._api_key)

    def generate(self, request: LLMRequest) -> LLMResponse:
        if not self.is_configured():
            raise LLMProviderError(
                "OpenAI-compatible provider is not configured.",
                code="configuration_error",
                status_code=500,
                retryable=False,
            )

        model = request.model or self.default_model
        payload: Dict[str, Any] = {
            "model": model,
            "messages": request.messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.json_mode or request.response_schema:
            payload["response_format"] = {"type": "json_object"}

        start = time.monotonic()
        try:
            res = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=request.timeout,
            )
        except requests.Timeout:
            raise LLMProviderError("Upstream provider timed out.", code="timeout", status_code=504, retryable=True)
        except requests.RequestException as exc:
            raise LLMProviderError(f"Connection failed: {str(exc)[:150]}", code="server_error", status_code=502, retryable=True)

        latency_ms = int((time.monotonic() - start) * 1000)
        if res.status_code in (401, 403):
            raise LLMProviderError("Provider authentication failed.", code="auth_error", status_code=res.status_code, retryable=False)
        if res.status_code == 429:
            raise LLMProviderError("Provider rate limit exceeded.", code="rate_limit", status_code=429, retryable=True)
        if res.status_code >= 500:
            raise LLMProviderError(f"Provider server error (HTTP {res.status_code}).", code="server_error", status_code=res.status_code, retryable=True)
        if res.status_code >= 400:
            raise LLMProviderError(f"Provider rejected request (HTTP {res.status_code}).", code="bad_request", status_code=res.status_code, retryable=False)

        data = res.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        usage = data.get("usage", {})
        input_tokens = int(usage.get("prompt_tokens", 0) or 0)
        output_tokens = int(usage.get("completion_tokens", 0) or 0)
        total_tokens = int(usage.get("total_tokens", input_tokens + output_tokens) or 0)

        return LLMResponse(
            content=content.strip(),
            model=data.get("model", model),
            provider=self.provider_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
        )

    def health_check(self, model: Optional[str] = None) -> Dict[str, Any]:
        target_model = model or self.default_model
        if not self.is_configured():
            return {
                "ok": False,
                "provider": self.provider_name,
                "model": target_model,
                "configured": False,
                "message": "OpenAI-compatible provider is not configured.",
            }
        try:
            resp = self.generate(
                LLMRequest(
                    messages=[{"role": "user", "content": "ping"}],
                    model=target_model,
                    max_tokens=20,
                    timeout=15.0,
                )
            )
            return {
                "ok": True,
                "provider": self.provider_name,
                "model": resp.model,
                "configured": True,
                "latency_ms": resp.latency_ms,
                "message": "Provider connection verified.",
            }
        except LLMProviderError as err:
            return {
                "ok": False,
                "provider": self.provider_name,
                "model": target_model,
                "configured": True,
                "error_code": err.code,
                "status_code": err.status_code,
                "message": err.message,
            }
