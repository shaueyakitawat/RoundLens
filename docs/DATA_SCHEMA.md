# RoundLens — Canonical Data Schema & Source Mappings (Phase 2)

**Canonical Schema Version:** `2.0.0`  
**Implementation:** [`backend/app/schemas/`](../backend/app/schemas/) (Pydantic `2.14.4` with `extra="forbid"`)  
**Adapters:** [`VctHackathonNormalizer`](../backend/app/normalization/vct_hackathon.py), [`GridOpenAccessNormalizer`](../backend/app/normalization/grid_open_access.py)

---

## 1. Canonical Pydantic Models

All downstream engines consume these source-independent models without inspecting upstream JSON structures:

| Model | File | Key Fields |
|---|---|---|
| `Match` | [`match.py`](../backend/app/schemas/match.py) | `canonical_schema_version`, `match_id`, `tournament_name`, `match_date`, `teams`, `maps`, `source_provider`, `source_url`, `dataset_hash`, `schema_version`, `provenance` |
| `Map` | [`match.py`](../backend/app/schemas/match.py) | `map_id`, `map_name`, `source_map_codename`, `final_score`, `winner_team_id`, `players`, `rounds`, `source_identifier` |
| `Team` | [`match.py`](../backend/app/schemas/match.py) | `team_id`, `name`, `short_name`, `source_identifier` |
| `Player` | [`match.py`](../backend/app/schemas/match.py) | `player_id`, `display_name`, `team_id`, `agent_name` (nullable), `source_identifier` (`display_name` is never used as primary key) |
| `Round` | [`round.py`](../backend/app/schemas/round.py) | `round_id`, `round_number`, `map_id`, `attacking_team_id`, `defending_team_id`, `winner_team_id`, `score_before`, `score_after`, `start_loadouts`, `team_equipment`, `events`, `ending_reason`, `capabilities`, `data_quality_issues`, `snapshot_selection_method`, `is_complete` |
| `Event` | [`events.py`](../backend/app/schemas/events.py) | `event_id`, `round_id`, `source_sequence_number`, `sequence_index`, `event_type`, `event_category` (`COMPETITIVE` / `POST_DECISION` / `NONCOMPETITIVE_CLEANUP`), `elapsed_seconds`, `active_elapsed_seconds`, `raw_event_time_seconds`, `included_pauses_seconds`, `wall_time`, `actor_player_id`, `target_player_id`, `actor_team_id`, `weapon_id`, `weapon_name`, `spike_site`, `source_event_type`, `source_reference`, `metadata` |
| `PlayerLoadout` | [`equipment.py`](../backend/app/schemas/equipment.py) | `player_id`, `team_id`, `starting_weapons`, `primary_weapon_id`, `primary_weapon_name`, `starting_armor_points`, `armor_category`, `weapon_price`, `armor_price`, `utility_value` (nullable), `total_value`, `valuation_method`, `data_quality_status`, `notes` |
| `TeamEquipment` | [`equipment.py`](../backend/app/schemas/equipment.py) | `team_id`, `equipment_value`, `verified_player_count`, `expected_player_count`, `valuation_method`, `missing_fields`, `comparison_eligible`, `notes` |
| `StateSnapshot` | [`state.py`](../backend/app/schemas/state.py) | `round_id`, `event_id`, `sequence_index`, `elapsed_seconds`, `current_phase`, `alive_player_ids`, `downed_player_ids`, `eliminated_player_ids`, `unknown_player_ids`, `player_states`, `team_a_surviving_count`, `team_b_surviving_count`, `team_a_active_count`, `team_b_active_count`, `numerical_advantage`, `spike_status`, `spike_site`, `attacking_team_id`, `defending_team_id`, `round_decided`, `state_quality`, `data_quality_issues` |
| `RoundState` | [`state.py`](../backend/app/schemas/state.py) | `round_id`, `team_a_id`, `team_b_id`, `initial_snapshot`, `snapshots`, `objective_state` (`ObjectiveStateRecord`), `excluded_post_decision_event_ids`, `data_quality_issues`, `overall_state_quality`, plus `state_before()`, `state_after()`, `final_competitive_state()`, `complete_timeline()`, `largest_verified_advantage()`, `uncertainty_intervals()` |
| `DataCapability` | [`capabilities.py`](../backend/app/schemas/capabilities.py) | 11 capability statuses (`VERIFIED`, `PARTIAL`, `UNRELIABLE`, `MISSING`, `NOT_EVALUATED`) |
| `DataQualityIssue` | [`capabilities.py`](../backend/app/schemas/capabilities.py) | `issue_code`, `severity`, `affected_round`, `affected_event`, `explanation`, `affected_capabilities` |
| `SourceProvenance` | [`capabilities.py`](../backend/app/schemas/capabilities.py) | `source_provider`, `source_url`, `dataset_hash`, `schema_version`, `retrieved_at`, `attribution_notice`, `permissions`, `raw_source_files` |

---

## 2. Deterministic Identifiers

All IDs are deterministic across repeated runs (`backend/app/normalization/base.py`):
- Match: `match:<source_match_id>` (or `grid:<series_id>`)
- Map: `map:<platform_game_id>`
- Team: `team:<esports_team_id>`
- Player: `player:<esports_player_id>`
- Round: `round:<platform_game_id>:R<nn>`
- Event: `ev:<platform_game_id>:R<nn>:<source_sequence_number_or_index>`

---

## 3. Canonical Event Mapping (`backend/app/normalization/event_mapper.py`)

| Raw Source Event (VCT Hackathon) | Canonical `CanonicalEventType` | Notes |
|---|---|---|
| `roundStarted` | `ROUND_START` | 1-indexed `roundNumber`; establishes round boundary |
| `gamePhase` (`phase == "IN_ROUND"`) | `ROUND_ACTIVE_START` | Anchors active-gameplay elapsed time |
| `gamePhase` (other phases) | `PHASE_CHANGE` | Preserves `phase` in `metadata` |
| `playerDied` | `KILL` | Resolves weapon GUID, ability slot/GUID, or `SPIKE` hazard |
| `playerDowned` | `PLAYER_DOWNED` | KAY/O ULT downed state |
| `playerRecovered` | `PLAYER_RECOVERED` | Recovery from `DOWNED` to `ALIVE` |
| `playerRevived` | `PLAYER_REVIVED` | Sage resurrection (`revivedId` is `target_player_id`) |
| `spikePlantStarted` / `spikePlantStopped` | `SPIKE_PLANT_STARTED` / `SPIKE_PLANT_STOPPED` | Never mapped to `SPIKE_PLANTED` |
| `spikePlantCompleted` | `SPIKE_PLANTED` | Preserves `plantLocation` in `metadata` |
| `spikeDefuseStarted` / `spikeDefuseStopped` | `SPIKE_DEFUSE_STARTED` / `SPIKE_DEFUSE_STOPPED` | — |
| `spikeDefuseCheckpointReached` | `SPIKE_DEFUSE_CHECKPOINT` | Never mapped to `SPIKE_DEFUSED` |
| `spikeStatus` (`status == "EXPLODED"`) | `SPIKE_DETONATED` | Other `spikeStatus` values treated as cleanup |
| `roundDecided` | `ROUND_DECIDED` | Freezes competitive state; carries `cause` & `winningTeam` |
| `roundEnded` | `ROUND_END` | Note: omitted on final map round (`gameDecided` closes round) |
| Any unmapped key (e.g. `gameDecided`) | `UNKNOWN` | Retained with `UNKNOWN_EVENT_TYPE` warning; never mutates competitive state |

High-frequency non-transition records (`snapshot`, `observerTarget`, `configuration`, `damageEvent`, `abilityUsed`, `inventoryTransaction`, `playerSpawn`, `roundCeremony`) are excluded from the canonical `Round.events` stream (`is_cleanup=True`) after starting loadout and GUID extraction.

---

## 4. Source Adapter Independence (`GridOpenAccessNormalizer`)

Live API verification on 2026-12-04 using the configured `GRID_API_KEY` confirmed:
- `https://api-op.grid.gg/central-data/graphql` and `https://api-op.grid.gg/live-data-feed/series-state/graphql` return HTTP `200` with final segment/round outcomes (`SegmentTeamStateValorant`, `SegmentPlayerStateValorant`).
- `https://api.grid.gg/file-download/list/{seriesId}` returns HTTP `403 request is forbidden` on Open Access.
- Accordingly, `GridOpenAccessNormalizer` normalizes `seriesState` into the exact same canonical `Match`/`Map`/`Round` schemas while explicitly setting `ordered_kills = MISSING`, `reliable_alive_states = MISSING`, and `starting_team_equipment_values = MISSING`.
