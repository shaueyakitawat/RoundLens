#!/usr/bin/env python3
"""Deterministic CLI to normalize local match data and reconstruct round states."""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ai.permissions import REAL_RESTRICTED_MATCH_IDS
from app.engine.round_state import reconstruct_round_state
from app.ingestion.vct_hackathon import DataValidationError, load_gzip_json
from app.normalization.base import NormalizationError
from app.normalization.grid_open_access import GridOpenAccessNormalizer
from app.normalization.validator import cross_validate_match_states
from app.normalization.vct_hackathon import VctHackathonNormalizer
from app.schemas.capabilities import CapabilityStatus
from app.schemas.events import EventCategory
from app.schemas.state import RoundState, StateQuality


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for match normalization."""
    parser = argparse.ArgumentParser(
        description="Normalize local match telemetry into canonical schemas and reconstruct deterministic round states."
    )
    parser.add_argument(
        "--source",
        choices=("vct_hackathon", "grid"),
        default="vct_hackathon",
        help="Upstream adapter to run.",
    )
    parser.add_argument("--match-id", default=None, help="Source match ID (e.g. 112138727088677911).")
    parser.add_argument(
        "--game-id",
        action="append",
        dest="game_ids",
        default=None,
        help="Specific platformGameId(s) to normalize (repeatable).",
    )
    parser.add_argument("--raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "vcthackathon")
    parser.add_argument("--metadata-dir", type=Path, default=REPO_ROOT / "data" / "metadata")
    parser.add_argument(
        "--fixture",
        type=Path,
        default=None,
        help="Optional synthetic JSON fixture bundle for test runs.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "data" / "restricted" / "processed",
        help="Destination directory (defaults to gitignored data/restricted/processed).",
    )
    return parser


def _load_json_or_gz(path: Path) -> Any:
    if path.suffix == ".gz":
        return load_gzip_json(path)
    return json.loads(path.read_text(encoding="utf-8"))


def run_normalization(args: argparse.Namespace) -> dict[str, Any]:
    """Execute normalization, state reconstruction, cross-validation, and safe persistence."""
    round_states: list[RoundState] = []
    raw_games_by_map_id: dict[str, list[dict[str, Any]]] = {}
    source_pid_maps: dict[str, dict[int, str]] = {}

    if args.source == "grid":
        if not args.fixture or not args.fixture.exists():
            raise NormalizationError("GRID adapter requires --fixture pointing to a local seriesState JSON file.")
        payload = _load_json_or_gz(args.fixture)
        match = GridOpenAccessNormalizer().normalize(payload)
    else:
        if args.fixture:
            if not args.fixture.exists():
                raise NormalizationError(f"Fixture not found: {args.fixture}")
            bundle = json.loads(args.fixture.read_text(encoding="utf-8"))
            match_id = str(args.match_id or bundle["match_id"])
            tournaments = bundle["tournaments"]
            teams = bundle["teams"]
            players = bundle["players"]
            mappings = bundle["mappings"]
            raw_games = bundle["games"]
            prov_meta = bundle.get("provenance")
        else:
            if not args.match_id:
                raise NormalizationError("Specify --match-id when normalizing local raw archives.")
            match_id = str(args.match_id)
            raw_dir: Path = args.raw_dir
            tournaments = load_gzip_json(raw_dir / "tournaments.json.gz")
            teams = load_gzip_json(raw_dir / "teams.json.gz")
            players = load_gzip_json(raw_dir / "players.json.gz")
            mappings = load_gzip_json(raw_dir / "mapping_data_v2.json.gz")

            target_gids = set(args.game_ids or [])
            raw_games = {}
            for entry in mappings:
                if not isinstance(entry, dict) or str(entry.get("matchId")) != match_id:
                    continue
                gid = str(entry.get("platformGameId"))
                if target_gids and gid not in target_gids:
                    continue
                gpath = raw_dir / f"{gid}.json.gz"
                if gpath.exists():
                    raw_games[gid] = load_gzip_json(gpath)
            if not raw_games:
                raise NormalizationError(f"No local game archives found in {raw_dir} for match_id={match_id!r}")
            prov_path = args.metadata_dir / "provenance.json"
            prov_meta = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.exists() else None

        normalizer = VctHackathonNormalizer()
        match, source_pid_maps = normalizer.normalize(
            match_id=match_id,
            tournaments=tournaments,
            teams=teams,
            players=players,
            mappings=mappings,
            raw_games_by_platform_id=raw_games,
            provenance_metadata=prov_meta,
        )
        for cmap in match.maps:
            if cmap.source_identifier in raw_games:
                raw_games_by_map_id[cmap.map_id] = raw_games[cmap.source_identifier]

    round_states_by_id: dict[str, RoundState] = {}
    for cmap in match.maps:
        if len(match.teams) < 2:
            raise NormalizationError(f"Match {match.match_id} has fewer than 2 teams")
        team_a_id, team_b_id = match.teams[0].team_id, match.teams[1].team_id
        player_teams = {p.player_id: p.team_id for p in cmap.players}

        for rnd in cmap.rounds:
            rstate = reconstruct_round_state(
                rnd,
                player_teams=player_teams,
                team_a_id=team_a_id,
                team_b_id=team_b_id,
            )
            round_states.append(rstate)
            round_states_by_id[rnd.round_id] = rstate

    cv_report = cross_validate_match_states(
        match,
        round_states_by_id,
        raw_games_by_map_id=raw_games_by_map_id or None,
        source_player_id_maps=source_pid_maps or None,
    )

    total_rounds = sum(len(m.rounds) for m in match.maps)
    accepted_rounds = sum(1 for m in match.maps for r in m.rounds if r.is_complete)
    rejected_rounds = total_rounds - accepted_rounds
    competitive_events = sum(
        1
        for m in match.maps
        for r in m.rounds
        for e in r.events
        if e.event_category == EventCategory.COMPETITIVE and e.event_id not in round_states_by_id[r.round_id].excluded_post_decision_event_ids
    )
    excluded_post_decision = sum(len(rs.excluded_post_decision_event_ids) for rs in round_states)
    resurrection_events = sum(
        1
        for m in match.maps
        for r in m.rounds
        for e in r.events
        if e.event_type.value == "PLAYER_REVIVED"
    )
    kayo_events = sum(
        1
        for m in match.maps
        for r in m.rounds
        for e in r.events
        if e.event_type.value in ("PLAYER_DOWNED", "PLAYER_RECOVERED")
    )
    reliable_alive_rounds = sum(
        1 for rs in round_states if rs.overall_state_quality == StateQuality.RELIABLE
    )
    valid_equip_rounds = sum(
        1
        for m in match.maps
        for r in m.rounds
        if r.capabilities.starting_team_equipment_values in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL)
    )
    reliable_obj_rounds = sum(
        1
        for m in match.maps
        for r in m.rounds
        if r.capabilities.objective_events == CapabilityStatus.VERIFIED
    )
    invalid_transitions = sum(
        1
        for rs in round_states
        for i in rs.data_quality_issues
        if i.issue_code in ("INVALID_STATE_TRANSITION", "DUPLICATE_KILL", "AMBIGUOUS_REVIVAL")
    )

    summary = {
        "canonical_schema_version": match.canonical_schema_version,
        "match_id": match.match_id,
        "maps": [
            {
                "map_id": m.map_id,
                "map_name": m.map_name,
                "final_score": m.final_score,
                "rounds_count": len(m.rounds),
            }
            for m in match.maps
        ],
        "total_rounds": total_rounds,
        "accepted_rounds": accepted_rounds,
        "rejected_rounds": rejected_rounds,
        "competitive_events": competitive_events,
        "excluded_post_decision_events": excluded_post_decision,
        "resurrection_events": resurrection_events,
        "kayo_down_recover_events": kayo_events,
        "reliable_alive_rounds": reliable_alive_rounds,
        "valid_equipment_comparison_rounds": valid_equip_rounds,
        "reliable_objective_rounds": reliable_obj_rounds,
        "snapshot_checks": cv_report.snapshot_checks,
        "snapshot_mismatches": cv_report.snapshot_mismatches,
        "score_mismatches": cv_report.score_mismatches,
        "invalid_state_transitions": invalid_transitions,
    }

    is_restricted = (not getattr(args, "fixture", None)) or (
        match.match_id.removeprefix("match:") in REAL_RESTRICTED_MATCH_IDS
    )
    out_dir: Path = args.output_dir.resolve()
    if is_restricted:
        restricted_root = (REPO_ROOT / "data" / "restricted").resolve()
        try:
            out_dir.relative_to(restricted_root)
        except ValueError as exc:
            raise NormalizationError(
                f"Restricted professional match outputs must stay inside {restricted_root}, got {out_dir}"
            ) from exc
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_stem = match.match_id.replace(":", "_")
    (out_dir / f"{safe_stem}.normalized.json").write_text(
        match.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / f"{safe_stem}.round_states.json").write_text(
        json.dumps([rs.model_dump(mode="json") for rs in round_states], indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / f"{safe_stem}.quality_report.json").write_text(
        json.dumps(
            {
                "summary": summary,
                "cross_validation_issues": [i.model_dump(mode="json") for i in cv_report.issues],
                "round_issues": [
                    {
                        "round_id": rs.round_id,
                        "issues": [i.model_dump(mode="json") for i in rs.data_quality_issues],
                    }
                    for rs in round_states
                    if rs.data_quality_issues
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return summary


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for canonical match normalization."""
    args = build_parser().parse_args(argv)
    if args.source == "vct_hackathon" and not args.fixture and not args.match_id:
        print("Error: specify --match-id or --fixture.", file=sys.stderr)
        return 2

    try:
        summary = run_normalization(args)
    except (NormalizationError, DataValidationError, KeyError, json.JSONDecodeError) as exc:
        print(f"Normalization failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
