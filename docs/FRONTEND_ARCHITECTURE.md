# RoundLens — Frontend Architecture (Clay Arena Redesign)

**Last Updated:** 2026-12-05  
**Stack:** Next.js `16.5.0` (App Router), React `19.3.1`, TypeScript `5.x` (strict), Tailwind CSS `4.3.3`, `lucide-react` `1.87.0`, Vitest `4.1.12` + Testing Library, Playwright.

---

## 1. Purpose & Design Scope

The RoundLens frontend (`frontend/`) is a light daylight **Clay Arena** (`#EFEDF8` canvas, `#F9F8FF` surface, `#FFFFFF` elevated, `#E3DEEF` recessed, `#7856E8` violet accent, `#4776E6` Vanguard blue, `#E96B87` Citadel coral) second-screen VALORANT spectator replay companion. See [`docs/FRONTEND_CLAYMORPHISM.md`](./FRONTEND_CLAYMORPHISM.md) for the complete visual system specification. It consumes only the versioned FastAPI REST contract (`NEXT_PUBLIC_API_BASE_URL`, defaulting locally to `http://127.0.0.1:8000`) and displays explicit `SYNTHETIC REPLAY — DEMONSTRATION DATA` attribution throughout.

It never embeds `GEMINI_API_KEY` or `GRID_API_KEY`, never duplicates Python trigger/economy/life-state logic, and never fabricates live broadcast claims, player locations, or unverified metrics.

---

## 2. Directory Layout

```text
frontend/
  src/
    app/
      globals.css                # Clay Arena semantic tokens, directional shadows, reduced-motion
      layout.tsx                 # Root metadata, ambient backdrop & Plus Jakarta Sans / Geist fonts
      page.tsx                   # Renders SpectatorWorkspace
    components/
      common/StatusBanner.tsx    # 403/429/network error & retry UX
      evaluation/TransparencyPanel.tsx # Collapsible governance & evaluation disclosure grid
      evidence/EvidenceDrawer.tsx
      insights/InsightCard.tsx
      layout/SpectatorHeader.tsx
      replay/
        ObjectiveAndFeed.tsx
        PlaybackControls.tsx
        ScoreboardBar.tsx
        TeamPanels.tsx
      spectator/
        IntroBanner.tsx
        SpectatorWorkspace.tsx
      ui/                        # Reusable ClayCard, ClayButton, ClayChip, ClayProgress, ClayMetric
    hooks/useReplaySession.ts    # Session lifecycle, timers, AbortController, lookahead
    lib/
      api/client.ts              # Typed fetch client, URI encoding, timeouts, error parsing
      formatting/
        evidence.ts              # Typed fact formatters & verified trigger visual extractors
        presentation.ts          # Stable Vanguard/Citadel palettes & recovering ratio normalization
      replay/
        stateMachine.ts          # Pure replayReducer & sessionGeneration invariants
        timing.ts                # RECORDED_TIMESTAMPS vs ORDER_BASED_SIMULATION pacing
    types/api.ts                 # Strict TypeScript DTOs matching FastAPI OpenAPI schema
    tests/
      apiClient.test.ts
      replayMachine.test.ts
      spectatorUi.test.tsx
```

---

## 3. Playback State Machine & Async Safety

- **Lifecycle States (`ReplayLifecycle`):** `LOADING -> READY -> ROUND_ACTIVE -> ROUND_COMPLETE -> BUY_PHASE -> MATCH_COMPLETE` (plus `ERROR` and orthogonal `isPaused` / `isBuffering` flags).
- **Session & Operation Isolation (`sessionGeneration` + `cursorEpoch` + dedicated `AbortController`s):** Round switches/restarts increment `sessionGeneration`; seeks increment `cursorEpoch` (`BEGIN_SEEK`) and abort active playback (`playbackAbortRef`) cleanly while round completion (`completionAbortRef`) executes independently of gameplay scheduler cleanup.
- **Authoritative Navigation (`orderedRoundNumbers`):** Standalone single-round scenarios (e.g., Rounds `3`, `8`, `11`) resolve from `navigation.rounds` rather than hardcoded round `1`.
- **Optional Evaluation & Explanation-Only Retry:** `getEvaluationStatus` failure never blocks replay; `retryExplanation` preserves completed round state and `score_after`.
- **Incremental Cursor & Lookahead:** Forward playback uses `after_cursor=displayedCursor&cursor=displayedCursor+1`; seek/restart uses cumulative `cursor=N` (`mode: "REPLACE"`). Events deduplicate strictly by `event_id` and sort by `sequence_index`.
- **Timing Modes:**
  - `RECORDED_TIMESTAMPS`: uses recorded `elapsed_seconds` deltas divided by selected playback speed (`1x`, `2x`, `4x`, `8x`, defaulting to `4x`), clamped cleanly (`180ms–6000ms`) for readability.
  - `ORDER_BASED_SIMULATION`: uses a documented `1600ms / speed` synthetic interval and labels timestamps as `Sim. order`.
- **Anti-Spoiler Gating:**
  - Scoreboard shows `score_before` during `READY` and `ROUND_ACTIVE`, updating to `score_after` only after `ROUND_COMPLETE` / `BUY_PHASE` analysis arrives.
  - `InsightCard` renders **only** in `ROUND_COMPLETE`, `BUY_PHASE`, or `MATCH_COMPLETE` with `delivery_status === "READY"`, stays silent on `SILENT_NORMAL_ROUND`, and distinguishes `AI_NARRATIVE_PLAN` (`Precomputed`) from `DETERMINISTIC_SUMMARY` fallback.
  - `EvidenceDrawer` resolves `supporting_fact_ids` and `supporting_event_ids` against current-round verified payloads and closes on round/session change or `Escape`.

---

## 4. Local Startup Commands

1. **Start FastAPI Backend:**
   ```bash
   EXPLANATION_RUNTIME_GENERATION_ENABLED=false .venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```
2. **Start Next.js Frontend (development or production):**
   ```bash
   cd frontend
   npm run dev -- --port 3000
   # or after `npm run build`:
   npm run start -- --port 3000
   ```
