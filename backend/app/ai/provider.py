"""Provider-neutral AI client abstractions, configuration, and error types."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Protocol, Type

from pydantic import BaseModel

from .schemas import ProviderResponse


class MissingCredentialError(RuntimeError):
    """Raised when a configured provider requires an API credential that is missing."""


class ProviderExecutionError(RuntimeError):
    """Raised when an AI provider call fails (network, timeout, SDK error, or bad payload)."""


class PermissionDeniedError(PermissionError):
    """Raised when dataset governance forbids sending inputs to an external AI provider."""


@dataclass(frozen=True)
class AiProviderConfig:
    """Runtime AI configuration parsed from environment variables."""

    ai_provider: str = "gemini"
    gemini_model: str = "gemini-2.5-flash"
    ai_model: str = ""
    gemini_api_key: str = ""
    timeout_seconds: float = 8.0
    max_retries: int = 1

    @property
    def effective_model(self) -> str:
        """Return configured model, preferring provider-specific override then AI_MODEL."""
        if self.ai_provider.lower() == "gemini":
            return (self.gemini_model or self.ai_model or "gemini-2.5-flash").strip()
        return (self.ai_model or self.gemini_model or "").strip()

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> AiProviderConfig:
        """Load AI configuration safely from environment variables without logging secrets."""
        source = env if env is not None else os.environ
        timeout_raw = source.get("AI_TIMEOUT_SECONDS", "").strip()
        retries_raw = source.get("AI_MAX_RETRIES", "").strip()
        return cls(
            ai_provider=(source.get("AI_PROVIDER") or "gemini").strip().lower(),
            gemini_model=(source.get("GEMINI_MODEL") or "gemini-2.5-flash").strip(),
            ai_model=(source.get("AI_MODEL") or "").strip(),
            gemini_api_key=(source.get("GEMINI_API_KEY") or "").strip(),
            timeout_seconds=float(timeout_raw) if timeout_raw else 8.0,
            max_retries=min(1, max(0, int(retries_raw))) if retries_raw else 1,
        )


class BaseAiProvider(Protocol):
    """Minimal structured-generation protocol shared by Gemini and optional local providers."""

    provider_name: str
    model_id: str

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
    """Instantiate the configured AI provider without implicitly downloading models."""
    from .gemini_provider import GeminiAiProvider
    from .local_provider import LocalAiProvider

    provider = config.ai_provider.lower()
    if provider == "gemini":
        return GeminiAiProvider(config)
    if provider in {"local", "ollama"}:
        return LocalAiProvider(config)
    raise ProviderExecutionError(f"Unsupported AI_PROVIDER: {config.ai_provider!r}")
