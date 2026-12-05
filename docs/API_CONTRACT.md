# RoundLens Phase 5 API contract

This is a stateless synthetic demonstration API, not a live feed. Start from the repository root:

```sh
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Interactive documentation and the complete machine-readable schemas are at `/docs` and `/openapi.json`. The schema inventory below is generated from this implementation. All IDs are server-owned opaque strings; URL-encode path segments when necessary. `round_number` is an integer >= 1. The registry currently requires exactly one map per match and checks the requested map ID; unknown maps cannot resolve to the first map.

| Method and path | Request | Response |
|---|---|---|
| `GET /health` | none | `HealthResponse` readiness and runtime generation setting |
| `GET /api/v1/matches` | none | array of `MatchSummaryDto` |
| `GET /api/v1/matches/{match_id}` | path IDs | `MatchDetailDto` |
| `GET /api/v1/matches/{match_id}/maps/{map_id}/rounds` | path IDs | `RoundNavigationResponse` |
| `GET /api/v1/matches/{match_id}/maps/{map_id}/rounds/{round_number}` | path IDs | `RoundStartStateDto` |
| `GET /api/v1/matches/{match_id}/maps/{map_id}/rounds/{round_number}/events` | optional integers `cursor` >= 0 and `after_cursor` >= 0 (`after_cursor <= cursor`) | `RoundEventsResponse` |
| `GET /api/v1/matches/{match_id}/maps/{map_id}/rounds/{round_number}/analysis` | optional `playback_context`; defaults to `ROUND_ACTIVE` | `CompletedRoundAnalysisDto` |
| `POST /api/v1/matches/{match_id}/maps/{map_id}/rounds/{round_number}/explanation` | JSON object `{"playback_context":"BUY_PHASE"}`; `{}` defaults to `ROUND_ACTIVE`; extra fields rejected | `ExplanationDeliverableDto` |
| `GET /api/v1/demo` | none | `DemoConfigDto` |
| `GET /api/v1/evaluation` | none | `EvaluationStatusDto`; metrics are historical, not a live test run |
| `GET /api/v1/round-review/matches` | none | array of `RoundReviewMatchSummaryDto` (VCT Reference completed-round reviews when `PROFESSIONAL_REVIEW_PUBLIC_ENABLED=true`; else `[]`) |
| `GET /api/v1/round-review/matches/{match_id}/maps/{map_id}` | path IDs | `RoundReviewMapDetailDto` (all completed rounds, `DETERMINISTIC_SUMMARY` / `NONE`, zero replay cursor) |

## Playback and evidence

Events use a cumulative count, not an event ID or timestamp: `cursor=0` (also the default when omitted) returns no competitive events and the initial pre-round snapshot (`current_player_states`, `current_active_player_counts`, `current_surviving_player_counts`); `cursor=N` returns the first N events in canonical order, or the incremental slice `(after_cursor, cursor]` when optional `after_cursor` (`0 <= after_cursor <= cursor`) is supplied. `next_cursor` is N+1 if more remain; `has_more` reports that state. An out-of-range `cursor` or `after_cursor` returns 400 `REPLAY_POSITION_INVALID`. Polling the same cursor returns the same prefix; the client should deduplicate by `event_id` and cancel stale requests on seek. `total_competitive_events` is the total count, not the current position. Authoritative per-player life states (`ALIVE`, `DOWNED`, `ELIMINATED`, `UNKNOWN`) distinguish active (`ALIVE`) from surviving (`ALIVE` or `DOWNED`) team counts; uncertain counts serialize as `null`, never `0`. `limitations` during `ROUND_ACTIVE` omit future event-scoped and completed-round outcome issues. Timestamps are factual only for `RECORDED_TIMESTAMPS`; `ORDER_BASED_SIMULATION` means pacing is simulated and `elapsed_seconds` is null.

Use `ROUND_ACTIVE` until the round is actually complete. Analysis then reports `NOT_YET_AVAILABLE` and no winner; explanation returns `UNAVAILABLE` with no prose. Explicit `ROUND_COMPLETE` or `BUY_PHASE` reveals completed-round data; `DEMO_JUMP` is an explicit curated jump. The server does not track a user's replay position and cannot authenticate the claimed playback context, so the frontend must manage timing and suppress stale responses. Normal rounds return `SILENT_NORMAL_ROUND`, while outcome-only/insufficient eligible rounds abstain; render only `READY` insights. `generation_source` and `model_identifier` distinguish cached AI plans from deterministic fallback. Evidence facts carry `fact_id`, `evidence_status`, `payload`, derivation and limitations; explanations reference fact IDs and, when publication is permitted, event IDs. Resolve event IDs through the event list, and do not invent missing timestamps or values. `null`, empty collections and capability flags represent absent or withheld data; none means zero by default.

The `/demo` response names the default synthetic exhibition and independently labelled curated jumps. The `source_label` is `SYNTHETIC REPLAY — DEMONSTRATION DATA`, not a professional match; display it throughout playback. The synthetic exhibition has 10 rounds and the other eight entries are separate synthetic scenarios, not additional rounds of the exhibition.

Errors use `{ "error_code": string, "message": string, "request_id": string }` and `X-Request-Id`. Typical statuses: 400 `REPLAY_POSITION_INVALID` or `INVALID_PARAMETERS`; 403 `PERMISSION_DENIED`; 404 `UNKNOWN_MATCH`, `UNKNOWN_MAP`, `UNKNOWN_ROUND` or `NOT_FOUND`; 413 `PAYLOAD_TOO_LARGE`; 422 `INVALID_PARAMETERS`; 429 `RATE_LIMITED`; 500 `INTERNAL_SERVICE_ERROR`. CORS is an allowlist. Limits are per server process; runtime generation defaults off.

## Response and nested object fields

`?` marks a field not required in the serialized schema. Values may also be nullable as indicated. For complete constraints, payload-specific definitions and enum expansion use `/openapi.json`.

- **CapabilitySummaryDto:** `ordered_kills` (CapabilityStatus); `reliable_player_identities` (CapabilityStatus); `reliable_alive_states` (CapabilityStatus); `reliable_timestamps` (CapabilityStatus); `starting_team_equipment_values` (CapabilityStatus); `individual_loadouts` (CapabilityStatus); `kill_weapons` (CapabilityStatus); `objective_events` (CapabilityStatus); `resurrection_handling` (CapabilityStatus); `temporary_life_state_handling` (CapabilityStatus); `verified_round_outcomes` (CapabilityStatus).
- **CompletedRoundAnalysisDto:** `match_id` (string); `map_id` (string); `round_number` (integer); `round_id` (string); `availability_status` (AvailabilityStatus); `source_label` (string); `winner_team_id?` (string | null); `ending_reason?` (string | null); `score_after?` (object | null); `round_classification?` (RoundClassification | null); `primary_trigger?` (TriggerType | null); `additional_triggers?` (list[TriggerType]); `insight_quality?` (InsightQuality | null); `evidence_available?` (boolean); `contextual_facts?` (list[PublicContextualFactDto]); `limitations?` (list[string]).
- **DemoConfigDto:** `is_synthetic` (boolean); `source_label` (string); `default_match_id` (string); `default_map_id` (string); `default_round_number` (integer); `playback_speeds` (list[number]); `buy_phase_window_seconds` (integer); `supported_trigger_categories` (list[TriggerType]); `evidence_limitations` (list[string]); `showcase_scenarios` (list[DemoShowcaseItemDto]).
- **DemoShowcaseItemDto:** `showcase_id` (string); `title` (string); `match_id` (string); `map_id` (string); `round_number` (integer); `round_id` (string); `category_label` (string); `is_synthetic` (boolean).
- **EvaluationDimensionDto:** `dimension_id` (string); `name` (string); `status` (string); `denominator?` (integer | null); `metrics?` (object); `notes` (string).
- **EvaluationStatusDto:** `disclosure` (string); `professional_data_permission_status` (string); `dimensions` (list[EvaluationDimensionDto]).
- **ExplanationDeliverableDto:** `explanation_id` (string); `match_id` (string); `map_id?` (string | null); `round_id` (string); `round_number` (integer); `source_label` (string); `delivery_status` (ProductionDeliveryStatus); `generation_source` (GenerationSource); `round_classification?` (RoundClassification | null); `primary_trigger?` (TriggerType | null); `additional_triggers?` (list[TriggerType]); `insight_quality?` (InsightQuality | null); `headline?` (string | null); `explanation?` (string | null); `supporting_fact_ids?` (list[string]); `supporting_event_ids?` (list[string]); `model_identifier?` (string | null); `uncertainty_notice?` (string | null); `cache_hit?` (boolean); `schema_version` (string); `rule_version` (string); `prompt_version` (string); `renderer_version` (string); `generated_at` (string).
- **ExplanationRequestDto:** `playback_context?` (PlaybackContext).
- **HTTPValidationError:** `detail?` (list[ValidationError]).
- **HealthResponse:** `service_name` (string); `api_version` (string); `status` (string); `repository_ready` (boolean); `permitted_dataset_count` (integer); `runtime_generation_enabled` (boolean).
- **MapSummaryDto:** `map_id` (string); `map_name` (string); `round_count` (integer).
- **MatchDetailDto:** `match_id` (string); `dataset_id` (string); `display_name` (string); `source_label` (string); `source_attribution` (string); `tournament_name?` (string | null); `is_synthetic` (boolean); `teams` (list[TeamDto]); `roster` (list[PlayerDto]); `maps` (list[MapSummaryDto]); `replay_config` (ReplayConfigDto).
- **MatchSummaryDto:** `match_id` (string); `dataset_id` (string); `display_name` (string); `source_classification` (string); `source_label` (string); `source_attribution` (string); `tournament_name?` (string | null); `is_synthetic` (boolean); `public_display_permitted` (boolean); `teams` (list[TeamDto]); `maps` (list[MapSummaryDto]); `capabilities` (CapabilitySummaryDto).
- **ObjectiveSnapshotDto:** `status` (SpikeObjectiveState); `site?` (string | null); `is_post_plant` (boolean).
- **PlayerDto:** `player_id` (string); `display_name` (string); `team_id` (string); `agent_name?` (string | null).
- **PlayerStartLoadoutDto:** `player_id` (string); `display_name` (string); `team_id` (string); `primary_weapon_name?` (string | null); `armor_name?` (string | null); `equipment_value?` (integer | null).
- **PublicContextualFactDto:** `fact_id` (string); `fact_type` (FactType); `relevance_category` (FactRelevanceCategory); `evidence_status` (EvidenceStatus); `derivation_method` (string); `subject_team_id?` (string | null); `subject_player_id?` (string | null); `payload` (object); `supporting_event_ids?` (list[string]); `supporting_state_ids?` (list[string]); `limitations?` (list[string]).
- **ReplayConfigDto:** `playback_speeds` (list[number]); `buy_phase_window_seconds` (integer); `timing_note` (string).
- **ReplayEventDto:** `event_id` (string); `sequence_index` (integer); `event_type` (string); `elapsed_seconds?` (number | null); `actor_player_id?` (string | null); `actor_name?` (string | null); `target_player_id?` (string | null); `target_name?` (string | null); `team_id?` (string | null); `weapon_name?` (string | null); `site?` (string | null); `alive_counts` (object); `player_states?` (object[string, PlayerLifeState]); `active_player_counts?` (object[string, integer | null]); `surviving_player_counts?` (object[string, integer | null]); `state_quality?` (StateQuality); `objective_status` (string); `objective_context?` (ObjectiveSnapshotDto).
- **RoundEventsResponse:** `match_id` (string); `map_id` (string); `round_number` (integer); `round_id` (string); `source_label` (string); `timing_mode` (TimingMode); `total_competitive_events` (integer); `cursor_applied` (integer); `after_cursor?` (integer | null); `has_more` (boolean); `next_cursor?` (integer | null); `events` (list[ReplayEventDto]); `current_alive_counts` (object); `current_player_states?` (object[string, PlayerLifeState]); `current_active_player_counts?` (object[string, integer | null]); `current_surviving_player_counts?` (object[string, integer | null]); `current_state_quality?` (StateQuality); `objective_status` (string); `objective_context?` (ObjectiveSnapshotDto); `limitations` (list[string]).
- **RoundNavigationItemDto:** `round_number` (integer); `round_id` (string); `replay_available` (boolean); `is_complete` (boolean); `capabilities` (CapabilitySummaryDto).
- **RoundNavigationResponse:** `match_id` (string); `map_id` (string); `source_label` (string); `rounds` (list[RoundNavigationItemDto]).
- **RoundReviewMapDetailDto:** `match_id` (string); `map_id` (string); `map_name` (string); `dataset_id` (string); `display_name` (string); `review_mode` (`"COMPLETED_ROUND_REVIEW"`); `chronological_replay_available` (`false`); `external_llm_permitted` (`false`); `is_synthetic` (`false`); `source_classification` (string); `source_label` (string); `source_attribution` (string); `terms_url` (string); `prohibited_uses` (list[string]); `tournament_name?` (string | null); `match_date?` (string | null); `final_score` (object); `winner_team_id?` (string | null); `teams` (list[TeamDto]); `roster` (list[PlayerDto]); `supported_triggers` (list[TriggerType]); `unevaluable_triggers` (list[TriggerType]); `rounds` (list[RoundReviewRoundDto]).
- **RoundReviewMatchSummaryDto:** `match_id` (string); `dataset_id` (string); `display_name` (string); `review_mode` (`"COMPLETED_ROUND_REVIEW"`); `chronological_replay_available` (`false`); `external_llm_permitted` (`false`); `is_synthetic` (`false`); `source_classification` (string); `source_label` (string); `source_attribution` (string); `terms_url` (string); `prohibited_uses` (list[string]); `tournament_name?` (string | null); `match_date?` (string | null); `teams` (list[TeamDto]); `maps` (list[MapSummaryDto]); `supported_triggers` (list[TriggerType]); `unevaluable_triggers` (list[TriggerType]); `capabilities` (CapabilitySummaryDto); `explicit_clutch_events` (CapabilityStatus).
- **RoundReviewRoundDto:** `round_number` (integer); `round_id` (string); `replay_available` (`false`); `is_complete` (boolean); `attacking_team_id?` (string | null); `defending_team_id?` (string | null); `winner_team_id?` (string | null); `ending_reason?` (string | null); `score_before` (object); `score_after` (object); `team_equipment` (list[TeamEquipmentStartDto]); `source_bank_totals` (object); `round_classification` (RoundClassification); `primary_trigger?` (TriggerType | null); `additional_triggers?` (list[TriggerType]); `insight_quality` (InsightQuality); `contextual_facts?` (list[PublicContextualFactDto]); `delivery_status` (ProductionDeliveryStatus); `generation_source` (GenerationSource); `headline?` (string | null); `explanation?` (string | null); `supporting_fact_ids?` (list[string]); `model_identifier?` (string | null); `uncertainty_notice?` (string | null); `limitations?` (list[string]).
- **RoundStartStateDto:** `match_id` (string); `map_id` (string); `round_number` (integer); `round_id` (string); `source_label` (string); `score_before` (object); `attacking_team_id?` (string | null); `defending_team_id?` (string | null); `players` (list[PlayerDto]); `start_loadouts` (list[PlayerStartLoadoutDto]); `team_equipment` (list[TeamEquipmentStartDto]); `clock_available` (boolean); `timing_mode` (TimingMode); `limitations` (list[string]).
- **TeamDto:** `team_id` (string); `name` (string); `short_name?` (string | null).
- **TeamEquipmentStartDto:** `team_id` (string); `equipment_value?` (integer | null); `valuation_method?` (string | null).
- **ValidationError:** `loc` (list[string | integer]); `msg` (string); `type` (string); `input?` (any); `ctx?` (object).

## Enum values

- **AvailabilityStatus:** `READY`, `NOT_YET_AVAILABLE`.
- **CapabilityStatus:** `VERIFIED`, `PARTIAL`, `UNRELIABLE`, `MISSING`, `NOT_EVALUATED`.
- **EvidenceStatus:** `OBSERVED`, `DERIVED`, `UNAVAILABLE`.
- **FactRelevanceCategory:** `OPENING`, `NUMERICAL_SWING`, `UNANSWERED_RUN`, `TIMING`, `INDIVIDUAL_CONTRIBUTION`, `EQUIPMENT_WEAPON`, `OBJECTIVE`, `RESURRECTION_TEMP_STATE`.
- **FactType:** `OPENING_KILL`, `ADVANTAGE_PEAK`, `PARITY_RESTORED`, `ADVANTAGE_TRANSFERRED`, `OBJECTIVE_WIN_AGAINST_NUMBERS`, `UNANSWERED_ELIMINATION_SEQUENCE`, `PLAYER_MULTI_KILL`, `CLUTCH_PERFORMANCE`, `EQUIPMENT_DISPARITY`, `UNDER_EQUIPPED_KILL_WEAPONS`, `OBSERVED_WEAPON_CHANGE`, `SPIKE_PLANT_CONTEXT`, `OBJECTIVE_RESOLUTION`, `RESURRECTION_IMPACT`, `TEMPORARY_DOWNED_STATE`.
- **GenerationSource:** `AI_NARRATIVE_PLAN`, `DETERMINISTIC_SUMMARY`, `NONE`.
- **InsightQuality:** `MEANINGFUL_INSIGHT`, `LIMITED_EVIDENCE`, `OUTCOME_ONLY`, `INSUFFICIENT_DATA`.
- **PlaybackContext:** `ROUND_ACTIVE`, `ROUND_COMPLETE`, `BUY_PHASE`, `DEMO_JUMP`.
- **PlayerLifeState:** `ALIVE`, `DOWNED`, `ELIMINATED`, `UNKNOWN`.
- **ProductionDeliveryStatus:** `READY`, `SILENT_NORMAL_ROUND`, `ABSTAINED`, `BLOCKED_BY_PERMISSION`, `UNAVAILABLE`.
- **RoundClassification:** `UPSET`, `NORMAL`, `INDETERMINATE`.
- **SpikeObjectiveState:** `NOT_PLANTED`, `PLANTING`, `PLANTED`, `DEFUSING`, `DEFUSED`, `DETONATED`, `UNKNOWN`.
- **StateQuality:** `RELIABLE`, `UNCERTAIN`, `INCOMPLETE`.
- **TimingMode:** `RECORDED_TIMESTAMPS`, `ORDER_BASED_SIMULATION`.
- **TriggerType:** `ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`.
