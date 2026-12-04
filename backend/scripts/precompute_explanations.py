"""Precompute versioned production round explanations safely with permission enforcement."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai import (  # noqa: E402
    AiProviderConfig,
    ExplanationService,
    ExplanationServiceConfig,
    FileExplanationCache,
    GenerationSource,
    ProductionDeliveryStatus,
    SourceProvenanceClass,
    build_restricted_local_provenance,
    create_ai_provider,
    verify_trusted_synthetic_fixture,
)
from app.ai.artifacts import export_synthetic_artifacts  # noqa: E402
from app.ai.permissions import TRUSTED_SYNTHETIC_FIXTURES  # noqa: E402
from app.engine.round_analysis import analyze_match  # noqa: E402
from app.normalization.vct_hackathon import VctHackathonNormalizer  # noqa: E402

DEFAULT_SYNTHETIC_REPORT = REPO_ROOT / "evaluation" / "reports" / "phase4b_synthetic_precompute.json"
DEFAULT_SYNTHETIC_CACHE = REPO_ROOT / "evaluation" / "cache" / "synthetic"
DEFAULT_RESTRICTED_CACHE = REPO_ROOT / "data" / "restricted" / "cache"
DEFAULT_RESTRICTED_REPORT = REPO_ROOT / "data" / "restricted" / "reports" / "precompute_local_report.json"


def _is_under_restricted_root(path: Path) -> bool:
    restricted_root = (REPO_ROOT / "data" / "restricted").resolve()
    try:
        path.resolve().relative_to(restricted_root)
        return True
    except ValueError:
        return False


def run_synthetic_precompute(
    *,
    fixture_key: str = "phase4a_synthetic_scenarios",
    output_path: Path = DEFAULT_SYNTHETIC_REPORT,
    cache_dir: Path = DEFAULT_SYNTHETIC_CACHE,
    model_override: str | None = None,
    deterministic_only: bool = False,
    budget_seconds: float = 12.0,
) -> dict[str, Any]:
    """Execute bounded ExplanationService across all trusted synthetic scenarios."""
    load_dotenv(REPO_ROOT / ".env", override=False)
    provenance = verify_trusted_synthetic_fixture(fixture_key)
    if provenance.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
        raise PermissionError(provenance.verification_note)

    fixture_path = TRUSTED_SYNTHETIC_FIXTURES.get(fixture_key)
    if fixture_path is None or fixture_key not in {
        "phase4a_synthetic_scenarios",
        "phase5_synthetic_exhibition_replay",
    }:
        raise ValueError(f"Unsupported fixture_key for synthetic batching: {fixture_key!r}")

    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    cfg = AiProviderConfig.from_env()
    if model_override:
        cfg = AiProviderConfig(
            ai_provider=cfg.ai_provider,
            gemini_model=model_override,
            ai_model=cfg.ai_model,
            gemini_api_key=cfg.gemini_api_key,
            timeout_seconds=cfg.timeout_seconds,
            max_retries=cfg.max_retries,
            ollama_base_url=cfg.ollama_base_url,
        )

    provider = None if deterministic_only else create_ai_provider(cfg)
    cache = FileExplanationCache(synthetic_dir=cache_dir, restricted_dir=DEFAULT_RESTRICTED_CACHE)
    service = ExplanationService(
        provider=provider,
        cache=cache,
        config=ExplanationServiceConfig(
            total_budget_seconds=budget_seconds,
            max_retries=cfg.max_retries,
            deterministic_only=deterministic_only,
        ),
    )

    records: list[dict[str, Any]] = []
    totals = {
        "total_rounds": 0,
        "ready": 0,
        "ai_narrative_plan": 0,
        "deterministic_summary": 0,
        "silent_normal_round": 0,
        "abstained": 0,
        "blocked_by_permission": 0,
        "unavailable": 0,
        "cache_hits": 0,
        "cache_misses_eligible": 0,
        "provider_requests": 0,
        "fallback_used": 0,
        "total_tokens": 0,
        "batch_wall_ms": 0.0,
    }

    batch_start = time.perf_counter()
    work_items: list[tuple[str, Any, Any, Any]] = []
    if "scenarios" in payload:
        for sc in payload["scenarios"]:
            b = sc["bundle"]
            match, _ = VctHackathonNormalizer().normalize(
                match_id=b["match_id"],
                tournaments=b["tournaments"],
                teams=b["teams"],
                players=b["players"],
                mappings=b["mappings"],
                raw_games_by_platform_id=b["games"],
            )
            work_items.append((sc["scenario_id"], match.maps[0].rounds[0], analyze_match(match)[0], provenance))
    else:
        match, _ = VctHackathonNormalizer().normalize(
            match_id=payload["match_id"],
            tournaments=payload["tournaments"],
            teams=payload["teams"],
            players=payload["players"],
            mappings=payload["mappings"],
            raw_games_by_platform_id=payload["games"],
        )
        analyses = analyze_match(match)
        for rnd, analysis in zip(match.maps[0].rounds, analyses):
            work_items.append((f"EXH_R{rnd.round_number:02d}", rnd, analysis, provenance))

    for item_id, rnd, analysis, prov in work_items:
        res = service.generate_round_explanation(
            analysis_result=analysis,
            canonical_round=rnd,
            provenance=prov,
        )
        r = res.response
        m = res.metrics

        totals["total_rounds"] += 1
        totals["provider_requests"] += m.provider_request_count
        totals["total_tokens"] += m.total_tokens
        if m.fallback_used:
            totals["fallback_used"] += 1
        if m.cache_hit:
            totals["cache_hits"] += 1
        elif m.cache_lookup_attempted:
            totals["cache_misses_eligible"] += 1

        if r.delivery_status == ProductionDeliveryStatus.READY:
            totals["ready"] += 1
        elif r.delivery_status == ProductionDeliveryStatus.SILENT_NORMAL_ROUND:
            totals["silent_normal_round"] += 1
        elif r.delivery_status == ProductionDeliveryStatus.ABSTAINED:
            totals["abstained"] += 1
        elif r.delivery_status == ProductionDeliveryStatus.BLOCKED_BY_PERMISSION:
            totals["blocked_by_permission"] += 1
        elif r.delivery_status == ProductionDeliveryStatus.UNAVAILABLE:
            totals["unavailable"] += 1

        if r.generation_source == GenerationSource.AI_NARRATIVE_PLAN:
            totals["ai_narrative_plan"] += 1
        elif r.generation_source == GenerationSource.DETERMINISTIC_SUMMARY:
            totals["deterministic_summary"] += 1

        records.append(
            {
                "scenario_id": item_id,
                "cache_key": res.cache_key,
                "response": r.model_dump(mode="json"),
                "metrics": m.model_dump(mode="json"),
                "sanitized_errors": res.diagnostics.sanitized_errors,
            }
        )

    totals["batch_wall_ms"] = round((time.perf_counter() - batch_start) * 1000.0, 2)
    report = {
        "source_mode": "synthetic",
        "fixture_key": fixture_key,
        "deterministic_only": deterministic_only,
        "model_configured": "deterministic-summary" if deterministic_only else cfg.effective_model,
        "cache_directory": str(cache_dir.relative_to(REPO_ROOT))
        if cache_dir.is_relative_to(REPO_ROOT)
        else str(cache_dir),
        "totals": totals,
        "scenarios": records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def run_restricted_local_precompute(
    *,
    match_id: str,
    input_path: Path | None,
    output_path: Path = DEFAULT_RESTRICTED_REPORT,
    cache_dir: Path = DEFAULT_RESTRICTED_CACHE,
    deterministic_only: bool = True,
) -> dict[str, Any]:
    """Run strictly local, gitignored precomputation for restricted professional telemetry."""
    if not _is_under_restricted_root(cache_dir) or not _is_under_restricted_root(output_path):
        raise PermissionError(
            "Restricted precomputation MUST read/write strictly inside gitignored data/restricted/."
        )
    if not deterministic_only:
        raise PermissionError(
            "External or unverified AI inference is blocked on VCT_HACKATHON_RESTRICTED data."
        )

    provenance = build_restricted_local_provenance(source_provider="vcthackathon", match_id=match_id)
    summary = {
        "source_mode": "restricted_local",
        "match_id": match_id,
        "provenance_class": provenance.provenance_class.value,
        "deterministic_only": True,
        "external_ai_blocked": True,
        "input_present": bool(input_path and input_path.exists()),
        "rounds_processed": 0,
        "notes": "Restricted outputs remain isolated strictly inside gitignored data/restricted/.",
    }
    if input_path and input_path.exists():
        raw = json.loads(input_path.read_text(encoding="utf-8"))
        match, _ = VctHackathonNormalizer().normalize(
            match_id=match_id,
            tournaments=raw["tournaments"],
            teams=raw["teams"],
            players=raw["players"],
            mappings=raw["mappings"],
            raw_games_by_platform_id=raw["games"],
        )
        cache = FileExplanationCache(restricted_dir=cache_dir)
        service = ExplanationService(
            provider=None,
            cache=cache,
            config=ExplanationServiceConfig(deterministic_only=True),
        )
        analyses = analyze_match(match)
        round_lookup = {r.round_id: r for m in match.maps for r in m.rounds}
        statuses: dict[str, int] = {}
        for analysis in analyses:
            out = service.generate_round_explanation(
                analysis_result=analysis,
                canonical_round=round_lookup.get(analysis.round_id),
                provenance=provenance,
            )
            st = out.response.delivery_status.value
            statuses[st] = statuses.get(st, 0) + 1
            summary["rounds_processed"] += 1
        summary["delivery_status_counts"] = statuses

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Precompute RoundLens versioned explanations.")
    parser.add_argument("--source", choices=["synthetic", "restricted_local"], default="synthetic")
    parser.add_argument("--fixture-key", default="phase4a_synthetic_scenarios")
    parser.add_argument("--model", default=None)
    parser.add_argument("--deterministic-only", action="store_true")
    parser.add_argument("--budget-seconds", type=float, default=12.0)
    parser.add_argument("--match-id", default="")
    parser.add_argument("--input-path", default=None)
    parser.add_argument("--cache-dir", default=None)
    parser.add_argument("--output-report", default=None)
    parser.add_argument("--export-artifacts-dir", default=None)
    args = parser.parse_args()

    if args.source == "synthetic":
        cache_dir = Path(args.cache_dir) if args.cache_dir else DEFAULT_SYNTHETIC_CACHE
        out_path = Path(args.output_report) if args.output_report else DEFAULT_SYNTHETIC_REPORT
        report = run_synthetic_precompute(
            fixture_key=args.fixture_key,
            output_path=out_path,
            cache_dir=cache_dir,
            model_override=args.model,
            deterministic_only=args.deterministic_only,
            budget_seconds=args.budget_seconds,
        )
        if args.export_artifacts_dir:
            exp_cache = FileExplanationCache(synthetic_dir=cache_dir, restricted_dir=DEFAULT_RESTRICTED_CACHE)
            manifest = export_synthetic_artifacts(
                source_cache=exp_cache,
                export_dir=Path(args.export_artifacts_dir),
            )
            report["exported_artifact_count"] = len(manifest.entries)
        print(json.dumps(report["totals"], indent=2))
        return 0

    if not args.match_id:
        parser.error("--match-id is required for --source restricted_local")
    cache_dir = Path(args.cache_dir) if args.cache_dir else DEFAULT_RESTRICTED_CACHE
    out_path = Path(args.output_report) if args.output_report else DEFAULT_RESTRICTED_REPORT
    in_path = Path(args.input_path) if args.input_path else None
    report = run_restricted_local_precompute(
        match_id=args.match_id,
        input_path=in_path,
        output_path=out_path,
        cache_dir=cache_dir,
        deterministic_only=args.deterministic_only,
    )
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
