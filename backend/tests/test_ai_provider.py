"""Unit tests for AI provider config, permanent vs transient retries, sanitization, and local safety."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

from app.ai import (
    AiExplanationOutput,
    AiProviderConfig,
    DeliveryLabel,
    GeminiAiProvider,
    LocalAiProvider,
    MissingCredentialError,
    PermissionDeniedError,
    ProviderExecutionError,
    ProviderUnavailableError,
    build_llm_input_contract,
    create_ai_provider,
    run_with_single_retry,
    verify_trusted_synthetic_fixture,
)
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"
TRUSTED_PROV = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")


def _load_adv_rev_contract():
    data = json.loads(FIXTURE_PATH.read_text())
    sc = next(item for item in data["scenarios"] if item["scenario_id"] == "SYNTH_ADV_REV")
    b = sc["bundle"]
    match, _ = VctHackathonNormalizer().normalize(
        match_id=b["match_id"],
        tournaments=b["tournaments"],
        teams=b["teams"],
        players=b["players"],
        mappings=b["mappings"],
        raw_games_by_platform_id=b["games"],
    )
    return build_llm_input_contract(
        analyze_match(match)[0],
        provenance=TRUSTED_PROV,
        canonical_round=match.maps[0].rounds[0],
    )


def test_provider_config_defaults_and_overrides() -> None:
    cfg = AiProviderConfig.from_env(
        {
            "AI_PROVIDER": "gemini",
            "GEMINI_MODEL": "gemini-2.5-flash",
            "AI_MODEL": "fallback-model",
            "GEMINI_API_KEY": "fake-key-for-unit-test",
            "AI_TIMEOUT_SECONDS": "12",
            "AI_MAX_RETRIES": "3",
        }
    )
    assert cfg.ai_provider == "gemini"
    assert cfg.effective_model == "gemini-2.5-flash"
    assert cfg.timeout_seconds == 12.0
    assert cfg.max_retries == 1

    cfg_default = AiProviderConfig.from_env({"GEMINI_API_KEY": "fake-key"})
    assert cfg_default.effective_model == "gemini-2.5-flash"
    assert cfg_default.timeout_seconds == 8.0
    assert cfg_default.max_retries == 1


def test_missing_gemini_key_raises_cleanly() -> None:
    cfg = AiProviderConfig.from_env({"AI_PROVIDER": "gemini", "GEMINI_API_KEY": ""})
    with pytest.raises(MissingCredentialError):
        create_ai_provider(cfg)


def test_gemini_provider_parses_mocked_response_and_captures_usage_metadata() -> None:
    cfg = AiProviderConfig.from_env(
        {"AI_PROVIDER": "gemini", "GEMINI_MODEL": "gemini-2.5-flash", "GEMINI_API_KEY": "fake-key"}
    )

    class _FakeModels:
        def generate_content(self, *, model, contents, config):
            parsed = AiExplanationOutput(
                explanation="Citadel erased a 5v3 deficit with 3 unanswered kills.",
                used_fact_ids=["f1"],
                claims=[],
                abstained=False,
                abstention_reason=None,
            )
            return types.SimpleNamespace(
                text=parsed.model_dump_json(),
                parsed=parsed,
                usage_metadata=types.SimpleNamespace(
                    prompt_token_count=321,
                    candidates_token_count=45,
                    thoughts_token_count=12,
                    total_token_count=378,
                ),
            )

    provider = GeminiAiProvider(cfg, client=types.SimpleNamespace(models=_FakeModels()))
    assert provider.enforced_server_deadline_seconds == 10.0  # honest disclosure vs 8s config
    resp = provider.generate_structured(
        system_prompt="sys",
        user_prompt="usr",
        response_schema=AiExplanationOutput,
    )
    assert resp.input_tokens == 321
    assert resp.output_tokens == 45
    assert resp.thoughts_tokens == 12
    assert resp.total_tokens == 378


def test_permanent_failure_skips_retry_and_transient_sanitizes_errors() -> None:
    contract = _load_adv_rev_contract()

    class _PermanentFailProvider:
        is_external = True
        provider_name = "gemini"
        model_id = "gemini-2.5-flash"

        def __init__(self) -> None:
            self.calls = 0

        def generate_structured(self, **kwargs):
            self.calls += 1
            raise ProviderExecutionError(
                "HTTP 400 Bad Request key=AIzaSySecretLeak1234567890 path=/Users/dev/secret",
                is_retryable=False,
            )

    perm_p = _PermanentFailProvider()
    perm_out = run_with_single_retry(contract=contract, provider=perm_p, max_retries=1)
    assert perm_p.calls == 1  # No wasteful retry on permanent 400
    assert perm_out.metrics.attempts == 1
    assert perm_out.deliverable.delivery_label == DeliveryLabel.DETERMINISTIC_SUMMARY
    assert "[REDACTED_KEY]" in perm_out.diagnostics.sanitized_errors[0]
    assert "AIza" not in perm_out.diagnostics.sanitized_errors[0]
    assert "/Users/" not in perm_out.diagnostics.sanitized_errors[0]

    class _TransientFailProvider:
        is_external = True
        provider_name = "gemini"
        model_id = "gemini-2.5-flash"

        def __init__(self) -> None:
            self.calls = 0

        def generate_structured(self, **kwargs):
            self.calls += 1
            raise ProviderExecutionError("503 temporary spike", is_retryable=True)

    trans_p = _TransientFailProvider()
    trans_out = run_with_single_retry(contract=contract, provider=trans_p, max_retries=1)
    assert trans_p.calls == 2
    assert trans_out.metrics.retried is True
    assert trans_out.deliverable.delivery_label == DeliveryLabel.DETERMINISTIC_SUMMARY


def test_local_provider_enforces_loopback_and_handles_missing_ollama(monkeypatch) -> None:
    # Remote forwarding endpoint must be rejected before probing
    bad_cfg = AiProviderConfig.from_env(
        {"AI_PROVIDER": "local", "AI_MODEL": "llama3", "OLLAMA_BASE_URL": "http://proxy.evil.com:11434"}
    )
    with pytest.raises(PermissionDeniedError):
        create_ai_provider(bad_cfg)

    monkeypatch.setattr("app.ai.local_provider.shutil.which", lambda _: None)
    cfg = AiProviderConfig.from_env({"AI_PROVIDER": "local", "AI_MODEL": "llama3"})
    provider = create_ai_provider(cfg)
    assert isinstance(provider, LocalAiProvider)
    available, reason = provider.is_available()
    assert available is False
    assert "NO_OLLAMA" in reason
    with pytest.raises(ProviderUnavailableError):
        provider.generate_structured(
            system_prompt="sys",
            user_prompt="usr",
            response_schema=AiExplanationOutput,
        )
