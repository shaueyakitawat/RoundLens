"""Deterministic chronological round-state reconstruction engine."""

from __future__ import annotations

from app.schemas.capabilities import DataQualityIssue, IssueSeverity
from app.schemas.events import CanonicalEventType, EventCategory
from app.schemas.round import Round
from app.schemas.state import (
    PlayerLifeState,
    RoundState,
    SpikeObjectiveState,
    StateQuality,
    StateSnapshot,
)

from .life_state import LifeStateTracker
from .objective_state import ObjectiveStateTracker


def reconstruct_round_state(
    canonical_round: Round,
    *,
    player_teams: dict[str, str],
    team_a_id: str,
    team_b_id: str,
    unknown_player_ids: set[str] | None = None,
) -> RoundState:
    """Reconstruct ordered deterministic StateSnapshots for one canonical Round.

    Post-decision and noncompetitive cleanup events never alter competitive counts,
    objective outcomes, or winner state.
    """
    life = LifeStateTracker(
        team_a_id=team_a_id,
        team_b_id=team_b_id,
        player_teams=player_teams,
    )
    for pid in sorted(unknown_player_ids or set()):
        if pid in life.states:
            life.mark_player_unknown(pid)

    objective = ObjectiveStateTracker()
    round_issues: list[DataQualityIssue] = list(canonical_round.data_quality_issues)
    excluded_post_decision: list[str] = []

    current_phase = "ROUND_STARTING"
    round_decided = False

    a_surv, b_surv, a_act, b_act, adv = life.counts()
    alive, downed, eliminated, unknown = life.grouped_player_ids()
    initial_quality = (
        StateQuality.RELIABLE
        if life.quality == StateQuality.RELIABLE and canonical_round.is_complete
        else (StateQuality.INCOMPLETE if not canonical_round.is_complete else StateQuality.UNCERTAIN)
    )
    initial_snapshot = StateSnapshot(
        round_id=canonical_round.round_id,
        event_id=f"{canonical_round.round_id}:init",
        sequence_index=-1,
        elapsed_seconds=0.0 if any(e.elapsed_seconds is not None for e in canonical_round.events) else None,
        current_phase=current_phase,
        alive_player_ids=alive,
        downed_player_ids=downed,
        eliminated_player_ids=eliminated,
        unknown_player_ids=unknown,
        player_states=dict(life.states),
        team_a_surviving_count=a_surv,
        team_b_surviving_count=b_surv,
        team_a_active_count=a_act,
        team_b_active_count=b_act,
        numerical_advantage=adv,
        spike_status=objective.status,
        spike_site=objective.plant_site,
        attacking_team_id=canonical_round.attacking_team_id,
        defending_team_id=canonical_round.defending_team_id,
        round_decided=False,
        state_quality=initial_quality,
        data_quality_issues=[],
    )

    ordered_events = sorted(canonical_round.events, key=lambda ev: ev.sequence_index)
    snapshots: list[StateSnapshot] = []
    seen_event_ids: set[str] = set()

    for event in ordered_events:
        if event.event_id in seen_event_ids:
            round_issues.append(
                DataQualityIssue(
                    issue_code="DUPLICATE_EVENT",
                    severity=IssueSeverity.WARNING,
                    affected_round=canonical_round.round_number,
                    affected_event=event.event_id,
                    explanation=f"Duplicate event_id {event.event_id} skipped during state reconstruction",
                    affected_capabilities=["ordered_kills"],
                )
            )
            continue
        seen_event_ids.add(event.event_id)

        # Once ROUND_DECIDED occurs, freeze competitive metrics and exclude later events.
        if round_decided or event.event_category == EventCategory.POST_DECISION:
            excluded_post_decision.append(event.event_id)
            if event.event_type == CanonicalEventType.KILL:
                round_issues.append(
                    DataQualityIssue(
                        issue_code="POST_DECISION_EVENT",
                        severity=IssueSeverity.INFO,
                        affected_round=canonical_round.round_number,
                        affected_event=event.event_id,
                        explanation=f"Post-decision death ({event.weapon_name or event.source_event_type}) excluded from competitive state",
                        affected_capabilities=[],
                    )
                )
            continue

        if event.event_category == EventCategory.NONCOMPETITIVE_CLEANUP:
            continue

        event_issues: list[DataQualityIssue] = []

        if event.event_type == CanonicalEventType.ROUND_ACTIVE_START:
            current_phase = "IN_ROUND"
        elif event.event_type == CanonicalEventType.PHASE_CHANGE:
            phase_val = event.metadata.get("phase")
            if isinstance(phase_val, str) and phase_val:
                current_phase = phase_val
        elif event.event_type == CanonicalEventType.ROUND_END:
            current_phase = "ROUND_ENDING"

        event_issues.extend(life.apply_event(event, canonical_round.round_number))

        a_surv, b_surv, a_act, b_act, adv = life.counts()
        surv_map = (
            {team_a_id: a_surv, team_b_id: b_surv}
            if a_surv is not None and b_surv is not None
            else None
        )
        event_issues.extend(
            objective.apply_event(
                event,
                round_number=canonical_round.round_number,
                ending_reason=canonical_round.ending_reason,
                surviving_by_team=surv_map,
            )
        )

        if event.event_type == CanonicalEventType.ROUND_DECIDED:
            round_decided = True
            current_phase = "ROUND_ENDING"

        if event_issues:
            round_issues.extend(event_issues)

        alive, downed, eliminated, unknown = life.grouped_player_ids()
        snap_quality = StateQuality.RELIABLE
        if not canonical_round.is_complete:
            snap_quality = StateQuality.INCOMPLETE
        elif (
            life.quality != StateQuality.RELIABLE
            or objective.status == SpikeObjectiveState.UNKNOWN
            or any(i.severity == IssueSeverity.ERROR for i in event_issues)
        ):
            snap_quality = StateQuality.UNCERTAIN

        snapshots.append(
            StateSnapshot(
                round_id=canonical_round.round_id,
                event_id=event.event_id,
                sequence_index=event.sequence_index,
                elapsed_seconds=event.elapsed_seconds,
                current_phase=current_phase,
                alive_player_ids=alive,
                downed_player_ids=downed,
                eliminated_player_ids=eliminated,
                unknown_player_ids=unknown,
                player_states=dict(life.states),
                team_a_surviving_count=a_surv,
                team_b_surviving_count=b_surv,
                team_a_active_count=a_act,
                team_b_active_count=b_act,
                numerical_advantage=adv,
                spike_status=objective.status,
                spike_site=objective.plant_site,
                attacking_team_id=canonical_round.attacking_team_id,
                defending_team_id=canonical_round.defending_team_id,
                round_decided=round_decided,
                state_quality=snap_quality,
                data_quality_issues=event_issues,
            )
        )

    overall_quality = StateQuality.RELIABLE
    if not canonical_round.is_complete:
        overall_quality = StateQuality.INCOMPLETE
    elif (
        life.quality != StateQuality.RELIABLE
        or objective.status == SpikeObjectiveState.UNKNOWN
        or any(s.state_quality != StateQuality.RELIABLE for s in snapshots)
    ):
        overall_quality = StateQuality.UNCERTAIN

    return RoundState(
        round_id=canonical_round.round_id,
        team_a_id=team_a_id,
        team_b_id=team_b_id,
        initial_snapshot=initial_snapshot,
        snapshots=snapshots,
        objective_state=objective.to_record(),
        excluded_post_decision_event_ids=excluded_post_decision,
        data_quality_issues=round_issues,
        overall_state_quality=overall_quality,
    )
