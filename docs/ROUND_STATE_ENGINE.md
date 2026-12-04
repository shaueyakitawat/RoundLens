# RoundLens — Round State Engine Specification (Phase 2)

**Implementation:** [`backend/app/engine/`](../backend/app/engine/) (`round_state.py`, `life_state.py`, `objective_state.py`)  
**Clock & Normalization Support:** [`backend/app/normalization/clock.py`](../backend/app/normalization/clock.py)

---

## 1. Round Boundary & Indexing Rules

- Source `metadata.currentGamePhase.roundNumber` is **0-indexed** (`0..23`), whereas `roundStarted.roundNumber`, `roundDecided.result.roundNumber`, and `roundEnded.roundNumber` are **1-indexed** (`1..24`).
- `VctHackathonNormalizer` partitions rounds strictly using `roundStarted` -> `roundEnded` boundaries in `sequenceNumber` order, falling back to `gameDecided` or next `roundStarted` when `roundEnded` is omitted (observed on Round 24 of both Icebox and Breeze).
- Original `raw_phase_round_number_0idx` is retained in `Event.metadata` for provenance without affecting round assignment.
- Side switches at half-time (Round 13) and arbitrary round counts (including overtime) are driven directly from `roundStarted.spikeMode.attackingTeam` / `defendingTeam`, never hardcoded to 24 rounds.

---

## 2. Clock Normalization (`clock.py`)

- **Timebase:** `metadata.eventTime.omittingPauses` (pause-adjusted server gameplay clock, e.g. `"161.752s"`). `includedPauses` and UTC `wallTime` are preserved verbatim on each `Event`.
- **Dual Elapsed Anchors:**
  - `elapsed_seconds`: `max(0.0, event_omitting_pauses - round_start_omitting_pauses)` (non-negative across buy phase and active play).
  - `active_elapsed_seconds`: `max(0.0, event_omitting_pauses - in_round_start_omitting_pauses)` once `ROUND_ACTIVE_START` (`gamePhase: IN_ROUND`) occurs; `null` prior to active play.
- **Missing / Negative Clocks:** Missing timestamps remain `null` and degrade `reliable_timestamps` to `PARTIAL`; deltas `< -0.05s` emit `TIMESTAMP_INCONSISTENCY` without inventing replacement values.
- **Simultaneous Events:** Events sharing identical `elapsed_seconds` retain strict deterministic `source_sequence_number` / `sequence_index` ordering.

---

## 3. Player Life-State Finite-State Machine (`life_state.py`)

Each of the 10 roster players begins every round in `ALIVE`. States are:
- `ALIVE`: Surviving and active in combat.
- `DOWNED`: Incapacitated temporary state (e.g., KAY/O ULT). Counts toward `surviving_count`, **excluded** from `active_count`.
- `ELIMINATED`: Dead / removed from play.
- `UNKNOWN`: Missing or corrupted identity/state; propagates uncertainty and sets team counts to `None`.

### Transitions & Conservative Safeguards
| Event | Valid From -> To | Anomaly / Safeguard |
|---|---|---|
| `KILL` | `ALIVE`/`DOWNED` -> `ELIMINATED` | If already `ELIMINATED`, emits `DUPLICATE_KILL`, sets `StateQuality.UNCERTAIN`, and does **not** double-decrement team count. Unknown target emits `UNKNOWN_PLAYER`. |
| `PLAYER_REVIVED` | `ELIMINATED` -> `ALIVE` (on `target_player_id`) | Verified against Icebox R07, R12, R20 (`revivedId` restored, not `revivedById`). If target was not `ELIMINATED`, emits `AMBIGUOUS_REVIVAL` and marks `UNCERTAIN`. |
| `PLAYER_DOWNED` | `ALIVE` -> `DOWNED` | Verified against Icebox R12 & Breeze R07. Drops `active_count` without counting player as `ELIMINATED`. |
| `PLAYER_RECOVERED` | `DOWNED` -> `ALIVE` | Verified against Breeze R07 (`ATA KAPTAN` recovers `qRaxs`). If target was not `DOWNED`, emits `INVALID_STATE_TRANSITION` and marks `UNCERTAIN`. |

---

## 4. Objective State Finite-State Machine (`objective_state.py`)

States: `NOT_PLANTED -> PLANTING <-> NOT_PLANTED -> PLANTED -> DEFUSING <-> PLANTED -> DEFUSED | DETONATED` (or `UNKNOWN` on invalid transition).

- `SPIKE_PLANT_STARTED` / `SPIKE_PLANT_STOPPED` track plant attempts (`PLANTING` / `NOT_PLANTED`) and never imply `PLANTED`.
- `SPIKE_DEFUSE_STARTED`, `SPIKE_DEFUSE_STOPPED`, and `SPIKE_DEFUSE_CHECKPOINT` stay in `DEFUSING` / `PLANTED` and never imply `DEFUSED`.
- **Authoritative Defuse Derivation:** Riot server telemetry marks completed defuses via `roundDecided.result.spikeModeResult.cause == "SPIKE_DEFUSE"` rather than a separate `spikeDefused` event. When `cause == "SPIKE_DEFUSE"` occurs while spike state is `PLANTED` or `DEFUSING`, `ObjectiveStateTracker` transitions to `DEFUSED`, records `is_derived = True`, and links the `ROUND_DECIDED` `event_id` in `supporting_event_ids`.
- Defender wins via `ELIMINATION` or `TIME_EXPIRED` **never** infer `DEFUSED`.

---

## 5. Post-Decision Freezing & Uncertainty Propagation (`round_state.py`)

1. **Competitive Freeze on `ROUND_DECIDED`:** As soon as `ROUND_DECIDED` is processed, `round_decided = True` freezes competitive counts, objective outcomes, and winner state.
2. **Post-Decision Exclusion:** Subsequent events (e.g., `SPIKE` detonation hazard self-kills in Icebox R07, R09, R11, R14 and Breeze R20; post-decision kills in Breeze R10; post-decision `spikeDefuseStopped` in Breeze R03 and Icebox R12) are appended to `excluded_post_decision_event_ids` with an `INFO` `POST_DECISION_EVENT` diagnostic and **cannot** alter surviving counts, clutches, or round outcomes.
3. **Timeline Query API (`RoundState`):**
   - `complete_timeline()` (initial pre-event snapshot + post-event snapshots)
   - `state_before(event_id)` / `state_after(event_id)`
   - `final_competitive_state()`
   - `largest_verified_advantage(team_id)` (computed strictly across `RELIABLE`, unresolved snapshots)
   - `uncertainty_intervals()` (contiguous spans where `state_quality != RELIABLE`)
