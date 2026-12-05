# RoundLens — Frontend Architecture (Spectator Match Centre)

**Last Updated:** 2026-12-05  
**Stack:** Next.js `16.5.0` (App Router), React `19.3.1`, TypeScript `5.x` (strict), Tailwind CSS `4.3.3`, `lucide-react` `1.87.0`, Vitest `4.1.12` + Testing Library, Playwright.

---

## 1. Purpose & Design Scope

The RoundLens frontend (`frontend/`) is a curated warm-editorial **Spectator Match Centre** (`#F3F3F0` canvas, `#FFFFFF` surfaces, `#20232D` ink + dark `#20232D` editorial InsightCard, `#3159BF` team palette A / Vanguard, `#B74962` team palette B / Citadel, `#6850DA` selective clay highlights) structured around three client-side navigation views (`Watch`, `Explore`, `How it works`). Inside `Watch`, a mode toggle isolates **`Professional reviews`** (real VCT Reference completed-round aggregate review managed by `useRoundReview`) from **`Interactive replay`** (chronological synthetic AI replay over a persistent `useReplaySession` mount). See [`docs/FRONTEND_PRODUCT_REFINEMENT.md`](./FRONTEND_PRODUCT_REFINEMENT.md) and [`docs/PROFESSIONAL_REVIEW_INTEGRATION.md`](./PROFESSIONAL_REVIEW_INTEGRATION.md) for visual refinements and pro review guarantees.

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
      evaluation/TransparencyPanel.tsx # "How it works" methodology, validation & nested metrics view
      evidence/EvidenceDrawer.tsx
      explore/ShowcaseGallery.tsx # Curated "Explore" showcase gallery
      insights/InsightCard.tsx   # Dark editorial turning-point surface
      layout/SpectatorHeader.tsx # Compact Watch / Explore / How it works nav
      replay/
        ObjectiveAndFeed.tsx     # Single mounted objective summary + event timeline
        ReplayTransport.tsx      # Above-roster media transport & timeline scrubber
        ScoreboardBar.tsx        # Dominant sports scoreboard
        TeamPanels.tsx           # Side-by-side 2-team matchup lineups
      review/
        ProfessionalMatchReview.tsx # VCT Reference completed-round coordinator & fallback UX
        ReviewCapabilities.tsx   # Verified agents-only roster, governance & Legal Jibber Jabber disclosures
        ReviewEvidenceDrawer.tsx # Aggregate loadout, bank, clutch & limitation drawer (no fake timeline)
        ReviewInsightCard.tsx    # Deterministic insight card (zero AI/Gemini badges)
        ReviewMatchSelector.tsx  # Match selector & "PRO MATCH REVIEW · COMPLETED ROUNDS" framing
        ReviewRoundNavigator.tsx # Completed-round rail with All / Key round filtering
        ReviewScoreboard.tsx     # Completed-round score transition + final map score display
      spectator/
        IntroBanner.tsx          # Compact dismissible first-run banner
        SpectatorWorkspace.tsx   # Dual Watch mode switcher + 3-destination coordinator
      ui/                        # Selective clay primitives
    hooks/
      useReplaySession.ts        # Synthetic replay lifecycle, timers, AbortController, lookahead
      useRoundReview.ts          # Cancellable pro review loader, map cache & All/Key round filter
    lib/
      api/client.ts              # Typed fetch client, URI encoding, timeouts, error parsing
      formatting/
        evaluation.ts            # Typed validation metric, percent, latency & nested object formatters
        evidence.ts              # Typed fact formatters & verified trigger visual extractors
        presentation.ts          # Locked team palettes, verified reversal stages & showcase copy
      replay/
        stateMachine.ts          # Pure replayReducer & sessionGeneration invariants
        timing.ts                # RECORDED_TIMESTAMPS vs ORDER_BASED_SIMULATION pacing
    types/api.ts                 # Strict TypeScript DTOs matching FastAPI OpenAPI schema
    tests/
      apiClient.test.ts
      productRefinement.test.tsx
      professionalReview.test.tsx
      replayMachine.test.ts
      spectatorUi.test.tsx
      useReplaySession.test.tsx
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
