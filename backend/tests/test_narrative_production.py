"""Tests for Phase 4B production NarrativePlan validation, rendering fixes, and economy semantics."""

from __future__ import annotations

import json
from pathlib import Path

from app.ai.experimental_validator import count_words, split_sentences
from app.ai.narrative_renderer import render_production_fallback, render_production_narrative_plan
from app.ai.narrative_validation import validate_production_narrative_plan
from app.ai.permissions import verify_trusted_synthetic_fixture
from app.ai.prompts import build_llm_input_contract
from app.ai.schemas import NarrativePlan, NarrativeRelationshipType, NarrativeTemplateId
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.facts import FACT_SCHEMA_VERSION, FactType

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"
TRUSTED_PROV = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")


def _load_contract(scenario_id: str):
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
    return build_llm_input_contract(res, provenance=TRUSTED_PROV, canonical_round=rnd), res


def test_under_equipped_kill_weapons_v2_2_removes_mean_team_cost_comparison() -> None:
    assert FACT_SCHEMA_VERSION == "2.2.0"
    contract, _ = _load_contract("SYNTH_ECO_UPSET")
    wpn_fact = next(f for f in contract.facts if f.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS)
    payload_dump = wpn_fact.payload.model_dump()
    assert "lower_priced_kill_count" not in payload_dump
    assert payload_dump["team_equipment_disparity_verified"] is True
    assert payload_dump["opponent_held_weapon_unavailable"] is True
    for entry in payload_dump["kill_weapons"]:
        assert "loser_mean_player_equipment" not in entry
        assert "verified_lower_cost_than_loser_average" not in entry
        assert entry["weapon_name"] == "Sheriff"
        assert entry["weapon_price"] == 800


def test_defuse_completion_vs_stopped_attempt_and_prose_bounds() -> None:
    # SYN_CLUTCH_OBJ ends in DEFUSE -> must render explicit completed defuse, NEVER "(defusing)"
    clutch_c, _ = _load_contract("SYNTH_CLUTCH_OBJ")
    clutch_out = render_production_fallback(clutch_c)
    assert clutch_out.validation_errors == []
    assert clutch_out.headline and clutch_out.explanation
    assert "defuse" in clutch_out.explanation.lower()
    assert "defusing" not in clutch_out.explanation.lower()
    assert count_words(clutch_out.explanation) <= 40
    assert 1 <= len(split_sentences(clutch_out.explanation)) <= 2

    # SYNTH_NC_DEFUSE_ATTEMPT ends in DETONATE after stopped defuse attempt
    det_c, _ = _load_contract("SYNTH_NC_DEFUSE_ATTEMPT")
    det_out = render_production_fallback(det_c)
    assert det_out.validation_errors == []
    assert det_out.headline and det_out.explanation
    assert "stopped defuse" in det_out.explanation.lower()
    assert "defused" not in det_out.explanation.lower()

    # SYNTH_ADV_REV renders grammatical, non-duplicative sentences with explicit subjects
    adv_c, _ = _load_contract("SYNTH_ADV_REV")
    adv_out = render_production_fallback(adv_c)
    assert adv_out.validation_errors == []
    assert adv_out.headline and adv_out.explanation
    assert count_words(adv_out.explanation) <= 40
    assert 1 <= len(split_sentences(adv_out.explanation)) <= 2

    # SYNTH_ECO_UPSET reflects observed weapon usage & unavailable duel weapons cleanly
    eco_c, _ = _load_contract("SYNTH_ECO_UPSET")
    eco_out = render_production_fallback(eco_c)
    assert eco_out.validation_errors == []
    assert eco_out.explanation is not None
    assert "sheriff" in eco_out.explanation.lower()
    assert "unavailable" in (eco_out.uncertainty_notice or "").lower()

    # LIMITED_EVIDENCE explicitly preserves uncertainty qualification & notice
    lim_c, _ = _load_contract("SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON")
    lim_out = render_production_fallback(lim_c)
    assert lim_out.validation_errors == []
    assert lim_out.headline and lim_out.explanation
    assert any(tok in lim_out.explanation.lower() for tok in ("limited", "unavailable", "partial"))
    assert lim_out.uncertainty_notice is not None


def test_strict_narrative_plan_validation_rejects_bad_orders_chains_and_templates() -> None:
    adv_c, _ = _load_contract("SYNTH_ADV_REV")
    peak_id = next(f.fact_id for f in adv_c.facts if f.fact_type == FactType.ADVANTAGE_PEAK)
    win_run_id = next(
        f.fact_id
        for f in adv_c.facts
        if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE
        and f.subject_team_id == adv_c.winning_team_id
    )

    # Duplicate / invalid permutation narrative_order rejected both by schema & production validator
    dup_order = NarrativePlan.model_construct(
        selected_fact_ids=[peak_id, win_run_id],
        relationship_type=NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE,
        narrative_order=[peak_id, peak_id],
        template_id=NarrativeTemplateId.STANDARD_REVERSAL,
        abstained=False,
    )
    assert validate_production_narrative_plan(dup_order, adv_c).valid is False

    # Template mismatch rejected (CLUTCH_OBJECTIVE_CONVERSION on non-clutch round)
    bad_tmpl = NarrativePlan(
        selected_fact_ids=[peak_id, win_run_id],
        relationship_type=NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE,
        narrative_order=[peak_id, win_run_id],
        template_id=NarrativeTemplateId.CLUTCH_OBJECTIVE_CONVERSION,
        abstained=False,
    )
    assert validate_production_narrative_plan(bad_tmpl, adv_c).valid is False

    # Missing mandatory RESURRECTION_IMPACT & disallowed STANDARD_REVERSAL template rejected
    rev_c, _ = _load_contract("SYNTH_NC_RESURRECTION")
    rev_peak = next(f.fact_id for f in rev_c.facts if f.fact_type == FactType.ADVANTAGE_PEAK)
    rev_run = next(
        f.fact_id
        for f in rev_c.facts
        if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE
        and f.subject_team_id == rev_c.winning_team_id
    )
    omitted_rev = NarrativePlan(
        selected_fact_ids=[rev_peak, rev_run],
        relationship_type=NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE,
        narrative_order=[rev_peak, rev_run],
        template_id=NarrativeTemplateId.STANDARD_REVERSAL,
        abstained=False,
    )
    v_res = validate_production_narrative_plan(omitted_rev, rev_c)
    assert v_res.valid is False
    assert any("RESURRECTION_IMPACT" in e for e in v_res.errors)

    # Valid NarrativePlan renders cleanly
    rev_id = next(f.fact_id for f in rev_c.facts if f.fact_type == FactType.RESURRECTION_IMPACT)
    good_rev = NarrativePlan(
        selected_fact_ids=[rev_peak, rev_id, rev_run],
        relationship_type=NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL,
        narrative_order=[rev_peak, rev_id, rev_run],
        emphasis_fact_id=rev_id,
        template_id=NarrativeTemplateId.REVIVAL_REVERSAL,
        abstained=False,
    )
    rendered = render_production_narrative_plan(good_rev, rev_c)
    assert rendered.validation_errors == []
    assert rendered.headline and rendered.explanation
