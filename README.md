# RoundLens

**See the play behind the play.**  
An AI-powered second-screen esports spectator companion built around deterministic state reconstruction, capability-gated evidence, and non-interruptive buy-phase explanations.

> **Public Live Application (`main` baseline):** Frontend [`https://round-lens-rouge.vercel.app`](https://round-lens-rouge.vercel.app) · Backend [`https://roundlens.onrender.com`](https://roundlens.onrender.com) (`4b75475f12466be7862270fcd38be7e0991a41cf`; see [`docs/DEPLOYMENT.md`](./docs/DEPLOYMENT.md)). Branch `enhancement/evaluator-experience` stages controlled live Gemini regeneration and 4 Champions 2026 Playoff maps (`102` rounds) awaiting owner merge to `main` (while `GRID_DISCOVERY_ENABLED` defaults to `false` pending verified public redistribution rights).  
> **Dual-Mode Data Scope Disclosure:** RoundLens opens in **Professional match reviews** powered by real completed-round VCT data from **VCT Reference** (`4` Champions 2026 Playoff maps / `102` completed rounds on `enhancement/evaluator-experience`, defaulting to *100 Thieves vs G2 Esports* Ascent Round 14 `1v2` clutch + economy upset; strictly deterministic `DETERMINISTIC_SUMMARY` analysis with no fake replay timeline and `external_llm_permitted: false`). Spectators can also switch to **Interactive replay** to experience chronological AI-planned round insights on **9 permitted synthetic datasets** (`SYNTHETIC REPLAY — DEMONSTRATION DATA`), including controlled live `gemini-2.5-flash` regeneration on eligible upset rounds. Raw GRID/VCT Hackathon telemetry (`112138727088677911`) remains restricted (`BLOCKED_BY_PERMISSION`).

---

## 1. The Fan Problem (`Locked Specification`)

During fast-paced VALORANT rounds, spectators frequently know **what** ended a round while missing **why** it turned—such as when a team loses a 5v3 advantage, converts a post-plant clutch, or overcomes a steep equipment deficit. Checking replays or external breakdowns interrupts live viewing.

**Core Design Question:** *How might we help esports fans understand the decisive factors behind unexpected round outcomes before the next round begins, without interrupting their live viewing experience?*

---

## 2. How RoundLens Works

| Professional Review (`VCT Reference`) | Synthetic Active Gameplay (`SILENT`) | Unexpected Round (`BUY_PHASE`) | Inspectable Grounding (`EvidenceDrawer`) |
|---|---|---|---|
| ![Professional Review](docs/validation_screenshots/professional-review/02-pro-watch-desktop-r14-combined.png) | ![Active Gameplay](docs/validation_screenshots/product-refinement/02-watch-active-gameplay.png) | ![Advantage Reversal Insight](docs/validation_screenshots/product-refinement/03-watch-advantage-reversal.png) | ![Pro Evidence Drawer](docs/validation_screenshots/professional-review/03-pro-evidence-drawer.png) |

1. **Quiet During Live Action:** Renders only authoritative scoreboard state, ATK/DEF side indicators, surviving counts, equipment summaries, objective state, and replay controls—zero unsolicited overlays.
2. **Deterministic Upset & Quality Gating:** Evaluates locked rules (`ADVANTAGE_REVERSAL >= 2` margin, `CLUTCH >= 1v2`, `ECONOMY_UPSET <= 0.60` equipment ratio), suppresses routine rounds (`SILENT_NORMAL_ROUND`), and abstains when evidence is insufficient (`ABSTAINED`).
3. **Structured AI Narrative Planning & Deterministic Rendering:** Gemini (`gemini-2.5-flash`) selects structured `NarrativePlan` JSON plans (`narrative_order`, relationships, disambiguators) precomputed offline for the public synthetic demo; Python code validates every field and renders `1–2` sentence (`<= 40`-word) prose with explicit limitations and deterministic fallback.
4. **Traceable Evidence Drawer:** Spectators can inspect underlying `OBSERVED` and `DERIVED` facts mapped to exact chronological events.

---

## 3. System Architecture & Grounding Pipeline

```text
Checksum-Verified Synthetic Replay Fixtures (backend/tests/fixtures/*.json)
  │
  ▼
Canonical Normalization & Anomaly Checks (backend/app/normalization/)
  │
  ▼
Source-Order RoundState & Objective Tracking (backend/app/engine/round_state.py)
  │
  ├──► Deterministic Upset Detector (ADVANTAGE_REVERSAL / CLUTCH / ECONOMY_UPSET)
  │         ├─► NORMAL ──────────► SILENT_NORMAL_ROUND
  │         └─► UPSET ───────────► Contextual Facts + Integrity Check + Quality Gate
  │                                     ├─► OUTCOME_ONLY ──► ABSTAINED
  │                                     └─► ELIGIBLE ──────► Precomputed NarrativePlan Cache
  │                                                            (data/demo/precomputed_explanations/)
  ▼
FastAPI REST API (/api/v1/..., CORS allowlist, no runtime AI calls in public deployment)
  │
  ▼
Next.js 16 Spectator Companion (cold-start readiness + buy-phase insight + Evidence Drawer)
```

---

## 4. Technology Stack

- **Frontend:** Next.js `16.5.0` (App Router), React `19.3.1`, TypeScript (`tsc --noEmit`), Tailwind CSS v4, Vitest, Playwright Chromium (`frontend/`).
- **Backend:** Python `3.14.4`, FastAPI `0.165.1`, Uvicorn `0.55.0`, Pydantic `2.14.4`, HTTPX (`backend/`).
- **AI / Grounding:** Google Gen AI SDK (`google-genai 3.7.0`, offline precomputed `gemini-2.5-flash` structured JSON plans) + deterministic Python renderer & integrity validators.

---

## 5. Local Setup & Reproducible Verification

### Backend

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cp .env.example .env
PYTHONPATH=backend .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
npm ci
# Uses NEXT_PUBLIC_API_BASE_URL (defaults locally to http://127.0.0.1:8000)
npm run dev
```

### Automated Test & Audit Suite

```bash
# Backend unit, governance, API, adversarial claim/citation & fan-study validation checks
.venv/bin/pytest -q
.venv/bin/python -m pip check
PYTHONPATH=backend .venv/bin/python backend/scripts/validate_phase5_http.py

# Offline deterministic Phase 8A evaluation (zero external AI calls)
PYTHONPATH=backend .venv/bin/python backend/scripts/run_phase8a_evaluation.py

# Frontend static checks, unit/UI tests, production build & Playwright E2E tests
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
```

---

## 6. Deployment Summary (Render + Vercel)

See full step-by-step instructions and environment settings in [`docs/DEPLOYMENT.md`](./docs/DEPLOYMENT.md) and [`render.yaml`](./render.yaml):

- **Backend (Render Free Web Service):** Root `.` · Build `pip install -r backend/requirements.txt` · Start `python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT` · Health `/health` · `EXPLANATION_CACHE_DIR=/tmp/roundlens-cache` (hydrates all `11` read-only artifacts cleanly on ephemeral restarts; see [`docs/LIVE_API_INTEGRATION.md`](./docs/LIVE_API_INTEGRATION.md) for optional runtime `GEMINI_API_KEY` & `GRID_API_KEY` safeguards).
- **Frontend (Vercel Hobby):** Root `frontend` · Build `npm run build` · `NEXT_PUBLIC_API_BASE_URL=https://roundlens.onrender.com` (fails cleanly rather than falling back to `localhost` in production builds).

---

## 7. Evaluation Summary & Explicit Limitations

- **Specification-Derived Synthetic Detector Evaluation ([`docs/EVALUATION.md`](./docs/EVALUATION.md)):**
  - `12 / 12` exact classification & trigger-set agreement on frozen unseen synthetic cases (`11/11` binary evaluable rounds `TP=6, TN=5, FP=0, FN=0`; `1/1` separate `INDETERMINATE` edge case). **`human_review: NOT_REVIEWED`.**
- **Agent-Assisted Exhaustive Claim & Citation Audit:**
  - **`45 / 45`** structured atomic claims `SUPPORTED` (`0` contradicted/unsupported/not verifiable), **`28 / 28`** fact refs resolved, **`57 / 57`** event refs resolved, **`11 / 11`** round-scoped, **`11 / 11`** free of excluded/future events, **`43 / 43`** semantically cited (`human_review: NOT_REVIEWED`).
- **Coverage & Local Latency (`18` Registered Synthetic Rounds):**
  - `11 / 12` (`0.9167`) over all detected upsets; `11 / 11` (`1.0`) over genuinely AI-eligible rounds; `6 / 6` normal rounds silent; `1 / 1` outcome-only abstained; `3.796 ms` median local in-process ASGI warm-cache latency.
- **Secondary Community Research ([`docs/FAN_RESEARCH.md`](./docs/FAN_RESEARCH.md)):**
  - Inspected `8` supplied public Reddit discussions (`6` accessible via search index, `2` unindexed [`w1g34j`, `126oiq2`]), supporting `5` qualitative problem themes (fragmented POVs, cognitive overload, missed turning points, VOD/co-stream workarounds, experience-level divergence) plus counterpoints where video replays, HUD updates, or analytical co-streams suffice.
  - **Public commenters did not test RoundLens.** Primary human fan comprehension testing remains **`NOT_CONDUCTED` (`0` participants)**.
- **Legal / Attribution Notice:** RoundLens is an independent non-commercial educational spectator project and is **not affiliated with, endorsed by, or sponsored by Riot Games, VALORANT, VCT, GRID, VCT Reference, or Dream11**. Professional completed-round review statistics derive from VCT Reference (`https://vct-reference.com`) under Riot Games' Legal Jibber Jabber informational community policy (`external_llm_permitted: false`, non-betting / non-commercial only). Prior to Phase 4A.1, historical Git commits contained derived professional match diagnostics; `HEAD` enforces fail-closed permission boundaries across `/api/v1/matches` (synthetic) and `/api/v1/round-review` (VCT Reference aggregate).
