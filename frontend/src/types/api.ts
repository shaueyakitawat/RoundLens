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

export interface PublicContextualFactDto {
  fact_id: string;
  fact_type: FactType | string;
  relevance_category: FactRelevanceCategory;
  evidence_status: EvidenceStatus;
  derivation_method: string;
  subject_team_id?: string | null;
  subject_player_id?: string | null;
  payload: Record<string, unknown>;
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
