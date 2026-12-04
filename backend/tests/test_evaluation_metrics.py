"""Unit & adversarial tests for Phase 8A evaluation metrics, semantic claims, citations & fan study validator."""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer

REPO_ROOT = Path(__file__).resolve().parents[2]
FAN_STUDY_DIR = REPO_ROOT / "evaluation" / "fan_study"
if str(FAN_STUDY_DIR) not in sys.path:
    sys.path.insert(0, str(FAN_STUDY_DIR))

from analyze_fan_study import analyze_responses  # noqa: E402
from scripts.phase8a_claim_inventory import (  # noqa: E402
    STRUCTURED_CLAIM_INVENTORY,
    ClaimVerdict,
    evaluate_citations_separately,
    verify_atomic_claim,
)
from scripts.run_phase8a_evaluation import (  # noqa: E402
    compute_binary_metrics,
    count_sentences,
    count_words,
    verify_ground_truth_checksums,
)

FIXTURE_PATH = REPO_ROOT / "backend" / "tests" / "fixtures" / "synthetic_phase4a_scenarios.json"


def _load_scenario_round(scenario_id: str):
    data = json.loads(FIXTURE_PATH.read_text())
    sc = next(s for s in data["scenarios"] if s["scenario_id"] == scenario_id)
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
    analysis = analyze_match(match)[0]
    teams = {t.team_id: t.name for t in match.teams}
    players = {p.player_id: p.display_name for p in match.maps[0].players}
    return match, rnd, analysis, teams, players


def test_compute_binary_metrics_strictly_evaluable() -> None:
    metrics = compute_binary_metrics(tp=6, fp=0, tn=5, fn=0)
    assert metrics["evaluable_count"] == 11
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["f1"] == 1.0
    assert metrics["accuracy"] == 1.0


def test_compute_binary_metrics_handles_zero_denominators() -> None:
    metrics = compute_binary_metrics(tp=0, fp=0, tn=0, fn=0)
    assert metrics["precision"] is None
    assert metrics["recall"] is None
    assert metrics["f1"] is None
    assert metrics["accuracy"] is None


def test_word_and_sentence_counters() -> None:
    text = "Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 3. Citadel answered with 3 consecutive eliminations."
    assert count_words(text) == 18
    assert count_sentences(text) == 2


def test_verify_frozen_phase8a_ground_truth_checksums() -> None:
    manifest_path = REPO_ROOT / "evaluation" / "ground_truth" / "phase8a_manifest.json"
    info = verify_ground_truth_checksums(manifest_path)
    assert info["frozen_before_detector_run"] is True
    assert info["human_review"] == "NOT_REVIEWED"
    assert info["files"]["phase8a_synthetic_cases.json"]["verified"] is True
    assert info["files"]["phase8a_expected_labels.json"]["verified"] is True


def test_adversarial_semantic_claim_rejections() -> None:
    # 1. Wrong winner & swapped count orientation on ADV_REV
    _, rnd_adv, ana_adv, teams, players = _load_scenario_round("SYNTH_ADV_REV")
    adv_claims = STRUCTURED_CLAIM_INVENTORY[("match:SYNTH_4A_ADV_REV", rnd_adv.round_id)]
    base_h1 = next(c for c in adv_claims if c.claim_id == "ADV_REV_R03_H1")
    wrong_winner = replace(
        base_h1,
        team_orientation={"winner_team": "Vanguard", "loser_team": "Citadel"},
    )
    res_wrong_win = verify_atomic_claim(
        wrong_winner,
        canonical_round=rnd_adv,
        round_state=None,  # type: ignore[arg-type]
        analysis=ana_adv,
        cited_fact_ids=[f.fact_id for f in ana_adv.selected_evidence.selected_facts],  # type: ignore[union-attr]
        team_names=teams,
        player_names=players,
    )
    assert res_wrong_win["verdict"] == ClaimVerdict.CONTRADICTED.value

    swapped_count = replace(
        base_h1,
        numeric_value={"round_number": 3, "leader_surviving": 3, "winner_surviving": 5},
    )
    res_swapped = verify_atomic_claim(
        swapped_count,
        canonical_round=rnd_adv,
        round_state=None,  # type: ignore[arg-type]
        analysis=ana_adv,
        cited_fact_ids=[f.fact_id for f in ana_adv.selected_evidence.selected_facts],  # type: ignore[union-attr]
        team_names=teams,
        player_names=players,
    )
    assert res_swapped["verdict"] == ClaimVerdict.CONTRADICTED.value

    # 2. Wrong comma-parsed equipment value & wrong ratio on ECO_UPSET
    _, rnd_eco, ana_eco, _, _ = _load_scenario_round("SYNTH_ECO_UPSET")
    eco_claims = STRUCTURED_CLAIM_INVENTORY[("match:SYNTH_4A_ECO_UPSET", rnd_eco.round_id)]
    base_e1 = next(c for c in eco_claims if c.claim_id == "ECO_R05_E1")

    bad_eq_val = replace(
        base_e1,
        numeric_value={
            "round_number": 5,
            "winner_equipment_value": 4000,
            "loser_equipment_value": 19500,
            "equipment_ratio": 0.1641,
        },
    )
    assert (
        verify_atomic_claim(
            bad_eq_val,
            canonical_round=rnd_eco,
            round_state=None,  # type: ignore[arg-type]
            analysis=ana_eco,
            cited_fact_ids=[f.fact_id for f in ana_eco.selected_evidence.selected_facts],  # type: ignore[union-attr]
            team_names=teams,
            player_names=players,
        )["verdict"]
        == ClaimVerdict.CONTRADICTED.value
    )

    bad_ratio = replace(
        base_e1,
        numeric_value={
            "round_number": 5,
            "winner_equipment_value": 3200,
            "loser_equipment_value": 19500,
            "equipment_ratio": 0.2500,
        },
    )
    assert (
        verify_atomic_claim(
            bad_ratio,
            canonical_round=rnd_eco,
            round_state=None,  # type: ignore[arg-type]
            analysis=ana_eco,
            cited_fact_ids=[f.fact_id for f in ana_eco.selected_evidence.selected_facts],  # type: ignore[union-attr]
            team_names=teams,
            player_names=players,
        )["verdict"]
        == ClaimVerdict.CONTRADICTED.value
    )

    # 3. Wrong player name & wrong objective claim on CLUTCH_OBJ
    _, rnd_cl, ana_cl, _, _ = _load_scenario_round("SYNTH_CLUTCH_OBJ")
    cl_claims = STRUCTURED_CLAIM_INVENTORY[("match:SYNTH_4A_CLUTCH_OBJ", rnd_cl.round_id)]
    bad_player = replace(
        next(c for c in cl_claims if c.claim_id == "CLUTCH_OBJ_R07_E1"),
        player_orientation={"clutch_player": "Kiro"},
    )
    assert (
        verify_atomic_claim(
            bad_player,
            canonical_round=rnd_cl,
            round_state=None,  # type: ignore[arg-type]
            analysis=ana_cl,
            cited_fact_ids=[f.fact_id for f in ana_cl.selected_evidence.selected_facts],  # type: ignore[union-attr]
            team_names=teams,
            player_names=players,
        )["verdict"]
        == ClaimVerdict.CONTRADICTED.value
    )

    wrong_objective = replace(
        next(c for c in cl_claims if c.claim_id == "CLUTCH_OBJ_R07_E2"),
        action="DETONATED_SPIKE",
    )
    assert (
        verify_atomic_claim(
            wrong_objective,
            canonical_round=rnd_cl,
            round_state=None,  # type: ignore[arg-type]
            analysis=ana_cl,
            cited_fact_ids=[f.fact_id for f in ana_cl.selected_evidence.selected_facts],  # type: ignore[union-attr]
            team_names=teams,
            player_names=players,
        )["verdict"]
        == ClaimVerdict.CONTRADICTED.value
    )


def test_citation_separation_catches_excluded_or_semantic_mismatch() -> None:
    _, rnd_adv, ana_adv, _, _ = _load_scenario_round("SYNTH_ADV_REV")
    future_ev = f"ev:val:other-round:R99:1"
    post_ev = next(e.event_id for e in rnd_adv.events if e.event_type.value == "ROUND_END")
    cit_eval = evaluate_citations_separately(
        canonical_round=rnd_adv,
        analysis=ana_adv,
        response_fact_ids=[],
        response_event_ids=[post_ev, future_ev],
        claim_results=[{"supporting_fact_ids": ["f1"], "verdict": "SUPPORTED", "cited_in_response_facts": False}],
    )
    assert cit_eval["fact_reference_resolution"]["all_resolved"] is False
    assert cit_eval["event_reference_resolution"]["all_resolved"] is False
    assert cit_eval["correct_round_scope"]["passed"] is False
    assert cit_eval["absence_of_excluded_future_events"]["passed"] is False
    assert cit_eval["semantic_support_for_associated_claims"]["all_semantically_supported"] is False


def test_fan_study_validation_and_paired_gain(tmp_path: Path) -> None:
    # 1. Empty template stays NOT_YET_EVALUATED
    empty_res = analyze_responses(REPO_ROOT / "evaluation" / "fan_study" / "responses_template.json")
    assert empty_res["study_status"] == "NOT_YET_EVALUATED"
    assert empty_res["participant_count"] == 0

    # 2. Validation rejects missing consent, bad range, and duplicate participant/example
    bad_file = tmp_path / "bad.json"
    bad_file.write_text(
        json.dumps(
            {
                "participants": [
                    {
                        "participant_id": "P01",
                        "consent_given": False,
                        "responses": [
                            {"example_id": "EX01", "pre_score": 0.5, "post_score": 1.0, "usefulness": 6},
                            {"example_id": "EX01", "pre_score": 0.0, "post_score": 0.5, "usefulness": 4},
                        ],
                    }
                ]
            }
        )
    )
    bad_res = analyze_responses(bad_file)
    assert bad_res["study_status"] == "VALIDATION_FAILED"
    assert len(bad_res["validation_errors"]) >= 3

    # 3. Incomplete subset reports INCOMPLETE_RESPONSES with paired gain & separate counts
    partial_file = tmp_path / "partial.json"
    partial_file.write_text(
        json.dumps(
            {
                "participants": [
                    {
                        "participant_id": "P01",
                        "consent_given": True,
                        "responses": [
                            {
                                "example_id": "EX01",
                                "pre_score": 0.5,
                                "post_score": 1.0,
                                "novelty": "Yes",
                                "perceived_correctness": 5,
                                "readability": 5,
                                "usefulness": 5,
                                "fits_between_round_window": "Yes",
                            }
                        ],
                    }
                ]
            }
        )
    )
    part_res = analyze_responses(partial_file)
    assert part_res["study_status"] == "INCOMPLETE_RESPONSES"
    assert part_res["participant_count"] == 1
    assert part_res["example_rating_count"] == 1
    assert part_res["expected_example_rating_count"] == 5
    assert part_res["missing_example_rating_count"] == 4
    assert part_res["paired_comprehension"]["paired_gain_mean"] == 0.5


def test_phase8a_reports_exist_and_stay_within_bounds() -> None:
    reports_dir = REPO_ROOT / "evaluation" / "reports"
    claim_audit = json.loads((reports_dir / "phase8a_claim_audit.json").read_text())
    assert claim_audit["verification_mode"] == "EXHAUSTIVE_STRUCTURED_CLAIM_INVENTORY"
    assert claim_audit["audited_explanation_count"] == 11
    assert claim_audit["total_atomic_claims"] == 45
    assert claim_audit["explanations_within_40_words"] == 11
    assert claim_audit["explanations_within_2_sentences"] == 11

    coverage = json.loads((reports_dir / "phase8a_explanation_coverage.json").read_text())
    assert coverage["total_registered_rounds"] == 18
    assert coverage["genuinely_ai_eligible_rounds"] == 11
    assert coverage["ai_explanations_delivered_over_genuinely_ai_eligible_rounds"] == 1.0
    assert coverage["silent_normal_round"] == 6
    assert coverage["abstained"] == 1


def test_secondary_fan_research_and_empty_primary_templates() -> None:
    research_dir = REPO_ROOT / "evaluation" / "fan_research"
    registry = json.loads((research_dir / "source_registry.json").read_text())
    themes = json.loads((research_dir / "thematic_analysis.json").read_text())

    assert registry["research_status"] == "COMPLETED"
    assert registry["product_testing_performed"] is False
    assert registry["primary_human_participant_count"] == 0
    assert registry["access_summary"]["total_supplied_urls"] == 8
    assert registry["access_summary"]["accessible_via_search_index"] == 6
    assert registry["access_summary"]["inaccessible_or_unindexed"] == 2
    assert len(themes["themes"]) == 5
    assert themes["human_participant_count"] == 0

    tmpl = json.loads((REPO_ROOT / "evaluation" / "fan_study" / "responses_template.json").read_text())
    assert tmpl["study_status"] == "NOT_YET_EVALUATED"
    assert tmpl["participants"] == []
