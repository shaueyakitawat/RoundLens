"""Provider-neutral AI client abstractions, configuration, and retry-aware error types."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Protocol, Type

from pydantic import BaseModel

from .schemas import ProviderResponse


class MissingCredentialError(RuntimeError):
    """Permanent configuration error raised when an API credential is missing."""

    is_retryable = False


class PermissionDeniedError(PermissionError):
    """Permanent governance error raised when policy forbids executing AI inference."""

    is_retryable = False


class ProviderExecutionError(RuntimeError):
    """Raised when an AI provider call fails; tracks retryability and sanitized category."""

    def __init__(
        self,
        message: str,
        *,
        is_retryable: bool = True,
        error_category: str = "unavailable",
    ) -> None:
        super().__init__(message)
        self.is_retryable = is_retryable
        self.error_category = error_category


@dataclass(frozen=True)
class AiProviderConfig:
    """Runtime AI configuration parsed safely from environment variables."""

    ai_provider: str = "gemini"
    gemini_model: str = "gemini-2.5-flash"
    ai_model: str = ""
    gemini_api_key: str = ""
    timeout_seconds: float = 8.0
    max_retries: int = 1
    max_output_tokens: int = 512
    max_input_chars: int = 12000
    ollama_base_url: str = "http://localhost:11434"

    @property
    def effective_model(self) -> str:
        """Return configured model, preferring provider-specific override then AI_MODEL."""
        if self.ai_provider.lower() == "gemini":
            return (self.gemini_model or self.ai_model or "gemini-2.5-flash").strip()
        return (self.ai_model or self.gemini_model or "").strip()

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> AiProviderConfig:
        """Load AI configuration safely from environment variables without exposing secrets."""
        source = env if env is not None else os.environ
        timeout_raw = source.get("AI_TIMEOUT_SECONDS", "").strip()
        retries_raw = source.get("AI_MAX_RETRIES", "").strip()
        max_out_raw = source.get("FRESH_GENERATION_MAX_OUTPUT_TOKENS", "").strip()
        max_in_raw = source.get("FRESH_GENERATION_MAX_PROMPT_CHARS", "").strip()
        ollama_url = (source.get("OLLAMA_BASE_URL") or "http://localhost:11434").strip()
        return cls(
            ai_provider=(source.get("AI_PROVIDER") or "gemini").strip().lower(),
            gemini_model=(source.get("GEMINI_MODEL") or "gemini-2.5-flash").strip(),
            ai_model=(source.get("AI_MODEL") or "").strip(),
            gemini_api_key=(source.get("GEMINI_API_KEY") or "").strip(),
            timeout_seconds=float(timeout_raw) if timeout_raw else 8.0,
            max_retries=min(1, max(0, int(retries_raw))) if retries_raw else 1,
            max_output_tokens=max(128, min(2048, int(max_out_raw))) if max_out_raw else 512,
            max_input_chars=max(1000, min(50000, int(max_in_raw))) if max_in_raw else 12000,
            ollama_base_url=ollama_url,
        )


class BaseAiProvider(Protocol):
    """Minimal structured-generation protocol shared by Gemini and optional local providers."""

    provider_name: str
    model_id: str
    is_external: bool

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[BaseModel],
    ) -> ProviderResponse:
        """Generate structured JSON adhering to ``response_schema`` and capture exact metrics."""
        ...


def create_ai_provider(config: AiProviderConfig) -> BaseAiProvider:
    """Instantiate configured AI provider without downloading models."""
    from .gemini_provider import GeminiAiProvider
    from .local_provider import LocalAiProvider

    provider = config.ai_provider.lower()
    if provider == "gemini":
        return GeminiAiProvider(config)
    if provider in {"local", "ollama"}:
        return LocalAiProvider(config, base_url=config.ollama_base_url)
    raise ProviderExecutionError(f"Unsupported AI_PROVIDER: {config.ai_provider!r}", is_retryable=False)
