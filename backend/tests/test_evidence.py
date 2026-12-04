"""Unit tests for evidence selection and EvidencePackage invariants."""

from __future__ import annotations

from app.engine.evidence import select_evidence_package
from app.schemas.facts import ContextualFact, EvidenceStatus, FactRelevanceCategory
from app.schemas.round import Round
from app.schemas.triggers import TriggerEvaluationStatus, TriggerResult, TriggerType


def _fact(fid: str, ftype: str, cat: FactRelevanceCategory, events: list[str], team: str = "team_a") -> ContextualFact:
    return ContextualFact(
        fact_id=fid,
        round_id="r:1",
        fact_type=ftype,
        subject_team_id=team,
        typed_values={"x": 1},
        supporting_event_ids=events,
        required_capabilities=["ordered_kills"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=cat,
    )


def test_evidence_selection_stability_deduplication_and_secondary_boost() -> None:
    rnd = Round(round_id="r:1", round_number=1, map_id="m:1", winner_team_id="team_a")
    facts = [
        _fact("f1", "OPENING_KILL", FactRelevanceCategory.OPENING, ["e1"]),
        _fact("f2", "EQUIPMENT_DISPARITY", FactRelevanceCategory.EQUIPMENT_WEAPON, []),
        _fact("f3", "CLUTCH_PERFORMANCE", FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION, ["e3", "e4"]),
        # Redundant duplicate event set in same category as f3
        _fact("f4", "PLAYER_MULTI_KILL", FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION, ["e3", "e4"]),
        # Losing-team multi-kill should rank below winning-team facts
        _fact("f5", "PLAYER_MULTI_KILL", FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION, ["e2"], team="team_b"),
        _fact("f6", "OBJECTIVE_RESOLUTION", FactRelevanceCategory.OBJECTIVE, ["e5"]),
    ]
    triggers = [
        TriggerResult(
            trigger_id="t1",
            round_id="r:1",
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.TRIGGERED,
            rule_version="1.0.0",
        ),
        TriggerResult(
            trigger_id="t2",
            round_id="r:1",
            trigger_type=TriggerType.ECONOMY_UPSET,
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
    assert pkg1.model_dump() == pkg2.model_dump()
    assert pkg1.future_round_excluded is True
    # f4 deduplicated against f3; f2 boosted due to secondary ECONOMY_UPSET trigger
    assert "f4" not in pkg1.selected_fact_ids
    assert pkg1.selected_fact_ids[0] == "f3"
    assert "f2" in pkg1.selected_fact_ids[:3]
    assert pkg1.selected_fact_ids[-1] == "f5"
