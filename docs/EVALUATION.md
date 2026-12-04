# RoundLens — Technical Evaluation, Groundedness & Fan-Study Protocol

**Last Updated:** 2026-12-05 (Phase 8B Secondary Fan Research Added)  
**Baseline Commit:** `8d4de05f943c5c44446d9ed420d89990ba49d825`  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (v2.0, Section 20)

---

## 1. Evaluation Separation & Integrity Disclosures

RoundLens reports every evaluation dimension separately without blending into a single score:

1. **Specification-Derived Synthetic Engineering Evaluation (`SYNTHETIC_ENGINEERING_EVALUATION`):**
   - Ground truth ([`phase8a_expected_labels.json`](../evaluation/ground_truth/phase8a_expected_labels.json), [`phase8a_synthetic_cases.json`](../evaluation/ground_truth/phase8a_synthetic_cases.json)) was frozen with SHA-256 checksums in [`phase8a_manifest.json`](../evaluation/ground_truth/phase8a_manifest.json) **before** running the detector.
   - Labels are **`specification-derived synthetic test annotations`** with **`human_review: NOT_REVIEWED`**.
   - Excluded from the public replay registry and evaluated offline under detector config fingerprint **`dff0ebb2b3ce6589`** (`rule_version: 1.0.0`, `min_advantage_margin: 2`, `min_clutch_opponents: 2`, `max_winner_equipment_ratio: 0.60`, `fact_schema_version: 2.2.0`, `prompt_version: 4b.1.0`, `narrative_renderer_version: 5.0.0`, `permission_policy_version: 5.0.0`).
2. **Exhaustive Structured Atomic Claim & Separate Citation Audit (`AGENT_ASSISTED_CLAIM_AUDIT`):**
   - Supersedes the incomplete regex/pattern audit preserved as a historical record in [`phase8a_claim_audit_historical_v1.json`](../evaluation/reports/phase8a_claim_audit_historical_v1.json) (`53/53` regex matches).
   - Uses [`phase8a_claim_inventory.py`](../backend/scripts/phase8a_claim_inventory.py) covering every headline and explanation of all `11` deployable `AI_NARRATIVE_PLAN` artifacts (`0` external AI calls; **`human_review: NOT_REVIEWED`**).
3. **Secondary Community Problem Research (`secondary_fan_research: COMPLETED`):**
   - Qualitative thematic synthesis across `8` supplied public VALORANT Reddit discussions (`6` accessible via search index, `2` unindexed/inaccessible), documented in [`FAN_RESEARCH.md`](./FAN_RESEARCH.md), [`source_registry.json`](../evaluation/fan_research/source_registry.json), and [`thematic_analysis.json`](../evaluation/fan_research/thematic_analysis.json).
   - **Problem validation only:** Public commenters have **not tested RoundLens**; secondary research does not establish comprehension gain or product usefulness.
4. **Primary Fan Comprehension Study (`fan_comprehension_study: NOT_CONDUCTED`, `human_participant_count: 0`):**
   - Primary participant recruitment is currently unavailable. Prepared materials and empty templates under [`evaluation/fan_study/`](../evaluation/fan_study/) remain preserved with **0 human responses**.
5. **Professional Match Data (`BLOCKED_BY_PERMISSION`):**
   - Zero professional VCT telemetry or derived per-round pro evidence is published or sent to external LLMs.

---

## 2. Dimension A — Unseen Synthetic Detector Correctness (12 Cases)

Source: [`phase8a_detector_metrics.json`](../evaluation/reports/phase8a_detector_metrics.json), [`phase8a_detector_predictions.json`](../evaluation/reports/phase8a_detector_predictions.json).

- **Total Cases:** `12` (`6` positive upsets, `5` negative controls, `1` missing-equipment `INDETERMINATE` edge case).
- **Round Classification Exact Match:** `12 / 12` (`1.0`).
- **Exact Trigger-Set Match:** `12 / 12` (`1.0`).
- **Binary Upset Classification on Evaluable Rounds Only (`n = 11`):**
  - `TP = 6`, `FP = 0`, `TN = 5`, `FN = 0` -> Precision `1.0`, Recall `1.0`, F1 `1.0`, Accuracy `1.0`.
- **Indeterminate State Agreement (Reported Separately):**
  - Expected `INDETERMINATE`: `1`, Actual `INDETERMINATE`: `1`, Exact matches: `1 / 1` (`1.0`), Evaluable coverage: `11 / 12` (`0.9167`).

| Trigger | Evaluable `n` | TP | FP | TN | FN | Precision | Recall | F1 | Unevaluable Expected / Exact | Coverage |
|---|---|---|---|---|---|---|---|---|---|---|
| `ADVANTAGE_REVERSAL` | 12 | 3 | 0 | 9 | 0 | 1.0 | 1.0 | 1.0 | 0 / 0 | 1.0 |
| `CLUTCH` | 12 | 3 | 0 | 9 | 0 | 1.0 | 1.0 | 1.0 | 0 / 0 | 1.0 |
| `ECONOMY_UPSET` | 11 | 2 | 0 | 9 | 0 | 1.0 | 1.0 | 1.0 | 1 / 1 | 0.9167 |

---

## 3. Dimension B — Exhaustive Structured Atomic Claim Audit & 5-Part Citation Check

Source: [`phase8a_claim_audit.json`](../evaluation/reports/phase8a_claim_audit.json), [`phase8a_citation_audit.json`](../evaluation/reports/phase8a_citation_audit.json).

- **Explanations Audited:** `11 / 11` deployable `AI_NARRATIVE_PLAN` artifacts (`11 / 11` complete text-span & token coverage).
- **Corrected Atomic Claim Counts (Verdict Breakdown):**
  - `total_atomic_claims`: **`45`** (`SUPPORTED: 45`, `UNSUPPORTED: 0`, `CONTRADICTED: 0`, `NOT_VERIFIABLE: 0`, `grounded_claim_rate = 1.0`).
  - Each claim verifies subject, action, object, comma-formatted integers & calculated equipment ratios, directional team/player orientation, temporal event order, supporting fact/event IDs, and limitations against canonical `Round` / `Event` / `StateSnapshot` data.
- **Separate Citation Metrics (Never Combined):**
  - Fact reference resolution: `28 / 28` (`1.0`)
  - Event reference resolution: `57 / 57` (`1.0`)
  - Correct round scope (`round_id` + integrity check): `11 / 11` (`1.0`)
  - Absence of excluded / post-decision / future event references: `11 / 11` (`1.0`)
  - Semantic support for associated fact-backed claims: `43 / 43` (`1.0`) — (`2` additional claims are round-level `(limited telemetry)` notices grounded against `insight_quality = LIMITED_EVIDENCE` & `analysis.limitations`).
- **Length Compliance:** `11 / 11` within `<= 40` words (`17–29` words) and `<= 2` sentences.

---

## 4. Dimension C — Explanation Coverage & Negative Controls (`18` Registered Rounds)

Source: [`phase8a_explanation_coverage.json`](../evaluation/reports/phase8a_explanation_coverage.json).

- **Registered Datasets:** `9` (`18` total rounds: `12` `UPSET`, `6` `NORMAL`; `11` genuinely `eligible_for_ai_explanation = true`).
- **AI Explanations Delivered / All Detected Upsets:** `11 / 12` (`0.9167`).
- **AI Explanations Delivered / Genuinely AI-Eligible Rounds:** `11 / 11` (`1.0`).
- **Abstained (`ABSTAINED`):** `1 / 1` `OUTCOME_ONLY` negative control (`SYNTH_NC_OUTCOME_ONLY`).
- **Normal Silence (`SILENT_NORMAL_ROUND`):** `6 / 6` (`1.0`).

---

## 5. Dimension D — Local In-Process ASGI Warm-Cache Latency vs Historical Cold Generation

Source: [`phase8a_performance.json`](../evaluation/reports/phase8a_performance.json).

- **Local In-Process ASGI Benchmark (`FastAPI TestClient`, isolated temporary writable cache hydrated from read-only committed artifacts, `55` POST calls, `0` provider calls):**
  - `cache_hit_ratio = 1.0` (`55 / 55`)
  - `min = 3.531 ms`, `median = 3.796 ms`, `p95 = 4.296 ms`, `max = 11.691 ms`.
- **Historical Cold Generation Reference ([`phase4b_synthetic_precompute_cold.json`](../evaluation/reports/phase4b_synthetic_precompute_cold.json)):**
  - `gemini-2.5-flash`, `8` rounds (`5` `AI_NARRATIVE_PLAN`, `1` deterministic fallback), `10` provider requests, `24,004` tokens, `34,847.65 ms`.

---

## 6. Dimension E — Reproducibility

```bash
PYTHONPATH=backend .venv/bin/python backend/scripts/run_phase8a_evaluation.py
.venv/bin/pytest backend/tests/test_evaluation_metrics.py -q
```

---

## 7. Phase 8B Secondary Fan Research (`COMPLETED`) vs. Primary Fan Study (`NOT_CONDUCTED`)

- **Secondary Fan Research (`secondary_fan_research: COMPLETED`):** See [`docs/FAN_RESEARCH.md`](./FAN_RESEARCH.md) (`8` supplied Reddit discussions: `6` indexed/accessible, `2` inaccessible [`w1g34j`, `126oiq2`]; `5` qualitative themes + explicit counterpoints where replays/co-streams/HUD updates reduce reliance on RoundLens; `product_tested: false`).
- **Primary Fan Comprehension Study (`fan_comprehension_study: NOT_CONDUCTED`, `human_participant_count: 0`):** Prepared cleanly under [`evaluation/fan_study/`](../evaluation/fan_study/):
  - [`consent_and_instructions.md`](../evaluation/fan_study/consent_and_instructions.md): Informed consent, synthetic-data notice, and facilitator protocol disclosing repeated exposure, `n = 5` sample size, convenience/selection bias, and lack of randomized independent control group.
  - [`participant_questionnaire.md`](../evaluation/fan_study/participant_questionnaire.md): Standalone participant worksheet with spectator familiarity questions, **Part A fair spectator baselines** (verified starting equipment + full chronological event feed + live alive counts, zero RoundLens spoilers or answer keys), and **Part B RoundLens explanations + identical neutral comprehension prompt + novelty, perceived correctness, readability, usefulness, buy-phase fit, and qualitative feedback**.
  - [`study_examples.json`](../evaluation/fan_study/study_examples.json): Structured `5` examples (reversal `EX01`, objective clutch `EX02`, economy `EX03`, resurrection `EX04`, limited evidence `EX05`) without embedded answer keys or trigger labels.
  - [`reviewer_scoring_key.json`](../evaluation/fan_study/reviewer_scoring_key.json) & [`scoring_guide.md`](../evaluation/fan_study/scoring_guide.md): Separate reviewer-only rubric.
  - [`responses_import_template.csv`](../evaluation/fan_study/responses_import_template.csv), [`responses_template.json`](../evaluation/fan_study/responses_template.json), and [`analyze_fan_study.py`](../evaluation/fan_study/analyze_fan_study.py): Preserved empty templates (`participants: []`) + strict CSV/JSON validator & paired-gain analyzer.
