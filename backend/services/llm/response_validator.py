"""Pydantic-backed JSON output validation with controlled repair retries."""

import json
import logging
import re
from typing import Callable, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from .base_provider import BaseLLMProvider, LLMProviderError, LLMRequest, LLMResponse

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def extract_json_text(raw_text: str) -> str:
    """Strip markdown code fences and isolate the JSON object/array."""
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    if text.startswith("{") or text.startswith("["):
        return text

    obj_match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if obj_match:
        return obj_match.group(0)
    arr_match = re.search(r"\[.*\]", text, flags=re.DOTALL)
    if arr_match:
        return arr_match.group(0)
    return text


def pydantic_to_strict_schema(model_cls: Type[BaseModel]) -> dict:
    """Produce a JSON Schema compatible with strict structured output modes."""
    schema = model_cls.model_json_schema()

    def _enforce_no_additional_props(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                node.setdefault("additionalProperties", False)
                if "properties" in node:
                    node["required"] = list(node["properties"].keys())
            for value in node.values():
                _enforce_no_additional_props(value)
        elif isinstance(node, list):
            for item in node:
                _enforce_no_additional_props(item)

    _enforce_no_additional_props(schema)
    return schema


def generate_validated_json(
    provider: BaseLLMProvider,
    request: LLMRequest,
    schema_model: Type[T],
    max_validation_retries: int = 2,
    on_response: Optional[Callable[[LLMResponse, bool, Optional[str]], None]] = None,
) -> tuple[T, LLMResponse]:
    """
    Execute an LLM request and validate the output against `schema_model`.
    Retries up to `max_validation_retries` (default 2) on malformed JSON or Pydantic errors.
    """
    messages = list(request.messages)
    if request.response_schema is None:
        request.response_schema = pydantic_to_strict_schema(schema_model)

    last_error: Optional[str] = None
    last_response: Optional[LLMResponse] = None

    for attempt in range(max_validation_retries + 1):
        req = LLMRequest(
            messages=messages,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            timeout=request.timeout,
            response_schema=request.response_schema,
            schema_name=request.schema_name or schema_model.__name__,
            json_mode=True,
        )
        resp = provider.generate(req)
        last_response = resp
        try:
            cleaned = extract_json_text(resp.content)
            parsed = json.loads(cleaned)
            validated = schema_model.model_validate(parsed)
            if on_response:
                on_response(resp, True, None)
            return validated, resp
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)[:400]
            logger.warning(
                "LLM JSON validation failed for %s (attempt %s/%s): %s",
                schema_model.__name__,
                attempt + 1,
                max_validation_retries + 1,
                last_error,
            )
            if on_response:
                on_response(resp, False, last_error)
            if attempt >= max_validation_retries:
                break
            messages = messages + [
                {"role": "assistant", "content": resp.content or "{}"},
                {
                    "role": "user",
                    "content": (
                        "Your previous response did not match the required JSON schema. "
                        f"Validation error: {last_error}. "
                        "Return ONLY valid JSON matching the exact schema with no extra commentary."
                    ),
                },
            ]

    raise LLMProviderError(
        f"LLM output failed schema validation after {max_validation_retries + 1} attempts: {last_error}",
        code="validation_error",
        status_code=502,
        retryable=False,
    )
