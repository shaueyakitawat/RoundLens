# RoundLens — Project Status Tracker

**Last Updated:** 2026-12-04 (Phase 3 completion)  
**Overall Project Status:** **PHASE 3 COMPLETE — DETERMINISTIC INTELLIGENCE ENGINE VERIFIED LOCALLY**  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (v2.0)

---

## 1. Current Phase & Next Step

- **Completed:**
  - **Phase 0:** Persistent rules, architecture, implementation plan, status tracker, `.gitignore`, `.env.example`.
  - **Phase 1:** Source investigation, reproducible `fetch_match.py`, `48` real rounds retrieved, `7/7` ingestion tests.
  - **Phase 2:** Canonical Pydantic v2 schemas (`2.0.0`), VCT Hackathon & GRID adapters, deterministic life/objective/economy/round-state engines, `normalize_match.py`, `48/48` snapshot & `vct.duckdb` cross-checks, `23/23` tests.
  - **Phase 3:** Deterministic Upset Detector (`rule_version: 1.0.0`), Contextual Intelligence & Typed Fact Registry (`13` fact types, `68` derived facts across 48 real rounds), Evidence Selector, Insight Quality Gate, `analyze_match.py` & `audit_insights.py`, 3 Phase 4A dev packages, held-out evaluation templates (`evaluation/ground_truth/`), `35/35` tests passing, and full Phase 3 docs (`UPSET_DETECTION.md`, `CONTEXTUAL_INTELLIGENCE.md`, `EVIDENCE_SCHEMA.md`, `INSIGHT_QUALITY.md`, `PHASE_3_ANALYSIS.md`).
- **Not Implemented (Per Phase 3 Scope):** LLM explanation calls (Phase 4A/4B), FastAPI endpoints (Phase 5), Next.js frontend (Phase 6), E2E integration, held-out/fan evaluations, and deployment.
- **Next Gate:** **Phase 4A** (Three-Round Explanation Experiment — awaiting explicit human prompt and confirmation of external Gemini processing permissions + `GEMINI_API_KEY`).

---

## 2. Phase 3 Real-Match Analysis & Test Summary

- **Automated Tests:** `35 / 35` passing (`.venv/bin/pytest -v`: `test_ingestion.py`, `test_normalization.py`, `test_life_state.py`, `test_objective_state.py`, `test_economy.py`, `test_round_state.py`, `test_upset_detector.py`, `test_contextual_facts.py`, `test_evidence.py`, `test_insight_quality.py`, `test_round_analysis.py`).
- **48 Real Rounds Analyzed (`match:112138727088677911`, Icebox + Breeze):**
  - `UPSET`: `7` (`ADVANTAGE_REVERSAL`: `2`, `CLUTCH`: `5`, `ECONOMY_UPSET`: `2`; `2` dual-trigger rounds)
  - `NORMAL`: `40` (silent, `OUTCOME_ONLY`)
  - `INDETERMINATE`: `1` (Breeze `R17`: `ECONOMY_UPSET` unevaluable due to `23.67` carried armor)
  - `InsightQuality`: `MEANINGFUL_INSIGHT`: `7`, `LIMITED_EVIDENCE`: `0`, `OUTCOME_ONLY`: `40`, `INSUFFICIENT_DATA`: `1`
  - `AI-Explanation-Eligible`: `7` rounds (`68` contextual facts derived)
- **Candidate Phase 4A Development Rounds:** Breeze `R23` (`ADVANTAGE_REVERSAL`), Breeze `R03` (`CLUTCH`), Icebox `R05` (`ECONOMY_UPSET`).

---

## 3. Data Permissions & Active Blockers

- **Restricted Local Storage:** Raw archives (`data/raw/`), normalized/state outputs (`data/restricted/processed/`), and detailed Phase 3 analysis outputs (`data/restricted/analysis/`) remain local and gitignored.
- **Unresolved Blockers Before Phase 4A / Phase 9:**
  1. **External LLM Processing (`vcthackathon-data`):** Sending minimal derived facts to Google Gemini post-2024-hackathon remains **pending human confirmation**, and `GEMINI_API_KEY` is currently unset in `.env`.
  2. **Public Display:** Conditional under Riot **Legal Jibber Jabber** (non-commercial, attribution notice, no raw telemetry redistribution, no pro player photos).
  3. **GRID Open Access:** `file-download` historical JSONL endpoint returned `HTTP 403 Forbidden` on the Open Access tier.
  4. **Held-Out Evaluation Annotations:** Templates and non-overlapping split plan created in `evaluation/ground_truth/`; independent human labels remain uncollected (`PENDING`).

---

## 4. Evaluation & Deployment Metrics

**All AI, held-out evaluation, fan-study, and deployment metrics remain UNMEASURED / NOT EXECUTED:**

| Metric / Dimension | Target (Spec Reference) | Current Measured Status |
|---|---|---|
| Held-out detector correctness (Phase 8A) | `>= 90%` accuracy & precision on ~10 reviewed rounds | **Unmeasured** (templates prepared; unseen labels pending) |
| AI claim factual accuracy (Phase 8A) | 0 unsupported claims in displayed audited sample | **Unmeasured** (Phase 4A not started) |
| AI explanation coverage & length (Phase 8A) | Useful validated explanations; `<= 40` words; `~<= 5s` | **Unmeasured** |
| Fan comprehension study (Phase 8B) | ~5 real VALORANT spectators x 5 examples | **Not started** (0 participants) |
| Public deployment & E2E verification (Phase 9) | Live public URL verified across desktop & mobile | **Not deployed** |

---

## 5. Phase Completion Log

| Phase | Status | Date | Notes |
|---|---|---|---|
| **Phase 0** | Completed | 2026-12-04 | Context, instructions, architecture, plan, status, `.gitignore`, `.env.example`. |
| **Phase 1** | Completed (`CONDITIONAL GO`) | 2026-12-04 | Source investigation, `fetch_match.py`, 48 rounds retrieved, `7/7` ingestion tests. |
| **Phase 2** | Completed | 2026-12-04 | Canonical schemas (`2.0.0`), VCT Hackathon & GRID adapters, deterministic state/economy engines, `normalize_match.py`, `23/23` tests. |
| **Phase 3** | Completed | 2026-12-04 | Deterministic upset detector (`1.0.0`), 13 contextual fact types (`68` facts), evidence selector, quality gate, `analyze_match.py`, `audit_insights.py`, 48-round analysis (`7` upsets, `40` normal, `1` indeterminate), held-out templates, `35/35` tests. |
| **Phases 4A–9** | Not Started | — | Awaiting Phase 4A prompt & external LLM permission confirmation. |
