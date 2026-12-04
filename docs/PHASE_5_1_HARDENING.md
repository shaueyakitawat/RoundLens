# RoundLens — Phase 5.1 Backend Hardening & Frontend Readiness

**Date:** 2026-12-04  
**Baseline Commit:** `747e5f2618d3b805943afba8ec90c0968c24`  
**Phase Status:** **COMPLETED — SYNTHETIC BACKEND HARDENED FOR PHASE 6; PROFESSIONAL DATA & AI VALUE GATES REMAIN BLOCKED**

---

## 1. Summary of Backend Correctness & Performance Fixes

1. **Global Source Chronology & Boundary Integrity (`backend/app/normalization/vct_hackathon.py`):**
   - Sorted all raw platform game events deterministically by `(sequenceNumber, original_index)` **before** round partitioning (never sorting blindly across missing sequence numbers, which retain their relative position after valid sequenced events).
   - Distinguished idempotent identical duplicate `sequenceNumber` payloads (`DUPLICATE_EVENT`) from diverging payloads sharing a sequence number (`CONFLICTING_DUPLICATE_SEQUENCE`, downgrading `ordered_kills` and `reliable_alive_states`).
   - Added explicit diagnostics and capability downgrades for missing round closures (`MISSING_ROUND_BOUNDARY`), repeated starts (`REPEATED_ROUND_BOUNDARY`), duplicate round numbers (`DUPLICATE_ROUND_NUMBER`), and out-of-order round numbers (`NON_MONOTONIC_ROUND_NUMBER`).
   - Cleaned 3 orphaned interlude duplicate events in `backend/tests/fixtures/synthetic_exhibition_replay.json` (`128 -> 125` events, strictly monotonic `1..125` sequences across all 10 exhibition rounds) and updated its pinned SHA-256 checksum in `backend/app/ai/permissions.py`.

2. **Clock Validation Hardening (`backend/app/normalization/clock.py`, `vct_hackathon.py`):**
   - Added `parse_duration_checked(...)` rejecting `bool`, `NaN`, `±inf`, negative values, and non-numeric strings cleanly.
   - Added per-round monotonic `omittingPauses` verification emitting `TIMESTAMP_INCONSISTENCY` and propagating `CapabilityStatus.UNRELIABLE` distinctly from `MISSING` / `PARTIAL` / `VERIFIED`.

3. **Economy & Valuation Hardening (`backend/app/engine/economy.py`, `upset_detector.py`, `contextual_facts.py`, `vct_hackathon.py`):**
   - Enforced `PRIMARY` inventory slot precedence and stopped labeling `SECONDARY` sidearms as `primary_weapon_name` (sidearms remain in `starting_weapons`).
   - Distinguished absent raw inventory telemetry (`raw_inv is None` -> `LoadoutQualityStatus.MISSING`) from explicit empty eco inventories (`raw_inv == []` -> `0`).
   - Rejected duplicate player loadout records cleanly in both `vct_hackathon.py` (`DUPLICATE_LOADOUT`) and `build_team_equipment(...)`.
   - Qualified buy-phase fallback snapshots (`fallback_last_round_starting_snapshot`) with explicit `PARTIAL` loadout status and context notes.
   - Added `exact_team_equipment_ratio(...)` so `ECONOMY_UPSET` compares unrounded `winner / loser <= max_winner_equipment_ratio` (`0.60`), separating `6001/10000` (`NOT_TRIGGERED`) from `6000/10000` and `0/10000` (`TRIGGERED`).

4. **Independent Snapshot & Score Cross-Validation (`backend/app/normalization/validator.py`):**
   - Required full roster coverage (`seen_pids == expected_roster_pids`), numeric non-bool `aliveState.health`, and structured VCT player records (`deaths`/`kills`/`scores`/`inventory`/`abilities` present when `aliveState` is omitted on eliminated players in complete 10-player Riot snapshots), counting missing/partial/ambiguous records as `unavailable_snapshots` rather than inferring eliminations.
   - Propagated `SCORE_PROGRESSION_MISMATCH` and `ROUND_WINNER_MISMATCH` cleanly to `verified_round_outcomes = CapabilityStatus.UNRELIABLE`.
   - Required `mismatches == 0` alongside checks to award `independent_snapshot_verified_rounds`, enforced `None`-safe surviving count comparisons, and switched timeline alignment to `bisect` (`O(log N)`).
   - Preserved `7,699` local VCT intermediate snapshot checks (`7,699` matches, `0` mismatches, `0` score mismatches, `48/48` verified rounds under local-only processing).

5. **Double Reconstruction Removal & O(1) State Lookups (`backend/app/schemas/state.py`, `dataset_repository.py`, `round_analysis.py`):**
   - Added lazy signature-guarded `PrivateAttr` indexes (`state_at`, `position_of`, `state_before`, `state_after`) on `RoundState`.
   - Reconstructs each round ONCE per startup inside `DatasetRepository._build_entry_from_bundle`, passes `round_states_by_round_id` into `analyze_match(...)`, and stores immutable `PrecomputedRoundReplay` structures per round.

6. **Detector Config Fingerprinting & Restricted Write Guard (`trigger_config.py`, `insights.py`, `round_analysis.py`, `explanation_service.py`, `normalize_match.py`, `analyze_match.py`):**
   - Added deterministic 16-char SHA-256 `TriggerConfig.config_fingerprint` (`DEFAULT_TRIGGER_CONFIG_FINGERPRINT`) propagated onto `RoundAnalysisResult.detector_config_fingerprint`; non-default configs alter `CacheKeyComponents.trigger_rule_version` (`"{rule_version}#{fingerprint}"`) without breaking existing default cache keys.
   - Enforced `data/restricted/` output root when `REAL_RESTRICTED_MATCH_IDS` or `data/restricted/` inputs are normalized/analyzed via CLI scripts.

---

## 2. Frontend-Ready Public Replay API Extensions

- **Authoritative Per-Player & Objective State (`api.py`, `dataset_repository.py`, `replay_service.py`):**
  - `ReplayEventDto` and `RoundEventsResponse` now expose `player_states` / `current_player_states` (`ALIVE`, `DOWNED`, `ELIMINATED`, `UNKNOWN`), `active_player_counts` / `current_active_player_counts`, `surviving_player_counts` / `current_surviving_player_counts` (`null` when uncertain, never `0`), `state_quality` / `current_state_quality`, and structured `objective_context` (`ObjectiveSnapshotDto`).
  - `cursor=0` returns all initial roster states (`ALIVE` by default) cleanly before any event occurs; `PLAYER_DOWNED` / `PLAYER_RECOVERED` / `PLAYER_REVIVED` updates flow deterministically from server state reconstruction.
- **Evidence ID Traceability (`PublicContextualFactDto`):**
  - Added `supporting_event_ids` and `supporting_state_ids` to `PublicContextualFactDto` so explanation citations map directly from `/explanation` -> `/analysis` -> `/events`.
- **Spoiler-Safe Cursor Limitations:**
  - Outcome mismatches (`ROUND_WINNER_MISMATCH`, `SCORE_PROGRESSION_MISMATCH`), `INCOMPLETE_ROUND`, `POST_DECISION_EVENT`, and `INTERMEDIATE_SNAPSHOT_ALIVE_MISMATCH` stay withheld from `RoundStartStateDto` and active `/events` until round completion (`/analysis`).
  - Event-scoped limitations (such as `UNVERIFIED_WEAPON` referencing a specific kill) unlock in `RoundEventsResponse.limitations` only once `cursor_applied` reaches that event.
- **Incremental Pagination & Fast Cache Retrieval (`rounds.py`, `replay_service.py`, `explanation_service.py`):**
  - Added optional bounded `after_cursor` (`0 <= after_cursor <= cursor`) on `GET .../events`.
  - Added `ExplanationService.try_resolve_without_generation(...)` so `SILENT_NORMAL_ROUND`, `ABSTAINED`, blocked/unavailable states, and **validated cache hits** resolve immediately without consuming AI generation rate limits (`_check_rate_limit`) or `_concurrency_semaphore` slots.
- **Config Alignment (`core/config.py`, `.env.example`):**
  - Added `DATA_DEMO_DIR` fallback for `DEPLOYABLE_ARTIFACTS_DIR` and `MAX_REQUEST_BODY_BYTES` env parsing matching `.env.example`.

---

## 3. Deployable Synthetic Artifact Audit & Refresh

Because economy hardening (`secondary` sidearms no longer promoted to `primary_weapon_name`) and the `synthetic_exhibition_replay.json` R05 duplicate-sequence cleanup legitimately changed canonical loadouts/events on affected rounds:

- **4 unchanged `AI_NARRATIVE_PLAN` artifacts preserved (`cache_hit` during refresh):** `synth-4a-adv-rev:R03`, `synth-4a-clutch:R07`, `synth-4a-defuse-attempt:R10`, `synth-4a-revive:R11`.
- **3 re-bound exhibition artifacts refreshed for cleaned exhibition checksum / R05 sequence renumbering:** `synth-exh-haven:R03`, `synth-exh-haven:R05`, `synth-exh-haven:R07`.
- **4 economy-corrected `AI_NARRATIVE_PLAN` artifacts regenerated via bounded Gemini 2.5 Flash:** `synth-exh-haven:R02`, `synth-exh-haven:R09`, `synth-4a-eco:R05`, `synth-4a-limited:R08`.
- Fresh no-key Uvicorn startup hydrates **11/11 artifacts (`imported: 11, skipped_existing: 0, rejected: 0`)**.
