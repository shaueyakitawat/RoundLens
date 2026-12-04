"""Cross-validation against independent source snapshots and round-score records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.schemas.capabilities import DataQualityIssue, IssueSeverity
from app.schemas.events import CanonicalEventType
from app.schemas.match import Map, Match
from app.schemas.state import PlayerLifeState, RoundState


@dataclass
class CrossValidationReport:
    """Summary of snapshot and score cross-validation checks."""

    checked_maps: int = 0
    checked_rounds: int = 0
    snapshot_checks: int = 0
    snapshot_mismatches: int = 0
    score_mismatches: int = 0
    issues: list[DataQualityIssue] = field(default_factory=list)


def cross_validate_match_states(
    match: Match,
    round_states_by_round_id: dict[str, RoundState],
    *,
    raw_games_by_map_id: dict[str, list[dict[str, Any]]] | None = None,
    source_player_id_maps: dict[str, dict[int, str]] | None = None,
) -> CrossValidationReport:
    """Validate reconstructed RoundStates against final scores and raw telemetry snapshots."""
    report = CrossValidationReport(checked_maps=len(match.maps))

    for canonical_map in match.maps:
        prev_score: dict[str, int] | None = None
        for rnd in canonical_map.rounds:
            report.checked_rounds += 1
            if prev_score is not None and rnd.score_before != prev_score:
                report.score_mismatches += 1
                report.issues.append(
                    DataQualityIssue(
                        issue_code="SCORE_PROGRESSION_MISMATCH",
                        severity=IssueSeverity.ERROR,
                        affected_round=rnd.round_number,
                        explanation=f"Round {rnd.round_number} score_before {rnd.score_before} != previous score_after {prev_score}",
                        affected_capabilities=["verified_round_outcomes"],
                    )
                )
            prev_score = rnd.score_after

            rstate = round_states_by_round_id.get(rnd.round_id)
            if rstate is None:
                continue

            # Validate final competitive state against raw snapshots if available.
            if raw_games_by_map_id and canonical_map.map_id in raw_games_by_map_id:
                raw_events = raw_games_by_map_id[canonical_map.map_id]
                pid_map = (source_player_id_maps or {}).get(canonical_map.map_id, {})
                report.snapshot_checks += _cross_check_map_snapshots(
                    canonical_map=canonical_map,
                    round_number=rnd.round_number,
                    rstate=rstate,
                    raw_events=raw_events,
                    pid_map=pid_map,
                    report=report,
                )

        if canonical_map.final_score and prev_score is not None and canonical_map.final_score != prev_score:
            report.score_mismatches += 1
            report.issues.append(
                DataQualityIssue(
                    issue_code="ROUND_WINNER_MISMATCH",
                    severity=IssueSeverity.ERROR,
                    explanation=f"Map {canonical_map.map_name} final_score {canonical_map.final_score} != last round score_after {prev_score}",
                    affected_capabilities=["verified_round_outcomes"],
                )
            )

    return report


def _cross_check_map_snapshots(
    *,
    canonical_map: Map,
    round_number: int,
    rstate: RoundState,
    raw_events: list[dict[str, Any]],
    pid_map: dict[int, str],
    report: CrossValidationReport,
) -> int:
    """Compare reconstructed surviving counts at ROUND_DECIDED against the nearest snapshot."""
    if not pid_map:
        return 0

    final_snap = rstate.final_competitive_state()
    if final_snap.sequence_index < 0:
        return 0

    # Find the round_decided source sequence number from the canonical round's events.
    rnd = next((r for r in canonical_map.rounds if r.round_id == rstate.round_id), None)
    if rnd is None:
        return 0
    decided_ev = next((e for e in rnd.events if e.event_type == CanonicalEventType.ROUND_DECIDED), None)
    if decided_ev is None or decided_ev.source_sequence_number is None:
        return 0

    target_seq = decided_ev.source_sequence_number
    # Locate the first snapshot immediately before or at roundDecided inside this round.
    in_round = False
    candidate_snapshot: dict[str, Any] | None = None
    for raw in raw_events:
        if "roundStarted" in raw and raw["roundStarted"].get("roundNumber") == round_number:
            in_round = True
            continue
        if in_round and "snapshot" in raw:
            seq = int(raw["metadata"]["sequenceNumber"])
            if seq <= target_seq:
                candidate_snapshot = raw["snapshot"]
            else:
                break
        if in_round and "roundEnded" in raw:
            break

    if not candidate_snapshot:
        return 0

    # In Riot snapshots, aliveState.health > 0 indicates surviving players (including downed if health > 0? Check!).
    snap_alive_ids = {
        pid_map[pl["playerId"]["value"]]
        for pl in candidate_snapshot.get("players", [])
        if pl.get("playerId", {}).get("value") in pid_map
        and float((pl.get("aliveState") or {}).get("health", 0)) > 0
    }
    reconstructed_surviving = {
        pid
        for pid, st in final_snap.player_states.items()
        if st in (PlayerLifeState.ALIVE, PlayerLifeState.DOWNED)
    }

    # Allow exact match; record mismatch if snapshot differs (noting snapshot is sampled ~every 1-10s).
    if snap_alive_ids != reconstructed_surviving:
        # Check if a kill occurred between the snapshot's sequence number and roundDecided.
        # Since snapshots are periodic (often 10s or at sub-second intervals), find exact snapshot seq.
        snap_seq = next(
            (
                int(raw["metadata"]["sequenceNumber"])
                for raw in raw_events
                if raw.get("snapshot") is candidate_snapshot
            ),
            None,
        )
        # Re-evaluate at snap_seq if available so timing lag doesn't cause false mismatches!
        if snap_seq is not None:
            prior_snaps = [
                s
                for s in rstate.complete_timeline()
                if (
                    next(
                        (
                            ev.source_sequence_number
                            for ev in rnd.events
                            if ev.event_id == s.event_id
                        ),
                        -1,
                    )
                    or -1
                )
                <= snap_seq
            ]
            if prior_snaps:
                aligned = prior_snaps[-1]
                aligned_surv = {
                    pid
                    for pid, st in aligned.player_states.items()
                    if st in (PlayerLifeState.ALIVE, PlayerLifeState.DOWNED)
                }
                if aligned_surv == snap_alive_ids:
                    return 1

        report.snapshot_mismatches += 1
        report.issues.append(
            DataQualityIssue(
                issue_code="SNAPSHOT_ALIVE_MISMATCH",
                severity=IssueSeverity.WARNING,
                affected_round=round_number,
                explanation=(
                    f"{canonical_map.map_name} R{round_number}: snapshot alive set {sorted(snap_alive_ids)} "
                    f"!= reconstructed {sorted(reconstructed_surviving)}"
                ),
                affected_capabilities=["reliable_alive_states"],
            )
        )
    return 1
