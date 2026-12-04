# RoundLens — Project Status Tracker

**Last Updated:** 2026-12-04 (Phase 4A synthetic experiment completion)  
**Overall Project Status:** **PHASE 4A COMPLETE (`CONDITIONAL GO — SYNTHETIC EXPERIMENT`)**  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (v2.0)

---

## 1. Current Phase & Next Step

- **Completed:**
  - **Phase 0:** Persistent rules, architecture, implementation plan, status tracker, `.gitignore`, `.env.example`.
  - **Phase 1:** Source investigation, reproducible `fetch_match.py`, `48` real rounds retrieved, `7/7` ingestion tests.
  - **Phase 2:** Canonical Pydantic v2 schemas (`2.0.0`), VCT Hackathon & GRID adapters, deterministic life/objective/economy/round-state engines, `normalize_match.py`, `48/48` snapshot & `vct.duckdb` cross-checks, `23/23` tests.
  - **Phase 3:** Deterministic Upset Detector (`rule_version: 1.0.0`), Contextual Intelligence & Typed Fact Registry (`15` fact types, `68` derived facts across 48 real rounds), Evidence Selector, Insight Quality Gate, `analyze_match.py` & `audit_insights.py`, 3 Phase 4A dev packages, held-out evaluation templates (`evaluation/ground_truth/`), `35/35` tests passing.
  - **Phase 4A:** Experimental AI grounding schemas (`backend/app/ai/schemas.py`), prompts, permission gate (`RESTRICTED_LOCAL_ONLY` / `PENDING_HUMAN_CONFIRMATION` blocked cleanly before external API calls), `GeminiAiProvider` (`google-genai==3.7.0`, `gemini-2.5-flash`), optional `LocalAiProvider` (`NO_OLLAMA` verified cleanly), strict validator + Output A/B/D renderers + max-1-retry handler (`experimental_validator.py`), 8 synthetic test scenarios (`synthetic_phase4a_scenarios.json`), live synthetic Gemini experiment (`evaluation/reports/phase4a_synthetic_experiment.json`), [`docs/AI_EXPERIMENT.md`](./AI_EXPERIMENT.md), and `50/50` passing tests.
- **Not Implemented (Per Phase 4A Scope):** Production Phase 4B caching/batch explanation generation, FastAPI endpoints (Phase 5), Next.js frontend (Phase 6), E2E integration, held-out/fan evaluations, and deployment.
- **Next Gate:** **Phase 4B / Permission Resolution** — awaiting explicit human prompt and resolution of external LLM permissions on `vcthackathon-data` (currently `PENDING_HUMAN_CONFIRMATION`).

---

## 2. Phase 4A Experiment & Test Summary

- **Automated Tests:** `50 / 50` passing (`.venv/bin/pytest -v`: existing `35` tests + `15` Phase 4A contract/validation/provider unit tests).
- **Live Synthetic Gemini Run (`gemini-2.5-flash`, Path C — Synthetic Permitted):**
  - Executed `8` synthetic scenarios (`3` core upsets + `5` negative controls); `0` real VCT match records transmitted externally (`permission_gate_verified_block: true`).
  - Core synthetic upsets (`SYNTH_ADV_REV`, `SYNTH_CLUTCH_OBJ`, `SYNTH_ECO_UPSET`): all `3` produced valid `GROUNDED_AI` explanations (`15–24` words, `1–2` sentences) on 1 attempt after Phase 4A validator refinements; constrained `FactSelectionPlan` comparison (`output_d`) also succeeded (`1320–1621 ms`).
  - Negative controls: `SYNTH_NC_NORMAL` remained `SILENT_NORMAL_ROUND` (`0` AI calls); `SYNTH_NC_OUTCOME_ONLY` cleanly `ABSTAINED`; `SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON`, `SYNTH_NC_DEFUSE_ATTEMPT`, and `SYNTH_NC_RESURRECTION` passed all checks without fabricating timestamps, weapons, defusals, or `"solo clutch"` claims.
- **48 Real Rounds (`match:112138727088677911`, Icebox + Breeze):** Unchanged locally from Phase 3 (`7` upsets, `40` normal, `1` indeterminate, `68` facts; no external AI transmission executed).

---

## 3. Data Permissions & Active Blockers

- **Restricted Local Storage:** Raw archives (`data/raw/`), normalized/state outputs (`data/restricted/processed/`), and detailed Phase 3 analysis outputs (`data/restricted/analysis/`) remain local and gitignored.
- **Unresolved Blockers Before Phase 4B / Phase 9:**
  1. **External LLM Processing (`vcthackathon-data`):** `GEMINI_API_KEY` is configured locally for synthetic verification (`google-genai==3.7.0`), while transmitting real `vcthackathon-data` derived facts to Google Gemini remains **pending human confirmation** (`PENDING_HUMAN_CONFIRMATION` in [`docs/DATA_PERMISSIONS.md`](./DATA_PERMISSIONS.md)).
  2. **Local LLM Availability:** `NO_OLLAMA` on this 8 GB host; local open-model fallback is unavailable unless installed locally.
  3. **Public Display:** Conditional under Riot **Legal Jibber Jabber** (non-commercial, attribution notice, no raw telemetry redistribution, no pro player photos).
  4. **GRID Open Access:** `file-download` historical JSONL endpoint returned `HTTP 403 Forbidden` on the Open Access tier.
  5. **Held-Out Evaluation Annotations:** Templates and non-overlapping split plan created in `evaluation/ground_truth/`; independent human labels remain uncollected (`PENDING`).

---

## 4. Evaluation & Deployment Metrics

**Real-match AI, held-out evaluation, fan-study, and deployment metrics remain UNMEASURED (Phase 4A measured synthetic scenarios only):**

| Metric / Dimension | Target (Spec Reference) | Current Measured Status |
|---|---|---|
| Held-out detector correctness (Phase 8A) | `>= 90%` accuracy & precision on ~10 reviewed rounds | **Unmeasured** (templates prepared; unseen labels pending) |
| Synthetic AI experiment grounding (Phase 4A) | Concise `<= 40w`, `<= 2s`, zero unsupported claims | **Synthetic-only (`7/7` live Gemini calls valid, preliminary internal review)**; real-match AI blocked by permission |
| AI explanation latency (Phase 4A synthetic) | Target `~<= 5s` or cached offline | `1.57 s – 6.44 s` live synthetic (`gemini-2.5-flash`) |
| Fan comprehension study (Phase 8B) | ~5 real VALORANT spectators x 5 examples | **Not started** (0 participants) |
| Public deployment & E2E verification (Phase 9) | Live public URL verified across desktop & mobile | **Not deployed** |

---

## 5. Phase Completion Log

| Phase | Status | Date | Notes |
|---|---|---|---|
| **Phase 0** | Completed | 2026-12-04 | Context, instructions, architecture, plan, status, `.gitignore`, `.env.example`. |
| **Phase 1** | Completed (`CONDITIONAL GO`) | 2026-12-04 | Source investigation, `fetch_match.py`, 48 rounds retrieved, `7/7` ingestion tests. |
| **Phase 2** | Completed | 2026-12-04 | Canonical schemas (`2.0.0`), VCT Hackathon & GRID adapters, deterministic state/economy engines, `normalize_match.py`, `23/23` tests. |
| **Phase 3** | Completed | 2026-12-04 | Deterministic upset detector (`1.0.0`), 15 contextual fact types (`68` facts), evidence selector, quality gate, `analyze_match.py`, `audit_insights.py`, 48-round analysis (`7` upsets, `40` normal, `1` indeterminate), held-out templates, `35/35` tests. |
| **Phase 4A** | Completed (`CONDITIONAL GO — SYNTHETIC EXPERIMENT`) | 2026-12-04 | Permission gate verified, `google-genai==3.7.0` (`gemini-2.5-flash`), constrained validator & max-1-retry fallback, 8 synthetic scenarios & negative controls run live (`docs/AI_EXPERIMENT.md`), `50/50` tests. |
| **Phases 4B–9** | Not Started | — | Awaiting Phase 4B prompt & external LLM permission resolution on `vcthackathon-data`. |
