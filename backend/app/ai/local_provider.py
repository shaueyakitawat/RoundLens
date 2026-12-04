"""Optional local AI provider adapter (Ollama) enforcing strict loopback-only destinations."""

from __future__ import annotations

import json
import shutil
import time
from typing import Type

import httpx
from pydantic import BaseModel

from .permissions import validate_local_endpoint_url
from .prompts import sanitize_error_text
from .provider import AiProviderConfig, PermissionDeniedError, ProviderExecutionError
from .schemas import ProviderResponse


class ProviderUnavailableError(ProviderExecutionError):
    """Non-retryable error raised when local Ollama runtime is not installed or running."""

    def __init__(self, message: str) -> None:
        super().__init__(message, is_retryable=False)


class LocalAiProvider:
    """Adapter for a genuinely local Ollama runtime (never downloads models or forwards externally)."""

    is_external = False

    def __init__(self, config: AiProviderConfig, base_url: str = "http://localhost:11434") -> None:
        self.config = config
        self.base_url = base_url.rstrip("/")
        self.provider_name = "local_ollama"
        self.model_id = config.effective_model or "unconfigured-local-model"
        ok_local, msg = validate_local_endpoint_url(self.base_url)
        if not ok_local:
            raise PermissionDeniedError(msg)

    def is_available(self) -> tuple[bool, str]:
        """Inspect whether local Ollama is reachable on a verified loopback URL."""
        ok_local, msg = validate_local_endpoint_url(self.base_url)
        if not ok_local:
            return False, msg
        if shutil.which("ollama") is None:
            return False, "NO_OLLAMA: ollama binary is not installed on this machine."
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=1.5)
            if resp.status_code != 200:
                return False, f"Ollama reachable check returned HTTP {resp.status_code}."
            return True, "Verified local loopback Ollama runtime reachable."
        except Exception as exc:  # pragma: no cover - defensive runtime check
            return False, f"Ollama server unavailable at {self.base_url}: {sanitize_error_text(str(exc))}"

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[BaseModel],
    ) -> ProviderResponse:
        """Invoke verified loopback Ollama JSON generation when available; else raise cleanly."""
        ok_local, msg = validate_local_endpoint_url(self.base_url)
        if not ok_local:
            raise PermissionDeniedError(msg)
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
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            retryable = status_code not in {400, 401, 403, 404}
            raise ProviderExecutionError(
                f"Local Ollama execution failed: {sanitize_error_text(str(exc))}",
                is_retryable=retryable,
            ) from exc

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        raw_text = ((data.get("message") or {}).get("content") or "").strip()
        try:
            parsed_json = json.loads(raw_text) if raw_text else None
        except json.JSONDecodeError:
            parsed_json = None

        in_tok = data.get("prompt_eval_count")
        out_tok = data.get("eval_count")
        tot_tok = (in_tok or 0) + (out_tok or 0) if (in_tok is not None or out_tok is not None) else None

        return ProviderResponse(
            raw_text=raw_text,
            parsed_json=parsed_json,
            input_tokens=in_tok,
            output_tokens=out_tok,
            thoughts_tokens=None,
            total_tokens=tot_tok,
            latency_ms=latency_ms,
            model_id=self.model_id,
            provider_name=self.provider_name,
        )
