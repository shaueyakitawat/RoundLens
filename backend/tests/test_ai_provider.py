"""Unit tests for AI provider configuration, Gemini adapter mocking, failure handling, and Ollama availability."""

from __future__ import annotations

import json
import types
from pathlib import Path

import pytest

from app.ai import (
    AiExplanationOutput,
    AiProviderConfig,
    DeliveryLabel,
    ExternalAiPermissionStatus,
    GeminiAiProvider,
    LocalAiProvider,
    MissingCredentialError,
    ProviderExecutionError,
    ProviderUnavailableError,
    build_llm_input_contract,
    create_ai_provider,
    run_with_single_retry,
)
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"


def _load_scenario(scenario_id: str):
    data = json.loads(FIXTURE_PATH.read_text())
    sc = next(item for item in data["scenarios"] if item["scenario_id"] == scenario_id)
    b = sc["bundle"]
    match, _ = VctHackathonNormalizer().normalize(
        match_id=b["match_id"],
        tournaments=b["tournaments"],
        teams=b["teams"],
        players=b["players"],
        mappings=b["mappings"],
        raw_games_by_platform_id=b["games"],
    )
    return sc, match, match.maps[0].rounds[0], analyze_match(match)[0]


def test_provider_config_defaults_and_overrides() -> None:
    cfg = AiProviderConfig.from_env(
        {
            "AI_PROVIDER": "gemini",
            "GEMINI_MODEL": "gemini-2.5-flash",
            "AI_MODEL": "fallback-model",
            "GEMINI_API_KEY": "fake-key-for-unit-test",
            "AI_TIMEOUT_SECONDS": "12",
            "AI_MAX_RETRIES": "3",  # capped at 1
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


def test_gemini_provider_parses_mocked_response_and_captures_metrics() -> None:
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
                ),
            )

    fake_client = types.SimpleNamespace(models=_FakeModels())
    provider = GeminiAiProvider(cfg, client=fake_client)
    resp = provider.generate_structured(
        system_prompt="sys",
        user_prompt="usr",
        response_schema=AiExplanationOutput,
    )
    assert resp.provider_name == "gemini"
    assert resp.model_id == "gemini-2.5-flash"
    assert resp.input_tokens == 321
    assert resp.output_tokens == 45
    assert resp.latency_ms >= 0.0
    assert resp.parsed_json is not None
    assert resp.parsed_json["used_fact_ids"] == ["f1"]


def test_gemini_provider_failure_triggers_single_retry_then_deterministic_fallback() -> None:
    _, _, rnd, res = _load_scenario("SYNTH_ADV_REV")
    contract = build_llm_input_contract(res, canonical_round=rnd, synthetic_label="SYNTHETIC")

    class _FailingProvider:
        provider_name = "gemini"
        model_id = "gemini-2.5-flash"

        def __init__(self) -> None:
            self.calls = 0

        def generate_structured(self, **kwargs):
            self.calls += 1
            raise ProviderExecutionError("Simulated timeout after 8s")

    provider = _FailingProvider()
    outcome = run_with_single_retry(
        contract=contract,
        provider=provider,
        external_ai_processing=ExternalAiPermissionStatus.PERMITTED,
        max_retries=1,
    )
    assert provider.calls == 2
    assert outcome.attempts == 2
    assert outcome.retried is True
    assert outcome.delivery_label == DeliveryLabel.DETERMINISTIC_SUMMARY
    assert outcome.final_text is not None
    assert "Citadel won Round 3" in outcome.final_text


def test_local_provider_handles_missing_ollama_cleanly(monkeypatch) -> None:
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
