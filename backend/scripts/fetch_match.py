#!/usr/bin/env python3
"""Reproducible CLI to acquire and inspect professional VALORANT match telemetry."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ingestion.vct_hackathon import DEFAULT_BASE_URL, IngestionError, acquire_match_data


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for match acquisition."""
    parser = argparse.ArgumentParser(
        description="Acquire and verify permitted VCT match telemetry into data/raw and data/metadata."
    )
    parser.add_argument("--match-id", default=None, help="Target esports matchId (e.g. 112138727088677911).")
    parser.add_argument(
        "--game-id",
        action="append",
        dest="platform_game_ids",
        default=None,
        help="Target platformGameId (repeatable, e.g. val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa).",
    )
    parser.add_argument("--league", default="vct-international", help="Dataset league directory.")
    parser.add_argument("--year", type=int, default=2024, help="Dataset season year.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Source S3 base URL.")
    parser.add_argument("--raw-dir", type=Path, default=REPO_ROOT / "data" / "raw" / "vcthackathon")
    parser.add_argument("--metadata-dir", type=Path, default=REPO_ROOT / "data" / "metadata")
    parser.add_argument("--force", action="store_true", help="Re-download files even if already present locally.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute match acquisition and print concise verification summary."""
    load_dotenv(REPO_ROOT / ".env")
    args = build_parser().parse_args(argv)

    if not args.match_id and not args.platform_game_ids:
        print("Error: specify --match-id and/or --game-id.", file=sys.stderr)
        return 2

    # Reserved hook if GRID or another authenticated provider is added in later iterations.
    _ = os.getenv("GRID_API_KEY", "")

    try:
        result = acquire_match_data(
            match_id=args.match_id,
            platform_game_ids=args.platform_game_ids,
            league=args.league,
            year=args.year,
            base_url=args.base_url,
            raw_dir=args.raw_dir,
            metadata_dir=args.metadata_dir,
            force=args.force,
        )
    except IngestionError as exc:
        print(f"Acquisition failed: {exc}", file=sys.stderr)
        return 1

    print(f"Verified rounds: {result['verified_round_count']}")
    print(f"Downloaded: {len(result['downloaded_files'])}, Reused local cache: {len(result['skipped_cached_files'])}")
    print(f"Manifests: {result['provenance_path']}, {result['capabilities_path']}, {result['coverage_path']}")
    for game in result["games"]:
        teams_str = " vs ".join(game["teams"].values())
        print(
            f"  - {game['platform_game_id']} | map={game['map_codename']} | "
            f"{teams_str} | rounds={game['verified_round_count']} | events={game['event_count']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
