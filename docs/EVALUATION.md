# RoundLens — Phase 8A Technical Evaluation & Reproducibility Report

**Last Updated:** 2026-12-05 (Phase 8A Complete)  
**Baseline Commit:** `ded3386255052dbfb87b90e96c44e49dadeeca08`  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (v2.0, Section 20)

---

## 1. Evaluation Separation & Integrity Disclosures

RoundLens reports every evaluation dimension separately without blending into a single score:

1. **Unseen Synthetic Detector Evaluation (`SYNTHETIC_ENGINEERING_EVALUATION`):**
   - Ground truth (`evaluation/ground_truth/phase8a_expected_labels.json`, `phase8a_synthetic_cases.json`) was frozen with SHA-256 checksums in [`phase8a_manifest.json`](../evaluation/ground_truth/phase8a_manifest.json) **before** running the detector.
   - Labels are **`specification-derived synthetic test annotations`** with **`human_review: NOT_REVIEWED`**.
   - These 12 cases are excluded from the public replay registry and evaluated offline under locked `TriggerConfig` defaults (`rule_version: 1.0.0`, `min_advantage_margin: 2`, `min_clutch_opponents: 2`, `max_winner_equipment_ratio: 0.60`).
2. **Atomic Factual Claim & Citation Audit (`AGENT_ASSISTED_CLAIM_AUDIT`):**
   - Conducted across all `11` deployable `AI_NARRATIVE_PLAN` artifacts in `data/demo/precomputed_explanations/` and all `18` registered synthetic rounds.
   - Verification is **agent-assisted deterministic verification** (`human_review: NOT_REVIEWED`).
3. **Phase 8B Fan Comprehension Study (`NOT_YET_EVALUATED`):**
   - Study materials (`evaluation/fan_study/`) are prepared and ready, with **0 human responses** collected or fabricated.
4. **Professional Match Data (`BLOCKED_BY_PERMISSION`):**
   - No professional VCT telemetry or derived per-round pro evidence is published or sent to external LLMs.

---

## 2. Dimension A — Unseen Synthetic Detector Correctness (12 Cases)

Source: [`phase8a_detector_metrics.json`](../evaluation/reports/phase8a_detector_metrics.json), [`phase8a_detector_predictions.json`](../evaluation/reports/phase8a_detector_predictions.json).

- **Total Cases:** `12` (`6` positive upsets, `5` negative controls, `1` missing-equipment `INDETERMINATE` edge case).
- **Round Classification Exact Match:** `12 / 12` (`1.0`).
- **Exact Trigger-Set Match:** `12 / 12` (`1.0`).
- **Round-Level Upset Binary Metrics (11 evaluable, 1 unevaluable):**
  - `TP = 6`, `FP = 0`, `TN = 5`, `FN = 0`, `UNEVALUABLE = 1`
  - Precision: `1.0`, Recall: `1.0`, F1: `1.0`, Accuracy: `1.0`, Evaluation Coverage: `0.9167`.

| Trigger | TP | FP | TN | FN | UNEVALUABLE | Precision | Recall | F1 | Coverage |
|---|---|---|---|---|---|---|---|---|---|
| `ADVANTAGE_REVERSAL` | 3 | 0 | 9 | 0 | 0 | 1.0 | 1.0 | 1.0 | 1.0 |
| `CLUTCH` | 3 | 0 | 9 | 0 | 0 | 1.0 | 1.0 | 1.0 | 1.0 |
| `ECONOMY_UPSET` | 2 | 0 | 9 | 0 | 1 | 1.0 | 1.0 | 1.0 | 0.9167 |

---

## 3. Dimension B — Atomic Claim Groundedness & Citation Validity (11 Explanations)

Source: [`phase8a_claim_audit.json`](../evaluation/reports/phase8a_claim_audit.json), [`phase8a_citation_audit.json`](../evaluation/reports/phase8a_citation_audit.json).

- **Explanations Audited:** `11` deployable `AI_NARRATIVE_PLAN` artifacts (`0` external AI calls).
- **Atomic Claims Supported:** `53 / 53` (`grounded_claim_rate = 1.0`, `unsupported_claims = 0`).
- **Supporting Fact Citations Valid:** `28 / 28` (`citation_validity_rate = 1.0`).
- **Length Compliance:** `11 / 11` within `<= 40` words (observed range: `17–29` words) and `11 / 11` within `<= 2` sentences.
- **Frontend Presentation Fixes Applied Before Evaluation:**
  - `extractClutchVisual` ([evidence.ts](../frontend/src/lib/formatting/evidence.ts)) no longer treats `objective_interaction_count > 0` as a completed defuse when `ending_reason === "ELIMINATE"`.
  - `extractAdvantageReversalVisual` ([evidence.ts](../frontend/src/lib/formatting/evidence.ts)) no longer attaches disjoint `UNANSWERED_ELIMINATION_SEQUENCE` bursts.

---

## 4. Dimension C — Explanation Coverage & Negative Controls (18 Registered Rounds)

Source: [`phase8a_explanation_coverage.json`](../evaluation/reports/phase8a_explanation_coverage.json).

- **Registered Datasets:** `9` (`18` total rounds: `12` `UPSET`, `6` `NORMAL`).
- **AI Narrative Delivery (`READY` + `AI_NARRATIVE_PLAN`):** `11 / 12` upsets (`0.9167`).
- **Abstained (`ABSTAINED`):** `1 / 18` (`SYNTH_NC_OUTCOME_ONLY`, `OUTCOME_ONLY` negative control).
- **Normal Silence (`SILENT_NORMAL_ROUND`):** `6 / 6` normal rounds (`normal_silence_rate = 1.0`).

---

## 5. Dimension D — Warm-Cache HTTP Latency vs Historical Cold Generation

Source: [`phase8a_performance.json`](../evaluation/reports/phase8a_performance.json).

- **Warm-Cache HTTP Benchmark (55 local `TestClient` POST requests across 11 rounds, `0` provider calls):**
  - `cache_hit_ratio = 1.0` (`55 / 55`)
  - `min = 3.52 ms`, `median = 3.822 ms`, `p95 = 4.049 ms`, `max = 11.065 ms`.
- **Historical Cold Generation Reference ([`phase4b_synthetic_precompute_cold.json`](../evaluation/reports/phase4b_synthetic_precompute_cold.json)):**
  - `gemini-2.5-flash`, `8` rounds (`5` `AI_NARRATIVE_PLAN`, `1` deterministic fallback), `10` provider requests, `24,004` tokens, `34,847.65 ms` batch wall time.

---

## 6. Dimension E — Reproducibility

Run offline with zero external AI calls:

```bash
PYTHONPATH=backend .venv/bin/python backend/scripts/run_phase8a_evaluation.py
.venv/bin/pytest backend/tests/test_evaluation_metrics.py -q
```

---

## 7. Phase 8B Fan Study Readiness (`NOT_YET_EVALUATED`)

Prepared under [`evaluation/fan_study/`](../evaluation/fan_study/):
- [`consent_and_instructions.md`](../evaluation/fan_study/consent_and_instructions.md)
- [`study_examples.json`](../evaluation/fan_study/study_examples.json) (`5` verified synthetic examples)
- [`responses_template.json`](../evaluation/fan_study/responses_template.json) (`participants: []`)
- [`scoring_guide.md`](../evaluation/fan_study/scoring_guide.md)
- [`analyze_fan_study.py`](../evaluation/fan_study/analyze_fan_study.py)
