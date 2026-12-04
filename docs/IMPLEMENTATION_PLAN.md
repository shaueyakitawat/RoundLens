# RoundLens — Implementation Plan

**Authoritative Source:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (especially Sections 6, 16, 20, 22, 24, 25).  
**Delivery Window:** 3 days.  
**Core Sequencing Rule:** Prove data access and meaningful AI contextual intelligence **before** building the polished spectator frontend.

---

## 1. Three-Day Schedule

| Day | Target Phases | Primary Objective |
|---|---|---|
| **Day 1** | Phases 1–4A (4B if time permits) | Verify permitted professional match data, build normalization/state/upset/fact engines, and pass the mandatory 3-round AI explanation value gate. |
| **Day 2** | Finish 4B, Phases 5–7 | Productionize grounded AI pipeline & cache, expose typed FastAPI endpoints, build chronological replay frontend, and verify end-to-end integration. |
| **Day 3** | Phases 8A, 8B, 9 | Execute held-out detector & AI claim audits, run exploratory fan comprehension study, fix critical issues, deploy publicly, verify live URL, and finalize submission note (`<= 200` words). |

If time becomes constrained, reduce optional UI scope rather than sacrificing factual integrity, evidence grounding, or the core between-round interaction.

---

## 2. Phased Roadmap & Exit Gates

| Phase | Name | Key Deliverables | Exit Gate |
|---|---|---|---|
| **0** | Context & Documentation | Root `ROUNDLENS_CONTEXT.md` (preserved), `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROJECT_STATUS.md`, `.gitignore`, `.env.example`, technical risk register. | Instructions persisted; assumptions and blockers recorded; **zero application code or dependencies installed**. |
| **1** | Permitted Data Acquisition (Go/No-Go) | Environment & dependency check; source rights/terms inspection (GRID Open Access -> `vct-reference.com` -> authorized VLR -> permitted manual annotation, timeboxed 60–90m initial check); reproducible fetch/import script; `docs/DATA_FEASIBILITY.md`; `docs/DATA_SCHEMA.md`. | **GO / CONDITIONAL GO / NO-GO:** Actual verified match data retrieved locally, provenance & capability manifest generated, `>= 2` upset categories supported (3 preferred), credible replay path (or human-approved reduced scope), and LLM transmission rights verified. |
| **2** | Normalization & Round State | Canonical Pydantic schemas (`backend/app/schemas/`); normalization & anomaly checks (null-safety, clock semantics, duplicate/life-state checks); `round_state.py` reconstruction; backend unit tests. | Validated real normalized records; tested state reconstruction from source-order events; missing/uncertain fields explicitly flagged rather than fabricated. |
| **3** | Triggers, Contextual Facts & Quality Gate | Configurable upset detector (`ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`); typed contextual fact registry (`OBSERVED`/`DERIVED`); insight quality gate (`MEANINGFUL_INSIGHT`, `LIMITED_EVIDENCE`, `OUTCOME_ONLY`, `INSUFFICIENT_DATA`); held-out evaluation ground-truth labels prepared **before** tuning. | Tested enabled rules (including zero-denominator, normal, unevaluable, multi-trigger); verified evidence lineage; held-out labels frozen separately from development tuning. |
| **4A** | Three-Round Explanation Experiment (Product-Value Gate) | Real LLM test across 3 actual professional rounds (ideally 1 reversal, 1 clutch, 1 economy upset, or across supported categories); `docs/EXPLANATION_FEASIBILITY.md` with baseline recap vs. AI output, claim-by-claim audit, latency, and limitations. | Actual model outputs audited; demonstrable improvement over basic factual recap without hallucinated tactics. **Stop and revise (or report blocker) if explanations are shallow.** |
| **4B** | Production AI Integration | Replaceable AI provider interface (Gemini via official Google Gen AI SDK initially); structured explanation plan + deterministic/constrained rendering; validator + 1-retry + labelled fallback (`DETERMINISTIC_SUMMARY` / `LIMITED_EVIDENCE` / `UNAVAILABLE`); versioned cache for curated/supported rounds. | Bounded timeouts/retries, zero unvalidated outputs served as verified, stale-cache invalidation, and passing AI grounding/fallback tests. |
| **5** | Backend API | Minimal versioned FastAPI REST endpoints (`/health`, `/api/v1/matches...`, `/api/v1/demo`, `/api/v1/evaluation`); CORS allowlist, rate/concurrency limits, public-safe DTOs; integration tests. | Typed endpoints serving actual normalized data, capability flags, and validated insight statuses; zero raw restricted data or credential leaks. |
| **6** | Spectator Frontend | Next.js App Router + strict TypeScript + Tailwind dark-charcoal broadcast UI; replay clock state machine (`READY -> ROUND_ACTIVE -> ROUND_COMPLETE -> BUY_PHASE -> NEXT_ROUND -> MATCH_COMPLETE`); prominent buy-phase insight card; Evidence Drawer; curated + uncurated navigation; Transparency/Evaluation panel. | Working chronological replay (`1x/2x/4x/8x`, seek, pause, restart), **HISTORICAL MATCH / MATCH REPLAY** label, silence during active play & normal rounds, responsive desktop/mobile layout, frontend unit tests. |
| **7** | End-to-End Integration | Wire frontend to FastAPI backend; cancel stale timers/requests on seek/pause/round jump; verify no future-round spoilers; browser smoke test against real permitted data and cached/generated AI outputs. | Correct phase timing, zero active-round interruptions or future leakage, graceful provider-failure fallback, passing E2E browser smoke test. |
| **8A** | Technical Evaluation | Freeze detector config; evaluate ~10 held-out rounds (5 positive / 5 negative) for operational rule correctness (`TP/TN/FP/FN`, precision, recall, F1, coverage); audit all displayed AI claims against evidence; record generation latencies/fallbacks in `docs/EVALUATION.md` and `evaluation/reports/`. | Actual measured metrics with explicit denominators, sample limitations, and zero invented/cherry-picked figures. |
| **8B** | Fan Comprehension Study | Consent-based study (~5 real VALORANT spectators x 5 verified examples); baseline recap vs. RoundLens insight comprehension, novelty, correctness, readability, 1–5 usefulness score; anonymized results in `evaluation/fan_study/` and `docs/EVALUATION.md`. | Actual participant responses recorded (participant count distinct from rating count) OR explicit documentation of recruitment blocker—never fabricated participants. |
| **9** | Deployment & Submission | Public deployment (clean browser + mobile verification); finalize `README.md`, attribution, limitations, `docs/SUBMISSION.md`, evaluator walkthrough, and `<= 200`-word submission note. | Verified live public URL covering curated upset, evidence drawer, normal silence, uncurated round, fallback, and transparent metrics; truthful submission note. |

---

## 3. Technical Risks & Mitigation Priorities

| Priority | Risk | Impact | Mitigation Strategy |
|---|---|---|---|
| **P0** | **Data rights & API/dataset access** | Cannot retrieve legal, redistributable, or LLM-eligible VALORANT match events within Day 1 window. | Timebox Source A (GRID Open Access) to 60–90m; immediately evaluate Source B (`vct-reference.com`) or permitted alternatives; record exact rights/capabilities before writing downstream code; stop at Phase 1 gate if unmet. |
| **P0** | **Shallow or recap-only contextual insights** | AI produces accurate but trivial kill-feed summaries ("lost 4v2 after 2 kills"), failing fan value. | Build rich deterministic contextual facts (unanswered runs, intervals, weapon mismatches, objective deadlines) and enforce the Insight Quality Gate + mandatory Phase 4A 3-round audit **before** frontend investment. |
| **P1** | **Missing or uncertain life states / telemetry** | Revives, missing timestamps, or aggregate-only economy break reversal/clutch/timing claims. | Track per-round capability flags (`reliable_alive_states`, `timestamps`, etc.), handle revives conservatively without guessing, suppress unsupported triggers (`UNEVALUABLE`), and forbid simulated-clock timing claims. |
| **P1** | **LLM hallucination, orientation errors, & latency** | Model invents tactical causes, swaps attacker/defender counts, exceeds 40 words, or interrupts next round. | Pass minimal server-owned fact registry; use structured plan + deterministic validation + bounded 1-retry + labelled deterministic fallback; pre-generate/cache curated rounds; cancel late responses on round start. |
| **P2** | **Public deployment & small-sample fan evaluation** | Free-tier cold starts, CORS/secret misconfiguration, or difficulty recruiting 5 real spectators in 3 days. | Keep runtime footprint minimal (JSON + file cache); mitigate/disclose host cold starts; verify live public URL early on Day 3; prepare consent-based study materials early and document any genuine recruitment shortfall honestly. |
