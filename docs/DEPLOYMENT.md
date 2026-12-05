# RoundLens — Free-Tier Public Deployment & Rollback Guide

**Last Updated:** 2026-12-05 (Live Public Release on `main` + `enhancement/evaluator-experience` Production Hardening)  
**Target Providers:** Render Free Web Service (FastAPI Backend) + Vercel Hobby (Next.js Frontend)  
**Production Baseline (`main`):** Frontend `https://round-lens-rouge.vercel.app` · Backend `https://roundlens.onrender.com` (rollback checkpoint commit `4b75475f12466be7862270fcd38be7e0991a41cf`)  
**Enhancement Release Candidate:** Branch `enhancement/evaluator-experience` (verified locally with live Gemini & GRID APIs; **not yet merged to `main`** pending project owner review).

---

## 1. Pre-Deployment Production Safety Verification

Confirmed locally before packaging:

- Public API loads checksum-pinned synthetic fixtures (`9` datasets, `18` rounds, `11` precomputed synthetic `AI_NARRATIVE_PLAN` artifacts) **and** read-only VCT Reference completed-round snapshots (`4` Champions 2026 Playoff maps in `data/real_review/`, `102` completed rounds total, served deterministically over `/api/v1/round-review/*` with `external_llm_permitted: false`).
- `APP_ENV=production`, `DEMO_DATASET_MODE=synthetic`, `PROFESSIONAL_REVIEW_PUBLIC_ENABLED=true`.
- Authoritative production Render Dashboard settings for controlled live Gemini inference (`enhancement/evaluator-experience`):
  - `EXPLANATION_RUNTIME_GENERATION_ENABLED=true`
  - `FRESH_GENERATION_ENABLED=true`
  - `FRESH_GENERATION_DAILY_BUDGET=30` (paired with `FRESH_GENERATION_CLIENT_COOLDOWN_SECONDS=60`, `FRESH_GENERATION_ROUND_COOLDOWN_SECONDS=30`, `TRUST_PROXY_HEADERS=false`)
  - `GRID_DISCOVERY_ENABLED=false` *(must remain `false` unless explicit GRID Open Access public-display/redistribution permission is verified on the account; authenticated `200 OK` alone does not grant public redistribution rights)*
  - `GRID_MIN_REFRESH_INTERVAL_SECONDS=30`
  - Existing Render Dashboard secrets/origins preserved: `GEMINI_API_KEY`, `GRID_API_KEY`, `CORS_ALLOWED_ORIGINS=https://round-lens-rouge.vercel.app`.
- Process-local & ephemeral storage caveat: `/tmp/roundlens-cache` resets when a Render Free instance sleeps/restarts; precomputed artifacts rehydrate cleanly from `DEPLOYABLE_ARTIFACTS_DIR`, while `fresh_budget_state.json` is process-local/ephemeral per container lifecycle (not a durable production-wide billing quota).
- Controlled gate: setting `PROFESSIONAL_REVIEW_PUBLIC_ENABLED=false` cleanly hides `/api/v1/round-review/matches` (`[]` / `403` on detail) without affecting synthetic replay.
- Wildcard CORS (`*`) is strictly rejected in code (`backend/app/core/config.py`); production backend allows `https://round-lens-rouge.vercel.app`.
- Non-localhost frontend builds never silently fall back to `127.0.0.1:8000` (`frontend/src/lib/api/client.ts`).
- Historical Git notice preserved transparently (see [`docs/DATA_PERMISSIONS.md`](./DATA_PERMISSIONS.md)).

---

## 2. Step-by-Step Deployment (Render + Vercel)

### Part A — Deploy FastAPI Backend on Render (Free Tier)

1. Log into Render and select **New -> Web Service** (or **Blueprint** using [`render.yaml`](../render.yaml)).
2. Connect GitHub repository **`shaueyakitawat/RoundLens`** on branch **`main`**.
3. Configure service settings:
   - **Name:** `roundlens-api`
   - **Runtime:** `Python 3` (uses root [`.python-version`](../.python-version): `3.14.4`)
   - **Root Directory:** `.` *(repository root — required so relative paths to `backend/tests/fixtures/`, `data/demo/precomputed_explanations/`, `evaluation/reports/`, and `evaluation/fan_research/` resolve cleanly)*
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
   - **Instance Type:** `Free`
4. Set environment variables:
   - `PYTHON_VERSION=3.14.4`
   - `APP_ENV=production`
   - `DEMO_DATASET_MODE=synthetic`
   - `PROFESSIONAL_REVIEW_PUBLIC_ENABLED=true` *(set `"false"` if upstream data clearance requires hiding public pro round-review routes)*
   - `EXPLANATION_RUNTIME_GENERATION_ENABLED=false`
   - `DEPLOYABLE_ARTIFACTS_DIR=data/demo/precomputed_explanations`
   - `EXPLANATION_CACHE_DIR=/tmp/roundlens-cache`
   - `CORS_ALLOWED_ORIGINS=http://localhost:3000` *(temporary placeholder; update to exact Vercel HTTPS URL immediately after Part B!)*
   - `BUY_PHASE_WINDOW_SECONDS=30`
   - `API_REQUEST_TIMEOUT_SECONDS=12`
   - `API_RATE_LIMIT=30`
   - `API_MAX_CONCURRENT_GENERATIONS=2`
   - *(Do **NOT** add `GEMINI_API_KEY` or `GRID_API_KEY`.)*
5. Deploy and record the resulting HTTPS URL (e.g., `https://roundlens-api.onrender.com`). Confirm `GET <RENDER_URL>/health` returns `"repository_ready": true`, `"permitted_dataset_count": 9`, `"runtime_generation_enabled": false`.

### Part B — Deploy Next.js Frontend on Vercel (Hobby Free Tier)

1. Log into Vercel and click **Add New -> Project**, importing GitHub repo **`shaueyakitawat/RoundLens`**.
2. Configure Build & Root settings:
   - **Framework Preset:** `Next.js`
   - **Root Directory:** `frontend`
   - **Install Command:** `npm ci`
   - **Build Command:** `npm run build`
   - **Authentication / Deployment Protection:** Ensure **public access without Vercel SSO login** so external Dream11 evaluators can open it directly.
3. Add Environment Variable (both **Production** and **Preview** scopes before clicking Deploy):
   - `NEXT_PUBLIC_API_BASE_URL=<exact Render HTTPS URL from Part A, no trailing slash>`
4. Deploy and record the assigned HTTPS URL (e.g., `https://roundlens.vercel.app`).

### Part C — Lock Backend CORS to Deployed Vercel Origin & Verify

1. Return to Render Dashboard -> `roundlens-api` -> **Environment** -> update:
   `CORS_ALLOWED_ORIGINS=<exact Vercel HTTPS URL from Part B, no trailing slash>`
2. Trigger **Manual Deploy / Restart** on Render so CORS picks up the final origin.

---

## 3. Mandatory Post-Deploy Public Smoke Test Checklist

Verify both live HTTPS URLs in an isolated incognito browser session:

- [ ] `<RENDER_URL>/health` -> HTTP `200`, `repository_ready: true`, `permitted_dataset_count: 9`, `runtime_generation_enabled: false`
- [ ] `<RENDER_URL>/api/v1/demo` -> `is_synthetic: true`, `source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA"`
- [ ] `<RENDER_URL>/api/v1/matches` -> `9` permitted synthetic datasets
- [ ] `<RENDER_URL>/api/v1/round-review/matches` -> `1` VCT Reference completed-round review entry (`review_mode: "COMPLETED_ROUND_REVIEW"`, `chronological_replay_available: false`, `external_llm_permitted: false`)
- [ ] `<RENDER_URL>/api/v1/matches/112138727088677911` -> `403 PERMISSION_DENIED` (restricted ID blocked)
- [ ] `<RENDER_URL>/api/v1/evaluation` -> shows `SYNTHETIC_ENGINEERING_EVALUATION`, `AGENT_ASSISTED_CLAIM_AUDIT`, `secondary_fan_research: COMPLETED`, `fan_comprehension_study: NOT_CONDUCTED`
- [ ] `<VERCEL_URL>` opens publicly without login in **Professional reviews** mode (`100 Thieves vs G2 Esports`, `Ascent`, `11–13`, zero fake replay controls); switching to **Interactive replay** loads `SYNTHETIC REPLAY — DEMONSTRATION DATA` cleanly; zero console errors, zero `localhost` requests, zero mixed-content warnings
- [ ] Cold-start check (after Render free tier sleeps): browser displays `"Waking demonstration backend service…"` cleanly without infinite retry storms and transitions into replay cleanly once awake
- [ ] Complete walkthrough (normal R1 silence -> R3 Advantage Reversal -> Evidence Drawer -> Economy / Clutch / Revive scenarios -> Round 8 standalone -> mobile `390px` responsive check)

---

## 4. Rollback Instructions

- **Vercel:** Open Vercel Project -> **Deployments** -> select previous known-good deployment -> **Promote to Production**.
- **Render:** Open Render Service -> **Events / Deploys** -> **Rollback** to prior commit build, or revert commit cleanly on `main` (`git revert <sha> && git push origin main`).

---

## 5. Recorded Deployment State

- **Backend HTTPS URL (deployed `main` baseline):** `https://roundlens.onrender.com`
- **Frontend HTTPS URL (deployed `main` baseline):** `https://round-lens-rouge.vercel.app`
- **Rollback Checkpoint Commit (`main`):** `4b75475f12466be7862270fcd38be7e0991a41cf`
- **Enhancement Branch (`enhancement/evaluator-experience`):** Local backend, frontend, Playwright Chromium E2E, live Gemini smoke test, and live GRID smoke test verified. Production deployment of branch commits awaits explicit project owner merge to `main`.
