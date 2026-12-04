"""Cross-validation against independent raw telemetry snapshots and score records."""

from __future__ import annotations

import bisect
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
    snapshot_matches: int = 0
    snapshot_mismatches: int = 0
    unavailable_snapshots: int = 0
    skipped_snapshots: int = 0
    turning_point_checks: int = 0
    resurrection_interval_checks: int = 0
    independent_snapshot_verified_rounds: int = 0
    mismatched_or_partial_rounds: int = 0
    reconstruction_only_rounds: int = 0
    synthetic_consistency_checks: int = 0
    is_synthetic_bundle: bool = False
    score_mismatches: int = 0
    issues: list[DataQualityIssue] = field(default_factory=list)


def cross_validate_match_states(
    match: Match,
    round_states_by_round_id: dict[str, RoundState],
    *,
    raw_games_by_map_id: dict[str, list[dict[str, Any]]] | None = None,
    source_player_id_maps: dict[str, dict[int, str]] | None = None,
    is_synthetic: bool = False,
) -> CrossValidationReport:
    """Validate reconstructed RoundStates against scores and all usable intermediate snapshots."""
    report = CrossValidationReport(
        checked_maps=len(match.maps),
        is_synthetic_bundle=is_synthetic,
    )

    for canonical_map in match.maps:
        prev_score: dict[str, int] | None = None
        expected_roster_pids = {p.player_id for p in canonical_map.players}

        # Group usable raw snapshots by roundNumber in a single O(M) pass per map
        snaps_by_round_num: dict[int, list[tuple[int, dict[str, Any]]]] = {}
        if raw_games_by_map_id and canonical_map.map_id in raw_games_by_map_id:
            raw_events = raw_games_by_map_id[canonical_map.map_id]
            all_have_seq = all(
                isinstance((e.get("metadata") or {}).get("sequenceNumber"), int)
                and not isinstance((e.get("metadata") or {}).get("sequenceNumber"), bool)
                for e in raw_events
            )
            ordered = (
                sorted(
                    raw_events,
                    key=lambda ev: int((ev.get("metadata") or {})["sequenceNumber"]),
                )
                if all_have_seq
                else raw_events
            )
            cur_rn: int | None = None
            for raw in ordered:
                if "roundStarted" in raw:
                    cur_rn = int(raw["roundStarted"]["roundNumber"])
                    continue
                if cur_rn is None:
                    continue
                if "roundEnded" in raw or "gameDecided" in raw:
                    cur_rn = None
                    continue
                if "snapshot" in raw:
                    seq_raw = (raw.get("metadata") or {}).get("sequenceNumber")
                    if isinstance(seq_raw, int) and not isinstance(seq_raw, bool):
                        snaps_by_round_num.setdefault(cur_rn, []).append((seq_raw, raw["snapshot"]))
                    else:
                        report.unavailable_snapshots += 1

        for rnd in canonical_map.rounds:
            report.checked_rounds += 1
            if prev_score is not None and rnd.score_before != prev_score:
                report.score_mismatches += 1
                score_issue = DataQualityIssue(
                    issue_code="SCORE_PROGRESSION_MISMATCH",
                    severity=IssueSeverity.ERROR,
                    affected_round=rnd.round_number,
                    explanation=(
                        f"Round {rnd.round_number} score_before {rnd.score_before} "
                        f"!= previous score_after {prev_score}"
                    ),
                    affected_capabilities=["verified_round_outcomes"],
                )
                report.issues.append(score_issue)
                rnd.data_quality_issues.append(score_issue)
                rnd.capabilities.verified_round_outcomes = CapabilityStatus.UNRELIABLE
            prev_score = rnd.score_after

            rstate = round_states_by_round_id.get(rnd.round_id)
            if rstate is None:
                report.reconstruction_only_rounds += 1
                continue

            pid_map = (source_player_id_maps or {}).get(canonical_map.map_id, {})
            raw_round_snaps = snaps_by_round_num.get(rnd.round_number)
            if raw_games_by_map_id and canonical_map.map_id in raw_games_by_map_id and pid_map and raw_round_snaps:
                matched, mismatches, checked = _cross_check_round_intermediate_snapshots(
                    canonical_map=canonical_map,
                    round_number=rnd.round_number,
                    rstate=rstate,
                    raw_round_snaps=raw_round_snaps,
                    pid_map=pid_map,
                    expected_roster_pids=expected_roster_pids,
                    report=report,
                    canonical_round=rnd,
                )
                if checked >= 1 and mismatches == 0 and matched == checked:
                    if is_synthetic:
                        report.synthetic_consistency_checks += 1
                    else:
                        report.independent_snapshot_verified_rounds += 1
                elif checked >= 1 and mismatches > 0:
                    report.mismatched_or_partial_rounds += 1
                else:
                    report.reconstruction_only_rounds += 1
            else:
                if raw_games_by_map_id and not raw_round_snaps:
                    report.unavailable_snapshots += 1
                report.reconstruction_only_rounds += 1

        if canonical_map.final_score and prev_score is not None and canonical_map.final_score != prev_score:
            report.score_mismatches += 1
            fin_issue = DataQualityIssue(
                issue_code="ROUND_WINNER_MISMATCH",
                severity=IssueSeverity.ERROR,
                explanation=(
                    f"Map {canonical_map.map_name} final_score {canonical_map.final_score} "
                    f"!= last round score_after {prev_score}"
                ),
                affected_capabilities=["verified_round_outcomes"],
            )
            report.issues.append(fin_issue)
            if canonical_map.rounds:
                last_rnd = canonical_map.rounds[-1]
                last_rnd.data_quality_issues.append(fin_issue)
                last_rnd.capabilities.verified_round_outcomes = CapabilityStatus.UNRELIABLE

    return report


def _cross_check_round_intermediate_snapshots(
    *,
    canonical_map: Map,
    round_number: int,
    rstate: RoundState,
    raw_round_snaps: list[tuple[int, dict[str, Any]]],
    pid_map: dict[int, str],
    expected_roster_pids: set[str],
    report: CrossValidationReport,
    canonical_round: Any,
) -> tuple[int, int, int]:
    """Align complete usable intermediate raw snapshots in O(log N) per check."""
    decided_ev = next(
        (e for e in canonical_round.events if e.event_type == CanonicalEventType.ROUND_DECIDED),
        None,
    )
    decided_seq = decided_ev.source_sequence_number if decided_ev else None

    event_seq_by_id = {
        ev.event_id: ev.source_sequence_number
        for ev in canonical_round.events
        if ev.source_sequence_number is not None
    }
    timeline_seqs: list[tuple[int, Any]] = []
    for snap in rstate.snapshots:
        seq = event_seq_by_id.get(snap.event_id)
        if seq is not None:
            timeline_seqs.append((seq, snap))
    timeline_seqs.sort(key=lambda item: item[0])
    seq_keys = [pair[0] for pair in timeline_seqs]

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

    matched_count = 0
    mismatched_count = 0
    checked_count = 0

    for snap_seq, raw_snap in raw_round_snaps:
        if decided_seq is not None and snap_seq > decided_seq:
            report.skipped_snapshots += 1
            continue

        players_payload = raw_snap.get("players") or []
        if not players_payload:
            report.unavailable_snapshots += 1
            continue

        snap_alive_ids: set[str] = set()
        seen_pids: set[str] = set()
        partial_or_ambiguous = False

        for pl in players_payload:
            src_pid = (pl.get("playerId") or {}).get("value")
            if src_pid not in pid_map:
                partial_or_ambiguous = True
                continue
            cpid = pid_map[src_pid]
            if cpid in seen_pids:
                partial_or_ambiguous = True
                continue
            seen_pids.add(cpid)
            if "aliveState" not in pl or pl.get("aliveState") is None:
                # Riot VCT telemetry keeps eliminated roster members in `players` with
                # stat/inventory keys present and `aliveState` omitted; bare stubs remain partial.
                if not any(k in pl for k in ("deaths", "kills", "scores", "inventory", "abilities")):
                    partial_or_ambiguous = True
                continue
            alive_state = pl.get("aliveState")
            if not isinstance(alive_state, dict):
                partial_or_ambiguous = True
                continue
            health = alive_state.get("health")
            if (
                health is None
                or isinstance(health, bool)
                or not isinstance(health, (int, float))
            ):
                partial_or_ambiguous = True
                continue
            if float(health) > 0:
                snap_alive_ids.add(cpid)

        # Require complete verified roster coverage so missing players are NEVER treated as eliminated.
        if partial_or_ambiguous or (expected_roster_pids and seen_pids != expected_roster_pids):
            report.unavailable_snapshots += 1
            continue

        idx = bisect.bisect_right(seq_keys, snap_seq) - 1
        if idx < 0:
            report.skipped_snapshots += 1
            continue

        aligned_state = timeline_seqs[idx][1]
        if (
            aligned_state.team_a_surviving_count is None
            or aligned_state.team_b_surviving_count is None
            or aligned_state.state_quality != StateQuality.RELIABLE
        ):
            report.unavailable_snapshots += 1
            continue

        reconstructed_surviving = {
            pid
            for pid, st in aligned_state.player_states.items()
            if st in (PlayerLifeState.ALIVE, PlayerLifeState.DOWNED)
        }

        checked_count += 1
        report.snapshot_checks += 1
        if abs(aligned_state.team_a_surviving_count - aligned_state.team_b_surviving_count) >= 2:
            report.turning_point_checks += 1
        if any(abs(snap_seq - sp) <= 5 for sp in special_seqs):
            report.resurrection_interval_checks += 1

        if snap_alive_ids == reconstructed_surviving:
            matched_count += 1
            report.snapshot_matches += 1
        else:
            mismatched_count += 1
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

    return matched_count, mismatched_count, checked_count
