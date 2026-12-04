"""Optional local AI provider adapter (Ollama); never pulls or installs models."""

from __future__ import annotations

import json
import shutil
import time
from typing import Type

import httpx
from pydantic import BaseModel

from .provider import AiProviderConfig, ProviderExecutionError
from .schemas import ProviderResponse


class ProviderUnavailableError(ProviderExecutionError):
    """Raised when local runtime (e.g. Ollama) is not installed or running."""


class LocalAiProvider:
    """Adapter for an already-running local Ollama instance."""

    def __init__(self, config: AiProviderConfig, base_url: str = "http://localhost:11434") -> None:
        self.config = config
        self.base_url = base_url.rstrip("/")
        self.provider_name = "local_ollama"
        self.model_id = config.effective_model or "unconfigured-local-model"

    def is_available(self) -> tuple[bool, str]:
        """Inspect whether Ollama CLI or local server is reachable without altering system state."""
        if shutil.which("ollama") is None:
            return False, "NO_OLLAMA: ollama binary is not installed on this machine."
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=1.5)
            if resp.status_code != 200:
                return False, f"Ollama reachable check returned HTTP {resp.status_code}."
            return True, "Ollama local runtime reachable."
        except Exception as exc:  # pragma: no cover - defensive runtime check
            return False, f"Ollama server unavailable at {self.base_url}: {exc}"

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[BaseModel],
    ) -> ProviderResponse:
        """Invoke local Ollama JSON generation when available; otherwise raise clearly."""
        available, reason = self.is_available()
        if not available:
            raise ProviderUnavailableError(reason)
        if not self.config.effective_model:
            raise ProviderUnavailableError("Local AI model is not configured in AI_MODEL.")

        started = time.perf_counter()
        try:
            payload = {
                "model": self.model_id,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "format": response_schema.model_json_schema(),
            }
            response = httpx.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.config.timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            raise ProviderExecutionError(f"Local Ollama execution failed: {exc}") from exc

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        raw_text = ((data.get("message") or {}).get("content") or "").strip()
        try:
            parsed_json = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed_json = None

        return ProviderResponse(
            raw_text=raw_text,
            parsed_json=parsed_json,
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
            latency_ms=latency_ms,
            model_id=self.model_id,
            provider_name=self.provider_name,
        )
