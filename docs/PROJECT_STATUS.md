# RoundLens — Project Status Tracker

**Last Updated:** 2026-12-04 (Phase 5.1 Backend Hardening & Frontend Readiness)  
**Overall Project Status:** **PHASE 5.1 SYNTHETIC BACKEND HARDENED — PROFESSIONAL DATA AND EXPLANATION VALUE GATES BLOCKED**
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
  - **Phase 4B (Production Grounded AI Engine):**
    - Fact schema bumped cleanly to **`2.2.0`** ([facts.py](../backend/app/schemas/facts.py)), removing `loser_mean_player_equipment`, `verified_lower_cost_than_loser_average`, and `lower_priced_kill_count` in favor of verified team disparity, resolved kill-weapon pricing, and explicit `opponent_held_weapon_unavailable: true`.
    - Fixed `ObjectiveStateTracker` `DEFUSE` completion transition ([objective_state.py](../backend/app/engine/objective_state.py)) eliminating the `"resolved the objective (defusing)"` bug.
    - Pinning exact SHA-256 checksums for controlled synthetic fixtures plus strict match/round/content-digest binding (`bind_provenance_to_evidence`, `verify_bound_provenance`), caller `approved_actions` tamper rejection, and closed unverified local endpoint enforcement (`local_runtime_verified_no_egress=False` default) in [permissions.py](../backend/app/ai/permissions.py).
    - Disabled hidden 5x `google-genai` SDK auto-retries via `HttpRetryOptions(attempts=1)` ([gemini_provider.py](../backend/app/ai/gemini_provider.py)).
    - Implemented strict production validation & natural prose rendering ([narrative_validation.py](../backend/app/ai/narrative_validation.py), [narrative_renderer.py](../backend/app/ai/narrative_renderer.py)), 11-dimension atomic file cache ([cache_models.py](../backend/app/ai/cache_models.py), [cache.py](../backend/app/ai/cache.py)), `ExplanationService` ([explanation_service.py](../backend/app/ai/explanation_service.py)), and batch precomputation CLI ([precompute_explanations.py](../backend/scripts/precompute_explanations.py)).
    - **`64 / 64` automated tests passing** (`.venv/bin/pytest -v`).
- **Phase 5 & 5.1 synthetic backend hardened & validated:** Typed routes, authoritative `player_states`/`active_player_counts`/`surviving_player_counts`/`objective_context` DTOs, `after_cursor` incremental slicing, spoiler-free cursor-gated limitations, fact `supporting_event_ids`/`supporting_state_ids`, global source-event ordering, economy/validator hardening, cache-first rate/concurrency decoupling, and `TriggerConfig.config_fingerprint` cache invalidation were verified across **82 / 82 passing tests** and fresh no-Gemini Uvicorn HTTP validation importing all **11 synthetic artifacts (`0 rejected`)**. See [PHASE_5_1_HARDENING.md](./PHASE_5_1_HARDENING.md), [PHASE_5_VALIDATION.md](./PHASE_5_VALIDATION.md), [API_CONTRACT.md](./API_CONTRACT.md) and [DEMO_DATASET.md](./DEMO_DATASET.md).
- **Not Implemented (Per Scope):** Next.js frontend (Phase 6), E2E integration, held-out/fan evaluations, and deployment.
- **Next Gate:** Obtain verified permissions for the intended professional data use and external inference, or establish a permitted source and verified inference path. Validate actual professional replay/explanation value before claiming the Phase 5/product gates or advancing to Phase 6.

---

## 2. Verification & Before/After Local Integration Summary

- **Phase 4B baseline:** **`64 / 64` passing** (`.venv/bin/pytest -v`, previously reported).
- **Phase 5.1 validation:** **`82 / 82` passing** (`.venv/bin/pytest -v`); local Uvicorn HTTP validation verified nine synthetic datasets, 11 freshly hydrated `AI_NARRATIVE_PLAN` artifacts, concurrent cached retrieval under `API_RATE_LIMIT=1`, resurrection state transitions, `after_cursor` slicing, normal silence, and abstention (`4.31 ms` cached HTTP latency). See [PHASE_5_1_HARDENING.md](./PHASE_5_1_HARDENING.md) and [PHASE_5_VALIDATION.md](./PHASE_5_VALIDATION.md).
- **Phase 4B Live Synthetic Precompute (`gemini-2.5-flash`, `phase4a_synthetic_scenarios`):**
  - Cold Run ([phase4b_synthetic_precompute_cold.json](../evaluation/reports/phase4b_synthetic_precompute_cold.json)): `8` rounds processed (`5` `AI_NARRATIVE_PLAN`, `1` truthful `DETERMINISTIC_SUMMARY` fallback after `503` retry exhaustion on `SYNTH_CLUTCH_OBJ`, `1` `SILENT_NORMAL_ROUND`, `1` `ABSTAINED`), `10` provider requests, `24,004` tokens, `34,847.65 ms`.
  - Warm Run ([phase4b_synthetic_precompute.json](../evaluation/reports/phase4b_synthetic_precompute.json)): **`6 / 6` eligible cache hits (`100%`)**, `6` `AI_NARRATIVE_PLAN` `READY` responses, `0` provider calls, `0` tokens, **`21.08 ms`** total batch wall latency (`1,653x` faster).
  - Detailed breakdown in [`PHASE_4B_VALIDATION.md`](./PHASE_4B_VALIDATION.md).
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
| **Phase 4B** | Completed (`CONDITIONAL GO — SYNTHETIC`) | 2026-12-04 | Production `ExplanationService`, provenance binding (`4b.2.0`), schema `2.2.0`, 11-dim atomic cache, precompute CLI, live synthetic warm-cache verification, `64/64` tests. |
| **Phase 5 & 5.1** | Synthetic backend hardened; professional gate blocked | 2026-12-04 | 82 passing tests; all hardened routes, authoritative life/objective states, `after_cursor`, cache decoupling, and 11 fresh synthetic artifacts verified over HTTP; professional replay and explanation-value gates remain blocked on data rights. |
| **Phases 6–9** | Not Started | — | Awaiting completion of the relevant preceding gates. |
