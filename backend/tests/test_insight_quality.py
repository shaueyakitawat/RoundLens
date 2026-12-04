"""Unit tests for relationship-based Insight Quality Gate & adversarial false-positive guards."""

from __future__ import annotations

from app.engine.insight_quality import evaluate_insight_quality
from app.schemas.capabilities import CapabilityStatus, DataCapability
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.facts import (
    AdvantagePeakPayload,
    ClutchPerformancePayload,
    ContextualFact,
    EquipmentDisparityPayload,
    EvidenceStatus,
    FactRelevanceCategory,
    FactType,
    OpeningKillPayload,
    ParityRestoredPayload,
    PlayerMultiKillPayload,
    SpikePlantContextPayload,
    TemporaryDownedStatePayload,
    UnansweredEliminationSequencePayload,
)
from app.schemas.insights import EvidencePackage, InsightQuality
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification, TriggerType


def _pkg(facts: list[ContextualFact], trigger: TriggerType = TriggerType.ADVANTAGE_REVERSAL) -> EvidencePackage:
    return EvidencePackage(
        round_id="r:1",
        primary_trigger=trigger,
        selected_fact_ids=[f.fact_id for f in facts],
        selected_facts=facts,
    )


def _ev(seq: int, eid: str, etype: CanonicalEventType = CanonicalEventType.KILL) -> Event:
    return Event(
        event_id=eid,
        round_id="r:1",
        sequence_index=seq,
        event_type=etype,
        event_category=EventCategory.COMPETITIVE,
        source_event_type=etype.value,
        source_reference=f"test:{eid}",
        elapsed_seconds=float(seq * 5),
    )


def test_quality_gate_meaningful_limited_outcome_only_and_insufficient() -> None:
    full_caps = DataCapability(
        ordered_kills=CapabilityStatus.VERIFIED,
        reliable_alive_states=CapabilityStatus.VERIFIED,
        reliable_timestamps=CapabilityStatus.VERIFIED,
        kill_weapons=CapabilityStatus.VERIFIED,
        starting_team_equipment_values=CapabilityStatus.VERIFIED,
    )
    rnd = Round(
        round_id="r:1",
        round_number=1,
        map_id="m:1",
        winner_team_id="team_a",
        events=[_ev(0, "e_peak1"), _ev(1, "e_peak2"), _ev(2, "e_w1"), _ev(3, "e_w2"), _ev(4, "e_w3")],
        capabilities=full_caps,
    )

    rich_facts = [
        ContextualFact(
            fact_id="f1",
            round_id="r:1",
            fact_type=FactType.ADVANTAGE_PEAK,
            subject_team_id="team_b",
            payload=AdvantagePeakPayload(
                losing_team_id="team_b",
                winning_team_id="team_a",
                loser_surviving=5,
                winner_surviving=3,
                advantage_margin=2,
                earliest_loser_surviving=5,
                earliest_winner_surviving=3,
            ),
            supporting_event_ids=["e_peak1", "e_peak2"],
            required_capabilities=["ordered_kills", "reliable_alive_states"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.NUMERICAL_SWING,
        ),
        ContextualFact(
            fact_id="f2",
            round_id="r:1",
            fact_type=FactType.UNANSWERED_ELIMINATION_SEQUENCE,
            subject_team_id="team_a",
            payload=UnansweredEliminationSequencePayload(
                team_id="team_a",
                elimination_count=3,
                killer_ids=["a1", "a1", "a2"],
                victim_ids=["b1", "b2", "b3"],
            ),
            supporting_event_ids=["e_w1", "e_w2", "e_w3"],
            required_capabilities=["ordered_kills", "reliable_alive_states"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.UNANSWERED_RUN,
        ),
        ContextualFact(
            fact_id="f3",
            round_id="r:1",
            fact_type=FactType.PARITY_RESTORED,
            subject_team_id="team_a",
            payload=ParityRestoredPayload(
                restoring_player_id="a1",
                alive_at_parity={"team_a": 3, "team_b": 3},
            ),
            supporting_event_ids=["e_w2"],
            required_capabilities=["ordered_kills", "reliable_alive_states"],
            evidence_status=EvidenceStatus.DERIVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.NUMERICAL_SWING,
        ),
    ]

    q, reason, elig = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg(rich_facts),
    )
    assert q == InsightQuality.MEANINGFUL_INSIGHT and elig is True
    assert "erased 2-player deficit" in reason

    no_ts_rnd = rnd.model_copy(
        update={"capabilities": full_caps.model_copy(update={"reliable_timestamps": CapabilityStatus.MISSING})}
    )
    q_lim, reason_lim, elig_lim = evaluate_insight_quality(
        no_ts_rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg(rich_facts),
    )
    assert q_lim == InsightQuality.LIMITED_EVIDENCE and elig_lim is True
    assert "reliable_timestamps" in reason_lim

    # Shallow facts without post-deficit reversal -> OUTCOME_ONLY
    shallow_facts = [
        rich_facts[0],
        ContextualFact(
            fact_id="f_open",
            round_id="r:1",
            fact_type=FactType.OPENING_KILL,
            subject_team_id="team_b",
            payload=OpeningKillPayload(
                killer_id="b1",
                killer_team_id="team_b",
                victim_id="a5",
                victim_team_id="team_a",
                opening_team_won=False,
                opening_lead_lost=True,
            ),
            supporting_event_ids=["e_peak1"],
            required_capabilities=["ordered_kills"],
            evidence_status=EvidenceStatus.OBSERVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.OPENING,
        ),
        ContextualFact(
            fact_id="f_down",
            round_id="r:1",
            fact_type=FactType.TEMPORARY_DOWNED_STATE,
            subject_team_id="team_a",
            payload=TemporaryDownedStatePayload(downed_player_id="a4", recovered=True),
            supporting_event_ids=["e_peak2"],
            required_capabilities=["temporary_life_state_handling"],
            evidence_status=EvidenceStatus.OBSERVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.RESURRECTION_TEMP_STATE,
        ),
    ]
    q_out, _, elig_out = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg(shallow_facts),
    )
    assert q_out == InsightQuality.OUTCOME_ONLY and elig_out is False

    # Indeterminate and Normal rounds
    q_ind, _, elig_ind = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.INDETERMINATE,
        primary_trigger=None,
        evidence=None,
    )
    assert q_ind == InsightQuality.INSUFFICIENT_DATA and elig_ind is False

    q_norm, _, elig_norm = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.NORMAL,
        primary_trigger=None,
        evidence=None,
    )
    assert q_norm == InsightQuality.OUTCOME_ONLY and elig_norm is False


def test_quality_gate_rejects_false_positive_unrelated_streaks_and_routine_plants() -> None:
    caps = DataCapability(
        ordered_kills=CapabilityStatus.VERIFIED,
        reliable_alive_states=CapabilityStatus.VERIFIED,
        reliable_timestamps=CapabilityStatus.VERIFIED,
        kill_weapons=CapabilityStatus.VERIFIED,
        starting_team_equipment_values=CapabilityStatus.VERIFIED,
        objective_events=CapabilityStatus.VERIFIED,
        verified_round_outcomes=CapabilityStatus.VERIFIED,
    )
    events = [_ev(0, "e0"), _ev(1, "e1"), _ev(2, "e2"), _ev(3, "e3"), _ev(4, "e4", CanonicalEventType.SPIKE_PLANTED)]
    rnd = Round(
        round_id="r:1",
        round_number=1,
        map_id="m:1",
        attacking_team_id="team_b",
        defending_team_id="team_a",
        winner_team_id="team_a",
        ending_reason="TIME_EXPIRED",
        events=events,
        capabilities=caps,
    )

    # 1. Adversarial ADVANTAGE_REVERSAL: losing-team streak only + pre-deficit winner streak
    peak = ContextualFact(
        fact_id="f_peak",
        round_id="r:1",
        fact_type=FactType.ADVANTAGE_PEAK,
        subject_team_id="team_b",
        payload=AdvantagePeakPayload(
            losing_team_id="team_b",
            winning_team_id="team_a",
            loser_surviving=4,
            winner_surviving=2,
            advantage_margin=2,
            earliest_loser_surviving=4,
            earliest_winner_surviving=2,
        ),
        supporting_event_ids=["e2", "e3"],
        required_capabilities=["ordered_kills", "reliable_alive_states"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.NUMERICAL_SWING,
    )
    pre_deficit_winner_run = ContextualFact(
        fact_id="f_pre",
        round_id="r:1",
        fact_type=FactType.UNANSWERED_ELIMINATION_SEQUENCE,
        subject_team_id="team_a",
        payload=UnansweredEliminationSequencePayload(
            team_id="team_a",
            elimination_count=2,
            killer_ids=["a1", "a2"],
            victim_ids=["b4", "b5"],
        ),
        supporting_event_ids=["e0", "e1"],  # occurs BEFORE peak deficit at e2!
        required_capabilities=["ordered_kills", "reliable_alive_states"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.UNANSWERED_RUN,
    )
    loser_run = ContextualFact(
        fact_id="f_lose",
        round_id="r:1",
        fact_type=FactType.UNANSWERED_ELIMINATION_SEQUENCE,
        subject_team_id="team_b",
        payload=UnansweredEliminationSequencePayload(
            team_id="team_b",
            elimination_count=2,
            killer_ids=["b1", "b2"],
            victim_ids=["a4", "a5"],
        ),
        supporting_event_ids=["e2", "e3"],
        required_capabilities=["ordered_kills", "reliable_alive_states"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.UNANSWERED_RUN,
    )
    q_rev_fp, _, elig_rev_fp = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg([peak, pre_deficit_winner_run, loser_run]),
    )
    assert q_rev_fp == InsightQuality.OUTCOME_ONLY and elig_rev_fp is False

    # 2. Adversarial ECONOMY_UPSET: disparity + routine enemy plant + unrelated loser multikill -> OUTCOME_ONLY
    disparity = ContextualFact(
        fact_id="f_disp",
        round_id="r:1",
        fact_type=FactType.EQUIPMENT_DISPARITY,
        subject_team_id="team_a",
        payload=EquipmentDisparityPayload(
            winning_team_id="team_a",
            losing_team_id="team_b",
            winner_equipment_value=3200,
            loser_equipment_value=19500,
            equipment_ratio=0.1641,
            equipment_value_difference=-16300,
        ),
        supporting_data_paths=["round:r:1.team_equipment.team_a"],
        required_capabilities=["starting_team_equipment_values", "individual_loadouts"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.EQUIPMENT_WEAPON,
    )
    routine_plant = ContextualFact(
        fact_id="f_plant",
        round_id="r:1",
        fact_type=FactType.SPIKE_PLANT_CONTEXT,
        subject_team_id="team_b",
        payload=SpikePlantContextPayload(planting_team_id="team_b"),
        supporting_event_ids=["e4"],
        required_capabilities=["objective_events"],
        evidence_status=EvidenceStatus.OBSERVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.OBJECTIVE,
    )
    unrelated_mk = ContextualFact(
        fact_id="f_mk",
        round_id="r:1",
        fact_type=FactType.PLAYER_MULTI_KILL,
        subject_team_id="team_b",
        payload=PlayerMultiKillPayload(player_id="b1", team_id="team_b", kill_count=2, victim_ids=["a1", "a2"]),
        supporting_event_ids=["e2", "e3"],
        required_capabilities=["ordered_kills"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
    )
    q_eco_fp, _, elig_eco_fp = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ECONOMY_UPSET,
        evidence=_pkg([disparity, routine_plant, unrelated_mk], trigger=TriggerType.ECONOMY_UPSET),
    )
    assert q_eco_fp == InsightQuality.OUTCOME_ONLY and elig_eco_fp is False

    # 3. Adversarial CLUTCH: 0 clutch kills + 0 objective interactions + routine spike plant -> OUTCOME_ONLY
    empty_clutch = ContextualFact(
        fact_id="f_cl",
        round_id="r:1",
        fact_type=FactType.CLUTCH_PERFORMANCE,
        subject_team_id="team_a",
        payload=ClutchPerformancePayload(
            clutch_player_id="a1",
            winning_team_id="team_a",
            losing_team_id="team_b",
            opponent_count=2,
            initial_opponent_count=2,
            remaining_opponent_ids=["b1", "b2"],
            clutch_category="OBJECTIVE_BASED",
            starting_objective_state="NOT_PLANTED",
            subsequent_clutch_player_kills=0,
            objective_interaction_count=0,
        ),
        supporting_event_ids=["e2"],
        required_capabilities=["ordered_kills", "reliable_alive_states"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
    )
    q_cl_fp, _, elig_cl_fp = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.CLUTCH,
        evidence=_pkg([empty_clutch, routine_plant], trigger=TriggerType.CLUTCH),
    )
    assert q_cl_fp == InsightQuality.OUTCOME_ONLY and elig_cl_fp is False
