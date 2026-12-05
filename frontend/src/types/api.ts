export type PlaybackContext =
  | "ROUND_ACTIVE"
  | "ROUND_COMPLETE"
  | "BUY_PHASE"
  | "DEMO_JUMP";

export type TimingMode = "RECORDED_TIMESTAMPS" | "ORDER_BASED_SIMULATION";

export type AvailabilityStatus = "READY" | "NOT_YET_AVAILABLE";

export type CapabilityStatus =
  | "VERIFIED"
  | "PARTIAL"
  | "UNRELIABLE"
  | "MISSING"
  | "NOT_EVALUATED";

export type PlayerLifeState = "ALIVE" | "DOWNED" | "ELIMINATED" | "UNKNOWN";

export type SpikeObjectiveState =
  | "NOT_PLANTED"
  | "PLANTING"
  | "PLANTED"
  | "DEFUSING"
  | "DEFUSED"
  | "DETONATED"
  | "UNKNOWN";

export type StateQuality = "RELIABLE" | "UNCERTAIN" | "INCOMPLETE";

export type EvidenceStatus = "OBSERVED" | "DERIVED" | "UNAVAILABLE";

export type FactRelevanceCategory =
  | "OPENING"
  | "NUMERICAL_SWING"
  | "UNANSWERED_RUN"
  | "TIMING"
  | "INDIVIDUAL_CONTRIBUTION"
  | "EQUIPMENT_WEAPON"
  | "OBJECTIVE"
  | "RESURRECTION_TEMP_STATE";

export type FactType =
  | "OPENING_KILL"
  | "ADVANTAGE_PEAK"
  | "PARITY_RESTORED"
  | "ADVANTAGE_TRANSFERRED"
  | "OBJECTIVE_WIN_AGAINST_NUMBERS"
  | "UNANSWERED_ELIMINATION_SEQUENCE"
  | "PLAYER_MULTI_KILL"
  | "CLUTCH_PERFORMANCE"
  | "EQUIPMENT_DISPARITY"
  | "UNDER_EQUIPPED_KILL_WEAPONS"
  | "OBSERVED_WEAPON_CHANGE"
  | "SPIKE_PLANT_CONTEXT"
  | "OBJECTIVE_RESOLUTION"
  | "RESURRECTION_IMPACT"
  | "TEMPORARY_DOWNED_STATE";

export type GenerationSource =
  | "AI_NARRATIVE_PLAN"
  | "DETERMINISTIC_SUMMARY"
  | "NONE";

export type InsightQuality =
  | "MEANINGFUL_INSIGHT"
  | "LIMITED_EVIDENCE"
  | "OUTCOME_ONLY"
  | "INSUFFICIENT_DATA";

export type ProductionDeliveryStatus =
  | "READY"
  | "SILENT_NORMAL_ROUND"
  | "ABSTAINED"
  | "BLOCKED_BY_PERMISSION"
  | "UNAVAILABLE";

export type RoundClassification = "UPSET" | "NORMAL" | "INDETERMINATE";

export type TriggerType = "ADVANTAGE_REVERSAL" | "CLUTCH" | "ECONOMY_UPSET";

export interface ApiErrorResponse {
  error_code: string;
  message: string;
  request_id: string;
}

export interface HealthResponse {
  service_name: string;
  api_version: string;
  status: string;
  repository_ready: boolean;
  permitted_dataset_count: number;
  runtime_generation_enabled: boolean;
}

export interface TeamDto {
  team_id: string;
  name: string;
  short_name?: string | null;
}

export interface PlayerDto {
  player_id: string;
  display_name: string;
  team_id: string;
  agent_name?: string | null;
}

export interface MapSummaryDto {
  map_id: string;
  map_name: string;
  round_count: number;
}

export interface CapabilitySummaryDto {
  ordered_kills: CapabilityStatus;
  reliable_player_identities: CapabilityStatus;
  reliable_alive_states: CapabilityStatus;
  reliable_timestamps: CapabilityStatus;
  starting_team_equipment_values: CapabilityStatus;
  individual_loadouts: CapabilityStatus;
  kill_weapons: CapabilityStatus;
  objective_events: CapabilityStatus;
  resurrection_handling: CapabilityStatus;
  temporary_life_state_handling: CapabilityStatus;
  verified_round_outcomes: CapabilityStatus;
}

export interface MatchSummaryDto {
  match_id: string;
  dataset_id: string;
  display_name: string;
  source_classification: string;
  source_label: string;
  source_attribution: string;
  tournament_name?: string | null;
  is_synthetic: boolean;
  public_display_permitted: boolean;
  teams: TeamDto[];
  maps: MapSummaryDto[];
  capabilities: CapabilitySummaryDto;
}

export interface ReplayConfigDto {
  playback_speeds: number[];
  buy_phase_window_seconds: number;
  timing_note: string;
}

export interface MatchDetailDto {
  match_id: string;
  dataset_id: string;
  display_name: string;
  source_label: string;
  source_attribution: string;
  tournament_name?: string | null;
  is_synthetic: boolean;
  teams: TeamDto[];
  roster: PlayerDto[];
  maps: MapSummaryDto[];
  replay_config: ReplayConfigDto;
}

export interface DemoShowcaseItemDto {
  showcase_id: string;
  title: string;
  match_id: string;
  map_id: string;
  round_number: number;
  round_id: string;
  category_label: string;
  is_synthetic: boolean;
}

export interface DemoConfigDto {
  is_synthetic: boolean;
  source_label: string;
  default_match_id: string;
  default_map_id: string;
  default_round_number: number;
  playback_speeds: number[];
  buy_phase_window_seconds: number;
  supported_trigger_categories: TriggerType[];
  evidence_limitations: string[];
  showcase_scenarios: DemoShowcaseItemDto[];
}

export interface RoundNavigationItemDto {
  round_number: number;
  round_id: string;
  replay_available: boolean;
  is_complete: boolean;
  capabilities: CapabilitySummaryDto;
}

export interface RoundNavigationResponse {
  match_id: string;
  map_id: string;
  source_label: string;
  rounds: RoundNavigationItemDto[];
}

export interface PlayerStartLoadoutDto {
  player_id: string;
  display_name: string;
  team_id: string;
  primary_weapon_name?: string | null;
  armor_name?: string | null;
  equipment_value?: number | null;
}

export interface TeamEquipmentStartDto {
  team_id: string;
  equipment_value?: number | null;
  valuation_method?: string | null;
}

export interface RoundStartStateDto {
  match_id: string;
  map_id: string;
  round_number: number;
  round_id: string;
  source_label: string;
  score_before: Record<string, number>;
  attacking_team_id?: string | null;
  defending_team_id?: string | null;
  players: PlayerDto[];
  start_loadouts: PlayerStartLoadoutDto[];
  team_equipment: TeamEquipmentStartDto[];
  clock_available: boolean;
  timing_mode: TimingMode;
  limitations: string[];
}

export interface ObjectiveSnapshotDto {
  status: SpikeObjectiveState;
  site?: string | null;
  is_post_plant: boolean;
}

export interface ReplayEventDto {
  event_id: string;
  sequence_index: number;
  event_type: string;
  elapsed_seconds?: number | null;
  actor_player_id?: string | null;
  actor_name?: string | null;
  target_player_id?: string | null;
  target_name?: string | null;
  team_id?: string | null;
  weapon_name?: string | null;
  site?: string | null;
  alive_counts: Record<string, number>;
  player_states: Record<string, PlayerLifeState>;
  active_player_counts: Record<string, number | null>;
  surviving_player_counts: Record<string, number | null>;
  state_quality: StateQuality;
  objective_status: string;
  objective_context: ObjectiveSnapshotDto;
}

export interface RoundEventsResponse {
  match_id: string;
  map_id: string;
  round_number: number;
  round_id: string;
  source_label: string;
  timing_mode: TimingMode;
  total_competitive_events: number;
  cursor_applied: number;
  after_cursor?: number | null;
  has_more: boolean;
  next_cursor?: number | null;
  events: ReplayEventDto[];
  current_alive_counts: Record<string, number>;
  current_player_states: Record<string, PlayerLifeState>;
  current_active_player_counts: Record<string, number | null>;
  current_surviving_player_counts: Record<string, number | null>;
  current_state_quality: StateQuality;
  objective_status: string;
  objective_context: ObjectiveSnapshotDto;
  limitations: string[];
}

export interface UnderEquippedKillWeaponEntry {
  event_id: string;
  killer_id: string;
  victim_id: string;
  weapon_name?: string | null;
  weapon_price?: number | null;
}

export type ContextualFactPayload =
  | {
      fact_type: "OPENING_KILL";
      killer_id: string;
      killer_team_id?: string | null;
      victim_id: string;
      victim_team_id?: string | null;
      weapon_name?: string | null;
      elapsed_seconds?: number | null;
      alive_before?: Record<string, number> | null;
      alive_after?: Record<string, number> | null;
      opening_team_won: boolean;
      opening_lead_lost: boolean;
    }
  | {
      fact_type: "ADVANTAGE_PEAK";
      losing_team_id: string;
      winning_team_id: string;
      loser_surviving: number;
      winner_surviving: number;
      advantage_margin: number;
      earliest_loser_surviving: number;
      earliest_winner_surviving: number;
      elapsed_seconds?: number | null;
      surviving_loser_player_ids: string[];
      surviving_winner_player_ids: string[];
    }
  | {
      fact_type: "PARITY_RESTORED";
      restoring_player_id?: string | null;
      alive_at_parity?: Record<string, number> | null;
      seconds_from_earliest_advantage?: number | null;
    }
  | {
      fact_type: "ADVANTAGE_TRANSFERRED";
      winning_team_id: string;
      losing_team_id: string;
      transferring_player_id?: string | null;
      alive_after_transfer: Record<string, number>;
      elapsed_seconds?: number | null;
    }
  | {
      fact_type: "OBJECTIVE_WIN_AGAINST_NUMBERS";
      ending_reason?: string | null;
      final_competitive_counts: Record<string, number | null>;
      parity_restored: false;
    }
  | {
      fact_type: "UNANSWERED_ELIMINATION_SEQUENCE";
      team_id: string;
      elimination_count: number;
      killer_ids: string[];
      victim_ids: string[];
      weapons: Array<string | null>;
      alive_before?: Record<string, number> | null;
      alive_after?: Record<string, number> | null;
      duration_seconds?: number | null;
      answering_kill_window_seconds?: number | null;
      answering_kill_status?:
        | "NO_OPPOSING_KILL_WITHIN_WINDOW"
        | "OPPOSING_KILL_AFTER_WINDOW"
        | "NO_OPPOSING_KILL_IN_ROUND"
        | "OPPOSING_KILL_WITHIN_WINDOW"
        | null;
      seconds_to_next_opposing_kill?: number | null;
      resurrection_during_sequence: boolean;
    }
  | {
      fact_type: "PLAYER_MULTI_KILL";
      player_id: string;
      team_id: string;
      kill_count: number;
      victim_ids: string[];
      weapons: Array<string | null>;
      span_seconds?: number | null;
    }
  | {
      fact_type: "CLUTCH_PERFORMANCE";
      clutch_player_id: string;
      winning_team_id: string;
      losing_team_id: string;
      opponent_count: number;
      initial_opponent_count: number;
      remaining_opponent_ids: string[];
      clutch_category: string;
      starting_objective_state: string;
      subsequent_clutch_player_kills: number;
      objective_interaction_count: number;
      ending_reason?: string | null;
    }
  | {
      fact_type: "EQUIPMENT_DISPARITY";
      winning_team_id: string;
      losing_team_id: string;
      winner_equipment_value: number;
      loser_equipment_value: number;
      equipment_ratio: number;
      equipment_value_difference: number;
      valuation_method: "DERIVED_WEAPON_PLUS_ARMOR" | "SOURCE_LOADOUT_VALUE";
      utility_excluded: boolean;
      winner_starting_weapons: Array<string | null>;
      loser_starting_weapons: Array<string | null>;
      damaged_armor_uncertainty: boolean;
    }
  | {
      fact_type: "UNDER_EQUIPPED_KILL_WEAPONS";
      team_id: string;
      kill_weapons: UnderEquippedKillWeaponEntry[];
      unknown_weapon_count: number;
      verified_priced_kill_count: number;
      team_equipment_disparity_verified: boolean;
      opponent_held_weapon_unavailable: true;
    }
  | {
      fact_type: "OBSERVED_WEAPON_CHANGE";
      player_id: string;
      starting_weapons: string[];
      observed_kill_weapon: string;
      acquisition_provenance: "UNOBSERVED";
    }
  | {
      fact_type: "SPIKE_PLANT_CONTEXT";
      planting_team_id?: string | null;
      planter_id?: string | null;
      spike_site?: string | null;
      elapsed_seconds?: number | null;
      surviving_counts_at_plant?: Record<string, number> | null;
    }
  | {
      fact_type: "OBJECTIVE_RESOLUTION";
      objective_status: string;
      ending_reason?: string | null;
      is_derived: boolean;
      defuse_attempts: number;
      defuse_interruptions: number;
      defuse_checkpoints: number;
      plant_to_detonation_seconds?: number | null;
      plant_to_defuse_seconds?: number | null;
      estimated_seconds_remaining_at_final_defuse_start?: number | null;
    }
  | {
      fact_type: "RESURRECTION_IMPACT";
      reviver_id?: string | null;
      revived_player_id: string;
      alive_before?: Record<string, number> | null;
      alive_after?: Record<string, number> | null;
      subsequent_kills_by_revived_player: number;
      subsequent_spike_plant_by_revived_player: boolean;
      subsequent_defuse_action_by_revived_player: boolean;
    }
  | {
      fact_type: "TEMPORARY_DOWNED_STATE";
      downed_player_id: string;
      downed_by_id?: string | null;
      recovered: boolean;
      recovered_by_id?: string | null;
    };

export interface PublicContextualFactDto {
  fact_id: string;
  fact_type: FactType | string;
  relevance_category: FactRelevanceCategory;
  evidence_status: EvidenceStatus;
  derivation_method: string;
  subject_team_id?: string | null;
  subject_player_id?: string | null;
  payload: ContextualFactPayload | Record<string, unknown>;
  supporting_event_ids: string[];
  supporting_state_ids: string[];
  limitations: string[];
}

export interface CompletedRoundAnalysisDto {
  match_id: string;
  map_id: string;
  round_number: number;
  round_id: string;
  availability_status: AvailabilityStatus;
  source_label: string;
  winner_team_id?: string | null;
  ending_reason?: string | null;
  score_after?: Record<string, number> | null;
  round_classification?: RoundClassification | null;
  primary_trigger?: TriggerType | null;
  additional_triggers: TriggerType[];
  insight_quality?: InsightQuality | null;
  evidence_available: boolean;
  contextual_facts: PublicContextualFactDto[];
  limitations: string[];
}

export interface ExplanationDeliverableDto {
  explanation_id: string;
  match_id: string;
  map_id?: string | null;
  round_id: string;
  round_number: number;
  source_label: string;
  delivery_status: ProductionDeliveryStatus;
  generation_source: GenerationSource;
  round_classification?: RoundClassification | null;
  primary_trigger?: TriggerType | null;
  additional_triggers: TriggerType[];
  insight_quality?: InsightQuality | null;
  headline?: string | null;
  explanation?: string | null;
  supporting_fact_ids: string[];
  supporting_event_ids: string[];
  model_identifier?: string | null;
  uncertainty_notice?: string | null;
  cache_hit: boolean;
  schema_version: string;
  rule_version: string;
  prompt_version: string;
  renderer_version: string;
  generated_at: string;
}

export interface TokenUsageDto {
  input_tokens?: number | null;
  output_tokens?: number | null;
  total_tokens?: number | null;
}

export type FreshGenerationStatus =
  | "FRESH_AI_EXPLANATION"
  | "PRECOMPUTED_AI_EXPLANATION"
  | "DETERMINISTIC_EXPLANATION"
  | "PROVIDER_UNAVAILABLE"
  | "GROUNDING_VALIDATION_FAILED"
  | "GENERATION_BUDGET_EXHAUSTED";

export interface FreshRegenerateResponseDto {
  fresh_status: FreshGenerationStatus;
  explanation?: ExplanationDeliverableDto | null;
  preserved_explanation?: ExplanationDeliverableDto | null;
  fallback_preserved: boolean;
  cache_status: "FRESHLY_GENERATED" | "PRECOMPUTED_CACHE" | "FALLBACK_PRESERVED";
  grounding_validation_status: "PASSED" | "FAILED" | "NOT_RUN";
  generation_latency_ms?: number | null;
  token_usage?: TokenUsageDto | null;
  model_identifier?: string | null;
  budget_used: number;
  budget_limit: number;
  budget_remaining: number;
  message: string;
}

export interface EvaluationDimensionDto {
  dimension_id: string;
  name: string;
  status: string;
  denominator?: number | null;
  metrics: Record<string, unknown>;
  notes: string;
}

export interface EvaluationStatusDto {
  disclosure: string;
  professional_data_permission_status: string;
  dimensions: EvaluationDimensionDto[];
}

export interface RoundReviewMatchSummaryDto {
  match_id: string;
  dataset_id: string;
  display_name: string;
  review_mode: "COMPLETED_ROUND_REVIEW";
  chronological_replay_available: false;
  external_llm_permitted: false;
  is_synthetic: false;
  source_classification: string;
  source_label: string;
  source_attribution: string;
  terms_url: string;
  prohibited_uses: string[];
  tournament_name?: string | null;
  match_date?: string | null;
  teams: TeamDto[];
  maps: MapSummaryDto[];
  supported_triggers: TriggerType[];
  unevaluable_triggers: TriggerType[];
  featured_round_number?: number | null;
  featured_round_reason?: string | null;
  upset_round_count?: number;
  triggers_present?: TriggerType[];
  capabilities: CapabilitySummaryDto;
  explicit_clutch_events: CapabilityStatus;
}

export interface RoundReviewRoundDto {
  round_number: number;
  round_id: string;
  replay_available: false;
  is_complete: boolean;
  attacking_team_id?: string | null;
  defending_team_id?: string | null;
  winner_team_id?: string | null;
  ending_reason?: string | null;
  score_before: Record<string, number>;
  score_after: Record<string, number>;
  team_equipment: TeamEquipmentStartDto[];
  source_bank_totals: Record<string, number>;
  round_classification: RoundClassification;
  primary_trigger?: TriggerType | null;
  additional_triggers: TriggerType[];
  insight_quality: InsightQuality;
  contextual_facts: PublicContextualFactDto[];
  delivery_status: ProductionDeliveryStatus;
  generation_source: GenerationSource;
  headline?: string | null;
  explanation?: string | null;
  supporting_fact_ids: string[];
  model_identifier?: string | null;
  uncertainty_notice?: string | null;
  limitations: string[];
}

export interface RoundReviewMapDetailDto {
  match_id: string;
  map_id: string;
  map_name: string;
  dataset_id: string;
  display_name: string;
  review_mode: "COMPLETED_ROUND_REVIEW";
  chronological_replay_available: false;
  external_llm_permitted: false;
  is_synthetic: false;
  source_classification: string;
  source_label: string;
  source_attribution: string;
  terms_url: string;
  prohibited_uses: string[];
  tournament_name?: string | null;
  match_date?: string | null;
  final_score: Record<string, number>;
  winner_team_id?: string | null;
  teams: TeamDto[];
  roster: PlayerDto[];
  supported_triggers: TriggerType[];
  unevaluable_triggers: TriggerType[];
  featured_round_number?: number | null;
  featured_round_reason?: string | null;
  upset_round_count?: number;
  triggers_present?: TriggerType[];
  rounds: RoundReviewRoundDto[];
}

export interface GridDiscoveredTeamDto {
  team_id: string;
  name: string;
  short_name?: string | null;
}

export interface GridDiscoveredSeriesDto {
  series_id: string;
  tournament_name: string;
  teams: GridDiscoveredTeamDto[];
  scheduled_start?: string | null;
  match_status: string;
  series_format?: string | null;
  review_available: boolean;
  review_match_id?: string | null;
  review_map_id?: string | null;
  review_status_label: string;
}

export interface GridDiscoveryResponseDto {
  status: "verified" | "not_configured" | "rate_limited" | "unavailable";
  total_series_reported?: number | null;
  series: GridDiscoveredSeriesDto[];
  cached: boolean;
  fetched_at: string;
  attribution: string;
  message: string;
}

export type IntegrationHealthState =
  | "not_configured"
  | "configured_untested"
  | "verified"
  | "quota_limited"
  | "rate_limited"
  | "unavailable";

export interface GeminiIntegrationStatusDto {
  configured: boolean;
  runtime_generation_enabled: boolean;
  fresh_generation_enabled: boolean;
  verification_state: IntegrationHealthState;
  model_identifier?: string | null;
  last_verified_at?: string | null;
  last_latency_ms?: number | null;
  last_error?: string | null;
  fresh_budget_used: number;
  fresh_budget_limit: number;
  fresh_budget_remaining: number;
}

export interface GridIntegrationStatusDto {
  configured: boolean;
  discovery_enabled: boolean;
  verification_state: IntegrationHealthState;
  last_verified_at?: string | null;
  last_series_count?: number | null;
  last_error?: string | null;
  available_capabilities: string[];
  restricted_capabilities: string[];
}

export interface EvidenceValidationStatusDto {
  schema_version: string;
  rule_version: string;
  validation_pipeline: string;
  evaluation_scope: string;
  automated_tests_summary: string;
}

export interface ProfessionalDataStatusDto {
  source_attribution: string;
  public_review_enabled: boolean;
  loaded_map_count: number;
  loaded_round_count: number;
  chronological_limitations: string;
}

export interface IntegrationStatusResponseDto {
  gemini: GeminiIntegrationStatusDto;
  grid: GridIntegrationStatusDto;
  evidence_validation: EvidenceValidationStatusDto;
  professional_data: ProfessionalDataStatusDto;
}
