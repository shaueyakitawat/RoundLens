# RoundLens — Architecture Overview

**Authoritative Source:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (Sections 6–19). This document summarizes component responsibilities and capability/permission boundaries without duplicating or overriding the master specification.

## 1. System Style & High-Level Pipeline

RoundLens is a **modular monolith** separating offline/scripted data ingestion from runtime serving, deterministic fact extraction from LLM reasoning, and canonical internal schemas from upstream provider formats.

```text
Permitted professional match data
  -> Provider adapter / reproducible fetch or import (offline/scripted)
  -> Private raw snapshot + provenance & capability manifest
  -> Canonical normalization & validation
  -> Round state engine (source-order snapshots)
  -> Deterministic upset detector (configurable rules)
       |-- NORMAL / UNEVALUABLE -> silence or explicit unavailable status
       |-- TRIGGERED
       v
     Contextual intelligence & typed fact registry
  -> Insight quality gate
       |-- OUTCOME_ONLY / INSUFFICIENT_DATA -> suppress / abstain
       |-- MEANINGFUL_INSIGHT / LIMITED_EVIDENCE
       v
     AI explanation engine (LLM plan: fact selection + relationships)
  -> Grounded validation & bounded retry
       |-- valid -> validated cache (AI_GENERATED_VALIDATED / AI_CACHED)
       |-- invalid / provider failure -> labelled fallback (DETERMINISTIC_SUMMARY / LIMITED_EVIDENCE / UNAVAILABLE)
       v
  -> FastAPI REST API (versioned `/api/v1/...`, public-safe fields only)
  -> Next.js Spectator Frontend (chronological replay clock + buy-phase insight + evidence drawer)
```

## 2. Proposed Technology Stack (Pending Phase Verification)

| Layer | Planned Selection | Verification Required In |
|---|---|---|
| Frontend | Next.js App Router, React, strict TypeScript, Tailwind CSS (shadcn/ui, Lucide as needed) | Phase 6 |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic, HTTPX, pytest | Phase 1 / Phase 5 |
| Storage / Cache | Validated local JSON snapshots + file-backed or in-memory cache (no database/vector DB) | Phase 2 / Phase 4B |
| AI | Gemini via official supported Google Gen AI SDK behind a replaceable provider interface | Phase 4A / Phase 4B |
| Hosting | Public frontend (e.g., Vercel) + Python backend (e.g., Render/Railway) if needed | Phase 9 |

## 3. Component Responsibilities

### 3.1 Ingestion & Provenance (`backend/app/ingestion/`, `backend/scripts/`)
- Fetch or import data strictly from **permitted** professional sources (Priority order: Riot Open Access via GRID -> reusable structured datasets e.g. `vct-reference.com` -> authorized VLR data only if permitted -> independently annotated public observations where permitted).
- Persist raw snapshots privately under `data/raw/` (excluded from Git and public APIs).
- Emit a **provenance & capability manifest** documenting provider, URLs/IDs, retrieval timestamp, license/redistribution rights, allowed public fields, LLM transmission permissions, and per-dataset/per-round capability flags (`ordered_kills`, `reliable_alive_states`, `timestamps`, `team_equipment_values`, `individual_loadouts`, `kill_weapons`, `objective_events`, `position_events`, `ability_events`, `explicit_clutch_events`, `supported_triggers`).

### 3.2 Canonical Normalization & Validation (`backend/app/normalization/`, `backend/app/schemas/`)
- Transform source payloads into canonical Pydantic models (`Dataset`, `Match`, `Map`, `Player`, `Round`, `Event`, `Loadout`, `DerivedFact`).
- Enforce invariants: unique IDs, valid team/roster references, round ordering, score progression, duplicate detection, event chronology (preserving source order on equal/ambiguous timestamps), verified clock semantics, and impossible life-state checks.
- **Null-safety rule:** Never coerce missing values to `0` or fabricate timestamps/weapons/objectives. Surface explicit `null` values, quality flags, and disable affected capabilities when anomalies occur.

### 3.3 Round State Engine (`backend/app/engine/round_state.py`)
- Initialize round participants from verified rosters; process events strictly in source order.
- Track alive/eliminated players, numerical differential, max advantage, unanswered sequences, individual kill contributions, objective state, and round outcome.
- Produce post-event snapshots for chronological replay and downstream rule evaluation.
- Handle resurrections/revives only when telemetry supports them; suppress unreliable alive-state counts rather than guessing. Aggregate-only rounds must never emit invented kill sequences.

### 3.4 Deterministic Upset Detector (`backend/app/engine/upset_detector.py`, `economy.py`)
- Evaluate configurable, versioned rules strictly deterministically (zero LLM involvement):
  - `ADVANTAGE_REVERSAL`: losing team previously led by `>= 2` living players while both sides had living players and the round was unresolved.
  - `CLUTCH`: winning team recovered from a verified `1v2` or worse, or source records a valid explicit clutch event.
  - `ECONOMY_UPSET`: winning starting equipment value / losing starting equipment value `<= 0.60` with comparable, positive, reliable denominators (starting equipment value, not credits spent).
- Emit per-rule status (`TRIGGERED`, `NOT_TRIGGERED`, `UNEVALUABLE`), supporting references, and one primary trigger (`CLUTCH > ADVANTAGE_REVERSAL > ECONOMY_UPSET`, subject to evidence quality).
- Freeze thresholds before held-out evaluation (Phase 8A).

### 3.5 Contextual Intelligence & Quality Gate (`backend/app/engine/contextual_facts.py`, `evidence.py`, `insight_quality.py`)
- Extract typed facts (`OBSERVED` or `DERIVED`) scoped to verified round capabilities: advantage swings, unanswered elimination sequences, verified timing gaps, individual contributions, weapon/economy mismatches, objective state, and answering kills within configured window (initial 5s) where timestamps support it.
- Enforce causal restraint: never infer tactical trades, positioning, rotations, weapon pickup origin, or player intent from kill logs alone.
- Run **Insight Quality Gate** (`MEANINGFUL_INSIGHT`, `LIMITED_EVIDENCE`, `OUTCOME_ONLY`, `INSUFFICIENT_DATA`) to suppress trivial scoreboard recaps and abstain when supporting evidence is missing.

### 3.6 AI Explanation Engine, Grounding & Cache (`backend/app/ai/`)
- **Role boundary:** The LLM selects and prioritizes verified facts and supported relationships for a fan-friendly 1–2 sentence explanation (`<= 40` words). It never calculates counts, determines winners, classifies upsets, or accesses future rounds.
- **Trusted inputs only:** Backend constructs a minimal completed-round evidence package; no arbitrary user prompting or unrestricted raw source text.
- **Structured plan + validation:** Prefer structured output linking claims (`claim_type`, `fact_ids`, `relationship`) to verified facts. Validate schema, IDs, fact membership, player/team identities, numbers, orientation, chronology, capabilities, word/sentence limits, and future-round leakage.
- **Bounded retry & fallback:** At most one targeted retry on validation error; on repeated failure or provider outage, serve validated cache or clearly labelled `DETERMINISTIC_SUMMARY` / `LIMITED_EVIDENCE` / `UNAVAILABLE`.
- **Cache provenance:** Persist model ID, prompt/validator version, dataset/evidence hash, timestamp, and status (`AI_GENERATED_VALIDATED`, `AI_CACHED`, `DETERMINISTIC_SUMMARY`, `LIMITED_EVIDENCE`, `UNAVAILABLE`).

### 3.7 FastAPI Backend (`backend/app/api/`, `backend/app/main.py`)
- Minimal versioned REST API (`/health`, `/api/v1/matches...`, `/api/v1/demo`, `/api/v1/evaluation`).
- Enforces CORS allowlist, timeouts, rate/concurrency bounds on generation endpoints, server-side secrets, and explicit capability/limitation fields.
- Never scrapes upstream sources on request; never leaks raw restricted snapshots or credentials.

### 3.8 Spectator Frontend (`frontend/`)
- Dark-charcoal broadcast companion (`#0B0D12` base) with explicit **MATCH REPLAY** / **HISTORICAL MATCH** labelling.
- Deterministic state machine (`READY -> ROUND_ACTIVE -> ROUND_COMPLETE -> BUY_PHASE -> NEXT_ROUND -> ... -> MATCH_COMPLETE`) with simulated buy-phase window (initially 30s) and speed controls (`1x/2x/4x/8x`).
- **Anti-spoilers & silence:** During `ROUND_ACTIVE` and normal rounds' `BUY_PHASE`, show no unsolicited insight cards. Cancel stale timers/requests on seek/pause/round change. Expose verifiable evidence on demand via the Evidence Drawer, plus curated demo shortcuts and all uncurated rounds, plus a transparent Methodology & Evaluation view.

## 4. Permission & Capability Boundaries

1. **Data rights gate LLM transmission:** Evidence may only be sent to an external AI provider if the source license/terms permit it.
2. **Public vs. private storage:** `data/raw/` holds private source snapshots (gitignored, never served). `data/processed/` and `data/demo/` hold only normalized, cleared, minimal derived structures.
3. **Capability-gated UI & claims:** UI elements (alive indicators, clocks, weapons, objective status) and analytical claims render **only** when the round's capability flags confirm support; unsupported fields stay hidden or explicitly labelled unavailable, never rendered as `0`.
4. **Strict scope exclusions:** No computer vision/video, live broadcast overlays, custom model training, betting/fantasy/predictions, chatbots, user accounts, vector DBs, multi-agent runtimes, or unsupported minimap reconstructions.
