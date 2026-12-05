"""Google Gemini structured AI provider built on google-genai."""

from __future__ import annotations

import json
import time
from typing import Any, Type

from google import genai
from google.genai import types
from pydantic import BaseModel

from .prompts import sanitize_error_text
from .provider import AiProviderConfig, MissingCredentialError, ProviderExecutionError
from .schemas import ProviderResponse

PERMANENT_STATUS_CODES = {400, 401, 403, 404}


def _gemini_compatible_schema(response_schema: Type[BaseModel]) -> dict[str, Any]:
    """Return JSON schema without ``additionalProperties`` (unsupported by Gemini Schema API)."""

    def _strip(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {k: _strip(v) for k, v in obj.items() if k != "additionalProperties"}
        if isinstance(obj, list):
            return [_strip(item) for item in obj]
        return obj

    return _strip(response_schema.model_json_schema())


class GeminiAiProvider:
    """Google Gemini adapter using official ``google-genai`` structured output."""

    is_external = True

    def __init__(self, config: AiProviderConfig, client: Any | None = None) -> None:
        self.config = config
        self.provider_name = "gemini"
        self.model_id = config.effective_model or "gemini-2.5-flash"
        self.enforced_server_deadline_seconds = max(10.0, config.timeout_seconds)
        if client is None and not config.gemini_api_key:
            raise MissingCredentialError(
                "GEMINI_API_KEY is missing. Set GEMINI_API_KEY in .env to run Gemini inference."
            )
        self._client = client if client is not None else genai.Client(api_key=config.gemini_api_key)

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: Type[BaseModel],
    ) -> ProviderResponse:
        """Invoke Gemini structured JSON generation and capture full telemetry cleanly."""
        # Gemini API enforces a 10s minimum server deadline when HttpOptions.timeout is set,
        # and google-genai HttpRetryOptions defaults to 5 attempts unless clamped to 1.
        if len(user_prompt) > self.config.max_input_chars:
            raise ProviderExecutionError(
                "Input prompt exceeds configured maximum character budget.",
                is_retryable=False,
                error_category="prompt_too_large",
            )
        timeout_ms = max(10000, int(self.config.timeout_seconds * 1000))
        gen_config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0.0,
            max_output_tokens=self.config.max_output_tokens,
            response_mime_type="application/json",
            response_schema=_gemini_compatible_schema(response_schema),
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

        started = time.perf_counter()
        try:
            response = self._client.models.generate_content(
                model=self.model_id,
                contents=user_prompt,
                config=gen_config,
            )
        except Exception as exc:
            status_code = getattr(exc, "code", None)
            err_lower = str(exc).lower()
            retryable = status_code not in PERMANENT_STATUS_CODES
            if status_code == 429 or "resource_exhausted" in err_lower or "quota" in err_lower:
                category = "quota_limited"
            elif status_code in {401, 403} or "api key" in err_lower or "permission" in err_lower:
                category = "auth_error"
                retryable = False
            elif "timeout" in err_lower or "deadline" in err_lower:
                category = "timeout"
            else:
                category = "unavailable"
            raise ProviderExecutionError(
                f"Gemini API call failed: {sanitize_error_text(str(exc))}",
                is_retryable=retryable,
                error_category=category,
            ) from exc

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        raw_text = (getattr(response, "text", None) or "").strip()

        parsed_obj = getattr(response, "parsed", None)
        parsed_json: dict[str, Any] | None = None
        if isinstance(parsed_obj, BaseModel):
            parsed_json = parsed_obj.model_dump(mode="json")
        elif isinstance(parsed_obj, dict):
            parsed_json = parsed_obj
        elif raw_text:
            try:
                loaded = json.loads(raw_text)
                if isinstance(loaded, dict):
                    parsed_json = loaded
            except json.JSONDecodeError:
                parsed_json = None

        usage = getattr(response, "usage_metadata", None)
        input_tokens = getattr(usage, "prompt_token_count", None) if usage is not None else None
        output_tokens = (
            getattr(usage, "candidates_token_count", None) if usage is not None else None
        )
        thoughts_tokens = (
            getattr(usage, "thoughts_token_count", None) if usage is not None else None
        )
        total_tokens = getattr(usage, "total_token_count", None) if usage is not None else None

        return ProviderResponse(
            raw_text=raw_text or (json.dumps(parsed_json) if parsed_json is not None else ""),
            parsed_json=parsed_json,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            thoughts_tokens=thoughts_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            model_id=self.model_id,
            provider_name=self.provider_name,
        )
