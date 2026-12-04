"""Unit tests for centralized AI permissions, provenance verification, abstention, and baselines."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.ai import (
    DeliveryLabel,
    GovernanceAction,
    PermissionDeniedError,
    SourceProvenanceClass,
    VerifiedDatasetProvenance,
    build_llm_input_contract,
    build_restricted_local_provenance,
    evaluate_permission_policy,
    render_basic_recap,
    render_contextual_deterministic_summary,
    run_narrative_plan,
    run_with_single_retry,
    verify_trusted_synthetic_fixture,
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
    return sc, match, match.maps[0].rounds[0], analyze_match(match)[0]


class _ExplodingProvider:
    is_external = True
    provider_name = "gemini"
    model_id = "mock-gemini"

    def __init__(self) -> None:
        self.calls = 0

    def generate_structured(self, **kwargs):
        self.calls += 1
        raise AssertionError("Provider must never be invoked when denied or pre-abstained.")


def test_centralized_permission_policy_all_actions_and_fail_closed(tmp_path: Path) -> None:
    # 1. Unknown provenance fails closed everywhere
    for action in GovernanceAction:
        dec = evaluate_permission_policy(None, action=action, local_endpoint_url="http://localhost:11434")
        assert dec.allowed is False
        assert dec.provenance_class == SourceProvenanceClass.UNKNOWN

    # 2. Unregistered/spoofed synthetic fixture path fails closed
    fake_file = tmp_path / "spoofed.json"
    fake_file.write_text('{"fixture_label": "SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH", "match_id": "M1"}')
    spoof_prov = verify_trusted_synthetic_fixture("unregistered_key", path=fake_file)
    assert spoof_prov.provenance_class == SourceProvenanceClass.UNKNOWN
    assert evaluate_permission_policy(spoof_prov, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE).allowed is False

    # Caller trying to forge TRUSTED_SYNTHETIC_FIXTURE without valid digest/registry fails
    forged = VerifiedDatasetProvenance(
        provenance_class=SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE,
        source_id="forged",
        fixture_key="phase4a_synthetic_scenarios",
        fixture_sha256="deadbeef",
        verification_note="caller forge",
    )
    assert evaluate_permission_policy(forged, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE).allowed is False

    # 3. Restricted VCT data: permitted locally (incl loopback local inference), blocked externally & publicly
    vct_prov = build_restricted_local_provenance(source_provider="vcthackathon", match_id="112138727088677911")
    assert evaluate_permission_policy(vct_prov, action=GovernanceAction.LOCAL_PROCESSING).allowed is True
    assert evaluate_permission_policy(vct_prov, action=GovernanceAction.CACHE_PERSISTENCE).allowed is True
    assert evaluate_permission_policy(vct_prov, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE).allowed is False
    assert evaluate_permission_policy(vct_prov, action=GovernanceAction.PUBLIC_DISPLAY).allowed is False
    assert evaluate_permission_policy(vct_prov, action=GovernanceAction.DERIVED_DATA_PUBLICATION).allowed is False
    # Loopback hostname alone fails closed for restricted data unless runtime no-egress check is verified
    assert evaluate_permission_policy(
        vct_prov, action=GovernanceAction.LOCAL_MODEL_INFERENCE, local_endpoint_url="http://127.0.0.1:11434"
    ).allowed is False
    assert evaluate_permission_policy(
        vct_prov,
        action=GovernanceAction.LOCAL_MODEL_INFERENCE,
        local_endpoint_url="http://127.0.0.1:11434",
        local_runtime_verified_no_egress=True,
    ).allowed is True
    assert evaluate_permission_policy(
        vct_prov,
        action=GovernanceAction.LOCAL_MODEL_INFERENCE,
        local_endpoint_url="http://remote-proxy.example.com:11434",
        local_runtime_verified_no_egress=True,
    ).allowed is False

    # 4. Trusted synthetic registry passes external inference cleanly
    trusted = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")
    assert trusted.provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE
    assert evaluate_permission_policy(trusted, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE).allowed is True


def test_all_ai_paths_block_restricted_and_unverified_provenance_before_call() -> None:
    _, _, rnd, res = _load_scenario("SYNTH_ADV_REV")
    vct_prov = build_restricted_local_provenance(source_provider="vcthackathon", match_id="112138727088677911")
    restricted_contract = build_llm_input_contract(res, provenance=vct_prov, canonical_round=rnd)

    provider = _ExplodingProvider()
    with pytest.raises(PermissionDeniedError):
        run_with_single_retry(contract=restricted_contract, provider=provider)
    with pytest.raises(PermissionDeniedError):
        run_narrative_plan(contract=restricted_contract, provider=provider)
    assert provider.calls == 0

    # Local provider pointed at non-loopback proxy also denied by policy
    class _RemoteOllamaMock:
        is_external = False
        provider_name = "local_ollama"
        model_id = "llama3"
        base_url = "https://external-relay.example.org"

        def generate_structured(self, **kwargs):
            raise AssertionError("Must block non-loopback endpoint")

    with pytest.raises(PermissionDeniedError):
        run_narrative_plan(contract=restricted_contract, provider=_RemoteOllamaMock())


def test_ordinary_execution_zero_calls_for_normal_and_outcome_only_and_credible_recap() -> None:
    trusted = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")
    provider = _ExplodingProvider()

    _, _, rnd_norm, res_norm = _load_scenario("SYNTH_NC_NORMAL")
    assert res_norm.round_classification == RoundClassification.NORMAL
    c_norm = build_llm_input_contract(
        res_norm,
        provenance=trusted,
        canonical_round=rnd_norm,
        team_labels={"TEAM_VGD": "Vanguard", "TEAM_CTD": "Citadel"},
        player_labels={"P_V1": "Vex", "P_C1": "Riven"},
    )
    out_norm = run_with_single_retry(contract=c_norm, provider=provider)
    assert out_norm.deliverable.delivery_label == DeliveryLabel.SILENT_NORMAL_ROUND
    assert out_norm.metrics.provider_request_count == 0

    _, _, rnd_oo, res_oo = _load_scenario("SYNTH_NC_OUTCOME_ONLY")
    assert res_oo.insight_quality == InsightQuality.OUTCOME_ONLY
    c_oo = build_llm_input_contract(res_oo, provenance=trusted, canonical_round=rnd_oo)
    out_oo = run_narrative_plan(contract=c_oo, provider=provider)
    assert out_oo.deliverable.delivery_label == DeliveryLabel.ABSTAINED
    assert out_oo.deliverable.abstained is True
    assert out_oo.metrics.provider_request_count == 0
    assert provider.calls == 0

    # Output A basic recap must extract CanonicalEventType.KILL (not dead PLAYER_DIED!)
    _, _, rnd_eco, res_eco = _load_scenario("SYNTH_ECO_UPSET")
    c_eco = build_llm_input_contract(res_eco, provenance=trusted, canonical_round=rnd_eco)
    recap_a = render_basic_recap(c_eco, canonical_round=rnd_eco)
    assert "Citadel def. Vanguard via DETONATION" in recap_a
    assert "Mako (Sheriff) -> Vex" in recap_a
    assert "0 eliminations" not in recap_a

    # Deterministic fallback preserves limits and uncertainty
    det_b = render_contextual_deterministic_summary(c_eco)
    assert det_b is not None
    assert "3,200-vs-19,500" in det_b
