"""Deterministic contextual intelligence and validated typed fact extraction."""

from __future__ import annotations

from collections import defaultdict

from app.schemas.capabilities import CapabilityStatus
from app.schemas.equipment import ValuationMethod
from app.schemas.events import CanonicalEventType, Event, EventCategory
from app.schemas.facts import (
    AdvantagePeakPayload,
    AdvantageTransferredPayload,
    ClutchPerformancePayload,
    ContextualFact,
    ContextualFactPayload,
    EquipmentDisparityPayload,
    EvidenceStatus,
    FactRelevanceCategory,
    FactType,
    ObjectiveResolutionPayload,
    ObjectiveWinAgainstNumbersPayload,
    ObservedWeaponChangePayload,
    OpeningKillPayload,
    ParityRestoredPayload,
    PlayerMultiKillPayload,
    ResurrectionImpactPayload,
    SpikePlantContextPayload,
    TemporaryDownedStatePayload,
    UnansweredEliminationSequencePayload,
    UnderEquippedKillWeaponEntry,
    UnderEquippedKillWeaponsPayload,
)
from app.schemas.round import Round
from app.schemas.state import RoundState, SpikeObjectiveState, StateQuality, StateSnapshot
from app.schemas.triggers import TriggerEvaluationStatus, TriggerResult, TriggerType

from .economy import (
    PATCH_8_07_WEAPON_PRICES,
    exact_team_equipment_ratio,
    is_comparison_valid,
    team_equipment_diff,
    team_equipment_ratio,
)
from .trigger_config import TriggerConfig

NON_FIREARM_ATTRIBUTIONS = ("Ability", "Spike Explosion")


def _competitive_events(canonical_round: Round, round_state: RoundState) -> list[Event]:
    excluded = set(round_state.excluded_post_decision_event_ids)
    return [
        ev
        for ev in sorted(canonical_round.events, key=lambda e: (e.sequence_index, e.event_id))
        if ev.event_category == EventCategory.COMPETITIVE and ev.event_id not in excluded
    ]


def _eligible_kills(events: list[Event], player_teams: dict[str, str]) -> list[Event]:
    """Return competitive kills excluding self-kills, team-kills, and hazard deaths."""
    out: list[Event] = []
    for ev in events:
        if ev.event_type != CanonicalEventType.KILL:
            continue
        if not ev.actor_player_id or not ev.target_player_id:
            continue
        if ev.actor_player_id == ev.target_player_id:
            continue
        if ev.weapon_id and str(ev.weapon_id).startswith("hazard:"):
            continue
        actor_team = ev.actor_team_id or player_teams.get(ev.actor_player_id)
        target_team = player_teams.get(ev.target_player_id)
        if actor_team and target_team and actor_team == target_team:
            continue
        out.append(ev)
    return out


def _team_counts(snap: StateSnapshot | None, team_a_id: str, team_b_id: str) -> dict[str, int] | None:
    if snap is None or snap.team_a_surviving_count is None or snap.team_b_surviving_count is None:
        return None
    return {team_a_id: snap.team_a_surviving_count, team_b_id: snap.team_b_surviving_count}


def _make_fact(
    *,
    round_id: str,
    fact_type: FactType,
    ordinal: int,
    relevance_category: FactRelevanceCategory,
    evidence_status: EvidenceStatus,
    derivation_method: str,
    required_capabilities: list[str],
    optional_capabilities_used: list[str] | None = None,
    payload: ContextualFactPayload,
    supporting_event_ids: list[str] | None = None,
    supporting_state_ids: list[str] | None = None,
    supporting_data_paths: list[str] | None = None,
    subject_team_id: str | None = None,
    subject_player_id: str | None = None,
    limitations: list[str] | None = None,
) -> ContextualFact:
    return ContextualFact(
        fact_id=f"fact:{round_id}:{fact_type.value}:{ordinal:02d}",
        round_id=round_id,
        fact_type=fact_type,
        payload=payload,
        subject_team_id=subject_team_id,
        subject_player_id=subject_player_id,
        supporting_event_ids=supporting_event_ids or [],
        supporting_state_ids=supporting_state_ids or [],
        supporting_data_paths=supporting_data_paths or [],
        required_capabilities=required_capabilities,
        optional_capabilities_used=optional_capabilities_used or [],
        evidence_status=evidence_status,
        derivation_method=derivation_method,
        limitations=limitations or [],
        relevance_category=relevance_category,
    )


def extract_contextual_facts(
    canonical_round: Round,
    round_state: RoundState,
    *,
    trigger_results: list[TriggerResult],
    player_teams: dict[str, str],
    config: TriggerConfig | None = None,
) -> list[ContextualFact]:
    """Extract all supported, deterministic contextual facts for a completed round."""
    cfg = config or TriggerConfig()
    caps = canonical_round.capabilities
    round_id = canonical_round.round_id
    team_a_id, team_b_id = round_state.team_a_id, round_state.team_b_id
    winner_tid = canonical_round.winner_team_id
    loser_tid = (
        (team_b_id if winner_tid == team_a_id else team_a_id)
        if winner_tid in (team_a_id, team_b_id)
        else None
    )

    events = _competitive_events(canonical_round, round_state)
    kills = _eligible_kills(events, player_teams)
    ts_reliable = caps.reliable_timestamps == CapabilityStatus.VERIFIED
    wpn_available = caps.kill_weapons in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL)
    alive_reliable = (
        caps.reliable_alive_states == CapabilityStatus.VERIFIED
        and round_state.overall_state_quality == StateQuality.RELIABLE
    )

    facts: list[ContextualFact] = []
    trig_map = {tr.trigger_type: tr for tr in trigger_results}

    # 1. Opening-kill context
    if kills and caps.ordered_kills == CapabilityStatus.VERIFIED and caps.reliable_player_identities == CapabilityStatus.VERIFIED:
        first_kill = kills[0]
        assert first_kill.actor_player_id and first_kill.target_player_id
        k_team = first_kill.actor_team_id or player_teams.get(first_kill.actor_player_id)
        before_snap = round_state.state_before(first_kill.event_id)
        after_snap = round_state.state_after(first_kill.event_id)
        lead_lost = bool(k_team and winner_tid and k_team != winner_tid)
        resolved_wpn = first_kill.weapon_name if wpn_available else None
        opt_caps = []
        if ts_reliable and first_kill.elapsed_seconds is not None:
            opt_caps.append("reliable_timestamps")
        if resolved_wpn is not None:
            opt_caps.append("kill_weapons")
        if alive_reliable:
            opt_caps.append("reliable_alive_states")

        facts.append(
            _make_fact(
                round_id=round_id,
                fact_type=FactType.OPENING_KILL,
                ordinal=1,
                relevance_category=FactRelevanceCategory.OPENING,
                evidence_status=EvidenceStatus.OBSERVED,
                derivation_method="first_eligible_competitive_kill",
                required_capabilities=["ordered_kills", "reliable_player_identities"],
                optional_capabilities_used=opt_caps,
                subject_team_id=k_team,
                subject_player_id=first_kill.actor_player_id,
                supporting_event_ids=[first_kill.event_id],
                supporting_state_ids=[s.event_id for s in (before_snap, after_snap) if s is not None],
                payload=OpeningKillPayload(
                    killer_id=first_kill.actor_player_id,
                    killer_team_id=k_team,
                    victim_id=first_kill.target_player_id,
                    victim_team_id=player_teams.get(first_kill.target_player_id),
                    weapon_name=resolved_wpn,
                    elapsed_seconds=first_kill.elapsed_seconds if ts_reliable else None,
                    alive_before=_team_counts(before_snap, team_a_id, team_b_id) if alive_reliable else None,
                    alive_after=_team_counts(after_snap, team_a_id, team_b_id) if alive_reliable else None,
                    opening_team_won=bool(k_team and winner_tid and k_team == winner_tid),
                    opening_lead_lost=lead_lost,
                ),
                limitations=(["Kill weapon unknown."] if resolved_wpn is None else []),
            )
        )

    # 2. Numerical turning points (from ADVANTAGE_REVERSAL)
    rev_trig = trig_map.get(TriggerType.ADVANTAGE_REVERSAL)
    if (
        rev_trig
        and rev_trig.evaluation_status == TriggerEvaluationStatus.TRIGGERED
        and alive_reliable
        and winner_tid
        and loser_tid
    ):
        details = rev_trig.structured_trigger_details
        peak = details["maximum_verified_advantage"]
        earliest = details["earliest_qualifying_state"]
        peak_snap = round_state.state_at(peak["event_id"])
        facts.append(
            _make_fact(
                round_id=round_id,
                fact_type=FactType.ADVANTAGE_PEAK,
                ordinal=1,
                relevance_category=FactRelevanceCategory.NUMERICAL_SWING,
                evidence_status=EvidenceStatus.DERIVED,
                derivation_method="verified_life_state_differential",
                required_capabilities=["ordered_kills", "reliable_alive_states"],
                optional_capabilities_used=(
                    ["reliable_timestamps"]
                    if (peak_snap and peak_snap.elapsed_seconds is not None and ts_reliable)
                    else []
                ),
                subject_team_id=details["losing_team_id"],
                supporting_event_ids=[earliest["event_id"], peak["event_id"]],
                supporting_state_ids=[peak["event_id"]],
                payload=AdvantagePeakPayload(
                    losing_team_id=details["losing_team_id"],
                    winning_team_id=details["winning_team_id"],
                    loser_surviving=peak["loser_surviving"],
                    winner_surviving=peak["winner_surviving"],
                    advantage_margin=peak["margin"],
                    earliest_loser_surviving=earliest["loser_surviving"],
                    earliest_winner_surviving=earliest["winner_surviving"],
                    elapsed_seconds=peak_snap.elapsed_seconds if (peak_snap and ts_reliable) else None,
                    surviving_loser_player_ids=earliest["loser_player_ids"],
                    surviving_winner_player_ids=earliest["winner_player_ids"],
                ),
            )
        )

        if details["parity_restored"] and details["parity_event_id"]:
            p_ev = next((e for e in events if e.event_id == details["parity_event_id"]), None)
            p_snap = round_state.state_after(details["parity_event_id"])
            e_snap = round_state.state_at(earliest["event_id"])
            raw_dur = (
                round(p_ev.elapsed_seconds - e_snap.elapsed_seconds, 3)
                if (
                    ts_reliable
                    and p_ev
                    and p_ev.elapsed_seconds is not None
                    and e_snap
                    and e_snap.elapsed_seconds is not None
                )
                else None
            )
            dur = raw_dur if (raw_dur is not None and raw_dur >= 0.0) else None
            facts.append(
                _make_fact(
                    round_id=round_id,
                    fact_type=FactType.PARITY_RESTORED,
                    ordinal=1,
                    relevance_category=FactRelevanceCategory.NUMERICAL_SWING,
                    evidence_status=EvidenceStatus.DERIVED,
                    derivation_method="verified_life_state_parity",
                    required_capabilities=["ordered_kills", "reliable_alive_states"],
                    optional_capabilities_used=(["reliable_timestamps"] if dur is not None else []),
                    subject_team_id=winner_tid,
                    subject_player_id=p_ev.actor_player_id if p_ev else None,
                    supporting_event_ids=[details["parity_event_id"]],
                    supporting_state_ids=[p_snap.event_id] if p_snap else [],
                    payload=ParityRestoredPayload(
                        restoring_player_id=p_ev.actor_player_id if p_ev else None,
                        alive_at_parity=_team_counts(p_snap, team_a_id, team_b_id),
                        seconds_from_earliest_advantage=dur,
                    ),
                )
            )
            # Guard against downed_player_ids when verifying advantage transfer cleanly.
            for snap in round_state.complete_timeline():
                if snap.sequence_index <= (p_snap.sequence_index if p_snap else 0) or snap.round_decided:
                    continue
                if snap.downed_player_ids:
                    continue
                if snap.team_a_surviving_count is None or snap.team_b_surviving_count is None:
                    continue
                w_c = snap.team_a_surviving_count if winner_tid == team_a_id else snap.team_b_surviving_count
                l_c = snap.team_b_surviving_count if winner_tid == team_a_id else snap.team_a_surviving_count
                if w_c > l_c:
                    t_ev = next((e for e in events if e.event_id == snap.event_id), None)
                    counts = _team_counts(snap, team_a_id, team_b_id)
                    if counts is not None:
                        facts.append(
                            _make_fact(
                                round_id=round_id,
                                fact_type=FactType.ADVANTAGE_TRANSFERRED,
                                ordinal=1,
                                relevance_category=FactRelevanceCategory.NUMERICAL_SWING,
                                evidence_status=EvidenceStatus.DERIVED,
                                derivation_method="verified_life_state_transfer",
                                required_capabilities=["ordered_kills", "reliable_alive_states"],
                                optional_capabilities_used=(
                                    ["reliable_timestamps"]
                                    if (t_ev and t_ev.elapsed_seconds is not None and ts_reliable)
                                    else []
                                ),
                                subject_team_id=winner_tid,
                                subject_player_id=t_ev.actor_player_id if t_ev else None,
                                supporting_event_ids=[snap.event_id],
                                supporting_state_ids=[snap.event_id],
                                payload=AdvantageTransferredPayload(
                                    winning_team_id=winner_tid,
                                    losing_team_id=loser_tid,
                                    transferring_player_id=t_ev.actor_player_id if t_ev else None,
                                    alive_after_transfer=counts,
                                    elapsed_seconds=(
                                        t_ev.elapsed_seconds if (t_ev and ts_reliable) else None
                                    ),
                                ),
                            )
                        )
                    break
        elif details["objective_win_with_loser_surviving"] and caps.objective_events == CapabilityStatus.VERIFIED and caps.verified_round_outcomes == CapabilityStatus.VERIFIED:
            final_snap = round_state.final_competitive_state()
            facts.append(
                _make_fact(
                    round_id=round_id,
                    fact_type=FactType.OBJECTIVE_WIN_AGAINST_NUMBERS,
                    ordinal=1,
                    relevance_category=FactRelevanceCategory.OBJECTIVE,
                    evidence_status=EvidenceStatus.DERIVED,
                    derivation_method="objective_decision_with_surviving_losers",
                    required_capabilities=[
                        "reliable_alive_states",
                        "objective_events",
                        "verified_round_outcomes",
                    ],
                    subject_team_id=winner_tid,
                    supporting_event_ids=[final_snap.event_id],
                    supporting_state_ids=[final_snap.event_id],
                    payload=ObjectiveWinAgainstNumbersPayload(
                        ending_reason=canonical_round.ending_reason,
                        final_competitive_counts=details["final_competitive_counts"],
                        parity_restored=False,
                    ),
                )
            )

    # 3. Unanswered elimination sequences & timing / answering-kill window
    if kills and alive_reliable and caps.ordered_kills == CapabilityStatus.VERIFIED:
        runs: list[tuple[str, list[Event]]] = []
        cur_team: str | None = None
        cur_run: list[Event] = []
        for k_ev in kills:
            kt = k_ev.actor_team_id or player_teams.get(k_ev.actor_player_id or "")
            if kt is None:
                continue
            if kt == cur_team:
                cur_run.append(k_ev)
            else:
                if cur_team and len(cur_run) >= 2:
                    runs.append((cur_team, cur_run))
                cur_team = kt
                cur_run = [k_ev]
        if cur_team and len(cur_run) >= 2:
            runs.append((cur_team, cur_run))

        for idx, (run_team, run_events) in enumerate(runs, start=1):
            first_ev, last_ev = run_events[0], run_events[-1]
            before_snap = round_state.state_before(first_ev.event_id)
            after_snap = round_state.state_after(last_ev.event_id)
            raw_dur = (
                round(last_ev.elapsed_seconds - first_ev.elapsed_seconds, 3)
                if (
                    ts_reliable
                    and first_ev.elapsed_seconds is not None
                    and last_ev.elapsed_seconds is not None
                )
                else None
            )
            dur = raw_dur if (raw_dur is not None and raw_dur >= 0.0) else None

            answering_status: str | None = None
            next_opposing_delta: float | None = None
            if ts_reliable and last_ev.elapsed_seconds is not None:
                next_opp = next(
                    (
                        ke
                        for ke in kills
                        if ke.sequence_index > last_ev.sequence_index
                        and (ke.actor_team_id or player_teams.get(ke.actor_player_id or "")) != run_team
                    ),
                    None,
                )
                if next_opp is None:
                    answering_status = "NO_OPPOSING_KILL_IN_ROUND"
                elif next_opp.elapsed_seconds is not None:
                    delta = round(next_opp.elapsed_seconds - last_ev.elapsed_seconds, 3)
                    next_opposing_delta = delta if delta >= 0.0 else None
                    if delta <= cfg.answering_kill_window_seconds:
                        answering_status = "OPPOSING_KILL_WITHIN_WINDOW"
                    else:
                        answering_status = "NO_OPPOSING_KILL_WITHIN_WINDOW"

            res_during = any(
                ev.event_type == CanonicalEventType.PLAYER_REVIVED
                and first_ev.sequence_index <= ev.sequence_index <= last_ev.sequence_index
                for ev in events
            )
            opt_caps = []
            if ts_reliable and (dur is not None or answering_status is not None):
                opt_caps.append("reliable_timestamps")

            facts.append(
                _make_fact(
                    round_id=round_id,
                    fact_type=FactType.UNANSWERED_ELIMINATION_SEQUENCE,
                    ordinal=idx,
                    relevance_category=FactRelevanceCategory.UNANSWERED_RUN,
                    evidence_status=EvidenceStatus.DERIVED,
                    derivation_method="competitive_state_sequence",
                    required_capabilities=["ordered_kills", "reliable_alive_states"],
                    optional_capabilities_used=opt_caps,
                    subject_team_id=run_team,
                    supporting_event_ids=[e.event_id for e in run_events],
                    supporting_state_ids=[
                        s.event_id for s in (before_snap, after_snap) if s is not None
                    ],
                    payload=UnansweredEliminationSequencePayload(
                        team_id=run_team,
                        elimination_count=len(run_events),
                        killer_ids=[e.actor_player_id or "" for e in run_events],
                        victim_ids=[e.target_player_id or "" for e in run_events],
                        weapons=[e.weapon_name if wpn_available else None for e in run_events],
                        alive_before=_team_counts(before_snap, team_a_id, team_b_id),
                        alive_after=_team_counts(after_snap, team_a_id, team_b_id),
                        duration_seconds=dur,
                        answering_kill_window_seconds=(
                            cfg.answering_kill_window_seconds if (ts_reliable and opt_caps) else None
                        ),
                        answering_kill_status=answering_status,  # type: ignore[arg-type]
                        seconds_to_next_opposing_kill=next_opposing_delta,
                        resurrection_during_sequence=res_during,
                    ),
                    limitations=(
                        ["Timestamps unavailable for duration calculation."] if dur is None else []
                    ),
                )
            )

    # 4. Individual contributions (multi-kills + clutch performance)
    if caps.ordered_kills == CapabilityStatus.VERIFIED and caps.reliable_player_identities == CapabilityStatus.VERIFIED:
        kills_by_player: dict[str, list[Event]] = defaultdict(list)
        for k_ev in kills:
            if k_ev.actor_player_id:
                kills_by_player[k_ev.actor_player_id].append(k_ev)

        mk_ord = 0
        for pid in sorted(kills_by_player):
            pkills = kills_by_player[pid]
            if len(pkills) >= 2:
                mk_ord += 1
                team_id = player_teams.get(pid)
                if not team_id:
                    continue
                raw_dur = (
                    round(pkills[-1].elapsed_seconds - pkills[0].elapsed_seconds, 3)
                    if (
                        ts_reliable
                        and pkills[0].elapsed_seconds is not None
                        and pkills[-1].elapsed_seconds is not None
                    )
                    else None
                )
                dur = raw_dur if (raw_dur is not None and raw_dur >= 0.0) else None
                facts.append(
                    _make_fact(
                        round_id=round_id,
                        fact_type=FactType.PLAYER_MULTI_KILL,
                        ordinal=mk_ord,
                        relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
                        evidence_status=EvidenceStatus.DERIVED,
                        derivation_method="player_competitive_kill_count",
                        required_capabilities=["ordered_kills", "reliable_player_identities"],
                        optional_capabilities_used=(
                            ["reliable_timestamps"] if dur is not None else []
                        ),
                        subject_team_id=team_id,
                        subject_player_id=pid,
                        supporting_event_ids=[e.event_id for e in pkills],
                        payload=PlayerMultiKillPayload(
                            player_id=pid,
                            team_id=team_id,
                            kill_count=len(pkills),
                            victim_ids=[e.target_player_id or "" for e in pkills],
                            weapons=[e.weapon_name if wpn_available else None for e in pkills],
                            span_seconds=dur,
                        ),
                    )
                )
    elif (
        caps.explicit_clutch_events == CapabilityStatus.VERIFIED
        and caps.reliable_player_identities == CapabilityStatus.VERIFIED
        and canonical_round.explicit_multikill_records
    ):
        for mk_ord, mk_rec in enumerate(
            sorted(
                canonical_round.explicit_multikill_records,
                key=lambda r: (-r.kill_count, r.player_id),
            ),
            start=1,
        ):
            facts.append(
                _make_fact(
                    round_id=round_id,
                    fact_type=FactType.PLAYER_MULTI_KILL,
                    ordinal=mk_ord,
                    relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
                    evidence_status=EvidenceStatus.OBSERVED,
                    derivation_method="explicit_source_multikill_notable",
                    required_capabilities=["explicit_clutch_events", "reliable_player_identities"],
                    subject_team_id=mk_rec.player_team_id,
                    subject_player_id=mk_rec.player_id,
                    supporting_data_paths=[f"round:{round_id}.explicit_multikills.{mk_rec.player_id}"],
                    payload=PlayerMultiKillPayload(
                        player_id=mk_rec.player_id,
                        team_id=mk_rec.player_team_id,
                        kill_count=mk_rec.kill_count,
                        victim_ids=list(mk_rec.opponent_ids),
                        weapons=[None for _ in range(mk_rec.kill_count)],
                        span_seconds=None,
                    ),
                    limitations=[
                        "Multi-kill derived from round-level notable record; kill order and timestamps unavailable."
                    ],
                )
            )

    clutch_trig = trig_map.get(TriggerType.CLUTCH)
    if clutch_trig and clutch_trig.evaluation_status == TriggerEvaluationStatus.TRIGGERED:
        cd = clutch_trig.structured_trigger_details
        is_explicit_clutch = bool(cd.get("explicit_source_clutch"))
        facts.append(
            _make_fact(
                round_id=round_id,
                fact_type=FactType.CLUTCH_PERFORMANCE,
                ordinal=1,
                relevance_category=FactRelevanceCategory.INDIVIDUAL_CONTRIBUTION,
                evidence_status=EvidenceStatus.OBSERVED if is_explicit_clutch else EvidenceStatus.DERIVED,
                derivation_method=(
                    "explicit_source_clutch_notable"
                    if is_explicit_clutch
                    else "verified_1vx_clutch_reconstruction"
                ),
                required_capabilities=(
                    ["explicit_clutch_events", "verified_round_outcomes"]
                    if is_explicit_clutch
                    else [
                        "ordered_kills",
                        "reliable_alive_states",
                        "verified_round_outcomes",
                    ]
                ),
                subject_team_id=cd["winning_team_id"],
                subject_player_id=cd["clutch_player_id"],
                supporting_event_ids=(
                    []
                    if is_explicit_clutch
                    else [
                        eid
                        for eid in [clutch_trig.qualifying_event_id, *clutch_trig.decisive_event_ids]
                        if eid and not eid.endswith(":init")
                    ]
                ),
                supporting_state_ids=(
                    []
                    if is_explicit_clutch
                    else ([clutch_trig.qualifying_event_id] if clutch_trig.qualifying_event_id else [])
                ),
                supporting_data_paths=(
                    [f"round:{round_id}.explicit_clutches"] if is_explicit_clutch else []
                ),
                limitations=(
                    [
                        "Clutch derived from round-level source notable; intra-round duel timing and alive sequence unavailable."
                    ]
                    if is_explicit_clutch
                    else []
                ),
                payload=ClutchPerformancePayload(
                    clutch_player_id=cd["clutch_player_id"],
                    winning_team_id=cd["winning_team_id"],
                    losing_team_id=cd["losing_team_id"],
                    opponent_count=cd["opponent_count"],
                    initial_opponent_count=cd["initial_opponent_count"],
                    remaining_opponent_ids=cd["remaining_opponent_ids"],
                    clutch_category=cd["clutch_category"],
                    starting_objective_state=cd["starting_objective_state"],
                    subsequent_clutch_player_kills=cd["subsequent_clutch_player_kills"],
                    objective_interaction_count=cd["objective_interaction_count"],
                    ending_reason=cd["ending_reason"],
                ),
            )
        )

    # 5. Equipment & weapon context (without assuming Classic or victim loadout matchups)
    if (
        winner_tid
        and loser_tid
        and caps.starting_team_equipment_values in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL)
    ):
        w_eq = canonical_round.team_equipment.get(winner_tid)
        l_eq = canonical_round.team_equipment.get(loser_tid)
        is_source_loadout = bool(
            w_eq is not None
            and l_eq is not None
            and w_eq.valuation_method == ValuationMethod.SOURCE_LOADOUT_VALUE
            and l_eq.valuation_method == ValuationMethod.SOURCE_LOADOUT_VALUE
        )
        loadout_gate_ok = is_source_loadout or (
            caps.individual_loadouts in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL)
        )
        if loadout_gate_ok and is_comparison_valid(w_eq, l_eq):
            exact_ratio = exact_team_equipment_ratio(w_eq, l_eq)
            ratio = team_equipment_ratio(w_eq, l_eq)
            diff = team_equipment_diff(w_eq, l_eq)
            assert w_eq is not None and l_eq is not None
            assert w_eq.equipment_value is not None and l_eq.equipment_value is not None
            damaged_armor = (
                False
                if is_source_loadout
                else any(lo.armor_category.value == "DAMAGED_HEAVY" for lo in canonical_round.start_loadouts)
            )
            eq_limitations = (
                ["Aggregate team loadout totals reported by source; per-player starting weapons unavailable."]
                if is_source_loadout
                else ["Utility/ability costs excluded from DERIVED_WEAPON_PLUS_ARMOR."]
            )
            if damaged_armor:
                eq_limitations.append(
                    "At least one loadout carried damaged Heavy armor (>25 shield) priced nominally at 1000."
                )
            if canonical_round.snapshot_selection_method == "fallback_last_round_starting_snapshot":
                eq_limitations.append(
                    "Derived from earlier buy-phase fallback snapshot; late purchases/drops are not guaranteed."
                )

            if exact_ratio is not None and ratio is not None and (exact_ratio <= cfg.max_winner_equipment_ratio or abs(diff or 0) >= 4000):
                facts.append(
                    _make_fact(
                        round_id=round_id,
                        fact_type=FactType.EQUIPMENT_DISPARITY,
                        ordinal=1,
                        relevance_category=FactRelevanceCategory.EQUIPMENT_WEAPON,
                        evidence_status=EvidenceStatus.OBSERVED if is_source_loadout else EvidenceStatus.DERIVED,
                        derivation_method=(
                            "source_reported_team_loadout_comparison"
                            if is_source_loadout
                            else "starting_weapon_plus_armor_comparison"
                        ),
                        required_capabilities=(
                            ["starting_team_equipment_values"]
                            if is_source_loadout
                            else ["starting_team_equipment_values", "individual_loadouts"]
                        ),
                        subject_team_id=winner_tid,
                        supporting_data_paths=[
                            f"round:{round_id}.team_equipment.{winner_tid}",
                            f"round:{round_id}.team_equipment.{loser_tid}",
                        ],
                        payload=EquipmentDisparityPayload(
                            winning_team_id=winner_tid,
                            losing_team_id=loser_tid,
                            winner_equipment_value=w_eq.equipment_value,
                            loser_equipment_value=l_eq.equipment_value,
                            equipment_ratio=ratio,
                            equipment_value_difference=diff if diff is not None else (w_eq.equipment_value - l_eq.equipment_value),
                            valuation_method="SOURCE_LOADOUT_VALUE" if is_source_loadout else "DERIVED_WEAPON_PLUS_ARMOR",
                            utility_excluded=not is_source_loadout,
                            winner_starting_weapons=(
                                []
                                if is_source_loadout
                                else [
                                    lo.primary_weapon_name
                                    for lo in canonical_round.start_loadouts
                                    if lo.team_id == winner_tid
                                ]
                            ),
                            loser_starting_weapons=(
                                []
                                if is_source_loadout
                                else [
                                    lo.primary_weapon_name
                                    for lo in canonical_round.start_loadouts
                                    if lo.team_id == loser_tid
                                ]
                            ),
                            damaged_armor_uncertainty=damaged_armor,
                        ),
                        limitations=eq_limitations,
                    )
                )

            # Lower-equipped winner kill weapons with verified individual weapon price checks
            if diff is not None and diff < 0 and caps.ordered_kills == CapabilityStatus.VERIFIED:
                w_kills = [
                    ke
                    for ke in kills
                    if (ke.actor_team_id or player_teams.get(ke.actor_player_id or "")) == winner_tid
                ]
                if w_kills:
                    entries: list[UnderEquippedKillWeaponEntry] = []
                    priced_cnt = 0
                    unknown_cnt = 0

                    for ke in w_kills:
                        w_name = ke.weapon_name if wpn_available else None
                        w_price = PATCH_8_07_WEAPON_PRICES.get(w_name) if w_name else None
                        if w_price is not None:
                            priced_cnt += 1
                        elif w_name is None:
                            unknown_cnt += 1

                        entries.append(
                            UnderEquippedKillWeaponEntry(
                                event_id=ke.event_id,
                                killer_id=ke.actor_player_id or "",
                                victim_id=ke.target_player_id or "",
                                weapon_name=w_name,
                                weapon_price=w_price,
                            )
                        )

                    weap_opt = ["kill_weapons"] if any(e.weapon_name is not None for e in entries) else []
                    wpn_limitations = [
                        "Individual opponent held weapons at the time of each duel are unavailable from starting-loadout snapshots."
                    ]
                    if unknown_cnt > 0:
                        wpn_limitations.append("At least one kill weapon could not be resolved from GUID.")
                    facts.append(
                        _make_fact(
                            round_id=round_id,
                            fact_type=FactType.UNDER_EQUIPPED_KILL_WEAPONS,
                            ordinal=1,
                            relevance_category=FactRelevanceCategory.EQUIPMENT_WEAPON,
                            evidence_status=EvidenceStatus.OBSERVED,
                            derivation_method="winner_kill_weapons_while_under_equipped",
                            required_capabilities=["ordered_kills", "starting_team_equipment_values"],
                            optional_capabilities_used=weap_opt,
                            subject_team_id=winner_tid,
                            supporting_event_ids=[ke.event_id for ke in w_kills],
                            payload=UnderEquippedKillWeaponsPayload(
                                team_id=winner_tid,
                                kill_weapons=entries,
                                unknown_weapon_count=unknown_cnt,
                                verified_priced_kill_count=priced_cnt,
                                team_equipment_disparity_verified=True,
                                opponent_held_weapon_unavailable=True,
                            ),
                            limitations=wpn_limitations,
                        )
                    )

    # Observed weapon change (strictly unobserved acquisition provenance)
    if wpn_available and caps.individual_loadouts in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL):
        loadouts_by_player = {lo.player_id: lo for lo in canonical_round.start_loadouts}
        wc_ord = 0
        for ke in kills:
            pid = ke.actor_player_id
            wname = ke.weapon_name
            if not pid or not wname or any(wname.startswith(p) for p in NON_FIREARM_ATTRIBUTIONS):
                continue
            lo = loadouts_by_player.get(pid)
            if lo and lo.starting_weapons and wname not in lo.starting_weapons:
                wc_ord += 1
                facts.append(
                    _make_fact(
                        round_id=round_id,
                        fact_type=FactType.OBSERVED_WEAPON_CHANGE,
                        ordinal=wc_ord,
                        relevance_category=FactRelevanceCategory.EQUIPMENT_WEAPON,
                        evidence_status=EvidenceStatus.OBSERVED,
                        derivation_method="kill_weapon_differs_from_starting_inventory",
                        required_capabilities=["individual_loadouts", "kill_weapons"],
                        subject_team_id=player_teams.get(pid),
                        subject_player_id=pid,
                        supporting_event_ids=[ke.event_id],
                        supporting_data_paths=[f"round:{round_id}.start_loadouts.{pid}"],
                        payload=ObservedWeaponChangePayload(
                            player_id=pid,
                            starting_weapons=lo.starting_weapons,
                            observed_kill_weapon=wname,
                            acquisition_provenance="UNOBSERVED",
                        ),
                        limitations=[
                            "Weapon acquisition location and previous owner are not recorded in kill log."
                        ],
                    )
                )

    # 6. Objective context
    obj = round_state.objective_state
    if obj.plant_event_id and caps.objective_events == CapabilityStatus.VERIFIED:
        plant_ev = next((e for e in events if e.event_id == obj.plant_event_id), None)
        opt_caps = []
        if ts_reliable and obj.plant_elapsed_seconds is not None:
            opt_caps.append("reliable_timestamps")
        if alive_reliable and obj.surviving_counts_at_plant is not None:
            opt_caps.append("reliable_alive_states")
        facts.append(
            _make_fact(
                round_id=round_id,
                fact_type=FactType.SPIKE_PLANT_CONTEXT,
                ordinal=1,
                relevance_category=FactRelevanceCategory.OBJECTIVE,
                evidence_status=EvidenceStatus.OBSERVED,
                derivation_method="verified_spike_plant_event",
                required_capabilities=["objective_events"],
                optional_capabilities_used=opt_caps,
                subject_team_id=canonical_round.attacking_team_id,
                subject_player_id=plant_ev.actor_player_id if plant_ev else None,
                supporting_event_ids=[obj.plant_event_id],
                supporting_state_ids=[obj.plant_event_id],
                payload=SpikePlantContextPayload(
                    planting_team_id=canonical_round.attacking_team_id,
                    planter_id=plant_ev.actor_player_id if plant_ev else None,
                    spike_site=obj.plant_site,
                    elapsed_seconds=obj.plant_elapsed_seconds if ts_reliable else None,
                    surviving_counts_at_plant=obj.surviving_counts_at_plant if alive_reliable else None,
                ),
            )
        )

    defuse_starts = [e for e in events if e.event_type == CanonicalEventType.SPIKE_DEFUSE_STARTED]
    defuse_stops = [e for e in events if e.event_type == CanonicalEventType.SPIKE_DEFUSE_STOPPED]
    defuse_ckpts = [e for e in events if e.event_type == CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT]
    if (
        caps.objective_events == CapabilityStatus.VERIFIED
        and caps.verified_round_outcomes == CapabilityStatus.VERIFIED
        and (defuse_starts or obj.status in (SpikeObjectiveState.DEFUSED, SpikeObjectiveState.DETONATED))
        and obj.supporting_event_ids
    ):
        remaining_at_dec: float | None = None
        if (
            ts_reliable
            and obj.plant_elapsed_seconds is not None
            and obj.status == SpikeObjectiveState.DETONATED
            and obj.detonation_elapsed_seconds is not None
            and defuse_starts
            and defuse_starts[-1].elapsed_seconds is not None
        ):
            remaining_at_dec = round(
                cfg.spike_detonation_seconds
                - (defuse_starts[-1].elapsed_seconds - obj.plant_elapsed_seconds),
                3,
            )

        p_to_det = (
            round(obj.detonation_elapsed_seconds - obj.plant_elapsed_seconds, 3)
            if (
                ts_reliable
                and obj.detonation_elapsed_seconds is not None
                and obj.plant_elapsed_seconds is not None
            )
            else None
        )
        p_to_def = (
            round(obj.defused_elapsed_seconds - obj.plant_elapsed_seconds, 3)
            if (
                ts_reliable
                and obj.defused_elapsed_seconds is not None
                and obj.plant_elapsed_seconds is not None
            )
            else None
        )
        if p_to_det is not None and p_to_det < 0:
            p_to_det = None
        if p_to_def is not None and p_to_def < 0:
            p_to_def = None

        opt_caps = []
        if ts_reliable and (p_to_det is not None or p_to_def is not None or remaining_at_dec is not None):
            opt_caps.append("reliable_timestamps")

        facts.append(
            _make_fact(
                round_id=round_id,
                fact_type=FactType.OBJECTIVE_RESOLUTION,
                ordinal=1,
                relevance_category=FactRelevanceCategory.OBJECTIVE,
                evidence_status=EvidenceStatus.DERIVED if obj.is_derived else EvidenceStatus.OBSERVED,
                derivation_method="objective_state_machine",
                required_capabilities=["objective_events", "verified_round_outcomes"],
                optional_capabilities_used=opt_caps,
                subject_team_id=winner_tid,
                supporting_event_ids=sorted(set(obj.supporting_event_ids)),
                payload=ObjectiveResolutionPayload(
                    objective_status=obj.status.value,
                    ending_reason=canonical_round.ending_reason,
                    is_derived=obj.is_derived,
                    defuse_attempts=len(defuse_starts),
                    defuse_interruptions=len(defuse_stops),
                    defuse_checkpoints=len(defuse_ckpts),
                    plant_to_detonation_seconds=p_to_det,
                    plant_to_defuse_seconds=p_to_def,
                    estimated_seconds_remaining_at_final_defuse_start=remaining_at_dec,
                ),
            )
        )
    elif (
        winner_tid
        and caps.objective_events == CapabilityStatus.PARTIAL
        and caps.verified_round_outcomes == CapabilityStatus.VERIFIED
        and canonical_round.ending_reason in ("DEFUSE", "DETONATED")
    ):
        obj_status = "DEFUSED" if canonical_round.ending_reason == "DEFUSE" else "DETONATED"
        facts.append(
            _make_fact(
                round_id=round_id,
                fact_type=FactType.OBJECTIVE_RESOLUTION,
                ordinal=1,
                relevance_category=FactRelevanceCategory.OBJECTIVE,
                evidence_status=EvidenceStatus.OBSERVED,
                derivation_method="objective_round_outcome_only",
                required_capabilities=["objective_events", "verified_round_outcomes"],
                subject_team_id=winner_tid,
                supporting_data_paths=[f"round:{round_id}.outcome"],
                limitations=[
                    "Objective resolution recorded at round level only; plant/defuse timings and intermediate attempts unavailable."
                ],
                payload=ObjectiveResolutionPayload(
                    objective_status=obj_status,
                    ending_reason=canonical_round.ending_reason,
                    is_derived=False,
                    defuse_attempts=0,
                    defuse_interruptions=0,
                    defuse_checkpoints=0,
                    plant_to_detonation_seconds=None,
                    plant_to_defuse_seconds=None,
                    estimated_seconds_remaining_at_final_defuse_start=None,
                ),
            )
        )

    # 7. Resurrection and temporary downed-state context
    if caps.resurrection_handling == CapabilityStatus.VERIFIED and alive_reliable:
        rev_ord = 0
        for ev in events:
            if ev.event_type == CanonicalEventType.PLAYER_REVIVED and ev.target_player_id:
                rev_ord += 1
                revived_pid = ev.target_player_id
                before_snap = round_state.state_before(ev.event_id)
                after_snap = round_state.state_after(ev.event_id)
                sub_kills = [
                    ke.event_id
                    for ke in kills
                    if ke.sequence_index > ev.sequence_index and ke.actor_player_id == revived_pid
                ]
                sub_plant = next(
                    (
                        oe.event_id
                        for oe in events
                        if oe.sequence_index > ev.sequence_index
                        and oe.event_type == CanonicalEventType.SPIKE_PLANTED
                        and oe.actor_player_id == revived_pid
                    ),
                    None,
                )
                sub_defuse = next(
                    (
                        oe.event_id
                        for oe in events
                        if oe.sequence_index > ev.sequence_index
                        and oe.event_type
                        in (CanonicalEventType.SPIKE_DEFUSE_STARTED, CanonicalEventType.SPIKE_DEFUSED)
                        and oe.actor_player_id == revived_pid
                    ),
                    None,
                )
                facts.append(
                    _make_fact(
                        round_id=round_id,
                        fact_type=FactType.RESURRECTION_IMPACT,
                        ordinal=rev_ord,
                        relevance_category=FactRelevanceCategory.RESURRECTION_TEMP_STATE,
                        evidence_status=EvidenceStatus.DERIVED,
                        derivation_method="post_revive_observable_contribution",
                        required_capabilities=["resurrection_handling", "reliable_alive_states"],
                        subject_team_id=player_teams.get(revived_pid),
                        subject_player_id=revived_pid,
                        supporting_event_ids=[
                            ev.event_id,
                            *sub_kills,
                            *([sub_plant] if sub_plant else []),
                            *([sub_defuse] if sub_defuse else []),
                        ],
                        supporting_state_ids=[
                            s.event_id for s in (before_snap, after_snap) if s is not None
                        ],
                        payload=ResurrectionImpactPayload(
                            reviver_id=ev.actor_player_id,
                            revived_player_id=revived_pid,
                            alive_before=_team_counts(before_snap, team_a_id, team_b_id),
                            alive_after=_team_counts(after_snap, team_a_id, team_b_id),
                            subsequent_kills_by_revived_player=len(sub_kills),
                            subsequent_spike_plant_by_revived_player=sub_plant is not None,
                            subsequent_defuse_action_by_revived_player=sub_defuse is not None,
                        ),
                    )
                )

    if caps.temporary_life_state_handling == CapabilityStatus.VERIFIED:
        downed_ord = 0
        for ev in events:
            if ev.event_type == CanonicalEventType.PLAYER_DOWNED and ev.target_player_id:
                downed_ord += 1
                pid = ev.target_player_id
                recovered_ev = next(
                    (
                        re
                        for re in events
                        if re.sequence_index > ev.sequence_index
                        and re.event_type == CanonicalEventType.PLAYER_RECOVERED
                        and re.target_player_id == pid
                    ),
                    None,
                )
                facts.append(
                    _make_fact(
                        round_id=round_id,
                        fact_type=FactType.TEMPORARY_DOWNED_STATE,
                        ordinal=downed_ord,
                        relevance_category=FactRelevanceCategory.RESURRECTION_TEMP_STATE,
                        evidence_status=EvidenceStatus.OBSERVED,
                        derivation_method="kayo_downed_state_tracking",
                        required_capabilities=["temporary_life_state_handling"],
                        subject_team_id=player_teams.get(pid),
                        subject_player_id=pid,
                        supporting_event_ids=[
                            ev.event_id,
                            *([recovered_ev.event_id] if recovered_ev else []),
                        ],
                        payload=TemporaryDownedStatePayload(
                            downed_player_id=pid,
                            downed_by_id=ev.actor_player_id,
                            recovered=recovered_ev is not None,
                            recovered_by_id=recovered_ev.actor_player_id if recovered_ev else None,
                        ),
                    )
                )

    return facts
