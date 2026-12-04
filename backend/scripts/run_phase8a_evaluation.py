"""Reproducible Phase 8A technical evaluation suite (offline, zero external AI calls)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import statistics
import sys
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
from app.main import create_app  # noqa: E402
from app.core.config import AppSettings  # noqa: E402
from app.engine.round_analysis import analyze_match  # noqa: E402
from app.normalization.vct_hackathon import VctHackathonNormalizer  # noqa: E402
from app.repositories.dataset_repository import DatasetRepository  # noqa: E402
from app.schemas.api import PlaybackContext  # noqa: E402
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus, TriggerType  # noqa: E402
from app.services.replay_service import ReplayService  # noqa: E402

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
    unevaluable: int = 0,
) -> dict[str, Any]:
    evaluable = tp + fp + tn + fn
    total = evaluable + unevaluable
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    f1 = (
        round((2 * precision * recall) / (precision + recall), 4)
        if precision is not None and recall is not None and (precision + recall) > 0
        else None
    )
    accuracy = round((tp + tn) / evaluable, 4) if evaluable > 0 else None
    coverage = round(evaluable / total, 4) if total > 0 else None
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "unevaluable": unevaluable,
        "evaluable_count": evaluable,
        "total_count": total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": accuracy,
        "evaluation_coverage": coverage,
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

    normalizer = VctHackathonNormalizer()
    predictions: list[dict[str, Any]] = []

    trigger_names = [
        TriggerType.ADVANTAGE_REVERSAL.value,
        TriggerType.CLUTCH.value,
        TriggerType.ECONOMY_UPSET.value,
    ]
    per_trigger_counts: dict[str, dict[str, int]] = {
        t: {"tp": 0, "fp": 0, "tn": 0, "fn": 0, "unevaluable": 0}
        for t in trigger_names
    }
    upset_counts = {"tp": 0, "fp": 0, "tn": 0, "fn": 0, "unevaluable": 0}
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
        analysis = analyze_match(match)[0]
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

        # Round-level UPSET vs non-UPSET (excluding INDETERMINATE from binary accuracy unless mismatched)
        if exp["expected_classification"] == RoundClassification.INDETERMINATE.value or actual_class == RoundClassification.INDETERMINATE.value:
            if class_match:
                upset_counts["unevaluable"] += 1
            else:
                upset_counts["fn" if exp["expected_classification"] == "UPSET" else "fp"] += 1
        else:
            exp_pos = exp["expected_classification"] == "UPSET"
            act_pos = actual_class == "UPSET"
            if exp_pos and act_pos:
                upset_counts["tp"] += 1
            elif not exp_pos and not act_pos:
                upset_counts["tn"] += 1
            elif not exp_pos and act_pos:
                upset_counts["fp"] += 1
            else:
                upset_counts["fn"] += 1

        for tname in trigger_names:
            exp_status = exp["expected_trigger_statuses"][tname]
            act_status = actual_statuses.get(tname, "UNEVALUABLE")
            if exp_status == "UNEVALUABLE" or act_status == "UNEVALUABLE":
                if exp_status == act_status:
                    per_trigger_counts[tname]["unevaluable"] += 1
                else:
                    per_trigger_counts[tname]["fn" if exp_status == "TRIGGERED" else "fp"] += 1
            else:
                e_t = exp_status == "TRIGGERED"
                a_t = act_status == "TRIGGERED"
                if e_t and a_t:
                    per_trigger_counts[tname]["tp"] += 1
                elif not e_t and not a_t:
                    per_trigger_counts[tname]["tn"] += 1
                elif not e_t and a_t:
                    per_trigger_counts[tname]["fp"] += 1
                else:
                    per_trigger_counts[tname]["fn"] += 1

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
                "insight_quality": analysis.insight_quality.value,
                "selected_fact_types": (
                    [f.fact_type.value for f in analysis.selected_evidence.selected_facts]
                    if analysis.selected_evidence
                    else []
                ),
            }
        )

    total_cases = len(cases_doc["cases"])
    per_trigger_metrics = {
        tname: compute_binary_metrics(**per_trigger_counts[tname])
        for tname in trigger_names
    }
    round_upset_metrics = compute_binary_metrics(**upset_counts)

    metrics_report = {
        "report_type": "phase8a_detector_metrics",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ground_truth": manifest_info,
        "total_cases": total_cases,
        "classification_exact_match_count": classification_exact_matches,
        "classification_exact_accuracy": round(classification_exact_matches / total_cases, 4),
        "trigger_set_exact_match_count": trigger_set_exact_matches,
        "trigger_set_exact_accuracy": round(trigger_set_exact_matches / total_cases, 4),
        "round_level_upset_metrics": round_upset_metrics,
        "per_trigger_metrics": per_trigger_metrics,
    }
    predictions_report = {
        "report_type": "phase8a_detector_predictions",
        "generated_at": metrics_report["generated_at"],
        "ground_truth": manifest_info,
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
            lookup[(entry.match.match_id, r.round_id)] = {
                "match": entry.match,
                "round": r,
                "analysis": analysis,
                "team_names": team_names,
                "player_names": player_names,
            }
    return lookup


def _verify_atomic_claims(
    *,
    headline: str,
    explanation: str,
    supporting_fact_ids: list[str],
    ctx: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Decompose headline + explanation into atomic claims and verify against facts."""
    analysis = ctx["analysis"]
    r = ctx["round"]
    team_names: dict[str, str] = ctx["team_names"]
    selected_facts = (
        analysis.selected_evidence.selected_facts if analysis.selected_evidence else []
    )
    facts_by_id = {f.fact_id: f for f in selected_facts}
    winner_name = team_names.get(r.winner_team_id or "", "")
    loser_id = next((tid for tid in team_names if tid != r.winner_team_id), None)
    loser_name = team_names.get(loser_id or "", "")
    combined_text = f"{headline} {explanation}".strip()

    claims: list[dict[str, Any]] = []

    # Claim 1: Round number reference
    round_matches = re.findall(r"\bRound\s+(\d+)\b", combined_text)
    if round_matches:
        ok = all(int(rn) == r.round_number for rn in round_matches)
        claims.append(
            {
                "claim": f"References Round {r.round_number}",
                "status": "SUPPORTED" if ok else "UNSUPPORTED",
                "evidence_source": f"round_number={r.round_number}",
            }
        )

    # Claim 2: Winning team attribution
    if winner_name and winner_name in combined_text:
        claims.append(
            {
                "claim": f"Identifies {winner_name} as winning/recovering team",
                "status": "SUPPORTED",
                "evidence_source": f"winner_team_id={r.winner_team_id}",
            }
        )

    # Claim 3: Numerical lead / parity / clutch ratios (e.g. 5v3, 1v2, 1v3)
    ratio_matches = re.findall(r"\b(\d+v\d+)\b", combined_text)
    fact_payload_str = json.dumps(
        [f.payload.model_dump(mode="json") for f in selected_facts]
    )
    for ratio in ratio_matches:
        left, right = [int(x) for x in ratio.split("v")]
        supported = False
        source = "NOT_FOUND"
        for f in selected_facts:
            p = f.payload.model_dump(mode="json")
            if f.fact_type.value == "ADVANTAGE_PEAK":
                if (p.get("loser_surviving"), p.get("winner_surviving")) in (
                    (left, right),
                    (right, left),
                ):
                    supported = True
                    source = f.fact_id
            elif f.fact_type.value == "CLUTCH_PERFORMANCE":
                if (left == 1 and right == p.get("opponent_count")) or (
                    right == 1 and left == p.get("opponent_count")
                ):
                    supported = True
                    source = f.fact_id
            elif f.fact_type.value in ("PARITY_RESTORED", "ADVANTAGE_TRANSFERRED"):
                key = (
                    "alive_at_parity"
                    if f.fact_type.value == "PARITY_RESTORED"
                    else "alive_after_transfer"
                )
                alive = p.get(key, {})
                vals = list(alive.values())
                if len(vals) == 2 and sorted(vals) == sorted([left, right]):
                    supported = True
                    source = f.fact_id
        claims.append(
            {
                "claim": f"Numerical ratio {ratio}",
                "status": "SUPPORTED" if supported else "UNSUPPORTED",
                "evidence_source": source,
            }
        )

    # Claim 4: Equipment values / weapon mentions
    eq_facts = [f for f in selected_facts if f.fact_type.value == "EQUIPMENT_DISPARITY"]
    if eq_facts:
        eq_p = eq_facts[0].payload.model_dump(mode="json")
        for num_str in re.findall(r"\b(\d{4,5})\b", combined_text):
            val = int(num_str)
            ok = val in (
                eq_p.get("winner_equipment_value"),
                eq_p.get("loser_equipment_value"),
            )
            claims.append(
                {
                    "claim": f"Equipment value {val}",
                    "status": "SUPPORTED" if ok else "UNSUPPORTED",
                    "evidence_source": eq_facts[0].fact_id if ok else "NOT_FOUND",
                }
            )
    for w_name in ("Sheriff", "Vandal", "Phantom", "Classic", "Spectre", "Marshal"):
        if w_name in combined_text:
            ok = w_name in fact_payload_str
            claims.append(
                {
                    "claim": f"Weapon mention {w_name}",
                    "status": "SUPPORTED" if ok else "UNSUPPORTED",
                    "evidence_source": "selected_facts_weapon_payload" if ok else "NOT_FOUND",
                }
            )

    # Claim 4b: Unanswered elimination burst count/duration
    burst_facts = [
        f for f in selected_facts if f.fact_type.value == "UNANSWERED_ELIMINATION_SEQUENCE"
    ]
    burst_match = re.search(r"(\d+)\s+consecutive\s+eliminations(?:\s+in\s+([0-9.]+)s)?", combined_text)
    if burst_match:
        cnt = int(burst_match.group(1))
        dur = float(burst_match.group(2)) if burst_match.group(2) else None
        matched_burst = next(
            (
                f
                for f in burst_facts
                if f.payload.model_dump(mode="json").get("elimination_count") == cnt
                and (
                    dur is None
                    or round(float(f.payload.model_dump(mode="json").get("duration_seconds", -1)), 1)
                    == round(dur, 1)
                )
            ),
            None,
        )
        claims.append(
            {
                "claim": f"Unanswered elimination burst ({cnt} kills{f' in {dur}s' if dur is not None else ''})",
                "status": "SUPPORTED" if matched_burst is not None else "UNSUPPORTED",
                "evidence_source": matched_burst.fact_id if matched_burst is not None else "NOT_FOUND",
            }
        )

    # Claim 5: Objective outcome / defuse disambiguation
    if "defuse" in combined_text.lower() or "defused" in combined_text.lower():
        obj_facts = [f for f in selected_facts if f.fact_type.value == "OBJECTIVE_RESOLUTION"]
        clutch_facts = [f for f in selected_facts if f.fact_type.value == "CLUTCH_PERFORMANCE"]
        if "defused" in combined_text.lower() or "completing the defuse" in combined_text.lower():
            ok = (
                r.ending_reason is not None and r.ending_reason.value == "DEFUSE"
            ) or any(
                f.payload.model_dump(mode="json").get("objective_status") == "DEFUSED"
                for f in obj_facts
            )
        else:
            ok = bool(obj_facts) or any(
                (f.payload.model_dump(mode="json").get("objective_interaction_count") or 0) > 0
                for f in clutch_facts
            )
        claims.append(
            {
                "claim": "Defuse / objective resolution claim",
                "status": "SUPPORTED" if ok else "UNSUPPORTED",
                "evidence_source": obj_facts[0].fact_id if obj_facts else f"ending_reason={r.ending_reason}",
            }
        )

    # Claim 6: Resurrection / temporary downed state / loser mention
    if "revive" in combined_text.lower() or "resurrection" in combined_text.lower():
        rev_facts = [f for f in selected_facts if f.fact_type.value == "RESURRECTION_IMPACT"]
        claims.append(
            {
                "claim": "Resurrection event occurred",
                "status": "SUPPORTED" if rev_facts else "UNSUPPORTED",
                "evidence_source": rev_facts[0].fact_id if rev_facts else "NOT_FOUND",
            }
        )
    if loser_name and loser_name in combined_text:
        claims.append(
            {
                "claim": f"Identifies {loser_name} as opposing team",
                "status": "SUPPORTED",
                "evidence_source": f"loser_team_id={loser_id}",
            }
        )

    # Citation checks
    citations: list[dict[str, Any]] = []
    for fid in supporting_fact_ids:
        fact = facts_by_id.get(fid)
        citations.append(
            {
                "fact_id": fid,
                "exists_in_selected_evidence": fact is not None,
                "fact_type": fact.fact_type.value if fact is not None else None,
                "evidence_status": fact.evidence_status.value if fact is not None else None,
            }
        )

    return claims, citations


def run_explanation_and_coverage_audits() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    settings = AppSettings(
        explanation_runtime_generation_enabled=False,
        explanation_cache_dir=PRECOMPUTED_DIR,
    )
    cache = FileExplanationCache(
        synthetic_dir=PRECOMPUTED_DIR,
        restricted_dir=REPO_ROOT / "evaluation" / "cache" / "phase8a_restricted_unused",
    )
    repo = DatasetRepository(settings=settings, cache=cache)
    repo.load_registered_datasets()
    service = ReplayService(settings=settings, repository=repo)
    lookup = _build_round_lookup(repo)

    manifest = json.loads((PRECOMPUTED_DIR / "manifest.json").read_text())
    claim_records: list[dict[str, Any]] = []
    citation_records: list[dict[str, Any]] = []

    total_claims = 0
    supported_claims = 0
    unsupported_claims = 0
    total_citations = 0
    valid_citations = 0
    word_limit_passes = 0
    sentence_limit_passes = 0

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

        claims, citations = _verify_atomic_claims(
            headline=headline,
            explanation=explanation,
            supporting_fact_ids=resp["supporting_fact_ids"],
            ctx=ctx,
        )
        for c in claims:
            total_claims += 1
            if c["status"] == "SUPPORTED":
                supported_claims += 1
            else:
                unsupported_claims += 1
        for cit in citations:
            total_citations += 1
            if cit["exists_in_selected_evidence"]:
                valid_citations += 1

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
                "atomic_claims": claims,
                "all_claims_supported": all(c["status"] == "SUPPORTED" for c in claims),
            }
        )
        citation_records.append(
            {
                "match_id": mid,
                "round_id": rid,
                "supporting_fact_count": len(resp["supporting_fact_ids"]),
                "all_citations_valid": len(citations) > 0 and all(c["exists_in_selected_evidence"] for c in citations),
                "citations": citations,
            }
        )

    claim_audit_report = {
        "report_type": "phase8a_claim_audit",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "audit_method": "AGENT_ASSISTED_DETERMINISTIC_CLAIM_VERIFICATION",
        "human_review": "NOT_REVIEWED",
        "audited_explanation_count": len(claim_records),
        "total_atomic_claims": total_claims,
        "supported_claims": supported_claims,
        "unsupported_claims": unsupported_claims,
        "grounded_claim_rate": round(supported_claims / total_claims, 4) if total_claims else None,
        "explanations_within_40_words": word_limit_passes,
        "explanations_within_2_sentences": sentence_limit_passes,
        "word_counts": [r["word_count"] for r in claim_records],
        "records": claim_records,
    }

    citation_audit_report = {
        "report_type": "phase8a_citation_audit",
        "generated_at": claim_audit_report["generated_at"],
        "audited_explanation_count": len(citation_records),
        "total_fact_citations": total_citations,
        "valid_fact_citations": valid_citations,
        "citation_validity_rate": round(valid_citations / total_citations, 4) if total_citations else None,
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
                            "delivery_status": exp_dto.delivery_status,
                            "generation_source": exp_dto.generation_source,
                            "cache_hit": exp_dto.cache_hit,
                            "word_count": count_words(exp_dto.explanation) if exp_dto.explanation else 0,
                        }
                    )
    asyncio.run(_collect_coverage())

    upset_total = sum(1 for r in coverage_records if r["classification"] == "UPSET")
    normal_total = sum(1 for r in coverage_records if r["classification"] == "NORMAL")
    indet_total = sum(1 for r in coverage_records if r["classification"] == "INDETERMINATE")
    ready_ai = sum(
        1 for r in coverage_records
        if r["delivery_status"] == "READY" and r["generation_source"] == "AI_NARRATIVE_PLAN"
    )
    ready_det = sum(
        1 for r in coverage_records
        if r["delivery_status"] == "READY" and r["generation_source"] == "DETERMINISTIC_SUMMARY"
    )
    silent_normal = sum(1 for r in coverage_records if r["delivery_status"] == "SILENT_NORMAL_ROUND")
    abstained = sum(1 for r in coverage_records if r["delivery_status"] == "ABSTAINED")

    coverage_report = {
        "report_type": "phase8a_explanation_coverage",
        "generated_at": claim_audit_report["generated_at"],
        "total_registered_datasets": len(repo.permitted_datasets),
        "total_registered_rounds": len(coverage_records),
        "upset_rounds": upset_total,
        "normal_rounds": normal_total,
        "indeterminate_rounds": indet_total,
        "ready_ai_narrative_plan": ready_ai,
        "ready_deterministic_summary": ready_det,
        "silent_normal_round": silent_normal,
        "abstained": abstained,
        "ai_coverage_of_upsets": round(ready_ai / upset_total, 4) if upset_total else None,
        "normal_silence_rate": round(silent_normal / normal_total, 4) if normal_total else None,
        "records": coverage_records,
    }

    return claim_audit_report, citation_audit_report, coverage_report


def run_warm_cache_performance_benchmark() -> dict[str, Any]:
    settings = AppSettings(
        explanation_runtime_generation_enabled=False,
        explanation_cache_dir=PRECOMPUTED_DIR,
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

        # Measured 5 passes (55 HTTP POST calls)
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
            "measurement_scope": "FastAPI TestClient local ASGI warm-cache GET /explanation",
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
    print(f"- Detector round upset metrics: {detector_metrics['round_level_upset_metrics']}")
    print(f"- Detector classification exact accuracy: {detector_metrics['classification_exact_accuracy']}")
    print(f"- Detector trigger set exact accuracy: {detector_metrics['trigger_set_exact_accuracy']}")
    print(f"- Claim audit: {claim_audit['supported_claims']}/{claim_audit['total_atomic_claims']} supported")
    print(f"- Citation audit: {citation_audit['valid_fact_citations']}/{citation_audit['total_fact_citations']} valid")
    print(f"- Coverage: {coverage_report['ready_ai_narrative_plan']} AI, {coverage_report['silent_normal_round']} silent, {coverage_report['abstained']} abstained / {coverage_report['total_registered_rounds']} rounds")
    print(f"- Warm cache median HTTP ms: {perf_report['warm_cache_http_benchmark']['median_ms']}")


if __name__ == "__main__":
    main()
