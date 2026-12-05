# RoundLens — Product Design Refinement & Spectator UX Transformation

**Last Updated:** 2026-12-05  
**Baseline Commit:** `43a2488822ed1a863d4df54e76e82aa6a4d521bb`  
**Design Direction:** Warm Editorial Sports Match Centre (`#F3F3F0` canvas, `#FFFFFF` surfaces, `#20232D` ink + signature dark InsightCard surface, selective claymorphism strictly on interactive/numerical highlights)

---

## 1. Root-Cause Product Improvements Implemented

Rather than tweaking styles on an overcrowded dashboard, the RoundLens spectator product was restructured around how a fan watches a competitive round and inspects what changed:

1. **First-Class Three-Destination Navigation (`Watch` · `Explore` · `How it works`):**
   - Replaced the settings-style top bar in [`SpectatorHeader.tsx`](../frontend/src/components/layout/SpectatorHeader.tsx) with a clean single-row editorial navigation bar housing all three destinations identically across desktop and `390px` mobile without hamburgers, fake account/settings buttons, or duplicated disclosures.
   - Synced client navigation state via URL hashes (`#watch`, `#explore`, `#how-it-works`) inside [`SpectatorWorkspace.tsx`](../frontend/src/components/spectator/SpectatorWorkspace.tsx) while preserving a **single `useReplaySession()` mount**. Leaving `Watch` during active play or buy-phase review cleanly invokes `pause()`, and returning never auto-resumes unexpectedly.
2. **Above-the-Fold Match Centre Workspace (`Watch`):**
   - **Compact First-Run Intro ([`IntroBanner.tsx`](../frontend/src/components/spectator/IntroBanner.tsx)):** Removed the generic `Buy-Phase Lens` illustrative line chart and bulky multi-card hero; condensed intro to *"See the play behind the play."* with direct *Start replay* and *Explore key rounds* CTAs.
   - **Sports Scoreboard ([`ScoreboardBar.tsx`](../frontend/src/components/replay/ScoreboardBar.tsx)):** Dominant `38px–52px` `Plus Jakarta Sans` `tabular-nums` score blocks (`0 : 0` / `2 : 1`) flanked by fixed Vanguard (`#3159BF`) and Citadel (`#B74962`) lettermarks, `ATK`/`DEF` badges, active counts, and grouped round/map/phase/timing metadata.
   - **Media-Player Transport Directly Beneath Scoreboard ([`ReplayTransport.tsx`](../frontend/src/components/replay/ReplayTransport.tsx)):** Separated playback transport from scenario showcases so Play/Pause/Resume, Prev/Next, speed switcher, timeline scrubber, and `R1..R10` strip sit cleanly above team lineups without scrolling past ten players.
   - **Cohesive 2-Team Matchup + Single Event Feed ([`TeamPanels.tsx`](../frontend/src/components/replay/TeamPanels.tsx), [`ObjectiveAndFeed.tsx`](../frontend/src/components/replay/ObjectiveAndFeed.tsx)):** Side-by-side `Vanguard` & `Citadel` divider lineups replacing heavy nested cards and repeated `ALIVE` pills, paired adjacently with ONE mounted `ObjectiveAndFeed` component (integrating Spike objective summary cleanly at the top of `Round events`).
3. **Signature Dark Editorial Intelligence Card ([`InsightCard.tsx`](../frontend/src/components/insights/InsightCard.tsx)):**
   - High-contrast `#20232D` editorial surface appearing strictly during eligible completed-round reviews, keeping routine rounds minimal and active playback silent.
   - Distinct data-driven visualizations for **Advantage Reversal** (`3v5 → 3v3 → 3v2`), **Clutch** (`1v2` spotlight + truthful objective completion pill), **Economy** (proportional equipment comparison bars keeping `0 cr` at `0%`), and **Resurrection** recovery notes.
4. **Curated Showcase Gallery ([`ShowcaseGallery.tsx`](../frontend/src/components/explore/ShowcaseGallery.tsx)):**
   - Fan-focused showcase cards keyed cleanly by exact `showcase_id` (`getShowcasePresentation` in [`presentation.ts`](../frontend/src/lib/formatting/presentation.ts)): *"The 5v3 comeback"*, *"Winning against the odds"*, *"The last-player clutch"*, *"A second chance"*, *"When the evidence is limited"*, and *"An ordinary round"* — keeping original technical titles cleanly tucked inside expandable `Scenario reference` disclosures while routing selections straight back to `Watch` via `jumpToShowcase()`.
5. **Human-Readable Methodology & Validation View ([`TransparencyPanel.tsx`](../frontend/src/components/evaluation/TransparencyPanel.tsx), [`evaluation.ts`](../frontend/src/lib/formatting/evaluation.ts)):**
   - Replaced raw JSON metric chips (and `[object Object]` coercion on `indeterminate_state_agreement`) with a structured narrative (`Detect the unexpected.`, `Find the decisive evidence.`, `Explain the turning point.`), live API summary cards (`12 of 12 cases`, `45 of 45 claims`, `11 of 11 eligible` / `91.67%` upset coverage, `100% silent` / `3.80 ms` local warm ASGI median), community research boundaries (*Not yet tested with fans*, `0` participants), explicit data/permission disclosures, and an expandable technical table rendering nested objects cleanly row-by-row.
6. **Factual Presentation Defect Corrected ([`presentation.ts`](../frontend/src/lib/formatting/presentation.ts)):**
   - Removed unconditional `visual.parityCountLabel ?? "Even"` and `visual.transferCountLabel ?? "Won"` fallbacks inside `buildAdvantageReversalStages()`. Parity and lead-transfer stages now render strictly when verified facts support them, preventing objective wins without numerical parity from misleadingly displaying `"Even"` or `"Won"`.

---

## 2. Before / After & Visual Inspection Artifacts

- **Prior Claymorphism Baseline:** [`docs/validation_screenshots/claymorphism/`](./validation_screenshots/claymorphism/)
- **Refined Spectator Match Centre Captures (visually inspected across `1440x900`, `1280x800`, `768px`, and `390x844`):**
  - [`01-watch-initial.png`](./validation_screenshots/product-refinement/01-watch-initial.png)
  - [`02-watch-active-gameplay.png`](./validation_screenshots/product-refinement/02-watch-active-gameplay.png)
  - [`03-watch-advantage-reversal.png`](./validation_screenshots/product-refinement/03-watch-advantage-reversal.png)
  - [`04-watch-clutch.png`](./validation_screenshots/product-refinement/04-watch-clutch.png)
  - [`05-watch-economy-upset.png`](./validation_screenshots/product-refinement/05-watch-economy-upset.png)
  - [`06-explore-gallery.png`](./validation_screenshots/product-refinement/06-explore-gallery.png)
  - [`07-how-it-works.png`](./validation_screenshots/product-refinement/07-how-it-works.png)
  - [`08-evidence-drawer.png`](./validation_screenshots/product-refinement/08-evidence-drawer.png)
  - [`09-mobile-watch-390.png`](./validation_screenshots/product-refinement/09-mobile-watch-390.png)
  - [`10-mobile-insight-390.png`](./validation_screenshots/product-refinement/10-mobile-insight-390.png)

Visual inspection of the initial product-refinement capture identified that `View evidence` clipped slightly past `y = 900` on `1440x900` (`03` & `05`), and the Watch context strip repeated `Haven · Round 1` directly above the Scoreboard (`09`). Tightening vertical rhythm across `SpectatorWorkspace`, `ScoreboardBar`, `ReplayTransport`, and `InsightCard` resolved both so the entire header, context strip, scoreboard, transport bar, and complete dark insight card with `View evidence` fit cleanly inside `1440x900`.

---

## 3. Protected Files & Scope Guarantees

- Zero modifications to `useReplaySession.ts`, `stateMachine.ts`, `timing.ts`, `client.ts`, `types/api.ts`, `evidence.ts`, or any `backend/`, `data/`, `evaluation/`, `render.yaml`, or `.python-version` file.
- Synthetic demonstration disclosures (`SYNTHETIC REPLAY — DEMONSTRATION DATA`), blocked professional telemetry gates (`BLOCKED_BY_PERMISSION`), unconducted primary fan study status (`0` participants), and normal-round silence remain fully intact.

---

## 4. Verification Results (Post-Final-Edit)

- `cd frontend && npm run typecheck`: **Passed (`0` errors)**
- `cd frontend && npm run lint`: **Passed (`0` warnings/errors)**
- `cd frontend && npm test`: **24 / 24 passed (5 Vitest files, including [`productRefinement.test.tsx`](../frontend/src/tests/productRefinement.test.tsx))**
- `cd frontend && npm run build`: **Passed (`next build`)**
- `cd frontend && npm run test:e2e`: **4 / 4 Playwright Chromium E2E tests passed (`28.2s`)** against live `uvicorn` (`EXPLANATION_RUNTIME_GENERATION_ENABLED=false`) + `next start -p 3000`
- Live DOM checks across `1440px`, `1280px`, `768px`, and `390px`: **`0px` horizontal overflow**, **`[object Object]` absent**, **`0` console errors**, **`0` page errors**.
