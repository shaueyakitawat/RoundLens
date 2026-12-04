"""Unit tests for validated discriminated fact payloads and centralized evidence-integrity validator."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.engine.evidence_integrity import validate_facts_integrity
from app.engine.round_state import reconstruct_round_state
from app.schemas.capabilities import CapabilityStatus, DataCapability
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.facts import (
    AdvantagePeakPayload,
    ContextualFact,
    EquipmentDisparityPayload,
    EvidenceStatus,
    FactRelevanceCategory,
    FactType,
    OpeningKillPayload,
    UnansweredEliminationSequencePayload,
)
from app.schemas.round import Round


def _ev(
    seq: int,
    eid: str,
    etype: CanonicalEventType = CanonicalEventType.KILL,
    cat: EventCategory = EventCategory.COMPETITIVE,
    actor: str | None = "a1",
    target: str | None = "b1",
) -> Event:
    return Event(
        event_id=eid,
        round_id="r:1",
        sequence_index=seq,
        event_type=etype,
        event_category=cat,
        source_event_type=etype.value,
        source_reference=f"test:{eid}",
        actor_player_id=actor,
        target_player_id=target,
        elapsed_seconds=float(seq * 2),
    )


def test_discriminated_fact_payload_validation_rejects_bad_durations_orientation_and_mismatch() -> None:
    # Negative duration rejected
    with pytest.raises(ValidationError):
        UnansweredEliminationSequencePayload(
            team_id="team_a",
            elimination_count=2,
            killer_ids=["a1", "a2"],
            victim_ids=["b1", "b2"],
            duration_seconds=-1.5,
        )

    # Same winning/losing team orientation rejected
    with pytest.raises(ValidationError):
        AdvantagePeakPayload(
            losing_team_id="team_a",
            winning_team_id="team_a",
            loser_surviving=4,
            winner_surviving=2,
            advantage_margin=2,
            earliest_loser_surviving=4,
            earliest_winner_surviving=2,
        )

    # Equipment value diff mismatch rejected
    with pytest.raises(ValidationError):
        EquipmentDisparityPayload(
            winning_team_id="team_a",
            losing_team_id="team_b",
            winner_equipment_value=3000,
            loser_equipment_value=19000,
            equipment_ratio=0.1579,
            equipment_value_difference=-1000,
        )

    # Payload incompatible with outer fact_type rejected
    with pytest.raises(ValidationError):
        ContextualFact(
            fact_id="f1",
            round_id="r:1",
            fact_type=FactType.PARITY_RESTORED,
            payload=OpeningKillPayload(
                killer_id="a1",
                killer_team_id="team_a",
                victim_id="b1",
                victim_team_id="team_b",
                opening_team_won=True,
                opening_lead_lost=False,
            ),
            supporting_event_ids=["ev1"],
            required_capabilities=["ordered_kills"],
            evidence_status=EvidenceStatus.OBSERVED,
            derivation_method="test",
            relevance_category=FactRelevanceCategory.OPENING,
        )


def test_evidence_integrity_validator_filters_bad_events_post_decision_future_and_missing_caps() -> None:
    caps = DataCapability(
        ordered_kills=CapabilityStatus.VERIFIED,
        reliable_player_identities=CapabilityStatus.VERIFIED,
        reliable_alive_states=CapabilityStatus.VERIFIED,
        reliable_timestamps=CapabilityStatus.MISSING,
    )
    events = [
        _ev(0, "ev:r1:0", CanonicalEventType.KILL, actor="a1", target="b1"),
        _ev(1, "ev:r1:1", CanonicalEventType.KILL, actor="a2", target="b2"),
        _ev(2, "ev:r1:decided", CanonicalEventType.ROUND_DECIDED, actor=None, target=None),
        _ev(3, "ev:r1:post", CanonicalEventType.KILL, cat=EventCategory.POST_DECISION, actor="b3", target="a1"),
    ]
    rnd = Round(
        round_id="r:1",
        round_number=1,
        map_id="m:1",
        attacking_team_id="team_a",
        defending_team_id="team_b",
        winner_team_id="team_a",
        events=events,
        capabilities=caps,
    )
    rs = reconstruct_round_state(
        rnd,
        player_teams={"a1": "team_a", "a2": "team_a", "b1": "team_b", "b2": "team_b", "b3": "team_b"},
        team_a_id="team_a",
        team_b_id="team_b",
    )

    valid_fact = ContextualFact(
        fact_id="f_ok",
        round_id="r:1",
        fact_type=FactType.UNANSWERED_ELIMINATION_SEQUENCE,
        subject_team_id="team_a",
        payload=UnansweredEliminationSequencePayload(
            team_id="team_a",
            elimination_count=2,
            killer_ids=["a1", "a2"],
            victim_ids=["b1", "b2"],
            duration_seconds=None,
        ),
        supporting_event_ids=["ev:r1:0", "ev:r1:1"],
        required_capabilities=["ordered_kills", "reliable_alive_states"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.UNANSWERED_RUN,
    )

    # Optional timestamp field populated without VERIFIED reliable_timestamps
    bad_ts_fact = ContextualFact(
        fact_id="f_bad_ts",
        round_id="r:1",
        fact_type=FactType.UNANSWERED_ELIMINATION_SEQUENCE,
        subject_team_id="team_a",
        payload=UnansweredEliminationSequencePayload(
            team_id="team_a",
            elimination_count=2,
            killer_ids=["a1", "a2"],
            victim_ids=["b1", "b2"],
            duration_seconds=2.0,
        ),
        supporting_event_ids=["ev:r1:0", "ev:r1:1"],
        required_capabilities=["ordered_kills", "reliable_alive_states"],
        optional_capabilities_used=["reliable_timestamps"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.UNANSWERED_RUN,
    )

    # Cites post-decision event
    bad_post_fact = ContextualFact(
        fact_id="f_bad_post",
        round_id="r:1",
        fact_type=FactType.OPENING_KILL,
        subject_team_id="team_b",
        payload=OpeningKillPayload(
            killer_id="b3",
            killer_team_id="team_b",
            victim_id="a1",
            victim_team_id="team_a",
            opening_team_won=False,
            opening_lead_lost=True,
        ),
        supporting_event_ids=["ev:r1:post"],
        required_capabilities=["ordered_kills", "reliable_player_identities"],
        evidence_status=EvidenceStatus.OBSERVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.OPENING,
    )

    # Future-round leakage via supporting_data_paths & round_id mismatch
    bad_future_fact = ContextualFact(
        fact_id="f_bad_future",
        round_id="r:99",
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
        supporting_event_ids=["ev:r99:0"],
        supporting_data_paths=["round:r:99.team_equipment.team_a"],
        required_capabilities=["ordered_kills", "reliable_player_identities"],
        evidence_status=EvidenceStatus.OBSERVED,
        derivation_method="test",
        relevance_category=FactRelevanceCategory.OPENING,
    )

    # Unknown legacy capability string ("timestamps" instead of "reliable_timestamps") rejected
    bad_cap_name = valid_fact.model_copy(
        update={
            "fact_id": "f_bad_cap",
            "required_capabilities": ["ordered_kills", "timestamps"],
        }
    )

    valid, summary = validate_facts_integrity(
        [valid_fact, bad_ts_fact, bad_post_fact, bad_future_fact, bad_cap_name],
        canonical_round=rnd,
        round_state=rs,
        allowed_team_ids={"team_a", "team_b"},
    )
    assert [f.fact_id for f in valid] == ["f_ok"]
    assert summary.rejected_fact_count == 4
    assert summary.verified_single_round_scope is False
    assert summary.verified_no_post_decision_events is False
    assert summary.verified_no_future_round_references is False
    assert summary.verified_capabilities_satisfied is False
