"""Deterministic, capability-gated upset detection over reconstructed RoundState."""

from __future__ import annotations

from typing import Any

from app.schemas.capabilities import CapabilityStatus
from app.schemas.equipment import ValuationMethod
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.round import Round
from app.schemas.state import PlayerLifeState, RoundState, StateQuality, StateSnapshot
from app.schemas.triggers import (
    ClutchCategory,
    RoundClassification,
    TriggerEvaluationStatus,
    TriggerResult,
    TriggerType,
)

from .economy import exact_team_equipment_ratio, is_comparison_valid, team_equipment_diff, team_equipment_ratio
from .trigger_config import TriggerConfig


def _counts_for_team(
    snap: StateSnapshot,
    team_id: str,
    team_a_id: str,
    team_b_id: str,
) -> tuple[int | None, int | None]:
    """Return (surviving_count, active_count) for team_id at snap."""
    if team_id == team_a_id:
        return snap.team_a_surviving_count, snap.team_a_active_count
    if team_id == team_b_id:
        return snap.team_b_surviving_count, snap.team_b_active_count
    return None, None


def _alive_players_for_team(
    snap: StateSnapshot,
    team_id: str,
    player_teams: dict[str, str],
) -> list[str]:
    """Return sorted surviving/active player IDs belonging to team_id at snap."""
    return sorted(
        pid
        for pid, st in snap.player_states.items()
        if player_teams.get(pid) == team_id and st in (PlayerLifeState.ALIVE, PlayerLifeState.DOWNED)
    )


def _is_valid_enemy_kill(
    ev: Event,
    *,
    attacker_team_id: str,
    defender_team_id: str,
    player_teams: dict[str, str],
) -> bool:
    """True only when ev is a valid enemy kill by attacker_team_id against defender_team_id."""
    if ev.event_type != CanonicalEventType.KILL:
        return False
    if not ev.actor_player_id or not ev.target_player_id:
        return False
    if ev.actor_player_id == ev.target_player_id:
        return False
    if ev.weapon_id and str(ev.weapon_id).startswith("hazard:"):
        return False
    actor_team = ev.actor_team_id or player_teams.get(ev.actor_player_id)
    target_team = player_teams.get(ev.target_player_id)
    return actor_team == attacker_team_id and target_team == defender_team_id


def _check_life_state_eligibility(canonical_round: Round, round_state: RoundState) -> str | None:
    """Return an explicit reason if life-state triggers cannot be reliably evaluated."""
    caps = canonical_round.capabilities
    if not canonical_round.is_complete or canonical_round.winner_team_id is None:
        return "incomplete_round_or_missing_winner"
    if canonical_round.winner_team_id not in (round_state.team_a_id, round_state.team_b_id):
        return f"unknown_winner_team_identity:{canonical_round.winner_team_id}"
    if caps.verified_round_outcomes != CapabilityStatus.VERIFIED:
        return f"verified_round_outcomes_{caps.verified_round_outcomes.value.lower()}"
    if caps.ordered_kills != CapabilityStatus.VERIFIED:
        return f"ordered_kills_{caps.ordered_kills.value.lower()}"
    if caps.reliable_alive_states != CapabilityStatus.VERIFIED:
        return f"reliable_alive_states_{caps.reliable_alive_states.value.lower()}"
    if round_state.overall_state_quality != StateQuality.RELIABLE:
        codes = sorted(
            {i.issue_code for i in round_state.data_quality_issues if i.issue_code != "POST_DECISION_EVENT"}
        )
        return f"state_quality_{round_state.overall_state_quality.value.lower()}:{','.join(codes) or 'uncertain'}"
    return None


def _evaluate_advantage_reversal(
    canonical_round: Round,
    round_state: RoundState,
    *,
    player_teams: dict[str, str],
    config: TriggerConfig,
) -> TriggerResult:
    """Detect whether the eventual losing team held >= min_advantage_margin while unresolved."""
    trig_id = f"trig:{canonical_round.round_id}:{TriggerType.ADVANTAGE_REVERSAL.value}"
    blocker = _check_life_state_eligibility(canonical_round, round_state)
    if blocker:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ADVANTAGE_REVERSAL,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable=blocker,
        )

    winner_tid = canonical_round.winner_team_id
    assert winner_tid is not None
    team_a_id, team_b_id = round_state.team_a_id, round_state.team_b_id
    loser_tid = team_b_id if winner_tid == team_a_id else team_a_id

    timeline = round_state.complete_timeline()
    clean_qualifying: list[tuple[StateSnapshot, int, int, int]] = []
    downed_dependent: list[StateSnapshot] = []

    for snap in timeline:
        if snap.round_decided:
            break
        w_surv, w_act = _counts_for_team(snap, winner_tid, team_a_id, team_b_id)
        l_surv, l_act = _counts_for_team(snap, loser_tid, team_a_id, team_b_id)
        if w_surv is None or l_surv is None or w_act is None or l_act is None:
            return TriggerResult(
                trigger_id=trig_id,
                round_id=canonical_round.round_id,
                trigger_type=TriggerType.ADVANTAGE_REVERSAL,
                evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
                rule_version=config.rule_version,
                reason_for_unevaluable="missing_team_surviving_counts",
            )
        if w_surv < 1 or l_surv < 1:
            continue
        surv_margin = l_surv - w_surv
        act_margin = l_act - w_act
        if snap.downed_player_ids:
            if surv_margin >= config.min_advantage_margin or act_margin >= config.min_advantage_margin:
                downed_dependent.append(snap)
            continue
        if surv_margin >= config.min_advantage_margin:
            clean_qualifying.append((snap, l_surv, w_surv, surv_margin))

    if not clean_qualifying:
        if downed_dependent:
            return TriggerResult(
                trigger_id=trig_id,
                round_id=canonical_round.round_id,
                trigger_type=TriggerType.ADVANTAGE_REVERSAL,
                evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
                rule_version=config.rule_version,
                reason_for_unevaluable="qualifying_advantage_depends_on_downed_state",
            )
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ADVANTAGE_REVERSAL,
            evaluation_status=TriggerEvaluationStatus.NOT_TRIGGERED,
            rule_version=config.rule_version,
            relevant_team_id=winner_tid,
        )

    earliest_snap, e_loser, e_winner, e_margin = clean_qualifying[0]
    peak_snap, p_loser, p_winner, p_margin = max(clean_qualifying, key=lambda item: item[3])

    # Guard against ambiguous downed-state snapshots when locating parity restoration.
    final_snap = round_state.final_competitive_state()
    parity_restored = False
    parity_event_id: str | None = None
    for snap in timeline:
        if snap.sequence_index <= earliest_snap.sequence_index or snap.round_decided:
            continue
        if snap.downed_player_ids:
            continue
        w_s, _ = _counts_for_team(snap, winner_tid, team_a_id, team_b_id)
        l_s, _ = _counts_for_team(snap, loser_tid, team_a_id, team_b_id)
        if w_s is not None and l_s is not None and w_s >= l_s:
            parity_restored = True
            parity_event_id = snap.event_id
            break

    final_w, _ = _counts_for_team(final_snap, winner_tid, team_a_id, team_b_id)
    final_l, _ = _counts_for_team(final_snap, loser_tid, team_a_id, team_b_id)
    objective_reasons = {"DETONATE", "DETONATED", "SPIKE_DEFUSE", "DEFUSE", "DEFUSED", "TIME_EXPIRED"}
    objective_win_with_loser_alive = bool(
        final_l is not None
        and final_l > 0
        and (canonical_round.ending_reason or "").upper() in objective_reasons
    )

    decisive_evs = sorted(
        (
            ev
            for ev in canonical_round.events
            if ev.event_category == EventCategory.COMPETITIVE
            and ev.sequence_index > earliest_snap.sequence_index
            and ev.event_id not in round_state.excluded_post_decision_event_ids
            and ev.event_type
            in (
                CanonicalEventType.KILL,
                CanonicalEventType.PLAYER_REVIVED,
                CanonicalEventType.SPIKE_PLANTED,
                CanonicalEventType.SPIKE_DEFUSED,
                CanonicalEventType.SPIKE_DETONATED,
                CanonicalEventType.ROUND_DECIDED,
            )
            and (
                ev.event_type != CanonicalEventType.KILL
                or _is_valid_enemy_kill(
                    ev,
                    attacker_team_id=winner_tid,
                    defender_team_id=loser_tid,
                    player_teams=player_teams,
                )
            )
        ),
        key=lambda e: (e.sequence_index, e.event_id),
    )
    decisive_ids = [ev.event_id for ev in decisive_evs]

    return TriggerResult(
        trigger_id=trig_id,
        round_id=canonical_round.round_id,
        trigger_type=TriggerType.ADVANTAGE_REVERSAL,
        evaluation_status=TriggerEvaluationStatus.TRIGGERED,
        rule_version=config.rule_version,
        relevant_team_id=winner_tid,
        qualifying_event_id=earliest_snap.event_id,
        decisive_event_ids=decisive_ids,
        structured_trigger_details={
            "winning_team_id": winner_tid,
            "losing_team_id": loser_tid,
            "earliest_qualifying_state": {
                "event_id": earliest_snap.event_id,
                "sequence_index": earliest_snap.sequence_index,
                "loser_surviving": e_loser,
                "winner_surviving": e_winner,
                "margin": e_margin,
                "loser_player_ids": _alive_players_for_team(earliest_snap, loser_tid, player_teams),
                "winner_player_ids": _alive_players_for_team(earliest_snap, winner_tid, player_teams),
            },
            "maximum_verified_advantage": {
                "event_id": peak_snap.event_id,
                "sequence_index": peak_snap.sequence_index,
                "loser_surviving": p_loser,
                "winner_surviving": p_winner,
                "margin": p_margin,
            },
            "parity_restored": parity_restored,
            "parity_event_id": parity_event_id,
            "objective_win_with_loser_surviving": objective_win_with_loser_alive,
            "final_competitive_counts": {winner_tid: final_w, loser_tid: final_l},
            "ending_reason": canonical_round.ending_reason,
        },
    )


def _evaluate_clutch(
    canonical_round: Round,
    round_state: RoundState,
    *,
    player_teams: dict[str, str],
    config: TriggerConfig,
) -> TriggerResult:
    """Detect whether eventual winner recovered from a verified 1v2+ clutch interval."""
    trig_id = f"trig:{canonical_round.round_id}:{TriggerType.CLUTCH.value}"
    blocker = _check_life_state_eligibility(canonical_round, round_state)
    if (
        blocker
        and canonical_round.is_complete
        and canonical_round.winner_team_id in (round_state.team_a_id, round_state.team_b_id)
        and canonical_round.capabilities.verified_round_outcomes == CapabilityStatus.VERIFIED
        and canonical_round.capabilities.explicit_clutch_events == CapabilityStatus.VERIFIED
    ):
        winner_tid = canonical_round.winner_team_id
        assert winner_tid is not None
        loser_tid = round_state.team_b_id if winner_tid == round_state.team_a_id else round_state.team_a_id
        qualifying = [
            rec
            for rec in canonical_round.explicit_clutch_records
            if rec.player_team_id == winner_tid and rec.opponent_count >= config.min_clutch_opponents
        ]
        if not qualifying:
            return TriggerResult(
                trigger_id=trig_id,
                round_id=canonical_round.round_id,
                trigger_type=TriggerType.CLUTCH,
                evaluation_status=TriggerEvaluationStatus.NOT_TRIGGERED,
                rule_version=config.rule_version,
                relevant_team_id=winner_tid,
                limitations=[
                    "Evaluated from round-level explicit clutch notables; intra-round timeline unavailable."
                ],
            )
        best = max(qualifying, key=lambda r: (r.opponent_count, r.player_id))
        category = (
            ClutchCategory.OBJECTIVE_BASED
            if canonical_round.ending_reason
            in ("DETONATE", "DETONATED", "SPIKE_DEFUSE", "DEFUSE", "DEFUSED", "TIME_EXPIRED")
            else ClutchCategory.CONVENTIONAL_ELIMINATION
        )
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.TRIGGERED,
            rule_version=config.rule_version,
            relevant_team_id=winner_tid,
            limitations=[
                "Evaluated from round-level explicit clutch notables; pre/post-clutch kill timing unavailable."
            ],
            structured_trigger_details={
                "explicit_source_clutch": True,
                "clutch_player_id": best.player_id,
                "winning_team_id": winner_tid,
                "losing_team_id": loser_tid,
                "opponent_count": best.opponent_count,
                "initial_opponent_count": best.opponent_count,
                "remaining_opponent_ids": list(best.opponent_ids),
                "starting_objective_state": "UNKNOWN",
                "clutch_category": category.value,
                "subsequent_clutch_player_kills": 0,
                "objective_interaction_count": 0,
                "earlier_winner_resurrection_or_recovery": False,
                "ending_reason": canonical_round.ending_reason,
            },
        )
    if blocker:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable=blocker,
        )

    winner_tid = canonical_round.winner_team_id
    assert winner_tid is not None
    team_a_id, team_b_id = round_state.team_a_id, round_state.team_b_id
    loser_tid = team_b_id if winner_tid == team_a_id else team_a_id

    timeline = round_state.complete_timeline()

    # Segment contiguous clean 1v2+ intervals (separated if winner recovers to >=2 alive via revive
    # or hits ambiguous downed-state gaps).
    intervals: list[list[tuple[StateSnapshot, int, str]]] = []
    cur_interval: list[tuple[StateSnapshot, int, str]] = []
    downed_1vx: list[StateSnapshot] = []
    identity_error = False

    for snap in timeline:
        if snap.round_decided:
            break
        w_surv, w_act = _counts_for_team(snap, winner_tid, team_a_id, team_b_id)
        l_surv, l_act = _counts_for_team(snap, loser_tid, team_a_id, team_b_id)
        if w_surv is None or l_surv is None or w_act is None or l_act is None:
            if cur_interval:
                intervals.append(cur_interval)
                cur_interval = []
            continue
        if snap.downed_player_ids:
            if w_act == 1 and l_act >= config.min_clutch_opponents:
                downed_1vx.append(snap)
            if cur_interval:
                intervals.append(cur_interval)
                cur_interval = []
            continue
        if w_surv == 1 and l_surv >= config.min_clutch_opponents:
            solo = _alive_players_for_team(snap, winner_tid, player_teams)
            if len(solo) != 1:
                identity_error = True
                if cur_interval:
                    intervals.append(cur_interval)
                    cur_interval = []
                continue
            cur_pid = solo[0]
            if cur_interval and cur_interval[-1][2] != cur_pid:
                # Clutch solo survivor identity changed cleanly across intervals.
                intervals.append(cur_interval)
                cur_interval = [(snap, l_surv, cur_pid)]
            else:
                cur_interval.append((snap, l_surv, cur_pid))
        else:
            if cur_interval:
                intervals.append(cur_interval)
                cur_interval = []
    if cur_interval:
        intervals.append(cur_interval)

    if identity_error and not intervals:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable="clutch_player_identity_not_unique",
        )

    if not intervals:
        if downed_1vx:
            return TriggerResult(
                trigger_id=trig_id,
                round_id=canonical_round.round_id,
                trigger_type=TriggerType.CLUTCH,
                evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
                rule_version=config.rule_version,
                reason_for_unevaluable="ambiguous_downed_state_during_clutch_interval",
            )
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.NOT_TRIGGERED,
            rule_version=config.rule_version,
            relevant_team_id=winner_tid,
        )

    comp_events = [
        ev
        for ev in sorted(canonical_round.events, key=lambda e: (e.sequence_index, e.event_id))
        if ev.event_category == EventCategory.COMPETITIVE
        and ev.event_id not in round_state.excluded_post_decision_event_ids
    ]

    # Inspect candidate intervals in chronological order; reject intervals broken by a
    # teammate revival/recovery with material participation, while allowing genuine
    # post-resurrection solo clutch intervals if a later 1v2+ interval holds through victory.
    chosen_interval: list[tuple[StateSnapshot, int, str]] | None = None
    suppressed_notes: list[str] = []

    for idx, interval in enumerate(intervals):
        start_snap, start_opp, c_pid = interval[0]
        next_interval_seq = (
            intervals[idx + 1][0][0].sequence_index if idx + 1 < len(intervals) else None
        )
        post_events = [
            ev
            for ev in comp_events
            if ev.sequence_index > start_snap.sequence_index
            and (next_interval_seq is None or ev.sequence_index < next_interval_seq)
        ]
        restored = {
            ev.target_player_id
            for ev in comp_events
            if ev.sequence_index > start_snap.sequence_index
            and ev.event_type in (CanonicalEventType.PLAYER_REVIVED, CanonicalEventType.PLAYER_RECOVERED)
            and ev.target_player_id
            and player_teams.get(ev.target_player_id) == winner_tid
            and ev.target_player_id != c_pid
        }
        teammate_participated = bool(
            restored
            and any(
                ev.actor_player_id in restored
                and ev.event_type
                in (
                    CanonicalEventType.KILL,
                    CanonicalEventType.SPIKE_PLANTED,
                    CanonicalEventType.SPIKE_DEFUSED,
                    CanonicalEventType.SPIKE_DEFUSE_STARTED,
                    CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT,
                )
                for ev in comp_events
                if ev.sequence_index > start_snap.sequence_index
            )
        )
        if teammate_participated:
            suppressed_notes.append(
                f"1v{start_opp} interval by {c_pid} preceded teammate restoration "
                f"({','.join(sorted(restored))}) who materially participated; solo clutch suppressed"
            )
            continue

        # Also ignore any interval before a later non-recovery gap if another teammate was still dead
        # and revived; wait — if no teammate participated after start_snap, keep this valid interval.
        chosen_interval = interval
        break

    if chosen_interval is None:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.CLUTCH,
            evaluation_status=TriggerEvaluationStatus.NOT_TRIGGERED,
            rule_version=config.rule_version,
            relevant_team_id=winner_tid,
            limitations=suppressed_notes,
            structured_trigger_details={
                "clutch_category": ClutchCategory.RECOVERY_ASSISTED.value,
                "suppressed_solo_clutch": True,
            },
        )

    start_snap, start_opponents, clutch_player_id = chosen_interval[0]
    peak_snap, max_opponents, _ = max(chosen_interval, key=lambda item: item[1])
    opponent_ids = _alive_players_for_team(start_snap, loser_tid, player_teams)

    post_clutch_events = [ev for ev in comp_events if ev.sequence_index > start_snap.sequence_index]
    clutch_kill_evs = [
        ev
        for ev in post_clutch_events
        if _is_valid_enemy_kill(
            ev,
            attacker_team_id=winner_tid,
            defender_team_id=loser_tid,
            player_teams=player_teams,
        )
        and ev.actor_player_id == clutch_player_id
    ]
    objective_evs = [
        ev
        for ev in post_clutch_events
        if ev.event_type
        in (
            CanonicalEventType.SPIKE_PLANTED,
            CanonicalEventType.SPIKE_DEFUSE_STARTED,
            CanonicalEventType.SPIKE_DEFUSE_STOPPED,
            CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT,
            CanonicalEventType.SPIKE_DEFUSED,
            CanonicalEventType.SPIKE_DETONATED,
        )
    ]

    any_winner_res_or_recov = any(
        ev.event_type in (CanonicalEventType.PLAYER_REVIVED, CanonicalEventType.PLAYER_RECOVERED)
        and ev.target_player_id
        and player_teams.get(ev.target_player_id) == winner_tid
        for ev in comp_events
    )

    if canonical_round.ending_reason in ("DETONATE", "DETONATED", "SPIKE_DEFUSE", "DEFUSE", "DEFUSED", "TIME_EXPIRED"):
        category = ClutchCategory.OBJECTIVE_BASED
    else:
        category = ClutchCategory.CONVENTIONAL_ELIMINATION

    final_snap = round_state.final_competitive_state()
    final_w, _ = _counts_for_team(final_snap, winner_tid, team_a_id, team_b_id)
    final_l, _ = _counts_for_team(final_snap, loser_tid, team_a_id, team_b_id)

    decided_evs = [ev for ev in post_clutch_events if ev.event_type == CanonicalEventType.ROUND_DECIDED]
    decisive_evs_sorted = sorted(
        [*clutch_kill_evs, *objective_evs, *decided_evs],
        key=lambda e: (e.sequence_index, e.event_id),
    )
    decisive_ids = [ev.event_id for ev in decisive_evs_sorted]

    return TriggerResult(
        trigger_id=trig_id,
        round_id=canonical_round.round_id,
        trigger_type=TriggerType.CLUTCH,
        evaluation_status=TriggerEvaluationStatus.TRIGGERED,
        rule_version=config.rule_version,
        relevant_team_id=winner_tid,
        qualifying_event_id=start_snap.event_id,
        decisive_event_ids=decisive_ids,
        limitations=suppressed_notes,
        structured_trigger_details={
            "clutch_player_id": clutch_player_id,
            "winning_team_id": winner_tid,
            "losing_team_id": loser_tid,
            "opponent_count": max_opponents,
            "initial_opponent_count": start_opponents,
            "max_opponent_state_event_id": peak_snap.event_id,
            "remaining_opponent_ids": opponent_ids,
            "starting_objective_state": start_snap.spike_status.value,
            "clutch_category": category.value,
            "subsequent_clutch_player_kills": len(clutch_kill_evs),
            "objective_interaction_count": len(objective_evs),
            "earlier_winner_resurrection_or_recovery": any_winner_res_or_recov,
            "final_competitive_counts": {winner_tid: final_w, loser_tid: final_l},
            "ending_reason": canonical_round.ending_reason,
        },
    )


def _evaluate_economy_upset(
    canonical_round: Round,
    round_state: RoundState,
    *,
    player_teams: dict[str, str],
    config: TriggerConfig,
) -> TriggerResult:
    """Detect whether winner started with <= max_winner_equipment_ratio of loser's equipment."""
    trig_id = f"trig:{canonical_round.round_id}:{TriggerType.ECONOMY_UPSET.value}"
    caps = canonical_round.capabilities
    if not canonical_round.is_complete or canonical_round.winner_team_id is None:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable="incomplete_round_or_missing_winner",
        )
    if canonical_round.winner_team_id not in (round_state.team_a_id, round_state.team_b_id):
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable=f"unknown_winner_team_identity:{canonical_round.winner_team_id}",
        )
    if caps.verified_round_outcomes != CapabilityStatus.VERIFIED:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable=f"verified_round_outcomes_{caps.verified_round_outcomes.value.lower()}",
        )

    equip_cap = caps.starting_team_equipment_values
    if equip_cap not in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL):
        incomp = [i.explanation for i in canonical_round.data_quality_issues if i.issue_code == "INCOMPLETE_LOADOUT"]
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable=(
                f"starting_team_equipment_values_{equip_cap.value.lower()}"
                + (f": {incomp[0]}" if incomp else "")
            ),
        )

    winner_tid = canonical_round.winner_team_id
    team_a_id, team_b_id = round_state.team_a_id, round_state.team_b_id
    loser_tid = team_b_id if winner_tid == team_a_id else team_a_id

    winner_eq = canonical_round.team_equipment.get(winner_tid)
    loser_eq = canonical_round.team_equipment.get(loser_tid)
    if not is_comparison_valid(winner_eq, loser_eq):
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable="equipment_comparison_ineligible",
        )

    exact_ratio = exact_team_equipment_ratio(winner_eq, loser_eq)
    ratio = team_equipment_ratio(winner_eq, loser_eq)
    if exact_ratio is None or ratio is None:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.UNEVALUABLE,
            rule_version=config.rule_version,
            reason_for_unevaluable="zero_or_invalid_loser_equipment_denominator",
        )

    assert winner_eq is not None and loser_eq is not None
    assert winner_eq.equipment_value is not None and loser_eq.equipment_value is not None
    diff = team_equipment_diff(winner_eq, loser_eq)
    pct_diff = round(((loser_eq.equipment_value - winner_eq.equipment_value) / loser_eq.equipment_value) * 100.0, 2)

    is_source_loadout = winner_eq.valuation_method == ValuationMethod.SOURCE_LOADOUT_VALUE
    limitations = (
        ["Team loadout totals reflect source-published round values; per-player weapons unavailable."]
        if is_source_loadout
        else ["Utility/ability costs excluded from DERIVED_WEAPON_PLUS_ARMOR."]
    )
    if equip_cap == CapabilityStatus.PARTIAL:
        limitations.append("Loadout valuation is partial (damaged armor or buy-phase fallback snapshot).")

    triggered = exact_ratio <= config.max_winner_equipment_ratio
    if not triggered:
        return TriggerResult(
            trigger_id=trig_id,
            round_id=canonical_round.round_id,
            trigger_type=TriggerType.ECONOMY_UPSET,
            evaluation_status=TriggerEvaluationStatus.NOT_TRIGGERED,
            rule_version=config.rule_version,
            relevant_team_id=winner_tid,
            limitations=limitations,
        )

    # Preserve unknown primary weapons as None instead of guessing "Classic".
    winner_primaries = [
        lo.primary_weapon_name
        for lo in canonical_round.start_loadouts
        if lo.team_id == winner_tid
    ]
    loser_primaries = [
        lo.primary_weapon_name
        for lo in canonical_round.start_loadouts
        if lo.team_id == loser_tid
    ]
    decisive_evs = sorted(
        (
            ev
            for ev in canonical_round.events
            if ev.event_category == EventCategory.COMPETITIVE
            and ev.event_id not in round_state.excluded_post_decision_event_ids
            and (
                ev.event_type in (CanonicalEventType.SPIKE_PLANTED, CanonicalEventType.ROUND_DECIDED)
                or _is_valid_enemy_kill(
                    ev,
                    attacker_team_id=winner_tid,
                    defender_team_id=loser_tid,
                    player_teams=player_teams,
                )
            )
        ),
        key=lambda e: (e.sequence_index, e.event_id),
    )
    decisive_ids = [ev.event_id for ev in decisive_evs]

    return TriggerResult(
        trigger_id=trig_id,
        round_id=canonical_round.round_id,
        trigger_type=TriggerType.ECONOMY_UPSET,
        evaluation_status=TriggerEvaluationStatus.TRIGGERED,
        rule_version=config.rule_version,
        relevant_team_id=winner_tid,
        decisive_event_ids=decisive_ids,
        limitations=limitations,
        structured_trigger_details={
            "winning_team_id": winner_tid,
            "losing_team_id": loser_tid,
            "winner_equipment_value": winner_eq.equipment_value,
            "loser_equipment_value": loser_eq.equipment_value,
            "equipment_value_difference": diff,
            "equipment_ratio": ratio,
            "percentage_disadvantage": pct_diff,
            "valuation_method": winner_eq.valuation_method.value,
            "utility_excluded": not is_source_loadout,
            "damaged_armor_uncertainty": equip_cap == CapabilityStatus.PARTIAL,
            "winner_starting_weapons": winner_primaries,
            "loser_starting_weapons": loser_primaries,
        },
    )


def evaluate_round_triggers(
    canonical_round: Round,
    round_state: RoundState,
    *,
    player_teams: dict[str, str],
    config: TriggerConfig | None = None,
) -> tuple[list[TriggerResult], RoundClassification, TriggerType | None, bool]:
    """Independently evaluate all enabled upset triggers and classify the round."""
    cfg = config or TriggerConfig()
    results_by_type: dict[TriggerType, TriggerResult] = {
        TriggerType.ADVANTAGE_REVERSAL: _evaluate_advantage_reversal(
            canonical_round, round_state, player_teams=player_teams, config=cfg
        ),
        TriggerType.CLUTCH: _evaluate_clutch(
            canonical_round, round_state, player_teams=player_teams, config=cfg
        ),
        TriggerType.ECONOMY_UPSET: _evaluate_economy_upset(
            canonical_round, round_state, player_teams=player_teams, config=cfg
        ),
    }

    ordered_results = [
        results_by_type[t]
        for t in (TriggerType.ADVANTAGE_REVERSAL, TriggerType.CLUTCH, TriggerType.ECONOMY_UPSET)
    ]
    triggered_types = {
        r.trigger_type for r in ordered_results if r.evaluation_status == TriggerEvaluationStatus.TRIGGERED
    }
    has_unevaluable = any(
        r.evaluation_status == TriggerEvaluationStatus.UNEVALUABLE for r in ordered_results
    )

    if triggered_types:
        classification = RoundClassification.UPSET
        primary = next((t for t in cfg.trigger_priority if t in triggered_types), None)
        incomplete_coverage = has_unevaluable
    elif has_unevaluable:
        classification = RoundClassification.INDETERMINATE
        primary = None
        incomplete_coverage = True
    else:
        classification = RoundClassification.NORMAL
        primary = None
        incomplete_coverage = False

    return ordered_results, classification, primary, incomplete_coverage
