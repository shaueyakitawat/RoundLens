"""Reproducible Phase 8A technical evaluation suite (offline, zero external AI calls)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.cache import FileExplanationCache  # noqa: E402
from app.ai.narrative_renderer import NARRATIVE_RENDERER_VERSION  # noqa: E402
from app.ai.permissions import PERMISSION_POLICY_VERSION  # noqa: E402
from app.ai.prompts import PROMPT_VERSION  # noqa: E402
from app.core.config import AppSettings  # noqa: E402
from app.engine.round_analysis import analyze_match  # noqa: E402
from app.engine.trigger_config import DEFAULT_TRIGGER_CONFIG_FINGERPRINT, TriggerConfig  # noqa: E402
from app.main import create_app  # noqa: E402
from app.normalization.vct_hackathon import VctHackathonNormalizer  # noqa: E402
from app.repositories.dataset_repository import DatasetRepository  # noqa: E402
from app.schemas.api import PlaybackContext  # noqa: E402
from app.schemas.facts import FACT_SCHEMA_VERSION  # noqa: E402
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus, TriggerType  # noqa: E402
from app.services.replay_service import ReplayService  # noqa: E402
from scripts.phase8a_claim_inventory import (  # noqa: E402
    STRUCTURED_CLAIM_INVENTORY,
    ClaimVerdict,
    check_text_span_coverage,
    evaluate_citations_separately,
    verify_atomic_claim,
)

GT_DIR = REPO_ROOT / "evaluation" / "ground_truth"
REPORTS_DIR = REPO_ROOT / "evaluation" / "reports"
PRECOMPUTED_DIR = REPO_ROOT / "data" / "demo" / "precomputed_explanations"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_ground_truth_checksums(manifest_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text())
    verified_files: dict[str, Any] = {}
    for name, info in manifest["files"].items():
        fpath = REPO_ROOT / info["path"]
        actual = sha256_file(fpath)
        if actual != info["sha256"]:
            raise RuntimeError(
                f"Checksum mismatch for {name}: expected {info['sha256']}, got {actual}"
            )
        verified_files[name] = {
            "path": info["path"],
            "sha256": actual,
            "verified": True,
        }
    return {
        "manifest_version": manifest["manifest_version"],
        "dataset_id": manifest["dataset_id"],
        "annotation_type": manifest["annotation_type"],
        "human_review": manifest["human_review"],
        "frozen_before_detector_run": manifest["frozen_before_detector_run"],
        "files": verified_files,
    }


def compute_binary_metrics(
    *,
    tp: int,
    fp: int,
    tn: int,
    fn: int,
) -> dict[str, Any]:
    """Compute binary metrics strictly over evaluable rounds (separate from unevaluable)."""
    evaluable = tp + fp + tn + fn
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    f1 = (
        round((2 * precision * recall) / (precision + recall), 4)
        if precision is not None and recall is not None and (precision + recall) > 0
        else None
    )
    accuracy = round((tp + tn) / evaluable, 4) if evaluable > 0 else None
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "evaluable_count": evaluable,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
    }


def count_words(text: str) -> int:
    return len([w for w in re.split(r"\s+", text.strip()) if w])


def count_sentences(text: str) -> int:
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    return len(parts)


def run_detector_evaluation() -> tuple[dict[str, Any], dict[str, Any]]:
    manifest_info = verify_ground_truth_checksums(GT_DIR / "phase8a_manifest.json")
    cases_doc = json.loads((GT_DIR / "phase8a_synthetic_cases.json").read_text())
    labels_doc = json.loads((GT_DIR / "phase8a_expected_labels.json").read_text())
    expected_by_id = {c["case_id"]: c for c in labels_doc["cases"]}

    cfg = TriggerConfig()
    normalizer = VctHackathonNormalizer()
    predictions: list[dict[str, Any]] = []

    trigger_names = [
        TriggerType.ADVANTAGE_REVERSAL.value,
        TriggerType.CLUTCH.value,
        TriggerType.ECONOMY_UPSET.value,
    ]
    per_trigger_binary: dict[str, dict[str, int]] = {
        t: {"tp": 0, "fp": 0, "tn": 0, "fn": 0} for t in trigger_names
    }
    per_trigger_uneval: dict[str, dict[str, int]] = {
        t: {"expected_unevaluable": 0, "actual_unevaluable": 0, "exact_unevaluable_matches": 0}
        for t in trigger_names
    }
    upset_binary = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
    indet_agreement = {
        "expected_indeterminate": 0,
        "actual_indeterminate": 0,
        "exact_indeterminate_matches": 0,
    }
    classification_exact_matches = 0
    trigger_set_exact_matches = 0

    for case in cases_doc["cases"]:
        cid = case["case_id"]
        exp = expected_by_id[cid]
        b = case["bundle"]
        match, _ = normalizer.normalize(
            match_id=b["match_id"],
            tournaments=b["tournaments"],
            teams=b["teams"],
            players=b["players"],
            mappings=b["mappings"],
            raw_games_by_platform_id=b["games"],
        )
        analysis = analyze_match(match, config=cfg)[0]
        actual_class = analysis.round_classification.value
        actual_statuses = {
            tr.trigger_type.value: tr.evaluation_status.value
            for tr in analysis.individual_trigger_results
        }
        actual_triggered = sorted(
            tr.trigger_type.value
            for tr in analysis.individual_trigger_results
            if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED
        )
        expected_triggered = sorted(exp["expected_triggered"])

        class_match = actual_class == exp["expected_classification"]
        trig_set_match = actual_triggered == expected_triggered
        if class_match:
            classification_exact_matches += 1
        if trig_set_match:
            trigger_set_exact_matches += 1

        # Separate binary UPSET vs NORMAL classification from INDETERMINATE state agreement
        exp_indet = exp["expected_classification"] == RoundClassification.INDETERMINATE.value
        act_indet = actual_class == RoundClassification.INDETERMINATE.value
        if exp_indet:
            indet_agreement["expected_indeterminate"] += 1
        if act_indet:
            indet_agreement["actual_indeterminate"] += 1
        if exp_indet or act_indet:
            if exp_indet and act_indet:
                indet_agreement["exact_indeterminate_matches"] += 1
            else:
                upset_binary["fn" if exp["expected_classification"] == "UPSET" else "fp"] += 1
        else:
            exp_pos = exp["expected_classification"] == "UPSET"
            act_pos = actual_class == "UPSET"
            if exp_pos and act_pos:
                upset_binary["tp"] += 1
            elif not exp_pos and not act_pos:
                upset_binary["tn"] += 1
            elif not exp_pos and act_pos:
                upset_binary["fp"] += 1
            else:
                upset_binary["fn"] += 1

        for tname in trigger_names:
            exp_status = exp["expected_trigger_statuses"][tname]
            act_status = actual_statuses.get(tname, "UNEVALUABLE")
            if exp_status == "UNEVALUABLE":
                per_trigger_uneval[tname]["expected_unevaluable"] += 1
            if act_status == "UNEVALUABLE":
                per_trigger_uneval[tname]["actual_unevaluable"] += 1
            if exp_status == "UNEVALUABLE" or act_status == "UNEVALUABLE":
                if exp_status == act_status:
                    per_trigger_uneval[tname]["exact_unevaluable_matches"] += 1
                else:
                    per_trigger_binary[tname]["fn" if exp_status == "TRIGGERED" else "fp"] += 1
            else:
                e_t = exp_status == "TRIGGERED"
                a_t = act_status == "TRIGGERED"
                if e_t and a_t:
                    per_trigger_binary[tname]["tp"] += 1
                elif not e_t and not a_t:
                    per_trigger_binary[tname]["tn"] += 1
                elif not e_t and a_t:
                    per_trigger_binary[tname]["fp"] += 1
                else:
                    per_trigger_binary[tname]["fn"] += 1

        predictions.append(
            {
                "case_id": cid,
                "title": exp["title"],
                "bucket": exp["bucket"],
                "expected_classification": exp["expected_classification"],
                "actual_classification": actual_class,
                "classification_match": class_match,
                "expected_triggered": expected_triggered,
                "actual_triggered": actual_triggered,
                "trigger_set_match": trig_set_match,
                "expected_trigger_statuses": exp["expected_trigger_statuses"],
                "actual_trigger_statuses": actual_statuses,
                "detector_config_fingerprint": analysis.detector_config_fingerprint,
                "insight_quality": analysis.insight_quality.value,
                "selected_fact_types": (
                    [f.fact_type.value for f in analysis.selected_evidence.selected_facts]
                    if analysis.selected_evidence
                    else []
                ),
            }
        )

    total_cases = len(cases_doc["cases"])
    per_trigger_metrics = {}
    for tname in trigger_names:
        bin_m = compute_binary_metrics(**per_trigger_binary[tname])
        uneval_m = per_trigger_uneval[tname]
        per_trigger_metrics[tname] = {
            "binary_evaluable_metrics": bin_m,
            "unevaluable_state_agreement": {
                **uneval_m,
                "evaluable_coverage": round(bin_m["evaluable_count"] / total_cases, 4),
            },
        }

    round_binary_m = compute_binary_metrics(**upset_binary)
    metrics_report = {
        "report_type": "phase8a_detector_metrics",
        "evaluation_classification": "specification-derived synthetic engineering evaluation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ground_truth": manifest_info,
        "detector_config": {
            "config_fingerprint": DEFAULT_TRIGGER_CONFIG_FINGERPRINT,
            "rule_version": cfg.rule_version,
            "min_advantage_margin": cfg.min_advantage_margin,
            "min_clutch_opponents": cfg.min_clutch_opponents,
            "max_winner_equipment_ratio": cfg.max_winner_equipment_ratio,
            "answering_kill_window_seconds": cfg.answering_kill_window_seconds,
            "spike_detonation_seconds": cfg.spike_detonation_seconds,
            "max_evidence_facts": cfg.max_evidence_facts,
            "trigger_priority": [t.value for t in cfg.trigger_priority],
        },
        "implementation_versions": {
            "fact_schema_version": FACT_SCHEMA_VERSION,
            "prompt_version": PROMPT_VERSION,
            "narrative_renderer_version": NARRATIVE_RENDERER_VERSION,
            "permission_policy_version": PERMISSION_POLICY_VERSION,
        },
        "total_cases": total_cases,
        "classification_exact_match_count": classification_exact_matches,
        "classification_exact_accuracy": round(classification_exact_matches / total_cases, 4),
        "trigger_set_exact_match_count": trigger_set_exact_matches,
        "trigger_set_exact_accuracy": round(trigger_set_exact_matches / total_cases, 4),
        "binary_upset_classification_on_evaluable_rounds": round_binary_m,
        "indeterminate_state_agreement": {
            **indet_agreement,
            "indeterminate_agreement_rate": (
                round(
                    indet_agreement["exact_indeterminate_matches"]
                    / indet_agreement["expected_indeterminate"],
                    4,
                )
                if indet_agreement["expected_indeterminate"] > 0
                else None
            ),
            "evaluable_coverage": round(round_binary_m["evaluable_count"] / total_cases, 4),
        },
        "per_trigger_metrics": per_trigger_metrics,
    }
    predictions_report = {
        "report_type": "phase8a_detector_predictions",
        "evaluation_classification": "specification-derived synthetic engineering evaluation",
        "generated_at": metrics_report["generated_at"],
        "ground_truth": manifest_info,
        "detector_config_fingerprint": DEFAULT_TRIGGER_CONFIG_FINGERPRINT,
        "predictions": predictions,
    }
    return metrics_report, predictions_report


def _build_round_lookup(repo: DatasetRepository) -> dict[tuple[str, str], dict[str, Any]]:
    lookup: dict[tuple[str, str], dict[str, Any]] = {}
    for entry in repo.permitted_datasets:
        team_names = {t.team_id: t.name for t in entry.match.teams}
        player_names = {p.player_id: p.display_name for p in entry.match.maps[0].players}
        for rnum, r in entry.rounds_by_number.items():
            analysis = entry.analyses_by_round[rnum]
            round_state = entry.round_states_by_number[rnum]
            lookup[(entry.match.match_id, r.round_id)] = {
                "match": entry.match,
                "round": r,
                "round_state": round_state,
                "analysis": analysis,
                "team_names": team_names,
                "player_names": player_names,
            }
    return lookup


def run_explanation_and_coverage_audits() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="roundlens_phase8a_audit_") as tmpdir:
        tmp_path = Path(tmpdir)
        settings = AppSettings(
            explanation_runtime_generation_enabled=False,
            explanation_cache_dir=tmp_path / "synthetic_cache",
            restricted_cache_dir=tmp_path / "restricted_cache",
        )
        cache = FileExplanationCache(
            synthetic_dir=settings.explanation_cache_dir,
            restricted_dir=settings.restricted_cache_dir,
        )
        repo = DatasetRepository(settings=settings, cache=cache)
        repo.load_registered_datasets()
        service = ReplayService(settings=settings, repository=repo)
        lookup = _build_round_lookup(repo)

        manifest = json.loads((PRECOMPUTED_DIR / "manifest.json").read_text())
        claim_records: list[dict[str, Any]] = []
        citation_records: list[dict[str, Any]] = []

        total_claims = 0
        verdict_counts = {
            ClaimVerdict.SUPPORTED.value: 0,
            ClaimVerdict.UNSUPPORTED.value: 0,
            ClaimVerdict.CONTRADICTED.value: 0,
            ClaimVerdict.NOT_VERIFIABLE.value: 0,
        }
        word_limit_passes = 0
        sentence_limit_passes = 0
        all_spans_covered_count = 0

        # Separate structural & semantic citation counters
        fact_ref_total = 0
        fact_ref_resolved = 0
        event_ref_total = 0
        event_ref_resolved = 0
        round_scope_passed = 0
        excluded_future_passed = 0
        semantic_fact_claims_total = 0
        semantic_fact_claims_supported = 0

        for entry in manifest["entries"]:
            artifact_path = PRECOMPUTED_DIR / entry["filename"]
            artifact = json.loads(artifact_path.read_text())
            resp = artifact["response"]
            mid = entry["match_id"]
            rid = entry["round_id"]
            ctx = lookup[(mid, rid)]

            headline = resp["headline"]
            explanation = resp["explanation"]
            wc = count_words(explanation)
            sc = count_sentences(explanation)
            within_words = wc <= 40
            within_sentences = sc <= 2
            if within_words:
                word_limit_passes += 1
            if within_sentences:
                sentence_limit_passes += 1

            claims_spec = STRUCTURED_CLAIM_INVENTORY[(mid, rid)]
            span_cov = check_text_span_coverage(
                headline=headline,
                explanation=explanation,
                claims=claims_spec,
                team_names=ctx["team_names"],
                player_names=ctx["player_names"],
            )
            if span_cov["all_spans_matched"] and not span_cov["uncaptured_tokens"]:
                all_spans_covered_count += 1

            claim_results = [
                verify_atomic_claim(
                    c,
                    canonical_round=ctx["round"],
                    round_state=ctx["round_state"],
                    analysis=ctx["analysis"],
                    cited_fact_ids=resp["supporting_fact_ids"],
                    team_names=ctx["team_names"],
                    player_names=ctx["player_names"],
                )
                for c in claims_spec
            ]
            for res in claim_results:
                total_claims += 1
                verdict_counts[res["verdict"]] += 1

            cit_eval = evaluate_citations_separately(
                canonical_round=ctx["round"],
                analysis=ctx["analysis"],
                response_fact_ids=resp["supporting_fact_ids"],
                response_event_ids=resp.get("supporting_event_ids", []),
                claim_results=claim_results,
            )
            fact_ref_total += cit_eval["fact_reference_resolution"]["total"]
            fact_ref_resolved += cit_eval["fact_reference_resolution"]["resolved"]
            event_ref_total += cit_eval["event_reference_resolution"]["total"]
            event_ref_resolved += cit_eval["event_reference_resolution"]["resolved"]
            if cit_eval["correct_round_scope"]["passed"]:
                round_scope_passed += 1
            if cit_eval["absence_of_excluded_future_events"]["passed"]:
                excluded_future_passed += 1
            semantic_fact_claims_total += cit_eval["semantic_support_for_associated_claims"][
                "total_fact_backed_claims"
            ]
            semantic_fact_claims_supported += cit_eval["semantic_support_for_associated_claims"][
                "supported_and_cited_count"
            ]

            claim_records.append(
                {
                    "match_id": mid,
                    "round_id": rid,
                    "primary_trigger": resp.get("primary_trigger"),
                    "insight_quality": resp.get("insight_quality"),
                    "generation_source": resp.get("generation_source"),
                    "headline": headline,
                    "explanation": explanation,
                    "word_count": wc,
                    "sentence_count": sc,
                    "within_40_word_limit": within_words,
                    "within_2_sentence_limit": within_sentences,
                    "span_coverage": span_cov,
                    "atomic_claims": claim_results,
                    "all_claims_supported": all(
                        c["verdict"] == ClaimVerdict.SUPPORTED.value for c in claim_results
                    ),
                }
            )
            citation_records.append(
                {
                    "match_id": mid,
                    "round_id": rid,
                    **cit_eval,
                }
            )

        claim_audit_report = {
            "report_type": "phase8a_claim_audit",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "audit_method": "AGENT_ASSISTED_CLAIM_AUDIT",
            "verification_mode": "EXHAUSTIVE_STRUCTURED_CLAIM_INVENTORY",
            "human_review": "NOT_REVIEWED",
            "historical_v1_reference": "evaluation/reports/phase8a_claim_audit_historical_v1.json",
            "implementation_versions": {
                "fact_schema_version": FACT_SCHEMA_VERSION,
                "prompt_version": PROMPT_VERSION,
                "narrative_renderer_version": NARRATIVE_RENDERER_VERSION,
                "detector_config_fingerprint": DEFAULT_TRIGGER_CONFIG_FINGERPRINT,
            },
            "audited_explanation_count": len(claim_records),
            "explanations_with_complete_span_coverage": all_spans_covered_count,
            "total_atomic_claims": total_claims,
            "verdict_counts": verdict_counts,
            "supported_claims": verdict_counts[ClaimVerdict.SUPPORTED.value],
            "unsupported_claims": verdict_counts[ClaimVerdict.UNSUPPORTED.value],
            "contradicted_claims": verdict_counts[ClaimVerdict.CONTRADICTED.value],
            "not_verifiable_claims": verdict_counts[ClaimVerdict.NOT_VERIFIABLE.value],
            "grounded_claim_rate": round(
                verdict_counts[ClaimVerdict.SUPPORTED.value] / total_claims, 4
            )
            if total_claims
            else None,
            "explanations_within_40_words": word_limit_passes,
            "explanations_within_2_sentences": sentence_limit_passes,
            "word_counts": [r["word_count"] for r in claim_records],
            "records": claim_records,
        }

        citation_audit_report = {
            "report_type": "phase8a_citation_audit",
            "generated_at": claim_audit_report["generated_at"],
            "audit_method": "AGENT_ASSISTED_CLAIM_AUDIT",
            "human_review": "NOT_REVIEWED",
            "audited_explanation_count": len(citation_records),
            "separate_metrics": {
                "fact_reference_resolution": {
                    "resolved": fact_ref_resolved,
                    "total": fact_ref_total,
                    "rate": round(fact_ref_resolved / fact_ref_total, 4)
                    if fact_ref_total
                    else None,
                },
                "event_reference_resolution": {
                    "resolved": event_ref_resolved,
                    "total": event_ref_total,
                    "rate": round(event_ref_resolved / event_ref_total, 4)
                    if event_ref_total
                    else None,
                },
                "correct_round_scope": {
                    "passed_explanations": round_scope_passed,
                    "total_explanations": len(citation_records),
                    "rate": round(round_scope_passed / len(citation_records), 4)
                    if citation_records
                    else None,
                },
                "absence_of_excluded_future_events": {
                    "passed_explanations": excluded_future_passed,
                    "total_explanations": len(citation_records),
                    "rate": round(excluded_future_passed / len(citation_records), 4)
                    if citation_records
                    else None,
                },
                "semantic_support_for_associated_claims": {
                    "supported_and_cited_claims": semantic_fact_claims_supported,
                    "total_fact_backed_claims": semantic_fact_claims_total,
                    "rate": round(
                        semantic_fact_claims_supported / semantic_fact_claims_total, 4
                    )
                    if semantic_fact_claims_total
                    else None,
                },
            },
            "records": citation_records,
        }

        # Coverage across all 18 registered synthetic rounds
        coverage_records: list[dict[str, Any]] = []

        async def _collect_coverage() -> None:
            for ds in repo.permitted_datasets:
                for rnum, rnd in sorted(ds.rounds_by_number.items()):
                    analysis = ds.analyses_by_round[rnum]
                    exp_dto = await service.get_round_explanation(
                        ds.match.match_id,
                        ds.match.maps[0].map_id,
                        rnum,
                        playback_context=PlaybackContext.ROUND_COMPLETE,
                    )
                    coverage_records.append(
                        {
                            "match_id": ds.match.match_id,
                            "round_id": rnd.round_id,
                            "round_number": rnd.round_number,
                            "classification": analysis.round_classification.value,
                            "insight_quality": analysis.insight_quality.value,
                            "eligible_for_ai_explanation": analysis.eligible_for_ai_explanation,
                            "delivery_status": exp_dto.delivery_status,
                            "generation_source": exp_dto.generation_source,
                            "cache_hit": exp_dto.cache_hit,
                            "word_count": count_words(exp_dto.explanation)
                            if exp_dto.explanation
                            else 0,
                        }
                    )

        asyncio.run(_collect_coverage())

        upset_total = sum(1 for r in coverage_records if r["classification"] == "UPSET")
        genuinely_eligible_total = sum(
            1 for r in coverage_records if r["eligible_for_ai_explanation"]
        )
        normal_total = sum(1 for r in coverage_records if r["classification"] == "NORMAL")
        indet_total = sum(1 for r in coverage_records if r["classification"] == "INDETERMINATE")
        ready_ai = sum(
            1
            for r in coverage_records
            if r["delivery_status"] == "READY"
            and r["generation_source"] == "AI_NARRATIVE_PLAN"
        )
        ready_ai_eligible = sum(
            1
            for r in coverage_records
            if r["eligible_for_ai_explanation"]
            and r["delivery_status"] == "READY"
            and r["generation_source"] == "AI_NARRATIVE_PLAN"
        )
        ready_det = sum(
            1
            for r in coverage_records
            if r["delivery_status"] == "READY"
            and r["generation_source"] == "DETERMINISTIC_SUMMARY"
        )
        silent_normal = sum(
            1 for r in coverage_records if r["delivery_status"] == "SILENT_NORMAL_ROUND"
        )
        abstained = sum(1 for r in coverage_records if r["delivery_status"] == "ABSTAINED")

        coverage_report = {
            "report_type": "phase8a_explanation_coverage",
            "generated_at": claim_audit_report["generated_at"],
            "total_registered_datasets": len(repo.permitted_datasets),
            "total_registered_rounds": len(coverage_records),
            "upset_rounds": upset_total,
            "genuinely_ai_eligible_rounds": genuinely_eligible_total,
            "normal_rounds": normal_total,
            "indeterminate_rounds": indet_total,
            "ready_ai_narrative_plan": ready_ai,
            "ready_ai_on_eligible_rounds": ready_ai_eligible,
            "ready_deterministic_summary": ready_det,
            "silent_normal_round": silent_normal,
            "abstained": abstained,
            "ai_explanations_delivered_over_all_detected_upsets": round(
                ready_ai / upset_total, 4
            )
            if upset_total
            else None,
            "ai_explanations_delivered_over_genuinely_ai_eligible_rounds": round(
                ready_ai_eligible / genuinely_eligible_total, 4
            )
            if genuinely_eligible_total
            else None,
            "normal_silence_rate": round(silent_normal / normal_total, 4)
            if normal_total
            else None,
            "records": coverage_records,
        }

        return claim_audit_report, citation_audit_report, coverage_report


def run_warm_cache_performance_benchmark() -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="roundlens_phase8a_bench_") as tmpdir:
        tmp_path = Path(tmpdir)
        settings = AppSettings(
            explanation_runtime_generation_enabled=False,
            explanation_cache_dir=tmp_path / "synthetic_cache",
            restricted_cache_dir=tmp_path / "restricted_cache",
        )
        app = create_app(settings=settings)
        manifest = json.loads((PRECOMPUTED_DIR / "manifest.json").read_text())
        entries = manifest["entries"]

        latencies_ms: list[float] = []
        cache_hits = 0
        total_requests = 0

        with TestClient(app) as client:
            repo: DatasetRepository = app.state.repository
            lookup = _build_round_lookup(repo)
            targets = []
            for e in entries:
                ctx = lookup[(e["match_id"], e["round_id"])]
                targets.append(
                    f"/api/v1/matches/{e['match_id']}/maps/{ctx['match'].maps[0].map_id}/rounds/{ctx['round'].round_number}/explanation"
                )

            # Warm-up pass
            for url in targets:
                client.post(url, json={"playback_context": "ROUND_COMPLETE"})

            # Measured 5 passes (55 in-process ASGI POST calls against isolated writable temp cache)
            for _ in range(5):
                for url in targets:
                    t0 = time.perf_counter()
                    resp = client.post(url, json={"playback_context": "ROUND_COMPLETE"})
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    if resp.status_code != 200:
                        raise RuntimeError(f"Benchmark HTTP {resp.status_code} on {url}")
                    body = resp.json()
                    if body.get("cache_hit"):
                        cache_hits += 1
                    total_requests += 1
                    latencies_ms.append(round(elapsed_ms, 3))

    sorted_lat = sorted(latencies_ms)
    p95_idx = min(len(sorted_lat) - 1, max(0, math.ceil(0.95 * len(sorted_lat)) - 1))

    cold_ref = json.loads((REPORTS_DIR / "phase4b_synthetic_precompute_cold.json").read_text())
    return {
        "report_type": "phase8a_performance",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "warm_cache_http_benchmark": {
            "measurement_scope": (
                "Local in-process ASGI latency (FastAPI TestClient POST /explanation against "
                "temporary writable cache hydrated from read-only committed artifacts)"
            ),
            "committed_artifacts_mutated": False,
            "rounds_benchmarked": len(entries),
            "passes": 5,
            "total_requests": total_requests,
            "cache_hits": cache_hits,
            "cache_hit_ratio": round(cache_hits / total_requests, 4) if total_requests else None,
            "provider_requests": 0,
            "min_ms": min(sorted_lat),
            "median_ms": round(statistics.median(sorted_lat), 3),
            "p95_ms": sorted_lat[p95_idx],
            "max_ms": max(sorted_lat),
        },
        "historical_cold_generation_reference": {
            "source_report": "evaluation/reports/phase4b_synthetic_precompute_cold.json",
            "model": cold_ref["model_configured"],
            "total_rounds": cold_ref["totals"]["total_rounds"],
            "ai_narrative_plan_count": cold_ref["totals"]["ai_narrative_plan"],
            "provider_requests": cold_ref["totals"]["provider_requests"],
            "total_tokens": cold_ref["totals"]["total_tokens"],
            "batch_wall_ms": cold_ref["totals"]["batch_wall_ms"],
        },
    }


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    detector_metrics, detector_predictions = run_detector_evaluation()
    claim_audit, citation_audit, coverage_report = run_explanation_and_coverage_audits()
    perf_report = run_warm_cache_performance_benchmark()

    (REPORTS_DIR / "phase8a_detector_metrics.json").write_text(
        json.dumps(detector_metrics, indent=2) + "\n"
    )
    (REPORTS_DIR / "phase8a_detector_predictions.json").write_text(
        json.dumps(detector_predictions, indent=2) + "\n"
    )
    (REPORTS_DIR / "phase8a_claim_audit.json").write_text(
        json.dumps(claim_audit, indent=2) + "\n"
    )
    (REPORTS_DIR / "phase8a_citation_audit.json").write_text(
        json.dumps(citation_audit, indent=2) + "\n"
    )
    (REPORTS_DIR / "phase8a_explanation_coverage.json").write_text(
        json.dumps(coverage_report, indent=2) + "\n"
    )
    (REPORTS_DIR / "phase8a_performance.json").write_text(
        json.dumps(perf_report, indent=2) + "\n"
    )

    print("Phase 8A reports written:")
    print(f"- Detector binary metrics (evaluable={detector_metrics['binary_upset_classification_on_evaluable_rounds']['evaluable_count']}): {detector_metrics['binary_upset_classification_on_evaluable_rounds']}")
    print(f"- Indeterminate state agreement: {detector_metrics['indeterminate_state_agreement']}")
    print(f"- Exhaustive claim audit: {claim_audit['verdict_counts']} / {claim_audit['total_atomic_claims']} total claims")
    print(f"- Citation separate metrics: {citation_audit['separate_metrics']}")
    print(f"- Coverage: upsets={coverage_report['ai_explanations_delivered_over_all_detected_upsets']}, eligible={coverage_report['ai_explanations_delivered_over_genuinely_ai_eligible_rounds']}, normal_silence={coverage_report['normal_silence_rate']}")
    print(f"- Local in-process ASGI warm cache median ms: {perf_report['warm_cache_http_benchmark']['median_ms']}")


if __name__ == "__main__":
    main()
