# RoundLens — Production Verification & Release Evidence

**Branch:** `enhancement/evaluator-experience`  
**Rollback Baseline (`main`):** `4b75475f12466be7862270fcd38be7e0991a41cf`  
**Public Deployed URLs (`main`):**  
- Frontend: `https://round-lens-rouge.vercel.app`  
- Backend: `https://roundlens.onrender.com`

---

## 1. Local Full-Stack Verification Summary (Branch `enhancement/evaluator-experience`)

All checks below ran directly after Phase 1–9 code changes:

| Suite / Check | Command | Result | Notes |
|---|---|---|---|
| **Backend Pytest Suite** | `.venv/bin/pytest -q` | **`108 passed`** (`21.33s`) | Includes verified GRID mapping & refresh/backoff guards, cancellation-safe inference concurrency & single-flight timeout dedup, proxy XFF & cache-miss budget checks, 4-map VCT Reference validation, schema/API contracts, claim audit, and restricted ID `403` isolation (`112138727088677911`). |
| **Frontend TypeScript Check** | `cd frontend && npm run typecheck` | **`0` errors** | Strict `tsc --noEmit`. |
| **Frontend ESLint Check** | `cd frontend && npm run lint` | **`0` errors, `0` warnings** | Next.js ESLint config. |
| **Frontend Unit/UI Tests** | `cd frontend && npm test` | **`37 passed`** across `8` files | Covers onboarding CTA, Pro Review 4-map filter & featured Round 14 default, fresh Gemini CTA + preserved fallback, Connected Services, slow-connection UX, and `aria-live` announcements. |
| **Frontend Production Build** | `cd frontend && npm run build` | **Succeeded** | Production App Router build (`NEXT_PUBLIC_API_BASE_URL` verified non-empty/non-localhost guard). |
| **Playwright Chromium E2E** | `cd frontend && npm run test:e2e` | **`6 passed`** (`31.5s`) | Live Next.js + FastAPI Chromium tests (`EXPLANATION_RUNTIME_GENERATION_ENABLED=false GRID_DISCOVERY_ENABLED=false` for local deterministic isolation) covering VCT Reference featured Round 14 default, Evidence Drawer, round navigation & trigger filters, Synthetic Interactive replay + buy-phase insight, onboarding CTA + mocked Gemini regeneration + mocked GRID discovery UI in Explore, and mobile `390px` viewport zero horizontal overflow. |

---

## 2. Visual Screenshot Audit (`docs/validation_screenshots/professional-review/`)

All 6 updated Playwright captures were visually inspected directly:
- `01-pro-watch-desktop-r1-indeterminate.png` — Honest non-upset Round 1 scope disclosure, team equipment bars, roster, Riot Legal Jibber Jabber notice.
- `02-pro-watch-desktop-r14-combined.png` — Featured Round 14 (`100 Thieves vs G2 Esports`, `1v2` clutch + `1,550 vs 15,450 cr` loadout deficit) rendered cleanly on initial load.
- `03-pro-evidence-drawer.png` — Verified aggregate evidence drawer with source loadout/bank totals and cited `OBSERVED` records.
- `04-explore-dual-mode.png` — Clean visual separation of VCT Reference moments, GRID Open Access discovery section, and Synthetic AI showcase cards.
- `05-how-it-works-dual-mode.png` — Clear two-mode disclosure, Connected Services cards, strictly scoped Synthetic validation cards, and data limitations.
- `06-pro-watch-mobile-r14.png` — Responsive `390px` stacked layout with crisp readability and zero horizontal clipping.

---

## 3. Authenticated Live Provider Verification (Local Staging `.env`)

- **Gemini (`gemini-2.5-flash`):** Live request to `POST /api/v1/explanations/regenerate` on `SYNTH_ADV_REV` Round 3 succeeded (`HTTP 200`, `FRESH_AI_EXPLANATION`, `GROUNDING_VALIDATION=PASSED`, `2370.47 ms`, `3865` total tokens, `27` rendered words). Precomputed fallback preservation under error/exhaustion verified in automated backend tests.
- **GRID Open Access (`central-data/graphql`):** Live request to `GET /api/v1/round-review/grid-matches` succeeded (`HTTP 200`, `status="verified"`, `total_series_reported=7187`, `10` bounded series returned with honest `review_status_label="Round-level evidence unavailable"`).

---

## 4. Security & Governance Verification

- Restricted dataset `112138727088677911` remains blocked (`403 PERMISSION_DENIED`), gitignored, and excluded from LLM calls and public routes.
- `.env` and API credentials are excluded from Git staging, logs, frontend bundles, and `render.yaml`.
- Wildcard CORS (`*`) fails closed on startup (`backend/app/core/config.py`).
- VCT Reference and GRID series data strictly forbid external AI transmission (`external_llm_permitted: false`).

---

## 5. Known Production Limitations & Release Status

1. **Deployment State of Enhancements:** Live URLs `https://round-lens-rouge.vercel.app` and `https://roundlens.onrender.com` currently serve the approved `main` rollback baseline (`4b75475f12466be7862270fcd38be7e0991a41cf`). Branch `enhancement/evaluator-experience` will be merged to `main` and verified in live production only after explicit owner review/approval.
2. **Process-Local & Ephemeral Budget Enforcement:** The `30/day` fresh-generation guard (`fresh_budget_state.json`) under `/tmp/roundlens-cache` is **process-local and ephemeral across Render Free cold restarts** (not a durable production-wide multi-worker quota; no paid Redis/DB is used). It serves alongside provider-side Gemini key/project limits while preventing retry amplification (`max_retries_override=0`), XFF spoofing (`TRUST_PROXY_HEADERS=false`), and cache-miss budget bypass.
3. **GRID Public Discovery Disabled Pending Permission (`GRID_DISCOVERY_ENABLED=false`):** Although `central-data/graphql` returned `HTTP 200` on an Open Access developer key during authenticated testing, public metadata redistribution via an unauthenticated public web endpoint lacks verified GRID portal publication clearance, so `GRID_DISCOVERY_ENABLED` defaults to `false`.
4. **Human Study Status:** Primary human fan comprehension study remains **`NOT_CONDUCTED` (`0` participants)**.
