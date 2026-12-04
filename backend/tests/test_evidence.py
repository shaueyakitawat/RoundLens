"""Unit tests for mandatory disambiguating evidence selection and EvidencePackage invariants."""

from __future__ import annotations

import json
from pathlib import Path

from app.engine.evidence import select_evidence_package
from app.engine.round_analysis import analyze_match
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.facts import (
    ClutchPerformancePayload,
    ContextualFact,
    EvidenceStatus,
    FactRelevanceCategory,
    FactType,
    ObjectiveResolutionPayload,
    OpeningKillPayload,
    PlayerMultiKillPayload,
    ResurrectionImpactPayload,
)
from app.schemas.round import Round
from app.schemas.triggers import TriggerEvaluationStatus, TriggerResult, TriggerType


def test_evidence_selection_stability_deduplication_and_mandatory_disambiguators() -> None:
    rnd = Round(round_id="r:1", round_number=1, map_id="m:1", winner_team_id="team_a")
    facts = [
        ContextualFact(
            fact_id="f1",
            round_id="r:1",
            fact_type=FactType.OPENING_KILL,
            subject_team_id="team_a",
            payload=OpeningKillPayload(
                killer_id="a1",
                killer_team_id="team_a",
                victim_id="b1",
                victim_team_id="team_b",
                opening_team_won=True,
                opening_lead_lost=False,
            ),
            supporting_event_ids=["e1"],
            required_capabilities=["ordered_kills"],
            evidence_status=EvidenceStatus.OBSERVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.OPENING,
        ),
        ContextualFact(
            fact_id="f3",
            round_id="r:1",
            fact_type=FactType.CLUTCH_PERFORMANCE,
            subject_team_id="team_a",
            payload=ClutchPerformancePayload(
                clutch_player_id="a1",
                winning_team_id="team_a",
                losing_team_id="team_b",
                opponent_count=2,
                initial_opponent_count=2,
                remaining_opponent_ids=["b2", "b3"],
                clutch_category="OBJECTIVE_BASED",
                starting_objective_state="PLANTED",
                subsequent_clutch_player_kills=2,
                objective_interaction_count=1,
            ),
            supporting_event_ids=["e3", "e4"],
            required_capabilities=["ordered_kills"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
        ),
        # Duplicate event set in same category as f3
        ContextualFact(
            fact_id="f4",
            round_id="r:1",
            fact_type=FactType.PLAYER_MULTI_KILL,
            subject_team_id="team_a",
            payload=PlayerMultiKillPayload(
                player_id="a1",
                team_id="team_a",
                kill_count=2,
                victim_ids=["b2", "b3"],
            ),
            supporting_event_ids=["e3", "e4"],
            required_capabilities=["ordered_kills"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
        ),
        ContextualFact(
            fact_id="f5",
            round_id="r:1",
            fact_type=FactType.PLAYER_MULTI_KILL,
            subject_team_id="team_b",
            payload=PlayerMultiKillPayload(
                player_id="b1",
                team_id="team_b",
                kill_count=2,
                victim_ids=["a2", "a3"],
            ),
            supporting_event_ids=["e2", "e2b"],
            required_capabilities=["ordered_kills"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
        ),
        ContextualFact(
            fact_id="f6",
            round_id="r:1",
            fact_type=FactType.OBJECTIVE_RESOLUTION,
            subject_team_id="team_a",
            payload=ObjectiveResolutionPayload(
                objective_status="DEFUSED",
                ending_reason="DEFUSE",
                is_derived=True,
                defuse_attempts=1,
                defuse_interruptions=0,
                defuse_checkpoints=0,
            ),
            supporting_event_ids=["e5"],
            required_capabilities=["objective_events"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.OBJECTIVE,
        ),
        ContextualFact(
            fact_id="f7",
            round_id="r:1",
            fact_type=FactType.RESURRECTION_IMPACT,
            subject_team_id="team_a",
            payload=ResurrectionImpactPayload(
                reviver_id="a1",
                revived_player_id="a2",
                subsequent_kills_by_revived_player=1,
                subsequent_spike_plant_by_revived_player=False,
                subsequent_defuse_action_by_revived_player=False,
            ),
            supporting_event_ids=["e_rev"],
            required_capabilities=["resurrection_handling"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.RESURRECTION_TEMP_STATE,
        ),
    ]
    triggers = [
        TriggerResult(
            trigger_id="t1",
            round_id="r:1",
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.TRIGGERED,
            rule_version="1.0.0",
        ),
    ]
    pkg1 = select_evidence_package(
        rnd,
        primary_trigger=TriggerType.CLUTCH,
        facts=facts,
        trigger_results=triggers,
        team_labels={"team_a": "Alpha", "team_b": "Bravo"},
        player_labels={},
    )
    pkg2 = select_evidence_package(
        rnd,
        primary_trigger=TriggerType.CLUTCH,
        facts=facts,
        trigger_results=triggers,
        team_labels={"team_a": "Alpha", "team_b": "Bravo"},
        player_labels={},
    )
    assert pkg1.selected_fact_ids == pkg2.selected_fact_ids
    assert "f4" not in pkg1.selected_fact_ids
    assert "f3" in pkg1.selected_fact_ids
    assert "f6" in pkg1.selected_fact_ids
    assert "f7" in pkg1.selected_fact_ids
    assert len(pkg1.selected_facts) <= 6


def test_ordinary_selection_includes_resurrection_without_override() -> None:
    fixture = Path(__file__).parent / "fixtures" / "synthetic_phase4a_scenarios.json"
    data = json.loads(fixture.read_text())
    sc = next(s for s in data["scenarios"] if s["scenario_id"] == "SYNTH_NC_RESURRECTION")
    b = sc["bundle"]
    match, _ = VctHackathonNormalizer().normalize(
        match_id=b["match_id"],
        tournaments=b["tournaments"],
        teams=b["teams"],
        players=b["players"],
        mappings=b["mappings"],
        raw_games_by_platform_id=b["games"],
    )
    analysis = analyze_match(match)[0]
    assert analysis.selected_evidence is not None
    assert len(analysis.selected_evidence.selected_facts) <= 6
    selected_types = {f.fact_type for f in analysis.selected_evidence.selected_facts}
    assert FactType.RESURRECTION_IMPACT in selected_types
    assert FactType.ADVANTAGE_PEAK in selected_types
