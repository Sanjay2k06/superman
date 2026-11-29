"""GroqCloud LLM provider using the official groq Python SDK."""

import logging
import random
import time
from typing import Any, Dict, Optional

from decouple import config

from .base_provider import BaseLLMProvider, LLMProviderError, LLMRequest, LLMResponse

logger = logging.getLogger(__name__)


class GroqProvider(BaseLLMProvider):
    """GroqCloud provider with retry, exponential backoff, and strict JSON schema support."""

    provider_name = "groq"

    def __init__(
        self,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        max_retries: int = 3,
        base_backoff: float = 1.0,
    ):
        self._api_key = api_key if api_key is not None else config("GROQ_API_KEY", default="")
        self.default_model = default_model or config("GROQ_MODEL", default="openai/gpt-oss-20b")
        self.max_retries = max_retries
        self.base_backoff = base_backoff

    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    def _get_client(self, timeout: float):
        if not self.is_configured():
            raise LLMProviderError(
                "GROQ_API_KEY is not configured in the backend environment.",
                code="configuration_error",
                status_code=500,
                retryable=False,
            )
        from groq import Groq

        return Groq(api_key=self._api_key.strip(), timeout=timeout, max_retries=0)

    @staticmethod
    def _classify_exception(exc: Exception) -> LLMProviderError:
        status_code = getattr(exc, "status_code", None)
        if status_code is None and hasattr(exc, "response") and exc.response is not None:
            status_code = getattr(exc.response, "status_code", None)

        exc_name = exc.__class__.__name__.lower()
        msg = str(exc)

        if status_code in (401, 403) or "authentication" in exc_name or "permission" in exc_name:
            return LLMProviderError(
                "Groq API authentication failed. Please verify GROQ_API_KEY.",
                code="auth_error",
                status_code=status_code or 401,
                retryable=False,
            )
        if status_code == 429 or "ratelimit" in exc_name:
            return LLMProviderError(
                "Groq API rate limit exceeded. Please retry shortly.",
                code="rate_limit",
                status_code=429,
                retryable=True,
            )
        if "timeout" in exc_name or "timed out" in msg.lower():
            return LLMProviderError(
                "Groq API request timed out.",
                code="timeout",
                status_code=504,
                retryable=True,
            )
        if status_code in (500, 502, 503, 504) or "internalserver" in exc_name or "apiconnection" in exc_name:
            return LLMProviderError(
                f"Groq API upstream error (HTTP {status_code or 502}).",
                code="server_error",
                status_code=status_code or 502,
                retryable=True,
            )
        if status_code == 400 or "badrequest" in exc_name:
            return LLMProviderError(
                f"Groq API rejected the request: {msg[:200]}",
                code="bad_request",
                status_code=400,
                retryable=False,
            )
        return LLMProviderError(
            f"Groq API error: {msg[:200]}",
            code="provider_error",
            status_code=status_code,
            retryable=False,
        )

    def _build_kwargs(self, request: LLMRequest, model: str, use_json_schema: bool = True) -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": request.messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.response_schema and use_json_schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "strict": True,
                    "schema": request.response_schema,
                },
            }
        elif request.json_mode or request.response_schema:
            kwargs["response_format"] = {"type": "json_object"}
        return kwargs

    def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        client = self._get_client(timeout=request.timeout)

        use_json_schema = bool(request.response_schema)
        use_json_mode = bool(request.json_mode or request.response_schema)
        attempt = 0
        last_error: Optional[LLMProviderError] = None

        while attempt <= self.max_retries:
            start = time.monotonic()
            try:
                kwargs: Dict[str, Any] = {
                    "model": model,
                    "messages": request.messages,
                    "temperature": request.temperature,
                    "max_tokens": request.max_tokens,
                }
                if request.response_schema and use_json_schema:
                    kwargs["response_format"] = {
                        "type": "json_schema",
                        "json_schema": {
                            "name": request.schema_name,
                            "strict": True,
                            "schema": request.response_schema,
                        },
                    }
                elif use_json_mode:
                    kwargs["response_format"] = {"type": "json_object"}

                completion = client.chat.completions.create(**kwargs)
                latency_ms = int((time.monotonic() - start) * 1000)

                content = ""
                if completion.choices:
                    content = (completion.choices[0].message.content or "").strip()

                usage = getattr(completion, "usage", None)
                input_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
                output_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
                total_tokens = int(getattr(usage, "total_tokens", input_tokens + output_tokens) or 0)

                return LLMResponse(
                    content=content,
                    model=getattr(completion, "model", model) or model,
                    provider=self.provider_name,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                    latency_ms=latency_ms,
                )
            except Exception as exc:
                classified = self._classify_exception(exc)
                err_text = str(exc).lower()
                # If strict json_schema isn't supported or json_validate_failed occurs, step down gracefully
                if classified.code == "bad_request" and (
                    "json_schema" in err_text or "response_format" in err_text or "json_validate_failed" in err_text
                ):
                    if use_json_schema:
                        logger.warning("Model %s rejected strict json_schema, falling back to json_object", model)
                        use_json_schema = False
                        attempt += 1
                        continue
                    if use_json_mode:
                        logger.warning("Model %s failed json_object validation, falling back to raw text JSON extraction", model)
                        use_json_mode = False
                        attempt += 1
                        continue

                last_error = classified
                if not classified.retryable or attempt >= self.max_retries:
                    logger.error(
                        "Groq request failed (code=%s, status=%s, attempt=%s): %s",
                        classified.code,
                        classified.status_code,
                        attempt + 1,
                        classified.message,
                    )
                    raise classified

                sleep_seconds = self.base_backoff * (2 ** attempt) + random.uniform(0, 0.35)
                logger.warning(
                    "Transient Groq error (%s). Retrying in %.2fs (attempt %s/%s)",
                    classified.code,
                    sleep_seconds,
                    attempt + 1,
                    self.max_retries,
                )
                time.sleep(sleep_seconds)
                attempt += 1

        raise last_error or LLMProviderError("Groq request failed after retries.")

    def health_check(self, model: Optional[str] = None) -> Dict[str, Any]:
        target_model = model or self.default_model
        if not self.is_configured():
            return {
                "ok": False,
                "provider": self.provider_name,
                "model": target_model,
                "configured": False,
                "message": "GROQ_API_KEY is not configured.",
            }
        try:
            resp = self.generate(
                LLMRequest(
                    messages=[
                        {"role": "system", "content": "Reply with OK."},
                        {"role": "user", "content": "ping"},
                    ],
                    model=target_model,
                    temperature=0.0,
                    max_tokens=256,
                    timeout=15.0,
                    json_mode=False,
                )
            )
            return {
                "ok": True,
                "provider": self.provider_name,
                "model": resp.model,
                "configured": True,
                "latency_ms": resp.latency_ms,
                "tokens": resp.total_tokens,
                "message": "GroqCloud connection verified.",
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
