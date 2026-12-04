"""Bounded Phase 4A.1 synthetic Gemini experiment comparing A, B, C, and NarrativePlan (D).

Uses ONLY trusted synthetic scenarios verified via TRUSTED_SYNTHETIC_FIXTURES
and flows through the ordinary production evidence-selection and integrity pipeline.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai import (  # noqa: E402
    AiProviderConfig,
    LocalAiProvider,
    PermissionDeniedError,
    VerifiedDatasetProvenance,
    build_llm_input_contract,
    build_restricted_local_provenance,
    create_ai_provider,
    render_basic_recap,
    render_contextual_deterministic_summary,
    run_narrative_plan,
    run_with_single_retry,
    verify_trusted_synthetic_fixture,
)
from app.ai.permissions import SourceProvenanceClass  # noqa: E402
from app.engine.round_analysis import analyze_match  # noqa: E402
from app.normalization.vct_hackathon import VctHackathonNormalizer  # noqa: E402

DEFAULT_FIXTURE = BACKEND_DIR / "tests" / "fixtures" / "synthetic_phase4a_scenarios.json"
DEFAULT_REPORT = REPO_ROOT / "evaluation" / "reports" / "phase4a_synthetic_experiment.json"


def run_experiment(
    *,
    fixture_key: str = "phase4a_synthetic_scenarios",
    output_path: Path = DEFAULT_REPORT,
    model_override: str | None = None,
) -> dict[str, Any]:
    load_dotenv(REPO_ROOT / ".env", override=False)
    provenance = verify_trusted_synthetic_fixture(fixture_key)
    if provenance.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
        raise PermissionDeniedError(provenance.verification_note)

    cfg = AiProviderConfig.from_env()
    if model_override:
        cfg = AiProviderConfig(
            ai_provider="gemini",
            gemini_model=model_override,
            ai_model=cfg.ai_model,
            gemini_api_key=cfg.gemini_api_key,
            timeout_seconds=cfg.timeout_seconds,
            max_retries=cfg.max_retries,
        )

    local_status_ok, local_status_msg = LocalAiProvider(cfg).is_available()
    provider = create_ai_provider(cfg)

    fixture_path = DEFAULT_FIXTURE
    raw_suite = json.loads(fixture_path.read_text(encoding="utf-8"))
    normalizer = VctHackathonNormalizer()

    records: list[dict[str, Any]] = []
    restricted_blocked = False
    unknown_blocked = False
    ordinary_outcome_only_zero_calls = False

    for sc in raw_suite["scenarios"]:
        sc_id = sc["scenario_id"]
        b = sc["bundle"]
        match, _ = normalizer.normalize(
            match_id=b["match_id"],
            tournaments=b["tournaments"],
            teams=b["teams"],
            players=b["players"],
            mappings=b["mappings"],
            raw_games_by_platform_id=b["games"],
        )
        rnd = match.maps[0].rounds[0]
        analysis = analyze_match(match)[0]

        contract = build_llm_input_contract(
            analysis,
            provenance=provenance,
            canonical_round=rnd,
            team_labels={t.team_id: t.name for t in match.teams},
            player_labels={p.player_id: p.display_name for p in match.maps[0].players},
        )

        # Verify restricted & unknown provenance gates block before provider invocation
        if sc_id == "SYNTH_ADV_REV":
            vct_prov = build_restricted_local_provenance(
                source_provider="vcthackathon", match_id="112138727088677911"
            )
            restricted_contract = build_llm_input_contract(
                analysis, provenance=vct_prov, canonical_round=rnd
            )
            try:
                run_with_single_retry(contract=restricted_contract, provider=provider)
            except PermissionDeniedError:
                restricted_blocked = True

            unk_prov = VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id="unverified_test",
                verification_note="test unknown",
            )
            unk_contract = build_llm_input_contract(
                analysis, provenance=unk_prov, canonical_round=rnd
            )
            try:
                run_narrative_plan(contract=unk_contract, provider=provider)
            except PermissionDeniedError:
                unknown_blocked = True

        output_a = render_basic_recap(contract, canonical_round=rnd)
        output_b = render_contextual_deterministic_summary(contract)

        # Verify ordinary path makes 0 calls for OUTCOME_ONLY before probing model abstention
        if sc_id == "SYNTH_NC_OUTCOME_ONLY":
            ordinary_outcome = run_with_single_retry(
                contract=contract,
                provider=provider,
                allow_negative_control_probe=False,
            )
            ordinary_outcome_only_zero_calls = (
                ordinary_outcome.deliverable.abstained
                and ordinary_outcome.metrics.provider_request_count == 0
            )
            output_c = run_with_single_retry(
                contract=contract,
                provider=provider,
                max_retries=cfg.max_retries,
                allow_negative_control_probe=True,
            )
        else:
            output_c = run_with_single_retry(
                contract=contract,
                provider=provider,
                max_retries=cfg.max_retries,
            )

        output_d = None
        if not sc["is_negative_control"] or sc_id == "SYNTH_NC_RESURRECTION":
            output_d = run_narrative_plan(
                contract=contract,
                provider=provider,
                max_retries=cfg.max_retries,
            )

        records.append(
            {
                "scenario_id": sc_id,
                "scenario_title": sc["scenario_title"],
                "is_negative_control": sc["is_negative_control"],
                "expected_behavior": sc["expected_behavior"],
                "round_classification": analysis.round_classification.value,
                "insight_quality": analysis.insight_quality.value,
                "primary_trigger": analysis.primary_trigger.value if analysis.primary_trigger else None,
                "ordinary_selected_fact_types": [f.fact_type.value for f in contract.facts],
                "ordinary_selected_fact_ids": [f.fact_id for f in contract.facts],
                "output_a_basic_recap": output_a,
                "output_b_deterministic_contextual": output_b,
                "output_c_freeform_ai": output_c.model_dump(mode="json"),
                "output_d_narrative_plan": output_d.model_dump(mode="json") if output_d else None,
            }
        )

    report = {
        "experiment_phase": "4A.1",
        "path_executed": "Path C: Verified Synthetic Registry -> Gemini 2.5 Flash (Zero Real Match Transmissions)",
        "provenance": provenance.model_dump(mode="json"),
        "provider": provider.provider_name,
        "model_id": provider.model_id,
        "configured_timeout_seconds": cfg.timeout_seconds,
        "enforced_server_deadline_seconds": getattr(provider, "enforced_server_deadline_seconds", cfg.timeout_seconds),
        "local_runtime_check": {
            "available": local_status_ok,
            "detail": local_status_msg,
        },
        "governance_checks": {
            "restricted_provenance_blocked": restricted_blocked,
            "unknown_provenance_blocked": unknown_blocked,
            "ordinary_outcome_only_zero_calls": ordinary_outcome_only_zero_calls,
        },
        "scenarios": records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run bounded Phase 4A.1 synthetic Gemini experiment.")
    parser.add_argument("--fixture-key", type=str, default="phase4a_synthetic_scenarios")
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--model", type=str, default=None)
    args = parser.parse_args()

    report = run_experiment(
        fixture_key=args.fixture_key,
        output_path=args.output,
        model_override=args.model,
    )
    print(f"Phase 4A.1 experiment complete: model={report['model_id']}, scenarios={len(report['scenarios'])}")
    print("Governance:", report["governance_checks"])
    for sc in report["scenarios"]:
        c_del = sc["output_c_freeform_ai"]["deliverable"]
        c_met = sc["output_c_freeform_ai"]["metrics"]
        d_info = ""
        if sc["output_d_narrative_plan"]:
            d_del = sc["output_d_narrative_plan"]["deliverable"]
            d_info = f" | D({d_del['delivery_label']}): {d_del['text']!r}"
        print(
            f"- {sc['scenario_id']}: C({c_del['delivery_label']}) reqs={c_met['provider_request_count']} "
            f"e2e={c_met['end_to_end_latency_ms']}ms text={c_del['text']!r}{d_info}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
