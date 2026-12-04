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

### 3.5 Contextual Intelligence, Integrity & Quality Gate (`contextual_facts.py`, `evidence_integrity.py`, `evidence.py`, `insight_quality.py`)
- Extract closed `FactType` instances (`OBSERVED` or `DERIVED`) paired with strict Pydantic v2 discriminated-union payload models (`FACT_SCHEMA_VERSION = "2.2.0"`), explicitly stating `opponent_held_weapon_unavailable: true` without speculative weapon-vs-mean comparisons.
- Run centralized `validate_facts_integrity` before selection/gating to enforce single-round provenance, event/state resolution, post-decision exclusion, and mandatory vs optional capability checks.
- Select up to `max_evidence_facts = 6` via two-stage mandatory disambiguating selection (`RESURRECTION_IMPACT`, `TEMPORARY_DOWNED_STATE`, `OBJECTIVE_RESOLUTION`, core trigger anchors).
- Run relationship-validated **Insight Quality Gate** strictly over `selected_facts` (`MEANINGFUL_INSIGHT`, `LIMITED_EVIDENCE`, `OUTCOME_ONLY`, `INSUFFICIENT_DATA`).

### 3.6 Production AI Explanation Engine, Cache & Permissions (`backend/app/ai/`)
- **Centralized Provenance Binding & Permissions (`permissions.py`, policy `4b.2.0`):** Checksum-pinned synthetic fixture validation and mandatory match/round/evidence-digest binding (`bind_provenance_to_evidence`, `verify_bound_provenance`). Rejects forged `approved_actions`, unverified loopback endpoints on restricted data (`local_runtime_verified_no_egress=False` default), and restricted external LLM calls.
- **Production Orchestrator (`explanation_service.py`):** Zero-prose `NarrativePlan` selection validated by `narrative_validation.py` (`4b.1.0`) and rendered deterministically by `narrative_renderer.py` (`4b.2.0`), enforcing overall `total_budget_seconds` deadlines and `HttpRetryOptions(attempts=1)` without SDK retry multiplication.
- **Versioned Atomic Cache (`cache.py`, `cache_models.py`):** 11-dimension hashed disk cache isolating `evaluation/cache/synthetic/` from gitignored `data/restricted/cache/` and enforcing permission checks on reads and writes.
- **Pre-abstention & fallback:** `NORMAL` (`SILENT_NORMAL_ROUND`) and insufficient rounds (`ABSTAINED`) execute zero provider calls; `try_resolve_without_generation` resolves terminal prechecks and validated cache hits without acquiring generation rate-limit quota or concurrency slots; permanent errors skip retries; transient/validation failures retry at most once and fall back truthfully to `DETERMINISTIC_SUMMARY` (`model_identifier=None`). Free-form synthesis remains isolated in `experimental_validator.py`.

### 3.7 FastAPI Backend (`backend/app/api/`, `backend/app/main.py`)
- Minimal versioned REST API (`/health`, `/api/v1/matches...`, `/api/v1/demo`, `/api/v1/evaluation`).
- Enforces CORS allowlist, bounded request bodies, per-process rate/concurrency bounds on uncached generation only, server-side secrets, and explicit capability/limitation fields. Runtime generation is disabled by default; timed-out worker threads retain a concurrency slot until they actually finish.
- A server-owned, checksum-verified synthetic registry reconstructs and precomputes immutable `PrecomputedRoundReplay` timelines once at startup and enforces exactly one map per match. Playback defaults to `cursor=0` and `ROUND_ACTIVE`, exposing authoritative `player_states`, `active_player_counts`, `surviving_player_counts`, `objective_context`, spoiler-free cursor-gated limitations, and optional bounded `after_cursor` slicing. Details: [API_CONTRACT.md](./API_CONTRACT.md), [DEMO_DATASET.md](./DEMO_DATASET.md), [PHASE_5_1_HARDENING.md](./PHASE_5_1_HARDENING.md).
- Deployable synthetic artifacts and cache hits are bound to current evidence and versions and must reproduce their validated plan rendering before serving.
- Never scrapes upstream sources on request; never leaks raw restricted snapshots or credentials.

### 3.8 Spectator Frontend (`frontend/`)
- Dark-charcoal broadcast companion (`#0B0D12` base, `#141820` surface, `#1B202A` elevated, `#FF4655` accent) with explicit **SYNTHETIC REPLAY — DEMONSTRATION DATA** labelling (`frontend/src/components/`).
- Deterministic reducer state machine (`LOADING -> READY -> ROUND_ACTIVE -> ROUND_COMPLETE -> BUY_PHASE -> MATCH_COMPLETE`) in `frontend/src/lib/replay/stateMachine.ts` with `sessionGeneration` + `AbortController` stale-response cancellation, simulated buy-phase window (`30s`), and speed controls (`1x/2x/4x/8x`, default `4x`).
- **Anti-spoilers & silence:** Renders `score_before` until completed analysis arrives, suppresses insight cards during `ROUND_ACTIVE` and `SILENT_NORMAL_ROUND`, resolves `supporting_fact_ids`/`supporting_event_ids` inside the accessible `EvidenceDrawer`, and loads methodology/permission disclosures from `/api/v1/evaluation`. Details: [FRONTEND_ARCHITECTURE.md](./FRONTEND_ARCHITECTURE.md).

## 4. Permission & Capability Boundaries

1. **Data rights gate LLM transmission:** Evidence may only be sent to an external AI provider if the source license/terms permit it.
2. **Public vs. private storage:** `data/raw/` holds private source snapshots (gitignored, never served). `data/processed/` and `data/demo/` hold only normalized, cleared, minimal derived structures.
3. **Capability-gated UI & claims:** UI elements (alive indicators, clocks, weapons, objective status) and analytical claims render **only** when the round's capability flags confirm support; unsupported fields stay hidden or explicitly labelled unavailable, never rendered as `0`.
4. **Strict scope exclusions:** No computer vision/video, live broadcast overlays, custom model training, betting/fantasy/predictions, chatbots, user accounts, vector DBs, multi-agent runtimes, or unsupported minimap reconstructions.
