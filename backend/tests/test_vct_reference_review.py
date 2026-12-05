"""Tests for VCT Reference normalization, capability gating, permissions, and completed-round review API."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.explanation_service import ExplanationService, ExplanationServiceConfig
from app.ai.permissions import (
    REPO_ROOT,
    GovernanceAction,
    SourceProvenanceClass,
    evaluate_permission_policy,
    verify_vct_reference_snapshot,
)
from app.ai.provider import BaseAiProvider
from app.ai.schemas import GenerationSource, ProductionDeliveryStatus, ProviderResponse
from app.core.config import AppSettings
from app.engine.round_analysis import analyze_match, analyze_round
from app.engine.round_state import reconstruct_round_state
from app.main import create_app
from app.normalization.vct_reference import (
    VctReferenceNormalizer,
    extract_vct_reference_map_payload,
)
from app.schemas.capabilities import CapabilityStatus
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus, TriggerType

SNAPSHOT_PATH = REPO_ROOT / "data" / "real_review" / "vct_reference_754730_283266.json"
DUCKDB_PATH = REPO_ROOT / "data" / "raw" / "vct.duckdb"


class _ForbidProvider(BaseAiProvider):
    provider_name = "mock-forbidden"
    model_id = "gemini-2.5-flash"

    def generate_structured(self, *, system_prompt: str, user_prompt: str, response_schema):
        raise AssertionError("External AI provider must NEVER be invoked on VCT_REFERENCE_ROUND_LEVEL")


def test_vct_reference_normalization_and_duckdb_parity() -> None:
    payload = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    if DUCKDB_PATH.exists():
        extracted = extract_vct_reference_map_payload(
            DUCKDB_PATH, match_id="754730", game_id="283266"
        )
        assert extracted == payload

    match = VctReferenceNormalizer().normalize(payload)
    assert match.match_id == "match:vctref:754730"
    assert [t.name for t in match.teams] == ["100 Thieves", "G2 Esports"]
    cmap = match.maps[0]
    assert cmap.map_name == "Ascent"
    assert cmap.final_score == {"team:vctref:120": 11, "team:vctref:11058": 13}
    assert len(cmap.rounds) == 24
    assert all(r.round_review_only is True and r.events == [] for r in cmap.rounds)
    assert all(r.capabilities.ordered_kills == CapabilityStatus.MISSING for r in cmap.rounds)
    assert all(r.capabilities.explicit_clutch_events == CapabilityStatus.VERIFIED for r in cmap.rounds)

    pt = {p.player_id: p.team_id for p in cmap.players}
    t0, t1 = match.teams[0].team_id, match.teams[1].team_id
    states = {
        r.round_id: reconstruct_round_state(r, player_teams=pt, team_a_id=t0, team_b_id=t1)
        for r in cmap.rounds
    }
    analyses = {
        a.round_number: a for a in analyze_match(match, round_states_by_round_id=states)
    }

    upsets = {rn: a for rn, a in analyses.items() if a.round_classification == RoundClassification.UPSET}
    assert sorted(upsets) == [6, 12, 14, 15]
    # All 24 rounds keep ADVANTAGE_REVERSAL strictly UNEVALUABLE
    for a in analyses.values():
        tr_by_type = {t.trigger_type: t for t in a.individual_trigger_results}
        assert tr_by_type[TriggerType.ADVANTAGE_REVERSAL].evaluation_status == TriggerEvaluationStatus.UNEVALUABLE
    # R06 & R15 have 1v1 clutches in notables, which stay NOT_TRIGGERED (< 1v2 threshold)
    assert analyses[6].primary_trigger == TriggerType.ECONOMY_UPSET
    assert analyses[12].primary_trigger == TriggerType.CLUTCH
    assert analyses[14].primary_trigger == TriggerType.CLUTCH
    assert any(
        t.trigger_type == TriggerType.ECONOMY_UPSET and t.evaluation_status == TriggerEvaluationStatus.TRIGGERED
        for t in analyses[14].individual_trigger_results
    )
    assert analyses[15].primary_trigger == TriggerType.ECONOMY_UPSET
    # Remaining 20 rounds remain honestly INDETERMINATE due to unevaluable ADVANTAGE_REVERSAL
    assert sum(1 for a in analyses.values() if a.round_classification == RoundClassification.INDETERMINATE) == 20


def test_vct_reference_missing_null_vs_zero_and_coverage_gating() -> None:
    payload = copy.deepcopy(json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8")))
    # Round 1: NULL loadout -> MISSING capability (comparison_eligible=False)
    payload["rounds"][0]["loadout_t0"] = None
    # Round 2: 0 loadout with economy_available=True -> VERIFIED zero value (not coerced to NULL)
    payload["rounds"][1]["loadout_t0"] = 0
    payload["map"]["performance_available"] = False

    match = VctReferenceNormalizer().normalize(payload)
    r1, r2 = match.maps[0].rounds[0], match.maps[0].rounds[1]
    assert r1.capabilities.starting_team_equipment_values == CapabilityStatus.MISSING
    assert r1.team_equipment["team:vctref:120"].equipment_value is None
    assert r1.team_equipment["team:vctref:120"].comparison_eligible is False

    assert r2.capabilities.starting_team_equipment_values == CapabilityStatus.VERIFIED
    assert r2.team_equipment["team:vctref:120"].equipment_value == 0
    assert r2.team_equipment["team:vctref:120"].comparison_eligible is True
    assert r2.capabilities.explicit_clutch_events == CapabilityStatus.MISSING


def test_vct_reference_permissions_deny_external_llm_and_isolate_synthetic_cache(tmp_path: Path) -> None:
    prov = verify_vct_reference_snapshot("vct_reference_754730_283266")
    assert prov.provenance_class == SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL

    ext_dec = evaluate_permission_policy(prov, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE)
    assert ext_dec.allowed is False
    pub_dec = evaluate_permission_policy(prov, action=GovernanceAction.PUBLIC_DISPLAY)
    assert pub_dec.allowed is True

    # Caller cannot spoof EXTERNAL_MODEL_INFERENCE into approved_actions
    spoofed = prov.model_copy(
        update={"approved_actions": [*prov.approved_actions, GovernanceAction.EXTERNAL_MODEL_INFERENCE]}
    )
    spoof_dec = evaluate_permission_policy(spoofed, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE)
    assert spoof_dec.allowed is False
    assert spoof_dec.provenance_class == SourceProvenanceClass.UNKNOWN

    # Even if an LLM provider is wired in config, ExplanationService fails closed on external inference
    payload = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    match = VctReferenceNormalizer().normalize(payload, dataset_hash=prov.fixture_sha256)
    cmap = match.maps[0]
    rnd14 = cmap.rounds[13]
    pt = {p.player_id: p.team_id for p in cmap.players}
    t0, t1 = match.teams[0].team_id, match.teams[1].team_id
    rs = reconstruct_round_state(rnd14, player_teams=pt, team_a_id=t0, team_b_id=t1)
    team_labels = {t.team_id: t.name for t in match.teams}
    a14 = analyze_round(
        match_id=match.match_id,
        canonical_map=cmap,
        canonical_round=rnd14,
        round_state=rs,
        team_labels=team_labels,
    )

    blocked_svc = ExplanationService(
        provider=_ForbidProvider(),
        config=ExplanationServiceConfig(deterministic_only=False, require_public_display_permission=True),
    )
    blocked_res = blocked_svc.generate_round_explanation(
        analysis_result=a14,
        canonical_round=rnd14,
        provenance=prov,
        team_labels=team_labels,
        player_labels={p.player_id: p.display_name for p in cmap.players},
    )
    assert blocked_res.response.delivery_status == ProductionDeliveryStatus.BLOCKED_BY_PERMISSION
    assert blocked_res.response.generation_source == GenerationSource.NONE


def test_round_review_api_separate_from_synthetic_matches(tmp_path: Path) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=False,
        )
    )
    with TestClient(app) as client:
        # Synthetic catalogue remains strictly 9 fixtures
        syn_matches = client.get("/api/v1/matches")
        assert syn_matches.status_code == 200
        assert len(syn_matches.json()) == 9

        rr = client.get("/api/v1/round-review/matches")
        assert rr.status_code == 200
        rr_items = rr.json()
        assert len(rr_items) == 4
        item = rr_items[0]
        assert item["match_id"] == "match:vctref:754730"
        assert all(m["review_mode"] == "COMPLETED_ROUND_REVIEW" for m in rr_items)
        assert all(m["chronological_replay_available"] is False for m in rr_items)
        assert all(m["external_llm_permitted"] is False for m in rr_items)
        assert all(m["is_synthetic"] is False for m in rr_items)
        assert all("vct-reference.com" in m["source_attribution"] for m in rr_items)
        assert all("Legal Jibber Jabber" in m["source_attribution"] for m in rr_items)
        assert item["supported_triggers"] == ["CLUTCH", "ECONOMY_UPSET"]
        assert item["unevaluable_triggers"] == ["ADVANTAGE_REVERSAL"]
        assert item["featured_round_number"] == 14
        assert item["upset_round_count"] == 4
        assert set(item["triggers_present"]) == {"CLUTCH", "ECONOMY_UPSET"}

        detail = client.get("/api/v1/round-review/matches/match:vctref:754730/maps/map:vctref:283266")
        assert detail.status_code == 200
        d = detail.json()
        assert d["featured_round_number"] == 14
        assert d["upset_round_count"] == 4
        assert d["final_score"] == {"team:vctref:120": 11, "team:vctref:11058": 13}
        assert len(d["rounds"]) == 24
        r14 = next(r for r in d["rounds"] if r["round_number"] == 14)
        assert r14["generation_source"] == "DETERMINISTIC_SUMMARY"
        assert r14["model_identifier"] is None
        assert r14["delivery_status"] == "READY"
        assert "100 Thieves" in r14["headline"]
        assert "Asuna" in r14["explanation"]
        assert "1,550-vs-15,450" in r14["explanation"]
        # VCT Reference artifacts must never be written into synthetic cache
        syn_files = list((tmp_path / "syn_cache").glob("*.json")) if (tmp_path / "syn_cache").exists() else []
        assert all("vctref" not in p.read_text(encoding="utf-8") for p in syn_files)


def test_round_review_governance_no_key_and_public_toggle(
    tmp_path: Path, monkeypatch: object
) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # type: ignore[attr-defined]
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=False,
            professional_review_public_enabled=True,
        )
    )
    with TestClient(app) as client:
        rr = client.get("/api/v1/round-review/matches")
        assert rr.status_code == 200
        ids = {m["match_id"] for m in rr.json()}
        assert "112138727088677911" not in ids
        assert "match:112138727088677911" not in ids

        blocked = client.get(
            "/api/v1/round-review/matches/match:112138727088677911/maps/map:112138727088677911"
        )
        assert blocked.status_code == 403

        detail = client.get(
            "/api/v1/round-review/matches/match:vctref:754730/maps/map:vctref:283266"
        )
        assert detail.status_code == 200
        rounds = detail.json()["rounds"]
        assert all(
            r["generation_source"] in {"DETERMINISTIC_SUMMARY", "NONE"} for r in rounds
        )
        assert all(
            r["generation_source"] == "DETERMINISTIC_SUMMARY"
            for r in rounds
            if r["round_classification"] == "UPSET"
        )
        assert all(r["model_identifier"] is None for r in rounds)
        upsets = [r["round_number"] for r in rounds if r["round_classification"] == "UPSET"]
        assert upsets == [6, 12, 14, 15]
        indet = [r for r in rounds if r["round_classification"] == "INDETERMINATE"]
        assert len(indet) == 20
        assert all((r["uncertainty_notice"] or r["limitations"]) for r in indet)

    # Disabling public pro review hides VCT Reference endpoints cleanly while keeping synthetic replay
    disabled_app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache_off",
            restricted_cache_dir=tmp_path / "res_cache_off",
            explanation_runtime_generation_enabled=False,
            professional_review_public_enabled=False,
        )
    )
    with TestClient(disabled_app) as client:
        assert client.get("/api/v1/round-review/matches").json() == []
        assert (
            client.get(
                "/api/v1/round-review/matches/match:vctref:754730/maps/map:vctref:283266"
            ).status_code
            == 403
        )
        assert len(client.get("/api/v1/matches").json()) == 9
