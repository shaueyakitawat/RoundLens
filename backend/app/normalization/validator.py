"""Cross-validation against independent raw telemetry snapshots and score records."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.schemas.capabilities import CapabilityStatus, DataQualityIssue, IssueSeverity
from app.schemas.events import CanonicalEventType
from app.schemas.match import Map, Match
from app.schemas.state import PlayerLifeState, RoundState, StateQuality


@dataclass
class CrossValidationReport:
    """Detailed audit report comparing reconstructed RoundStates against raw snapshots & scores."""

    checked_maps: int = 0
    checked_rounds: int = 0
    snapshot_checks: int = 0
    snapshot_mismatches: int = 0
    unavailable_snapshots: int = 0
    skipped_snapshots: int = 0
    turning_point_checks: int = 0
    resurrection_interval_checks: int = 0
    independent_snapshot_verified_rounds: int = 0
    reconstruction_only_rounds: int = 0
    score_mismatches: int = 0
    issues: list[DataQualityIssue] = field(default_factory=list)


def cross_validate_match_states(
    match: Match,
    round_states_by_round_id: dict[str, RoundState],
    *,
    raw_games_by_map_id: dict[str, list[dict[str, Any]]] | None = None,
    source_player_id_maps: dict[str, dict[int, str]] | None = None,
) -> CrossValidationReport:
    """Validate reconstructed RoundStates against scores and all usable intermediate snapshots."""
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
                        explanation=(
                            f"Round {rnd.round_number} score_before {rnd.score_before} "
                            f"!= previous score_after {prev_score}"
                        ),
                        affected_capabilities=["verified_round_outcomes"],
                    )
                )
            prev_score = rnd.score_after

            rstate = round_states_by_round_id.get(rnd.round_id)
            if rstate is None:
                continue

            if raw_games_by_map_id and canonical_map.map_id in raw_games_by_map_id:
                raw_events = raw_games_by_map_id[canonical_map.map_id]
                pid_map = (source_player_id_maps or {}).get(canonical_map.map_id, {})
                round_matched = _cross_check_round_intermediate_snapshots(
                    canonical_map=canonical_map,
                    round_number=rnd.round_number,
                    rstate=rstate,
                    raw_events=raw_events,
                    pid_map=pid_map,
                    report=report,
                    canonical_round=rnd,
                )
                if round_matched > 0:
                    report.independent_snapshot_verified_rounds += 1
                else:
                    report.reconstruction_only_rounds += 1
            else:
                report.reconstruction_only_rounds += 1

        if canonical_map.final_score and prev_score is not None and canonical_map.final_score != prev_score:
            report.score_mismatches += 1
            report.issues.append(
                DataQualityIssue(
                    issue_code="ROUND_WINNER_MISMATCH",
                    severity=IssueSeverity.ERROR,
                    explanation=(
                        f"Map {canonical_map.map_name} final_score {canonical_map.final_score} "
                        f"!= last round score_after {prev_score}"
                    ),
                    affected_capabilities=["verified_round_outcomes"],
                )
            )

    return report


def _cross_check_round_intermediate_snapshots(
    *,
    canonical_map: Map,
    round_number: int,
    rstate: RoundState,
    raw_events: list[dict[str, Any]],
    pid_map: dict[int, str],
    report: CrossValidationReport,
    canonical_round: Any,
) -> int:
    """Align every usable intermediate raw snapshot in this round by source sequence number."""
    if not pid_map:
        report.unavailable_snapshots += 1
        return 0

    decided_ev = next(
        (e for e in canonical_round.events if e.event_type == CanonicalEventType.ROUND_DECIDED),
        None,
    )
    decided_seq = decided_ev.source_sequence_number if decided_ev else None

    # Pre-index reconstructed timeline by source sequence number for deterministic O(N) lookup.
    event_seq_by_id = {
        ev.event_id: ev.source_sequence_number
        for ev in canonical_round.events
        if ev.source_sequence_number is not None
    }
    timeline_seqs: list[tuple[int, Any]] = []
    for snap in rstate.complete_timeline():
        if snap.sequence_index < 0:
            continue
        seq = event_seq_by_id.get(snap.event_id)
        if seq is not None:
            timeline_seqs.append((seq, snap))
    timeline_seqs.sort(key=lambda item: item[0])

    special_seqs = {
        ev.source_sequence_number
        for ev in canonical_round.events
        if ev.source_sequence_number is not None
        and ev.event_type
        in (
            CanonicalEventType.PLAYER_REVIVED,
            CanonicalEventType.PLAYER_DOWNED,
            CanonicalEventType.PLAYER_RECOVERED,
        )
    }

    # Collect raw snapshots strictly inside [roundStarted, roundEnded].
    in_round = False
    raw_round_snaps: list[tuple[int, dict[str, Any]]] = []
    for raw in raw_events:
        if "roundStarted" in raw and raw["roundStarted"].get("roundNumber") == round_number:
            in_round = True
            continue
        if not in_round:
            continue
        if "roundEnded" in raw or "gameDecided" in raw:
            break
        if "snapshot" in raw:
            seq_raw = (raw.get("metadata") or {}).get("sequenceNumber")
            if seq_raw is None:
                report.unavailable_snapshots += 1
                continue
            seq_int = int(seq_raw)
            if decided_seq is not None and seq_int > decided_seq:
                report.skipped_snapshots += 1
                continue
            raw_round_snaps.append((seq_int, raw["snapshot"]))

    if not raw_round_snaps:
        report.unavailable_snapshots += 1
        return 0

    matched_count = 0
    for snap_seq, raw_snap in raw_round_snaps:
        players_payload = raw_snap.get("players") or []
        if not players_payload:
            report.unavailable_snapshots += 1
            continue

        snap_alive_ids: set[str] = set()
        unmapped_player = False
        for pl in players_payload:
            src_pid = (pl.get("playerId") or {}).get("value")
            if src_pid not in pid_map:
                unmapped_player = True
                continue
            health = (pl.get("aliveState") or {}).get("health")
            if health is None:
                unmapped_player = True
                continue
            if float(health) > 0:
                snap_alive_ids.add(pid_map[src_pid])

        if unmapped_player and not snap_alive_ids:
            report.unavailable_snapshots += 1
            continue

        prior_states = [s for s_seq, s in timeline_seqs if s_seq <= snap_seq]
        if not prior_states:
            # Snapshot precedes initial IN_ROUND / earliest competitive state transition.
            report.skipped_snapshots += 1
            continue

        aligned_state = prior_states[-1]
        reconstructed_surviving = {
            pid
            for pid, st in aligned_state.player_states.items()
            if st in (PlayerLifeState.ALIVE, PlayerLifeState.DOWNED)
        }

        report.snapshot_checks += 1
        if abs(aligned_state.team_a_surviving_count - aligned_state.team_b_surviving_count) >= 2:  # type: ignore[operator]
            report.turning_point_checks += 1
        if any(abs(snap_seq - sp) <= 5 for sp in special_seqs):
            report.resurrection_interval_checks += 1

        if snap_alive_ids == reconstructed_surviving:
            matched_count += 1
        else:
            report.snapshot_mismatches += 1
            issue = DataQualityIssue(
                issue_code="INTERMEDIATE_SNAPSHOT_ALIVE_MISMATCH",
                severity=IssueSeverity.ERROR,
                affected_round=round_number,
                explanation=(
                    f"{canonical_map.map_name} R{round_number} seq={snap_seq}: raw snapshot alive set "
                    f"{sorted(snap_alive_ids)} != reconstructed {sorted(reconstructed_surviving)}"
                ),
                affected_capabilities=["reliable_alive_states"],
            )
            report.issues.append(issue)
            canonical_round.data_quality_issues.append(issue)
            canonical_round.capabilities.reliable_alive_states = CapabilityStatus.UNRELIABLE
            rstate.overall_state_quality = StateQuality.UNCERTAIN

    return matched_count
