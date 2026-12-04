# RoundLens — Phase 3 & Phase 4A.1 Aggregate Deterministic Intelligence Report

**Last Updated:** 2026-12-04 (Phase 4A.1 Relationship Gate, Fact Schema v2.1.0, and Governance Remediation)  
**Rule Version:** `1.0.0` (`TriggerConfig` defaults — thresholds preserved unchanged)  
**Detailed Per-Round Restricted Report:** Relocated to gitignored `data/restricted/reports/PHASE_3_ANALYSIS_DETAILED.md`

---

## 1. Before vs. After Aggregate Local Analysis Results (48 Local Rounds)

Re-running the complete Phase 4A.1 pipeline (upgraded detector edge-case guards, `validate_facts_integrity`, two-stage mandatory disambiguating evidence selection, and relationship-validated Insight Quality Gate) locally across the same `48` professional rounds produced:

| Aggregate Metric | Phase 3 Baseline | Phase 4A.1 Re-Run | Delta Notes |
|---|---|---|---|
| Total rounds analyzed | `48` | `48` | Unchanged |
| `UPSET` rounds | `7` | `7` | Same 7 local upsets verified |
| `NORMAL` rounds | `40` | `40` | Silent (`OUTCOME_ONLY`, `eligible=False`) |
| `INDETERMINATE` rounds | `1` | `1` | `1` round with ambiguous `<25` armor marked `UNEVALUABLE` for economy |
| `ADVANTAGE_REVERSAL` triggers | `2` | `2` | Verified |
| `CLUTCH` triggers | `5` | `5` | Verified with per-interval identity & enemy-kill guards |
| `ECONOMY_UPSET` triggers | `2` | `2` | Now also gated on `verified_round_outcomes == VERIFIED` |
| Multiple-trigger rounds | `2` | `2` | Verified |
| Unevaluable triggers | `1` | `1` | `ECONOMY_UPSET: 1` |
| Evidence-integrity rejected facts | Not tracked separately | `0` | All remaining facts passed provenance & capability checks |
| `MEANINGFUL_INSIGHT` rounds | `7` | `7` | Re-verified using relationship & chronology validation (not tag presence) |
| `LIMITED_EVIDENCE` rounds | `0` | `0` | — |
| `OUTCOME_ONLY` rounds | `40` | `40` | Suppressed cleanly |
| `INSUFFICIENT_DATA` rounds | `1` | `1` | Abstained cleanly |
| AI-explanation-eligible rounds (local deterministic gate) | `7` | `7` | Still **blocked from external LLM** until data-owner permission resolved |

*(Exact count stability reflects genuinely clean local telemetry; Phase 4A.1 adversarial synthetic unit tests verify that unrelated losing streaks, pre-deficit runs, routine plants, missing outcomes, and corrupted facts are downgraded/rejected cleanly.)*

---

## 2. Structural Integrity & Selector Improvements Applied in Phase 4A.1

- **Fact Schema v2.1.0 & Integrity Validator:** Replaced unvalidated `dict[str, Any]` fact payloads with `FactType` enum + 15 Pydantic v2 discriminated-union payload models and enforced [evidence_integrity.py](../backend/app/engine/evidence_integrity.py) before quality gating. Resolved the `"timestamps"` vs `"reliable_timestamps"` capability naming mismatch.
- **Two-Stage Mandatory Disambiguating Selection:** Stage 1 locks mandatory context (revivals, temporary downed states, objective resolutions, core trigger facts, winning reversal turning points) within the same 6-fact budget (`max_evidence_facts = 6`), eliminating the Phase 4A override workaround.
- **Relationship-Validated Quality Gate:** Evaluates **only** `evidence.selected_facts`, requiring verified winning-team attribution, post-deficit chronology, genuine clutch-interval participation, and lower-priced weapon / objective conversion rather than tag presence alone.
