# RoundLens — Project Status Tracker

**Last Updated:** 2026-12-04 (Phase 4A.1 Audit Remediation Complete)  
**Overall Project Status:** **PHASE 4A.1 COMPLETE (`CONDITIONAL GO — SYNTHETIC EXPERIMENT`)**  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (v2.0)

---

## 1. Current Phase & Next Step

- **Completed:**
  - **Phase 0:** Persistent rules, architecture, implementation plan, status tracker, `.gitignore`, `.env.example`.
  - **Phase 1:** Source investigation, `fetch_match.py`, `48` local rounds retrieved (`data/raw/`).
  - **Phase 2:** Canonical Pydantic v2 schemas (`2.0.0`), VCT Hackathon & GRID adapters, deterministic state/economy engines, `normalize_match.py`, `vct.duckdb` cross-check.
  - **Phase 3:** Deterministic Upset Detector (`rule_version: 1.0.0`), Contextual Intelligence, Evidence Selector, Insight Quality Gate, held-out evaluation templates (`evaluation/ground_truth/`).
  - **Phase 4A & 4A.1 Consolidation:**
    - Fact schema bumped to **`2.1.0`** (`FactType` enum + 15 discriminated-union payload models reused across `LLMFactInput`).
    - Centralized evidence-integrity validator ([evidence_integrity.py](../backend/app/engine/evidence_integrity.py)), relationship-validated [insight_quality.py](../backend/app/engine/insight_quality.py) (`selected_facts` only), two-stage mandatory disambiguating selector ([evidence.py](../backend/app/engine/evidence.py)), detector & weapon/economy fixes, and full **7,699-snapshot intermediate cross-validation** ([validator.py](../backend/app/normalization/validator.py)).
    - Centralized fail-closed permissions ([permissions.py](../backend/app/ai/permissions.py)), safe zero-prose `NarrativePlan` deterministic renderer ([experimental_validator.py](../backend/app/ai/experimental_validator.py)), fact-bound adversarial checks, credible kill-feed Output A, separated diagnostics/metrics, synthetic re-experiment via ordinary selection pipeline, and public repo data-governance sanitization ([PHASE_4A_1_AUDIT.md](./PHASE_4A_1_AUDIT.md), [AI_EXPERIMENT.md](./AI_EXPERIMENT.md)).
    - **`52 / 52` automated tests passing** (`.venv/bin/pytest -v`).
- **Not Implemented (Per Scope):** Phase 4B production batch caching/runtime integration, FastAPI endpoints (Phase 5), Next.js frontend (Phase 6), E2E integration, held-out/fan evaluations, and deployment.
- **Next Gate:** **Phase 4B** (Production AI Pipeline & Cache) — technically ready on **`NarrativePlan` + deterministic rendering** for synthetic/permitted fixtures; real professional match external inference remains blocked until data-owner rights or a licensed/local model path is secured.

---

## 2. Verification & Before/After Local Integration Summary

- **Automated Test Suite:** **`52 / 52` passing** (`.venv/bin/pytest -v`, 0 failed, 0 skipped).
- **Local Professional Data Re-Run (48 local rounds, `LOCAL_PROCESSING` only — zero external AI calls):**
  - Intermediate snapshot validation: **`7,699` snapshot checks** across `48/48` independent-verified rounds (`749` turning-point checks, `23` resurrection/downed interval checks, `325` pre-round/post-decision skipped, `0` mismatches, `0` score mismatches).
  - Analysis distribution (`Phase 3` -> `Phase 4A.1`): `UPSET: 7 -> 7`, `NORMAL: 40 -> 40`, `INDETERMINATE: 1 -> 1`, `ADVANTAGE_REVERSAL: 2 -> 2`, `CLUTCH: 5 -> 5`, `ECONOMY_UPSET: 2 -> 2`, `MEANINGFUL_INSIGHT: 7 -> 7`, `OUTCOME_ONLY: 40 -> 40`, `INSUFFICIENT_DATA: 1 -> 1`, integrity rejected facts: `0`.
- **Synthetic Phase 4A.1 Experiment (`gemini-2.5-flash`, trusted synthetic registry):**
  - `restricted_provenance_blocked: true`, `unknown_provenance_blocked: true`, `ordinary_outcome_only_zero_calls: true`.
  - Ordinary selection natively retained `RESURRECTION_IMPACT` without override (`SYNTH_NC_RESURRECTION`).
  - Safe `NarrativePlan` (`DETERMINISTIC_NARRATIVE_PLAN`) succeeded on `4 / 4` tested scenarios (`1.59s – 5.76s` e2e), preserving exact numbers (`5v3 -> 3v3 -> 3v2`, `3,200-vs-19,500`, `0.1641x`); free-form C caught a leaked raw ID (`P_C4`) on `SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON` and recovered cleanly from live Gemini `503` spikes via `DETERMINISTIC_SUMMARY`.

---

## 3. Data Permissions & Active Blockers

- **Public Repo Governance Remediation:** Detailed per-round derived professional reports and coverage tables were relocated from tracked `docs/` and `data/metadata/coverage_summary.json` into gitignored `data/restricted/`. Public docs retain aggregate diagnostics and synthetic/structural examples only. *Historical Git commits prior to HEAD retain earlier versions unless repository history is separately rewritten with explicit authorization.*
- **Active Blockers:**
  1. **External LLM Authorization (`vcthackathon-data`):** **`DENIED / PENDING_DATA_OWNER_PERMISSION`** (developer approval does not substitute for Riot/hackathon data-owner rights).
  2. **GRID Open Access:** **`BLOCKED_ON_OPEN_ACCESS_TIER`** (`file-download` historical JSONL returned `HTTP 403 Forbidden`).
  3. **Local Open-Weight Inference:** **`NO_OLLAMA`** on this 8 GB RAM host.
  4. **Public Display:** Conditional under Riot Legal Jibber Jabber constraints (non-commercial, notice, no raw telemetry dumps or pro player photos).
  5. **Held-Out & Fan Evaluation:** Remaining **`PENDING`** (`Phase 8A / 8B`).

---

## 4. Phase Completion Log

| Phase | Status | Date | Notes |
|---|---|---|---|
| **Phase 0** | Completed | 2026-12-04 | Context, instructions, architecture, plan, status, `.gitignore`, `.env.example`. |
| **Phase 1** | Completed (`CONDITIONAL GO`) | 2026-12-04 | Reproducible `fetch_match.py`, 48 local rounds retrieved, feasibility documented. |
| **Phase 2** | Completed | 2026-12-04 | Canonical schemas (`2.0.0`), VCT/GRID adapters, deterministic engines, `23/23` tests. |
| **Phase 3** | Completed | 2026-12-04 | Deterministic triggers (`1.0.0`), 15 fact types, quality gate, held-out templates, `35/35` tests. |
| **Phase 4A** | Conditional Go (`8074cbd`) | 2026-12-04 | Initial live synthetic Gemini experiment (`50/50` tests). |
| **Phase 4A.1** | Completed (`CONDITIONAL GO`) | 2026-12-04 | Consolidated correctness, schema `2.1.0`, integrity gate, 7,699 snapshot checks, fail-closed governance, zero-prose `NarrativePlan`, `docs/` sanitization, `52/52` tests. |
| **Phases 4B–9** | Not Started | — | Awaiting Phase 4B instruction; production candidate `NarrativePlan` ready for synthetic/cleared data. |
