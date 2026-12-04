"""Tests for Phase 4B production ExplanationService, bounded execution, cache, and isolation."""

from __future__ import annotations

import json
import time
from pathlib import Path

from google.genai import types

from app.ai.cache import FileExplanationCache
from app.ai.explanation_service import ExplanationService, ExplanationServiceConfig
from app.ai.gemini_provider import GeminiAiProvider
from app.ai.permissions import (
    build_restricted_local_provenance,
    verify_trusted_synthetic_fixture,
)
from app.ai.provider import AiProviderConfig, MissingCredentialError, ProviderExecutionError
from app.ai.schemas import (
    GenerationSource,
    NarrativePlan,
    NarrativeRelationshipType,
    NarrativeTemplateId,
    ProductionDeliveryStatus,
    ProductionExplanationResponse,
    ProviderResponse,
)
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.facts import FactType

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"
TRUSTED_PROV = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")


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
    rnd = match.maps[0].rounds[0]
    res = analyze_match(match)[0]
    return rnd, res


class _ExplodingProvider:
    is_external = True
    provider_name = "gemini"
    model_id = "mock-gemini"

    def __init__(self) -> None:
        self.calls = 0

    def generate_structured(self, **kwargs):
        self.calls += 1
        raise AssertionError("Provider must NOT be called in this path.")


class _ScriptedProvider:
    is_external = True
    provider_name = "gemini"
    model_id = "mock-gemini"

    def __init__(self, outcomes: list[ProviderResponse | Exception], delay_seconds: float = 0.0) -> None:
        self._outcomes = list(outcomes)
        self.delay_seconds = delay_seconds
        self.calls = 0

    def generate_structured(self, **kwargs):
        self.calls += 1
        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)
        item = self._outcomes.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _adv_valid_plan(analysis) -> NarrativePlan:
    facts = analysis.selected_evidence.selected_facts
    peak = next(f.fact_id for f in facts if f.fact_type == FactType.ADVANTAGE_PEAK)
    run = next(f.fact_id for f in facts if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE)
    return NarrativePlan(
        selected_fact_ids=[peak, run],
        relationship_type=NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE,
        narrative_order=[peak, run],
        template_id=NarrativeTemplateId.STANDARD_REVERSAL,
        abstained=False,
    )


def test_short_circuits_and_completeness_checks_make_zero_provider_calls(tmp_path: Path) -> None:
    provider = _ExplodingProvider()
    cache = FileExplanationCache(synthetic_dir=tmp_path / "syn", restricted_dir=tmp_path / "res")
    svc = ExplanationService(provider=provider, cache=cache)

    # Normal round -> SILENT_NORMAL_ROUND
    rnd_n, res_n = _load_scenario("SYNTH_NC_NORMAL")
    out_n = svc.generate_round_explanation(analysis_result=res_n, canonical_round=rnd_n, provenance=TRUSTED_PROV)
    assert out_n.response.delivery_status == ProductionDeliveryStatus.SILENT_NORMAL_ROUND
    assert out_n.response.generation_source == GenerationSource.NONE
    assert provider.calls == 0

    # OUTCOME_ONLY -> ABSTAINED
    rnd_o, res_o = _load_scenario("SYNTH_NC_OUTCOME_ONLY")
    out_o = svc.generate_round_explanation(analysis_result=res_o, canonical_round=rnd_o, provenance=TRUSTED_PROV)
    assert out_o.response.delivery_status == ProductionDeliveryStatus.ABSTAINED
    assert out_o.response.generation_source == GenerationSource.NONE
    assert provider.calls == 0

    # Incomplete round (missing ending_reason) -> UNAVAILABLE
    rnd_adv, res_adv = _load_scenario("SYNTH_ADV_REV")
    incomplete_rnd = rnd_adv.model_copy(update={"ending_reason": None})
    out_inc = svc.generate_round_explanation(
        analysis_result=res_adv, canonical_round=incomplete_rnd, provenance=TRUSTED_PROV
    )
    assert out_inc.response.delivery_status == ProductionDeliveryStatus.UNAVAILABLE
    assert provider.calls == 0


def test_permissions_block_restricted_external_and_unverified_local_with_zero_leaks(tmp_path: Path) -> None:
    rnd_adv, res_adv = _load_scenario("SYNTH_ADV_REV")
    provider = _ExplodingProvider()
    cache = FileExplanationCache(synthetic_dir=tmp_path / "syn", restricted_dir=tmp_path / "res")
    svc = ExplanationService(provider=provider, cache=cache)

    vct_prov = build_restricted_local_provenance(source_provider="vcthackathon", match_id=res_adv.match_id)
    out_vct = svc.generate_round_explanation(analysis_result=res_adv, canonical_round=rnd_adv, provenance=vct_prov)
    assert out_vct.response.delivery_status == ProductionDeliveryStatus.BLOCKED_BY_PERMISSION
    assert out_vct.response.generation_source == GenerationSource.NONE
    assert out_vct.response.supporting_fact_ids == []
    assert out_vct.response.supporting_event_ids == []
    assert provider.calls == 0

    # Local loopback provider WITHOUT verified no-egress check fails closed on VCT
    class _LocalMock:
        is_external = False
        provider_name = "local_ollama"
        model_id = "llama3"
        base_url = "http://127.0.0.1:11434"

        def generate_structured(self, **kwargs):
            raise AssertionError("Must block unverified local runtime")

    local_svc = ExplanationService(
        provider=_LocalMock(),
        cache=cache,
        config=ExplanationServiceConfig(local_runtime_verified_no_egress=False),
    )
    out_loc = local_svc.generate_round_explanation(
        analysis_result=res_adv, canonical_round=rnd_adv, provenance=vct_prov
    )
    assert out_loc.response.delivery_status == ProductionDeliveryStatus.BLOCKED_BY_PERMISSION

    # Tampered synthetic checksum also blocked with zero provider calls
    tampered_prov = TRUSTED_PROV.model_copy(update={"fixture_sha256": "deadbeef" * 8})
    out_tamp = svc.generate_round_explanation(
        analysis_result=res_adv, canonical_round=rnd_adv, provenance=tampered_prov
    )
    assert out_tamp.response.delivery_status == ProductionDeliveryStatus.BLOCKED_BY_PERMISSION
    assert set(out_tamp.response.model_dump().keys()) == set(ProductionExplanationResponse.model_fields.keys())


def test_cold_ai_then_warm_cache_hit_and_retry_fallback_semantics(tmp_path: Path) -> None:
    rnd_adv, res_adv = _load_scenario("SYNTH_ADV_REV")
    plan = _adv_valid_plan(res_adv)
    good_resp = ProviderResponse(
        raw_text=plan.model_dump_json(),
        parsed_json=plan.model_dump(mode="json"),
        input_tokens=150,
        output_tokens=30,
        total_tokens=180,
        latency_ms=42.0,
        model_id="mock-gemini",
        provider_name="gemini",
    )

    cache = FileExplanationCache(synthetic_dir=tmp_path / "syn", restricted_dir=tmp_path / "res")

    # Transient failure -> single bounded retry -> succeeds -> writes cache -> 2nd call is cache hit (0 AI calls)
    provider = _ScriptedProvider([ProviderExecutionError("503 transient", is_retryable=True), good_resp])
    svc = ExplanationService(provider=provider, cache=cache)

    r1 = svc.generate_round_explanation(analysis_result=res_adv, canonical_round=rnd_adv, provenance=TRUSTED_PROV)
    assert r1.response.delivery_status == ProductionDeliveryStatus.READY
    assert r1.response.generation_source == GenerationSource.AI_NARRATIVE_PLAN
    assert r1.response.cache_hit is False
    assert r1.metrics.attempts == 2
    assert r1.metrics.retried is True
    assert r1.metrics.cache_written is True
    assert provider.calls == 2

    r2 = svc.generate_round_explanation(analysis_result=res_adv, canonical_round=rnd_adv, provenance=TRUSTED_PROV)
    assert r2.response.delivery_status == ProductionDeliveryStatus.READY
    assert r2.response.generation_source == GenerationSource.AI_NARRATIVE_PLAN
    assert r2.response.cache_hit is True
    assert r2.metrics.cache_hit is True
    assert provider.calls == 2  # Zero extra provider calls!

    # Permanent failure (zero retries) -> truthful deterministic fallback (never AI_NARRATIVE_PLAN)
    cache2 = FileExplanationCache(synthetic_dir=tmp_path / "syn2", restricted_dir=tmp_path / "res2")
    perm_provider = _ScriptedProvider([
        ProviderExecutionError("400 Bad Request key=AIzaSySecretKey1234567890", is_retryable=False),
        good_resp,
    ])
    svc_perm = ExplanationService(provider=perm_provider, cache=cache2)
    r_perm = svc_perm.generate_round_explanation(
        analysis_result=res_adv, canonical_round=rnd_adv, provenance=TRUSTED_PROV
    )
    assert perm_provider.calls == 1  # No retry on permanent error!
    assert r_perm.response.delivery_status == ProductionDeliveryStatus.READY
    assert r_perm.response.generation_source == GenerationSource.DETERMINISTIC_SUMMARY
    assert r_perm.response.model_identifier is None
    assert r_perm.metrics.fallback_used is True
    assert "AIzaSySecretKey" not in json.dumps(r_perm.response.model_dump(mode="json"))
    assert "AIzaSySecretKey" not in json.dumps(r_perm.diagnostics.model_dump(mode="json"))

    # Tight budget exhaustion suppresses second attempt cleanly
    slow_provider = _ScriptedProvider(
        [ProviderExecutionError("503 slow", is_retryable=True), good_resp],
        delay_seconds=0.25,
    )
    svc_tight = ExplanationService(
        provider=slow_provider,
        cache=cache2,
        config=ExplanationServiceConfig(total_budget_seconds=0.20, max_retries=1),
    )
    r_tight = svc_tight.generate_round_explanation(
        analysis_result=res_adv, canonical_round=rnd_adv, provenance=TRUSTED_PROV
    )
    assert slow_provider.calls == 1
    assert r_tight.response.generation_source == GenerationSource.DETERMINISTIC_SUMMARY


def test_gemini_provider_disables_hidden_sdk_five_x_retries() -> None:
    captured: dict = {}

    class _MockModels:
        def generate_content(self, *, model, contents, config):
            captured["config"] = config
            raise ProviderExecutionError("stop cleanly", is_retryable=False)

    class _MockClient:
        models = _MockModels()

    cfg = AiProviderConfig(ai_provider="gemini", gemini_api_key="test-key", timeout_seconds=4.0)
    gp = GeminiAiProvider(cfg, client=_MockClient())
    try:
        gp.generate_structured(
            system_prompt="s",
            user_prompt="u",
            response_schema=NarrativePlan,
        )
    except ProviderExecutionError:
        pass

    http_opts = captured["config"].http_options
    assert isinstance(http_opts, types.HttpOptions)
    assert http_opts.timeout == 10000
    assert http_opts.retry_options is not None
    assert http_opts.retry_options.attempts == 1
