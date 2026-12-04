"""Integration tests for RoundAnalysis orchestrator, CLI, and 48 real VCT rounds."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.engine.round_analysis import analyze_match
from app.ingestion.vct_hackathon import load_gzip_json
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus, TriggerType
from scripts.analyze_match import main as analyze_main
from scripts.normalize_match import main as normalize_main

FIXTURES_DIR = Path(__file__).parent / "fixtures"
RAW_VCT_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "vcthackathon"


def test_analyze_cli_on_synthetic_fixture(tmp_path: Path) -> None:
    norm_dir = tmp_path / "processed"
    ana_dir = tmp_path / "analysis"
    assert (
        normalize_main([
            "--source", "vct_hackathon",
            "--fixture", str(FIXTURES_DIR / "synthetic_match_bundle.json"),
            "--output-dir", str(norm_dir),
        ])
        == 0
    )
    assert (
        analyze_main([
            "--input", str(norm_dir / "match_SYNTH_M1.normalized.json"),
            "--states-input", str(norm_dir / "match_SYNTH_M1.round_states.json"),
            "--output-dir", str(ana_dir),
        ])
        == 0
    )
    summary = json.loads((ana_dir / "match_SYNTH_M1.summary.json").read_text(encoding="utf-8"))
    assert summary["rounds_analyzed"] == 1


@pytest.mark.skipif(
    not (RAW_VCT_DIR / "val:59c3d764-d19a-40c9-b370-80671139b498.json.gz").exists(),
    reason="Private raw VCT match files not present locally",
)
def test_real_48_round_analysis_determinism_and_regression_edges() -> None:
    """Validate deterministic Phase 3 behavior across all 48 real VCT rounds."""
    tournaments = load_gzip_json(RAW_VCT_DIR / "tournaments.json.gz")
    teams = load_gzip_json(RAW_VCT_DIR / "teams.json.gz")
    players = load_gzip_json(RAW_VCT_DIR / "players.json.gz")
    mappings = load_gzip_json(RAW_VCT_DIR / "mapping_data_v2.json.gz")
    icebox_id = "val:59c3d764-d19a-40c9-b370-80671139b498"
    breeze_id = "val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa"
    raw_games = {
        icebox_id: load_gzip_json(RAW_VCT_DIR / f"{icebox_id}.json.gz"),
        breeze_id: load_gzip_json(RAW_VCT_DIR / f"{breeze_id}.json.gz"),
    }

    match, _ = VctHackathonNormalizer().normalize(
        match_id="112138727088677911",
        tournaments=tournaments,
        teams=teams,
        players=players,
        mappings=mappings,
        raw_games_by_platform_id=raw_games,
    )
    run1 = analyze_match(match)
    run2 = analyze_match(match)
    assert [r.model_dump() for r in run1] == [r.model_dump() for r in run2]
    assert len(run1) == 48

    by_id = {r.round_id: r for r in run1}
    assert sum(1 for r in run1 if r.round_classification == RoundClassification.UPSET) == 7
    assert sum(1 for r in run1 if r.round_classification == RoundClassification.NORMAL) == 40
    assert sum(1 for r in run1 if r.round_classification == RoundClassification.INDETERMINATE) == 1

    # Regression checks on mandatory real edge cases
    # Icebox R05: Economy upset
    r_ice5 = by_id["round:val:59c3d764-d19a-40c9-b370-80671139b498:R05"]
    assert r_ice5.primary_trigger == TriggerType.ECONOMY_UPSET
    assert r_ice5.insight_quality == InsightQuality.MEANINGFUL_INSIGHT

    # Icebox R12 & Breeze R07: KAY/O / revive edge cases remain NORMAL (no false clutch)
    assert by_id["round:val:59c3d764-d19a-40c9-b370-80671139b498:R12"].round_classification == RoundClassification.NORMAL
    assert by_id["round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R07"].round_classification == RoundClassification.NORMAL

    # Breeze R17: Incomplete loadout -> ECONOMY_UPSET UNEVALUABLE, others NOT_TRIGGERED -> INDETERMINATE
    r_br17 = by_id["round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R17"]
    assert r_br17.round_classification == RoundClassification.INDETERMINATE
    econ_17 = next(t for t in r_br17.individual_trigger_results if t.trigger_type == TriggerType.ECONOMY_UPSET)
    assert econ_17.evaluation_status == TriggerEvaluationStatus.UNEVALUABLE

    # Breeze R22: Dual trigger (CLUTCH + ECONOMY_UPSET) with both represented in selected_evidence
    r_br22 = by_id["round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R22"]
    assert r_br22.primary_trigger == TriggerType.CLUTCH
    assert r_br22.selected_evidence is not None
    assert "EQUIPMENT_DISPARITY" in {f.fact_type for f in r_br22.selected_evidence.selected_facts}

    # Breeze R23: 5v3 advantage reversal in 2.395s
    r_br23 = by_id["round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R23"]
    assert r_br23.primary_trigger == TriggerType.ADVANTAGE_REVERSAL
    assert any(
        f.fact_type.value == "UNANSWERED_ELIMINATION_SEQUENCE" and f.payload.duration_seconds == 2.395
        for f in r_br23.contextual_facts
    )

    # Verify zero post-decision event IDs entered any fact's supporting_event_ids
    for cmap in match.maps:
        for rnd in cmap.rounds:
            post_ids = {e.event_id for e in rnd.events if e.event_category.value == "POST_DECISION"}
            res = by_id[rnd.round_id]
            for fact in res.contextual_facts:
                assert not (set(fact.supporting_event_ids) & post_ids)


def test_trigger_config_fingerprint_stability_and_cache_invalidation(tmp_path: Path) -> None:
    """Custom TriggerConfig thresholds/windows change fingerprint & cache keys without altering default keys."""
    from app.ai import ExplanationService, ExplanationServiceConfig, FileExplanationCache, verify_trusted_synthetic_fixture
    from app.engine.round_analysis import analyze_match
    from app.engine.trigger_config import DEFAULT_TRIGGER_CONFIG_FINGERPRINT, TriggerConfig
    from app.normalization.vct_hackathon import VctHackathonNormalizer
    from app.ai.permissions import bind_provenance_to_evidence, compute_analysis_evidence_digest

    default_cfg = TriggerConfig()
    assert default_cfg.config_fingerprint == DEFAULT_TRIGGER_CONFIG_FINGERPRINT
    custom_cfg = TriggerConfig(answering_kill_window_seconds=4.5, max_winner_equipment_ratio=0.55)
    assert custom_cfg.config_fingerprint != default_cfg.config_fingerprint

    bundle = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/synthetic_match_bundle.json").read_text())
    match, _ = VctHackathonNormalizer().normalize(
        match_id=bundle["match_id"],
        tournaments=bundle["tournaments"],
        teams=bundle["teams"],
        players=bundle["players"],
        mappings=bundle["mappings"],
        raw_games_by_platform_id=bundle["games"],
    )
    a_def = analyze_match(match, config=default_cfg)[0]
    a_cust = analyze_match(match, config=custom_cfg)[0]
    assert a_def.detector_config_fingerprint == DEFAULT_TRIGGER_CONFIG_FINGERPRINT
    assert a_cust.detector_config_fingerprint == custom_cfg.config_fingerprint

    rnd = match.maps[0].rounds[0]
    svc = ExplanationService(
        cache=FileExplanationCache(synthetic_dir=tmp_path / "syn", restricted_dir=tmp_path / "res"),
        config=ExplanationServiceConfig(deterministic_only=True, precomputed_model_identifier="gemini-2.5-flash"),
    )
    prov = verify_trusted_synthetic_fixture("phase2_synthetic_bundle")
    dig = compute_analysis_evidence_digest(a_def, rnd)
    bprov = bind_provenance_to_evidence(prov, match_id=match.match_id, round_id=rnd.round_id, evidence_content_digest=dig)
    _, _, _, kc_def, k_def = svc._build_cache_key_context(
        analysis_result=a_def, canonical_round=rnd, bound_prov=bprov, digest=dig, team_labels=None, player_labels=None
    )
    _, _, _, kc_cust, k_cust = svc._build_cache_key_context(
        analysis_result=a_cust, canonical_round=rnd, bound_prov=bprov, digest=dig, team_labels=None, player_labels=None
    )
    assert kc_def.trigger_rule_version == a_def.rule_version
    assert "#" in kc_cust.trigger_rule_version
    assert k_def != k_cust
