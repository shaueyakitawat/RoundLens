# RoundLens — Project Status Tracker

**Last Updated:** 2026-12-05 (Real-Data Feasibility & Permission Re-Investigation Completed — Stopped Cleanly at Provider Entitlement/Authorization Gates)  
**Overall Project Status:** **SYNTHETIC SPECTATOR MATCH CENTRE COMPLETE; REAL-DATA INTEGRATION BLOCKED ON GRID FILE-DOWNLOAD / SERIES-EVENTS ENTITLEMENT (`HTTP 403`) & VCT DATA-OWNER PUBLIC/LLM PERMISSIONS**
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
- **Phase 7 (End-to-End Integration & Real Browser Validation):** Fixed P0 round-completion cancellation, aligned all 15 backend `FactType` TypeScript payloads & credits formatting, fixed standalone nonconsecutive round navigation (`orderedRoundNumbers`), added `cursorEpoch` seek-race protection, decoupled optional `/api/v1/evaluation` failure and explanation-only retries, added full `EvidenceDrawer` focus containment/restoration and original `icon.svg`, and verified **4/4 live Playwright Chromium E2E tests** + responsive screenshots across `390px`/`768px`/`1280px`/`1440px`. See [PHASE_7_INTEGRATION.md](./PHASE_7_INTEGRATION.md).
- **Phase 8A (Technical Evaluation, Exhaustive Groundedness Audit & Fair Fan-Study Protocol):**
  - Fixed narrow frontend evidence-visual defects ([evidence.ts](../frontend/src/lib/formatting/evidence.ts)), tightened Playwright seek test ([spectator.spec.ts](../frontend/e2e/spectator.spec.ts)), and disclosed recorded pacing compression (`180ms–6000ms` cap) and unreviewed status in [TransparencyPanel.tsx](../frontend/src/components/evaluation/TransparencyPanel.tsx).
  - Froze 12 unseen synthetic detector cases (`evaluation/ground_truth/phase8a_*.json`) under config fingerprint `dff0ebb2b3ce6589` (`specification-derived synthetic test annotations`, `human_review: NOT_REVIEWED`), reporting binary evaluable accuracy (`11/11 = 1.0`, `TP=6, TN=5, FP=0, FN=0`) strictly separately from `INDETERMINATE` agreement (`1/1 = 1.0`, coverage `11/12 = 0.9167`).
  - Preserved the initial pattern-based audit ([phase8a_claim_audit_historical_v1.json](../evaluation/reports/phase8a_claim_audit_historical_v1.json), `53/53`) and replaced it with an exhaustive structured claim inventory ([phase8a_claim_inventory.py](../backend/scripts/phase8a_claim_inventory.py)): **`45/45` supported atomic claims** (`0` unsupported/contradicted/not_verifiable, `11/11` complete span coverage), **5 separate citation metrics** (`28/28` fact refs, `57/57` event refs, `11/11` round scope, `11/11` excluded/future absence, `43/43` semantic backing), both coverage denominators (`11/12` detected upsets vs `11/11` AI-eligible rounds, `6/6` normal silence), and local in-process ASGI warm-cache benchmark (`3.796 ms` median across `55` requests over an isolated temp writable cache).
  - Upgraded Phase 8B primary-study materials under [`evaluation/fan_study/`](../evaluation/fan_study/) (`NOT_CONDUCTED`, `human_participant_count: 0`) with fair chronological spectator baselines, participant-only worksheet, separate reviewer rubric, and strict CSV/JSON validation & paired-gain analyzer (`analyze_fan_study.py`).
- **Phase 8B (Secondary Fan Research — Problem Validation Only):**
  - Inspected `8` supplied public VALORANT community Reddit discussions (`6` accessible via web search index, `2` inaccessible [`w1g34j`, `126oiq2`]), identifying `5` thematic spectator difficulties, existing workarounds, counterpoints where replays/co-streams/HUD updates suffice, and explicit scope limitations ([source_registry.json](../evaluation/fan_research/source_registry.json), [thematic_analysis.json](../evaluation/fan_research/thematic_analysis.json), [FAN_RESEARCH.md](./FAN_RESEARCH.md)).
  - Exposed separate `secondary_fan_research: COMPLETED` (`product_tested: false`) and `fan_comprehension_study: NOT_CONDUCTED` (`human_participant_count: 0`) statuses via `GET /api/v1/evaluation` and [TransparencyPanel.tsx](../frontend/src/components/evaluation/TransparencyPanel.tsx). See [EVALUATION.md](./EVALUATION.md).
- **Phase 9 (Deployment & Submission Preparation — Local Packaging & Verification Complete; Live Provisioning Handed Over):**
  - Verified clean Python `3.14.4` installation of `backend/requirements.txt` in a fresh virtualenv, ephemeral `/tmp/roundlens-cache` cold hydration and restart recovery (`11/11` artifacts rehydrated from read-only `data/demo/precomputed_explanations/`), wildcard CORS rejection, and restricted dataset `403` isolation.
  - Added repository-root [`.python-version`](../.python-version) and [`render.yaml`](../render.yaml) (runtime `python`, root `.`, `/health`, zero API secrets, `EXPLANATION_RUNTIME_GENERATION_ENABLED=false`).
  - Hardened [`frontend/src/lib/api/client.ts`](../frontend/src/lib/api/client.ts), [`useReplaySession.ts`](../frontend/src/hooks/useReplaySession.ts), and [`SpectatorWorkspace.tsx`](../frontend/src/components/spectator/SpectatorWorkspace.tsx) so deployed non-localhost origins reject missing `NEXT_PUBLIC_API_BASE_URL` or insecure/localhost targets (`CONFIGURATION_ERROR`), while free-tier cold starts show a cancellable waking indicator with 1 bounded sequential startup retry (`35s` timeout).
  - Created root [`README.md`](../README.md), [`docs/DEPLOYMENT.md`](./DEPLOYMENT.md), and [`docs/SUBMISSION.md`](./SUBMISSION.md) (185-word submission note `<= 200` words), cleaned [`frontend/README.md`](../frontend/README.md), and updated [`.env.example`](../.env.example).
- **Real-Data Feasibility & Governance Re-Investigation (2026-12-05 — Clean Stop Per §12–§13):**
  - Executed authenticated GraphQL introspection and live queries against Riot Open Access via GRID (`api-op.grid.gg`): `central-data/graphql` (`HTTP 200`, `20/min` limit) exposed **`1,948` VALORANT tournaments** and **`7,215` VALORANT series**; `series-state/graphql` (`HTTP 200`, `6 req/min` per series / `5`-minute delay) confirmed completed pro matches (`3024687` Nongshim RedForce vs VARREL, `3028010` DetonatioN FocusMe vs AMHR) contain aggregate round outcomes only (omitting intra-round kill chronology, intermediate alive counts, and per-segment starting `loadoutValue`, supporting **`0 / 3`** triggers); `https://api.grid.gg/file-download/list/{id}` returned **`HTTP 403 Forbidden`**; active `ESPORTS` window returned `0` live series; `Loopfeed` (`id = "6"`, `GRID-TEST`) confirmed non-production test data.
  - Re-confirmed `VCT_HACKATHON_RESTRICTED` (`112138727088677911`, 48 local rounds) remains blocked for `PUBLIC_DISPLAY`, `DERIVED_DATA_PUBLICATION`, and `EXTERNAL_MODEL_INFERENCE` under `permissions.py` (`5.0.0`) without explicit data-owner authorization. Recorded complete findings and capability matrix in [`docs/REAL_DATA_INTEGRATION.md`](./REAL_DATA_INTEGRATION.md) without weakening fail-closed checks or fabricating real matches.
- **Product Design Refinement & Spectator Match Centre (Complete & Verified):**
  - Restructured navigation around `Watch`, `Explore`, and `How it works` over a persistent `useReplaySession` mount with pause-on-exit protection, moved `ReplayTransport` directly beneath the sports `ScoreboardBar` and above side-by-side `TeamPanels` + single-mounted `ObjectiveAndFeed`, moved curated scenarios to [`ShowcaseGallery.tsx`](../frontend/src/components/explore/ShowcaseGallery.tsx) with fan-facing copy, styled [`InsightCard.tsx`](../frontend/src/components/insights/InsightCard.tsx) as a signature dark `#20232D` editorial centerpiece on warm `#F3F3F0` canvas, fixed unverified reversal stage fallbacks in `buildAdvantageReversalStages()`, and built [`evaluation.ts`](../frontend/src/lib/formatting/evaluation.ts) to eliminate `[object Object]` coercion inside `TransparencyPanel.tsx`.
  - Verified cleanly across `typecheck`, `lint`, **24/24 Vitest tests**, `next build`, **4/4 Playwright E2E tests**, `0px` horizontal overflow (`390px`–`1440px`), and visual inspection of all 10 captures under [`docs/validation_screenshots/product-refinement/`](./validation_screenshots/product-refinement/). See [`docs/FRONTEND_PRODUCT_REFINEMENT.md`](./FRONTEND_PRODUCT_REFINEMENT.md).
- **Not Implemented / Pending Authorization:** Live public Render + Vercel HTTPS deployment (`PENDING USER DASHBOARD EXECUTION`), primary fan study (`NOT_CONDUCTED`), and professional VCT publication/AI permissions (`BLOCKED_BY_PERMISSION`).
- **Next Action:** Follow [`docs/DEPLOYMENT.md`](./DEPLOYMENT.md) to deploy `roundlens-api` on Render and `frontend` on Vercel, run the public smoke checklist, and record verified HTTPS URLs in `README.md` and `docs/SUBMISSION.md`.

---

## 2. Verification & Before/After Local Integration Summary

- **Phase 4B baseline:** **`64 / 64` passing** (`.venv/bin/pytest -v`, previously reported).
- **Phase 8A Validation:** Backend `.venv/bin/pytest -q` (**90 passed** including adversarial claim/citation/fan-study validation tests), `.venv/bin/python -m pip check`, `validate_phase5_http.py`, `run_phase8a_evaluation.py`, frontend `typecheck` (`0` errors), `lint` (`0` errors), `npm test` (**19 / 19** Vitest tests), `npm run build`, and `npm run test:e2e` (**4 / 4** live Playwright Chromium E2E tests). See [EVALUATION.md](./EVALUATION.md) and [PHASE_8A_VALIDATION.md](./PHASE_8A_VALIDATION.md).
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
| **Phase 6** | Synthetic spectator frontend built; browser automation unattached | 2026-12-04 | Next.js App Router UI, replay state machine, 14/14 Vitest tests, `tsc`, `eslint`, `next build`, and live SSR/CORS smoke passed. |
| **Phase 7** | Completed (Synthetic E2E verified) | 2026-12-04 | Fixed P0 completion cancellation, 15 backend fact schemas, standalone round nav, seek races, dialog focus, and verified 4/4 real Playwright Chromium E2E tests (`82` backend + `18` Vitest + `4` Playwright). |
| **Phases 8–9** | Not Started | — | Awaiting Phase 8 evaluation authorization. |
