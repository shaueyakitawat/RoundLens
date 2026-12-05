# RoundLens — Professional Round Review Integration Report

**Date:** 2026-12-05  
**Scope:** End-to-end integration of VCT Reference completed-round tournament reviews alongside the synthetic chronological AI replay workspace.

---

## 1. Architecture & Strict Data-Boundary Separation

RoundLens maintains two isolated pipelines and spectator sub-experiences:

| Property | **Professional reviews** (Default Landing) | **Interactive replay** |
|---|---|---|
| Source | VCT Reference (`data/real_review/vct_reference_754730_283266.json`) | 9 permitted synthetic JSON fixtures (`backend/tests/fixtures/`) |
| Match & Map | **100 Thieves vs G2 Esports** — Ascent (`Valorant Champions 2026`, `11–13`, `24` rounds) | **Vanguard vs Citadel** (10-round Haven) + 8 isolated edge scenarios |
| Endpoints | `GET /api/v1/round-review/matches`, `/maps/{map_id}` | `/api/v1/matches`, `/rounds`, `/events`, `/analysis`, `/explanation` |
| Hook / State | `useRoundReview()` (`frontend/src/hooks/useRoundReview.ts`) | `useReplaySession()` (`frontend/src/hooks/useReplaySession.ts`) |
| Timeline / Playback | **None (`chronological_replay_available: false`)** — no `Play`, `Pause`, `Seek`, speed, or buy-phase timer | Full chronological replay (`1x–8x`, cursor seek, `30s` buy-phase timer) |
| Reasoning Source | Strictly **`DETERMINISTIC_SUMMARY`** or abstained `NONE` (`external_llm_permitted: false`, `model_identifier: null`) | Precomputed synthetic `AI_NARRATIVE_PLAN` (`gemini-2.5-flash`) + deterministic fallback |
| Supported Triggers | `CLUTCH` (explicit source notables: `R12`, `R14`) & `ECONOMY_UPSET` (`SOURCE_LOADOUT_VALUE`: `R6`, `R14`, `R15`) | All 3 (`ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`) |
| Non-Upset Handling | `INDETERMINATE` (`20` rounds): *"No qualifying clutch or economy upset was identified in the available records."* + *"Intra-round advantage reversals cannot be assessed with this dataset."* (never called `"normal round"`) | Routine `NORMAL` rounds cleanly return `SILENT_NORMAL_ROUND` |

---

## 2. Truthfulness, Attribution & Governance Guarantees

1. **Public Publication Control (`PROFESSIONAL_REVIEW_PUBLIC_ENABLED`):** Configured via `AppSettings` (default `true` for non-commercial informational review with attribution; setting `false` returns `[]` from `/api/v1/round-review/matches` and `403` on pro map detail without affecting synthetic replay). Restricted dataset `112138727088677911` remains strictly blocked (`403 PERMISSION_DENIED`).
2. **No Fabricated Facts:** `ReviewCapabilities.tsx` lists verified player handles and agent assignments (`Agents only`) without invented KDA/ACS/ADR or per-round life states; `evidence.ts` and `ReviewInsightCard.tsx` display `SOURCE_LOADOUT_VALUE` + remaining banks cleanly without synthetic weapon+armor estimation, and suppress `Clutch kills: 0` when `derivation_method === "explicit_source_clutch_notable"`.
3. **Attribution & Prohibited Uses:** VCT Reference attribution (`https://vct-reference.com/terms`), Riot Games Legal Jibber Jabber notice, non-endorsement statement, external AI prohibition, and anti-betting/gambling/fantasy restrictions are surfaced directly inside Watch (`ReviewCapabilities`), the Evidence Drawer (`ReviewEvidenceDrawer`), `Explore`, and `How it works` (`TransparencyPanel`).

---

## 3. Verified Components, Tests & Visual Captures

- **Backend:** Added `PROFESSIONAL_REVIEW_PUBLIC_ENABLED` policy control in `backend/app/core/config.py` + `DatasetRepository` and expanded `backend/tests/test_vct_reference_review.py` covering key-less startup, `112138727088677911` rejection, all 24 rounds' deterministic generation/indeterminacy bounds, and toggle-off isolation (**`96` passing pytest tests**).
- **Frontend Modules Added/Updated:**
  - Types & client: `frontend/src/types/api.ts`, `frontend/src/lib/api/client.ts`, `frontend/src/lib/formatting/evidence.ts`
  - Hook & UI: `frontend/src/hooks/useRoundReview.ts`, `frontend/src/components/review/{ProfessionalMatchReview,ReviewMatchSelector,ReviewScoreboard,ReviewRoundNavigator,ReviewInsightCard,ReviewCapabilities,ReviewEvidenceDrawer}.tsx`
  - Cross-app views: `SpectatorWorkspace.tsx`, `ShowcaseGallery.tsx`, `TransparencyPanel.tsx`
- **Automated Frontend Validation:** `tsc --noEmit` (`0` errors), `eslint` (`0` errors/warnings), **`32 / 32`** Vitest unit/UI tests (including `7` new professional review tests in `frontend/src/tests/professionalReview.test.tsx`), production `next build`, and **`5 / 5`** live Playwright Chromium E2E tests (`frontend/e2e/spectator.spec.ts`) with `0px` horizontal overflow across `390px`, `768px`, `1280px`, and `1440px`.
- **Visual Inspection Artifacts (`docs/validation_screenshots/professional-review/`):**
  - `01-pro-watch-desktop-r1-indeterminate.png`
  - `02-pro-watch-desktop-r14-combined.png`
  - `03-pro-evidence-drawer.png`
  - `04-explore-dual-mode.png`
  - `05-how-it-works-dual-mode.png`
  - `06-pro-watch-mobile-r14.png`
