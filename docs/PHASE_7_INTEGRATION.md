# Phase 7 — End-to-End Integration, Correctness & Product Polish

**Date:** 2026-12-04  
**Baseline Commits:** Backend `89338aff109757a93378c6dd38391d5e7d84dc3e`, Phase 6 Frontend `241bbf8e8ffcb9b11ab29f18431f18203fe77c75`  
**Phase Status:** **COMPLETED — SYNTHETIC SPECTATOR EXPERIENCE VERIFIED END-TO-END IN REAL CHROMIUM; PROFESSIONAL DATA & PHASE 8 EVALUATION GATES REMAIN UNEXECUTED**

---

## 1. Defects Reproduced & Root Causes Fixed

1. **P0 — Round Completion Lifecycle Cancellation (`frontend/src/hooks/useReplaySession.ts`):**
   - *Root Cause:* When `ROUND_ACTIVE` reached `displayedCursor >= totalCompetitiveEvents`, the active playback effect dispatched `COMPLETE_ROUND_STREAM` and called `fetchCompletedAndExplanation` using the gameplay effect's own `AbortController`, causing React effect cleanup on `ROUND_ACTIVE -> ROUND_COMPLETE` to abort the analysis request.
   - *Fix:* Separated `sessionAbortRef`, `playbackAbortRef`, and `completionAbortRef` with `completionStartedForGenRef` deduplication so transitioning `ROUND_ACTIVE -> ROUND_COMPLETE` never aborts round-completion analysis or buy-phase explanation retrieval.
2. **P0 — Backend Fact Schema Mismatches (`frontend/src/types/api.ts`, `frontend/src/lib/formatting/evidence.ts`, `frontend/src/components/insights/InsightCard.tsx`):**
   - *Root Cause:* Phase 6 formatters and visual extractors referenced non-existent payload keys (e.g., `leader_team_id`, `player_id` on `CLUTCH_PERFORMANCE`, `winner_to_loser_ratio`, string `kill_weapons`).
   - *Fix:* Added a 15-member discriminated `ContextualFactPayload` union matching `backend/app/schemas/facts.py` verbatim (`losing_team_id`/`winning_team_id`/`loser_surviving`/`winner_surviving`, `clutch_player_id`/`opponent_count`/`subsequent_clutch_player_kills`, `equipment_ratio`/`equipment_value_difference`, `UnderEquippedKillWeaponEntry` objects, `RESURRECTION_IMPACT`, `OBJECTIVE_RESOLUTION`, etc.), formatted values in `cr` (credits), and restricted `UNANSWERED_ELIMINATION_SEQUENCE` burst selection to `winning_team_id` with cited-fact priority.
3. **P0 — Standalone & Nonconsecutive Round Navigation (`stateMachine.ts`, `useReplaySession.ts`, `ScoreboardBar.tsx`, `InsightCard.tsx`):**
   - *Root Cause:* `selectMatch` hardcoded `roundNumber: 1` and `roundNumber >= totalRounds` checks, breaking single-round scenarios starting at rounds `3`, `4`, `5`, `6`, `7`, `8`, `10`, `11`.
   - *Fix:* Made `orderedRoundNumbers` (from `navigation.rounds`) authoritative across `selectMatch`, `restartReplay`, `previousRound`, `nextRound`, `isLastNavigationRound`, and `getNavigationPosition` (`Round 8 (1/1)`).
4. **P1 — Seek Races & Stale Same-Round Responses (`stateMachine.ts`, `useReplaySession.ts`):**
   - *Fix:* Added `cursorEpoch` + `BEGIN_SEEK` to suspend active playback while seeking, abort prior `playbackAbortRef` (and `completionAbortRef` on rewind), clear `completedAnalysis`/`explanation`/`isEvidenceOpen`, and reject stale `APPEND`/`REPLACE` responses whose `(sessionGeneration, cursorEpoch, match_id, map_id, round_number, cursor_applied)` do not match.
5. **P1 — Explanation Retry & Optional Evaluation Failure (`useReplaySession.ts`, `TransparencyPanel.tsx`):**
   - *Fix:* Added `retryExplanation` preserving completed round, events, and `score_after`; decoupled `getEvaluationStatus` from critical bootstrap (`Promise.all` now loads `demo` + `matches` independently while `evaluationError` renders non-blockingly with its own retry action).
6. **Accessibility, Focus Management & Branding (`EvidenceDrawer.tsx`, `ObjectiveAndFeed.tsx`, `frontend/src/app/icon.svg`):**
   - *Fix:* Added focus capture/restoration, `Tab`/`Shift+Tab` focus containment, background scroll lock, unavailable event reference pills, smooth scroll-into-view highlighting in the feed, and an original RoundLens SVG icon replacing the Next.js scaffold favicon.

---

## 2. Real Browser Integration & Responsive Verification (Playwright)

Executed `cd frontend && npm run test:e2e` (`Playwright` headless Chromium against live FastAPI on `127.0.0.1:8000` with `EXPLANATION_RUNTIME_GENERATION_ENABLED=false` and Next.js production server on `http://localhost:3000`):

- **4 / 4 Playwright E2E tests passed (`21.3s`):**
  1. Initial load (`SYNTHETIC REPLAY — DEMONSTRATION DATA`), zero secret leaks, ordinary chronological R1 playback (`SILENT_NORMAL_ROUND`), ordinary R3 playback -> `AI-planned · grounded evidence` (`Precomputed`, `Citadel 5v3 lead`), `EvidenceDrawer` opening/event highlight/`Escape` dismissal, and R4 insight clearing — **0 console errors, 0 failed network responses**.
  2. Curated showcases (`EXH_R02_ECO` credits visual, `EXH_R05_CLUTCH`, `EXH_R07_REVIVE`, `EXH_R09_LIMITED` simulated order, `SYNTH_NC_OUTCOME_ONLY` abstention), standalone nonconsecutive Round 8 navigation via dataset selector (`Round 8 (1/1)`), and forward/backward cursor seek clearing.
  3. Targeted route interception verifying optional `/api/v1/evaluation` `503` resilience and `429` explanation retry recovery without restarting gameplay.
  4. Zero horizontal page overflow (`scrollWidth <= innerWidth`) across `390px`, `768px`, `1280px`, and `1440px`.
- **Saved Screenshots (`docs/validation_screenshots/phase7/`):**
  - `01-desktop-initial.png`, `02-desktop-active-gameplay.png`, `03-desktop-advantage-reversal-insight.png`, `04-desktop-evidence-drawer.png`, `05-desktop-economy-insight.png`, `06-mobile-390-insight-controls.png`.

---

## 3. Remaining Limitations & Next Gate

- All public UI tests run on explicitly labelled synthetic demonstration fixtures (`SYNTHETIC REPLAY — DEMONSTRATION DATA`); professional telemetry public display and external LLM inference remain blocked (`DATA_PERMISSIONS.md`).
- Held-out detector accuracy (`Phase 8A`), independent claim audit (`Phase 8A`), fan comprehension study (`Phase 8B`), and public deployment (`Phase 9`) have not started.
