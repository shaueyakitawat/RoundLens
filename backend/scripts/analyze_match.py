#!/usr/bin/env python3
"""Deterministic Phase 3 CLI to detect upsets, extract contextual facts, and gate insight quality."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ai.permissions import REAL_RESTRICTED_MATCH_IDS
from app.engine.round_analysis import analyze_round
from app.engine.round_state import reconstruct_round_state
from app.engine.trigger_config import TriggerConfig
from app.normalization.base import CANONICAL_SCHEMA_VERSION, NormalizationError
from app.schemas.insights import InsightQuality, RoundAnalysisResult
from app.schemas.match import Match
from app.schemas.state import RoundState
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus, TriggerType


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for Phase 3 round analysis."""
    parser = argparse.ArgumentParser(
        description="Analyze normalized canonical match data into triggers, contextual facts, and insight quality."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=REPO_ROOT / "data" / "restricted" / "processed" / "match_112138727088677911.normalized.json",
        help="Path to normalized canonical Match JSON.",
    )
    parser.add_argument(
        "--states-input",
        type=Path,
        default=None,
        help="Optional path to precomputed RoundState list JSON.",
    )
    parser.add_argument("--map-id", default=None, help="Filter analysis to a single map_id.")
    parser.add_argument("--round-number", type=int, default=None, help="Filter analysis to a single round_number.")
    parser.add_argument("--min-advantage-margin", type=int, default=2)
    parser.add_argument("--min-clutch-opponents", type=int, default=2)
    parser.add_argument("--max-winner-equipment-ratio", type=float, default=0.60)
    parser.add_argument("--answering-kill-window", type=float, default=5.0)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "data" / "restricted" / "analysis",
        help="Output directory (defaults to gitignored data/restricted/analysis).",
    )
    return parser


def run_analysis(args: argparse.Namespace) -> dict[str, Any]:
    """Execute Phase 3 deterministic analysis and persist outputs safely."""
    if not args.input.exists():
        raise NormalizationError(f"Normalized input file not found: {args.input}")

    raw_match = json.loads(args.input.read_text(encoding="utf-8"))
    match = Match.model_validate(raw_match)
    if match.canonical_schema_version != CANONICAL_SCHEMA_VERSION:
        raise NormalizationError(
            f"Unsupported canonical_schema_version {match.canonical_schema_version!r} (expected {CANONICAL_SCHEMA_VERSION!r})"
        )

    states_by_id: dict[str, RoundState] = {}
    if args.states_input and args.states_input.exists():
        for raw_rs in json.loads(args.states_input.read_text(encoding="utf-8")):
            rs = RoundState.model_validate(raw_rs)
            states_by_id[rs.round_id] = rs

    cfg = TriggerConfig(
        min_advantage_margin=args.min_advantage_margin,
        min_clutch_opponents=args.min_clutch_opponents,
        max_winner_equipment_ratio=args.max_winner_equipment_ratio,
        answering_kill_window_seconds=args.answering_kill_window,
    )

    team_labels = {t.team_id: t.name for t in match.teams}
    team_a_id, team_b_id = match.teams[0].team_id, match.teams[1].team_id
    results: list[RoundAnalysisResult] = []

    for cmap in match.maps:
        if args.map_id and cmap.map_id != args.map_id:
            continue
        player_teams = {p.player_id: p.team_id for p in cmap.players}
        for rnd in cmap.rounds:
            if args.round_number is not None and rnd.round_number != args.round_number:
                continue
            rs = states_by_id.get(rnd.round_id)
            if rs is None:
                rs = reconstruct_round_state(
                    rnd,
                    player_teams=player_teams,
                    team_a_id=team_a_id,
                    team_b_id=team_b_id,
                )
            results.append(
                analyze_round(
                    match_id=match.match_id,
                    canonical_map=cmap,
                    canonical_round=rnd,
                    round_state=rs,
                    team_labels=team_labels,
                    config=cfg,
                )
            )

    unevaluable_counts = {t.value: 0 for t in TriggerType}
    trigger_counts = {t.value: 0 for t in TriggerType}
    multiple_trigger_rounds = 0
    for res in results:
        fired = 0
        for tr in res.individual_trigger_results:
            if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED:
                trigger_counts[tr.trigger_type.value] += 1
                fired += 1
            elif tr.evaluation_status == TriggerEvaluationStatus.UNEVALUABLE:
                unevaluable_counts[tr.trigger_type.value] += 1
        if fired >= 2:
            multiple_trigger_rounds += 1

    all_fact_types = sorted({f.fact_type for res in results for f in res.contextual_facts})
    summary = {
        "match_id": match.match_id,
        "rule_version": cfg.rule_version,
        "rounds_analyzed": len(results),
        "upset_rounds": sum(1 for r in results if r.round_classification == RoundClassification.UPSET),
        "normal_rounds": sum(1 for r in results if r.round_classification == RoundClassification.NORMAL),
        "indeterminate_rounds": sum(1 for r in results if r.round_classification == RoundClassification.INDETERMINATE),
        "trigger_counts": trigger_counts,
        "multiple_trigger_rounds": multiple_trigger_rounds,
        "unevaluable_triggers_by_category": unevaluable_counts,
        "quality_counts": {q.value: sum(1 for r in results if r.insight_quality == q) for q in InsightQuality},
        "ai_explanation_eligible_rounds": sum(1 for r in results if r.eligible_for_ai_explanation),
        "total_contextual_facts_derived": sum(len(r.contextual_facts) for r in results),
        "contextual_fact_types_observed": all_fact_types,
    }

    is_restricted = match.match_id.removeprefix("match:") in REAL_RESTRICTED_MATCH_IDS or (
        (REPO_ROOT / "data" / "restricted").resolve() in args.input.resolve().parents
    )
    out_dir = args.output_dir.resolve()
    if is_restricted:
        restricted_root = (REPO_ROOT / "data" / "restricted").resolve()
        try:
            out_dir.relative_to(restricted_root)
        except ValueError as exc:
            raise NormalizationError(
                f"Restricted analysis outputs must stay inside {restricted_root}, got {out_dir}"
            ) from exc
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_stem = match.match_id.replace(":", "_")
    (out_dir / f"{safe_stem}.analysis.json").write_text(
        json.dumps([r.model_dump(mode="json") for r in results], indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / f"{safe_stem}.summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for Phase 3 match analysis."""
    args = build_parser().parse_args(argv)
    try:
        summary = run_analysis(args)
    except (NormalizationError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"Analysis failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
