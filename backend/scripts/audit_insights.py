#!/usr/bin/env python3
"""Audit regression rounds and prepare local Phase 4A development evidence packages."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.schemas.insights import RoundAnalysisResult

REGRESSION_ROUND_IDS = [
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R05",
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R07",
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R09",
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R12",
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R20",
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R03",
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R07",
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R17",
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R22",
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R23",
    # Ordinary controls
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R04",
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R04",
]

PHASE_4A_DEV_ROUND_IDS = [
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R23",  # ADVANTAGE_REVERSAL
    "round:val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa:R03",  # CLUTCH
    "round:val:59c3d764-d19a-40c9-b370-80671139b498:R05",  # ECONOMY_UPSET
]


def build_dev_packages(analysis_path: Path, out_path: Path) -> dict[str, Any]:
    """Extract regression audit summaries and the 3 Phase 4A development evidence packages."""
    raw_items = json.loads(analysis_path.read_text(encoding="utf-8"))
    by_id = {item["round_id"]: RoundAnalysisResult.model_validate(item) for item in raw_items}

    regression_audit: list[dict[str, Any]] = []
    for rid in REGRESSION_ROUND_IDS:
        res = by_id[rid]
        regression_audit.append(
            {
                "round_id": res.round_id,
                "round_classification": res.round_classification.value,
                "incomplete_trigger_coverage": res.incomplete_trigger_coverage,
                "primary_trigger": res.primary_trigger.value if res.primary_trigger else None,
                "triggers": {
                    tr.trigger_type.value: {
                        "status": tr.evaluation_status.value,
                        "reason_for_unevaluable": tr.reason_for_unevaluable,
                        "details": tr.structured_trigger_details,
                    }
                    for tr in res.individual_trigger_results
                },
                "insight_quality": res.insight_quality.value,
                "insight_quality_reason": res.insight_quality_reason,
                "eligible_for_ai_explanation": res.eligible_for_ai_explanation,
                "selected_fact_types": (
                    [f.fact_type for f in res.selected_evidence.selected_facts]
                    if res.selected_evidence
                    else []
                ),
            }
        )

    dev_packages: list[dict[str, Any]] = []
    for rid in PHASE_4A_DEV_ROUND_IDS:
        res = by_id[rid]
        assert res.selected_evidence is not None
        dev_packages.append(
            {
                "round_id": res.round_id,
                "primary_trigger": res.primary_trigger.value if res.primary_trigger else None,
                "insight_quality": res.insight_quality.value,
                "insight_quality_reason": res.insight_quality_reason,
                "trigger_results": [
                    tr.model_dump(mode="json")
                    for tr in res.individual_trigger_results
                    if tr.evaluation_status.value == "TRIGGERED"
                ],
                "selected_evidence": res.selected_evidence.model_dump(mode="json"),
            }
        )

    payload = {
        "regression_audit": regression_audit,
        "phase_4a_dev_packages": dev_packages,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    analysis_path = REPO_ROOT / "data" / "restricted" / "analysis" / "match_112138727088677911.analysis.json"
    out_path = REPO_ROOT / "data" / "restricted" / "analysis" / "match_112138727088677911.audit_and_dev_packages.json"
    payload = build_dev_packages(analysis_path, out_path)
    print(f"Wrote audit & Phase 4A dev packages to {out_path}")
    for row in payload["regression_audit"]:
        print(
            f"  {row['round_id']} | cls={row['round_classification']} | primary={row['primary_trigger']} "
            f"| quality={row['insight_quality']} | facts={row['selected_fact_types']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
