"""Unit tests for Phase 4A grounding contracts, permission gates, prompts, and normal silence."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.ai import (
    DatasetClassification,
    DeliveryLabel,
    ExternalAiPermissionStatus,
    PermissionDeniedError,
    build_llm_input_contract,
    build_retry_user_prompt,
    build_user_prompt,
    check_external_ai_permission,
    render_basic_recap,
    render_contextual_deterministic_summary,
    run_with_single_retry,
)
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification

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
    rnd = match.maps[0].rounds[0]
    res = analyze_match(match)[0]
    return sc, match, rnd, res


class _ExplodingProvider:
    provider_name = "gemini"
    model_id = "mock-gemini"

    def __init__(self) -> None:
        self.calls = 0

    def generate_structured(self, **kwargs):
        self.calls += 1
        raise AssertionError("Provider must not be called when silent or blocked by permission.")


def test_permission_gate_blocks_restricted_and_pending_external_ai() -> None:
    blocked_restricted = check_external_ai_permission(
        dataset_classification=DatasetClassification.RESTRICTED_LOCAL_ONLY,
        external_ai_processing=ExternalAiPermissionStatus.PERMITTED,
    )
    assert blocked_restricted.allowed is False
    assert "RESTRICTED_LOCAL_ONLY" in blocked_restricted.reason

    blocked_pending = check_external_ai_permission(
        dataset_classification=DatasetClassification.PUBLIC_PERMITTED,
        external_ai_processing=ExternalAiPermissionStatus.PENDING_HUMAN_CONFIRMATION,
    )
    assert blocked_pending.allowed is False
    assert "PENDING_HUMAN_CONFIRMATION" in blocked_pending.reason

    allowed_synth = check_external_ai_permission(
        dataset_classification=DatasetClassification.SYNTHETIC_PERMITTED,
        external_ai_processing=ExternalAiPermissionStatus.PERMITTED,
    )
    assert allowed_synth.allowed is True


def test_runner_blocks_restricted_dataset_before_calling_provider() -> None:
    _, _, rnd, res = _load_scenario("SYNTH_ADV_REV")
    contract = build_llm_input_contract(
        res,
        canonical_round=rnd,
        dataset_classification=DatasetClassification.RESTRICTED_LOCAL_ONLY,
    )
    provider = _ExplodingProvider()
    with pytest.raises(PermissionDeniedError):
        run_with_single_retry(
            contract=contract,
            provider=provider,
            external_ai_processing=ExternalAiPermissionStatus.PENDING_HUMAN_CONFIRMATION,
        )
    assert provider.calls == 0


def test_normal_round_remains_silent_without_calling_provider() -> None:
    _, _, rnd, res = _load_scenario("SYNTH_NC_NORMAL")
    assert res.round_classification == RoundClassification.NORMAL
    assert res.eligible_for_ai_explanation is False
    contract = build_llm_input_contract(res, canonical_round=rnd, synthetic_label="SYNTHETIC")
    provider = _ExplodingProvider()
    outcome = run_with_single_retry(
        contract=contract,
        provider=provider,
        external_ai_processing=ExternalAiPermissionStatus.PERMITTED,
    )
    assert provider.calls == 0
    assert outcome.delivery_label == DeliveryLabel.SILENT_NORMAL_ROUND
    assert outcome.final_text is None
    assert outcome.attempts == 0


def test_compact_llm_contract_excludes_raw_events_and_future_rounds() -> None:
    _, _, rnd, res = _load_scenario("SYNTH_ECO_UPSET")
    assert res.insight_quality == InsightQuality.MEANINGFUL_INSIGHT
    contract = build_llm_input_contract(
        res,
        canonical_round=rnd,
        synthetic_label="SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH",
    )
    dumped = contract.model_dump(mode="json")
    assert dumped["future_round_excluded"] is True
    assert "events" not in dumped
    assert "start_loadouts" not in dumped
    assert len(contract.facts) <= 6
    assert contract.winning_team_name == "Citadel"
    assert contract.losing_team_name == "Vanguard"

    prompt = build_user_prompt(contract)
    assert "SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH" in prompt
    assert "EQUIPMENT_DISPARITY" in prompt
    retry_prompt = build_retry_user_prompt(contract, ["Explanation exceeds 40-word budget."])
    assert "Explanation exceeds 40-word budget." in retry_prompt

    recap_a = render_basic_recap(contract, canonical_round=rnd)
    det_b = render_contextual_deterministic_summary(contract)
    assert "Round 5: Citadel won" in recap_a
    assert "loadout disparity" in det_b
    assert "3,200" in det_b
