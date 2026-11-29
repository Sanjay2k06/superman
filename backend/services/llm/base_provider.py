"""Base provider abstractions and normalized error/response types for LLM services."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class LLMProviderError(Exception):
    """Normalized exception raised by LLM providers."""

    def __init__(
        self,
        message: str,
        code: str = "provider_error",
        status_code: Optional[int] = None,
        retryable: bool = False,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.retryable = retryable

    def to_safe_dict(self) -> Dict[str, Any]:
        return {
            "error": self.code,
            "message": self.message,
            "status_code": self.status_code,
        }


@dataclass
class LLMRequest:
    """Normalized request payload for any LLM provider."""

    messages: List[Dict[str, str]]
    model: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 1200
    timeout: float = 30.0
    response_schema: Optional[Dict[str, Any]] = None
    schema_name: str = "structured_response"
    json_mode: bool = False


@dataclass
class LLMResponse:
    """Normalized response payload returned by any LLM provider."""

    content: str
    model: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0
    raw_meta: Dict[str, Any] = field(default_factory=dict)


class BaseLLMProvider(ABC):
    """Abstract base class for pluggable LLM providers."""

    provider_name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials/configuration are present."""

    @abstractmethod
    def generate(self, request: LLMRequest) -> LLMResponse:
        """Execute a chat completion request and return a normalized LLMResponse."""

    @abstractmethod
    def health_check(self, model: Optional[str] = None) -> Dict[str, Any]:
        """Run a lightweight connectivity check without exposing secrets."""
