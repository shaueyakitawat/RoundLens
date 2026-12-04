"""Bounded Phase 4A experiment comparing Recap (A), Deterministic (B), and Grounded Gemini (C).

Permitted scope: runs ONLY on explicitly synthetic scenarios (SYNTHETIC_PERMITTED)
while restricted VCT match data stays local until human permission confirmation.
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
    FACT_SELECTION_SYSTEM_PROMPT,
    AiProviderConfig,
    DatasetClassification,
    ExperimentComparisonRecord,
    ExternalAiPermissionStatus,
    FactSelectionPlan,
    LocalAiProvider,
    PermissionDeniedError,
    build_fact_selection_user_prompt,
    build_llm_input_contract,
    create_ai_provider,
    ProviderExecutionError,
    render_basic_recap,
    render_contextual_deterministic_summary,
    render_selected_facts_explanation,
    run_with_single_retry,
)
from app.engine.round_analysis import analyze_match  # noqa: E402
from app.normalization.vct_hackathon import VctHackathonNormalizer  # noqa: E402

DEFAULT_FIXTURE = BACKEND_DIR / "tests" / "fixtures" / "synthetic_phase4a_scenarios.json"
DEFAULT_REPORT = REPO_ROOT / "evaluation" / "reports" / "phase4a_synthetic_experiment.json"


def _run_constrained_selection(
    *,
    contract,
    provider,
) -> dict[str, Any]:
    """Run constrained second experimental approach: LLM picks fact_ids + <=12w headline."""
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = provider.generate_structured(
                system_prompt=FACT_SELECTION_SYSTEM_PROMPT,
                user_prompt=build_fact_selection_user_prompt(contract),
                response_schema=FactSelectionPlan,
            )
            payload = (
                resp.parsed_json if resp.parsed_json is not None else json.loads(resp.raw_text)
            )
            plan = FactSelectionPlan.model_validate(payload)
            rendered_text, errors = render_selected_facts_explanation(plan, contract)
            return {
                "plan": plan.model_dump(mode="json"),
                "rendered_text": rendered_text,
                "errors": errors,
                "attempts": attempt + 1,
                "input_tokens": resp.input_tokens,
                "output_tokens": resp.output_tokens,
                "latency_ms": resp.latency_ms,
                "model_id": resp.model_id,
            }
        except ProviderExecutionError as exc:
            last_exc = exc
    return {
        "plan": None,
        "rendered_text": None,
        "errors": [str(last_exc)],
        "attempts": 2,
        "model_id": provider.model_id,
    }


def run_experiment(
    *,
    fixture_path: Path = DEFAULT_FIXTURE,
    output_path: Path = DEFAULT_REPORT,
    model_override: str | None = None,
) -> dict[str, Any]:
    load_dotenv(REPO_ROOT / ".env", override=False)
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

    raw_suite = json.loads(fixture_path.read_text(encoding="utf-8"))
    normalizer = VctHackathonNormalizer()
    records: list[dict[str, Any]] = []
    permission_gate_verified_block = False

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

        override_facts = None
        selector_note = None
        if sc_id == "SYNTH_NC_RESURRECTION":
            selected_types = {
                f.fact_type
                for f in (
                    analysis.selected_evidence.selected_facts
                    if analysis.selected_evidence
                    else []
                )
            }
            if "RESURRECTION_IMPACT" not in selected_types:
                override_facts = analysis.contextual_facts
                selector_note = (
                    "Phase 3 top-6 selector omitted RESURRECTION_IMPACT in favor of PLAYER_MULTI_KILL; "
                    "passed full contextual_facts for resurrection negative control."
                )

        contract = build_llm_input_contract(
            analysis,
            canonical_round=rnd,
            team_labels={t.team_id: t.name for t in match.teams},
            player_labels={p.player_id: p.display_name for p in match.maps[0].players},
            dataset_classification=DatasetClassification.SYNTHETIC_PERMITTED,
            synthetic_label=raw_suite["fixture_label"],
            override_facts=override_facts,
        )

        # Verify once before any synthetic AI run that RESTRICTED_LOCAL_ONLY blocks external calls.
        if not permission_gate_verified_block and sc_id == "SYNTH_ADV_REV":
            restricted_contract = build_llm_input_contract(
                analysis,
                canonical_round=rnd,
                dataset_classification=DatasetClassification.RESTRICTED_LOCAL_ONLY,
            )
            try:
                run_with_single_retry(
                    contract=restricted_contract,
                    provider=provider,
                    external_ai_processing=ExternalAiPermissionStatus.PENDING_HUMAN_CONFIRMATION,
                )
            except PermissionDeniedError:
                permission_gate_verified_block = True

        output_a = render_basic_recap(contract, canonical_round=rnd)
        output_b = render_contextual_deterministic_summary(contract)
        output_c = run_with_single_retry(
            contract=contract,
            provider=provider,
            external_ai_processing=ExternalAiPermissionStatus.PERMITTED,
            max_retries=cfg.max_retries,
        )

        # Compare constrained fact-selection approach on the 3 core positive synthetic scenarios.
        output_d = None
        if not sc["is_negative_control"]:
            output_d = _run_constrained_selection(contract=contract, provider=provider)

        rec = ExperimentComparisonRecord(
            scenario_id=sc_id,
            scenario_title=sc["scenario_title"],
            is_negative_control=sc["is_negative_control"],
            expected_behavior=sc["expected_behavior"],
            round_classification=analysis.round_classification,
            insight_quality=analysis.insight_quality,
            primary_trigger=analysis.primary_trigger,
            output_a_basic_recap=output_a,
            output_b_deterministic_contextual=output_b,
            output_c_grounded_ai=output_c,
            output_d_constrained_selection=output_d,
            fact_count=len(contract.facts),
            selected_fact_ids=[f.fact_id for f in contract.facts],
        ).model_dump(mode="json")
        if selector_note:
            rec["selector_note"] = selector_note
        records.append(rec)

    report = {
        "experiment_phase": "4A",
        "path_executed": "Path C: Synthetic Gemini Experiment (restricted data blocked by PENDING_HUMAN_CONFIRMATION)",
        "dataset_classification": "SYNTHETIC_PERMITTED",
        "provider": provider.provider_name,
        "model_id": provider.model_id,
        "local_runtime_check": {
            "available": local_status_ok,
            "detail": local_status_msg,
        },
        "permission_gate_verified_block": permission_gate_verified_block,
        "scenarios": records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Run bounded Phase 4A synthetic Gemini experiment.")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--model", type=str, default=None)
    args = parser.parse_args()

    report = run_experiment(
        fixture_path=args.fixture,
        output_path=args.output,
        model_override=args.model,
    )
    print(f"Experiment complete on model={report['model_id']}; scenarios={len(report['scenarios'])}")
    print(f"Permission gate blocked restricted test: {report['permission_gate_verified_block']}")
    for sc in report["scenarios"]:
        c = sc["output_c_grounded_ai"]
        print(
            f"- {sc['scenario_id']}: label={c['delivery_label']} attempts={c['attempts']} "
            f"tokens=({c['total_input_tokens']}in/{c['total_output_tokens']}out) "
            f"latency={c['total_latency_ms']}ms text={c['final_text']!r}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
