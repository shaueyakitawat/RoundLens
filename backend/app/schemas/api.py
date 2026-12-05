"""Explicit public-safe FastAPI response and request DTOs for Phase 5."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas import GenerationSource, ProductionDeliveryStatus
from app.schemas.capabilities import CapabilityStatus
from app.schemas.facts import EvidenceStatus, FactRelevanceCategory, FactType
from app.schemas.insights import InsightQuality
from app.schemas.state import PlayerLifeState, SpikeObjectiveState, StateQuality
from app.schemas.triggers import RoundClassification, TriggerType

SYNTHETIC_PUBLIC_DISPLAY_LABEL = "SYNTHETIC REPLAY — DEMONSTRATION DATA"


class PlaybackContext(str, Enum):
    """Validated client playback context controlling completed-round spoiler visibility."""

    ROUND_ACTIVE = "ROUND_ACTIVE"
    ROUND_COMPLETE = "ROUND_COMPLETE"
    BUY_PHASE = "BUY_PHASE"
    DEMO_JUMP = "DEMO_JUMP"


class TimingMode(str, Enum):
    """Distinguishes factual event timestamps from sequence-order simulation."""

    RECORDED_TIMESTAMPS = "RECORDED_TIMESTAMPS"
    ORDER_BASED_SIMULATION = "ORDER_BASED_SIMULATION"


class AvailabilityStatus(str, Enum):
    """Explicit readiness state preventing premature completed-round insight leakage."""

    READY = "READY"
    NOT_YET_AVAILABLE = "NOT_YET_AVAILABLE"


class ApiErrorResponse(BaseModel):
    """Structured sanitized API error body without stack traces or secrets."""

    model_config = ConfigDict(extra="forbid")

    error_code: str
    message: str
    request_id: str


class HealthResponse(BaseModel):
    """Lightweight health and repository readiness status (never calls external AI)."""

    model_config = ConfigDict(extra="forbid")

    service_name: str
    api_version: str
    status: str
    repository_ready: bool
    permitted_dataset_count: int = Field(ge=0)
    runtime_generation_enabled: bool


class TeamDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: str
    name: str
    short_name: str | None = None


class PlayerDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    player_id: str
    display_name: str
    team_id: str
    agent_name: str | None = None


class MapSummaryDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    map_id: str
    map_name: str
    round_count: int = Field(ge=0)


class CapabilitySummaryDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ordered_kills: CapabilityStatus
    reliable_player_identities: CapabilityStatus
    reliable_alive_states: CapabilityStatus
    reliable_timestamps: CapabilityStatus
    starting_team_equipment_values: CapabilityStatus
    individual_loadouts: CapabilityStatus
    kill_weapons: CapabilityStatus
    objective_events: CapabilityStatus
    resurrection_handling: CapabilityStatus
    temporary_life_state_handling: CapabilityStatus
    verified_round_outcomes: CapabilityStatus


class MatchSummaryDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    match_id: str
    dataset_id: str
    display_name: str
    source_classification: str
    source_label: str
    source_attribution: str
    tournament_name: str | None = None
    is_synthetic: bool
    public_display_permitted: bool
    teams: list[TeamDto]
    maps: list[MapSummaryDto]
    capabilities: CapabilitySummaryDto


class ReplayConfigDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    playback_speeds: list[float]
    buy_phase_window_seconds: int = Field(ge=5)
    timing_note: str


class MatchDetailDto(BaseModel):
    """Match context for replay setup; omits final scores and future outcomes."""

    model_config = ConfigDict(extra="forbid")

    match_id: str
    dataset_id: str
    display_name: str
    source_label: str
    source_attribution: str
    tournament_name: str | None = None
    is_synthetic: bool
    teams: list[TeamDto]
    roster: list[PlayerDto]
    maps: list[MapSummaryDto]
    replay_config: ReplayConfigDto


class RoundNavigationItemDto(BaseModel):
    """Round navigation metadata omitting future winners, triggers, and explanations."""

    model_config = ConfigDict(extra="forbid")

    round_number: int = Field(ge=1)
    round_id: str
    replay_available: bool
    is_complete: bool
    capabilities: CapabilitySummaryDto


class RoundNavigationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    match_id: str
    map_id: str
    source_label: str
    rounds: list[RoundNavigationItemDto]


class PlayerStartLoadoutDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    player_id: str
    display_name: str
    team_id: str
    primary_weapon_name: str | None = None
    armor_name: str | None = None
    equipment_value: int | None = None


class TeamEquipmentStartDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: str
    equipment_value: int | None = None
    valuation_method: str | None = None


class RoundStartStateDto(BaseModel):
    """Permitted round-start state without future round outcome or trigger disclosures."""

    model_config = ConfigDict(extra="forbid")

    match_id: str
    map_id: str
    round_number: int = Field(ge=1)
    round_id: str
    source_label: str
    score_before: dict[str, int]
    attacking_team_id: str | None = None
    defending_team_id: str | None = None
    players: list[PlayerDto]
    start_loadouts: list[PlayerStartLoadoutDto]
    team_equipment: list[TeamEquipmentStartDto]
    clock_available: bool
    timing_mode: TimingMode
    limitations: list[str]


class ObjectiveSnapshotDto(BaseModel):
    """Authoritative spike objective state at a replay cursor or event."""

    model_config = ConfigDict(extra="forbid")

    status: SpikeObjectiveState
    site: str | None = None
    is_post_plant: bool = False


class ReplayEventDto(BaseModel):
    """Single chronological competitive gameplay event scoped up to playback cursor."""

    model_config = ConfigDict(extra="forbid")

    event_id: str
    sequence_index: int
    event_type: str
    elapsed_seconds: float | None = None
    actor_player_id: str | None = None
    actor_name: str | None = None
    target_player_id: str | None = None
    target_name: str | None = None
    team_id: str | None = None
    weapon_name: str | None = None
    site: str | None = None
    alive_counts: dict[str, int]
    player_states: dict[str, PlayerLifeState] = Field(default_factory=dict)
    active_player_counts: dict[str, int | None] = Field(default_factory=dict)
    surviving_player_counts: dict[str, int | None] = Field(default_factory=dict)
    state_quality: StateQuality = StateQuality.RELIABLE
    objective_status: str
    objective_context: ObjectiveSnapshotDto = Field(
        default_factory=lambda: ObjectiveSnapshotDto(status=SpikeObjectiveState.UNKNOWN)
    )


class RoundEventsResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    match_id: str
    map_id: str
    round_number: int = Field(ge=1)
    round_id: str
    source_label: str
    timing_mode: TimingMode
    total_competitive_events: int = Field(ge=0)
    cursor_applied: int = Field(ge=0)
    after_cursor: int | None = None
    has_more: bool
    next_cursor: int | None = None
    events: list[ReplayEventDto]
    current_alive_counts: dict[str, int]
    current_player_states: dict[str, PlayerLifeState] = Field(default_factory=dict)
    current_active_player_counts: dict[str, int | None] = Field(default_factory=dict)
    current_surviving_player_counts: dict[str, int | None] = Field(default_factory=dict)
    current_state_quality: StateQuality = StateQuality.RELIABLE
    objective_status: str
    objective_context: ObjectiveSnapshotDto = Field(
        default_factory=lambda: ObjectiveSnapshotDto(status=SpikeObjectiveState.UNKNOWN)
    )
    limitations: list[str]


class PublicContextualFactDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact_id: str
    fact_type: FactType
    relevance_category: FactRelevanceCategory
    evidence_status: EvidenceStatus
    derivation_method: str
    subject_team_id: str | None = None
    subject_player_id: str | None = None
    payload: dict[str, Any]
    supporting_event_ids: list[str] = Field(default_factory=list)
    supporting_state_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class CompletedRoundAnalysisDto(BaseModel):
    """Completed-round classification & evidence; withheld cleanly while ROUND_ACTIVE."""

    model_config = ConfigDict(extra="forbid")

    match_id: str
    map_id: str
    round_number: int = Field(ge=1)
    round_id: str
    availability_status: AvailabilityStatus
    source_label: str
    winner_team_id: str | None = None
    ending_reason: str | None = None
    score_after: dict[str, int] | None = None
    round_classification: RoundClassification | None = None
    primary_trigger: TriggerType | None = None
    additional_triggers: list[TriggerType] = Field(default_factory=list)
    insight_quality: InsightQuality | None = None
    evidence_available: bool = False
    contextual_facts: list[PublicContextualFactDto] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class TokenUsageDto(BaseModel):
    """Measured provider token counts surfaced only when actually reported."""

    model_config = ConfigDict(extra="forbid")

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class FreshRegenerateRequestDto(BaseModel):
    """Strict identifier-only request for controlled live Gemini insight generation."""

    model_config = ConfigDict(extra="forbid")

    match_id: str = Field(min_length=1, max_length=128)
    map_id: str = Field(min_length=1, max_length=128)
    round_number: int = Field(ge=1, le=100)
    playback_context: PlaybackContext = PlaybackContext.BUY_PHASE


FreshGenerationStatus = Literal[
    "FRESH_AI_EXPLANATION",
    "PRECOMPUTED_AI_EXPLANATION",
    "DETERMINISTIC_EXPLANATION",
    "PROVIDER_UNAVAILABLE",
    "GROUNDING_VALIDATION_FAILED",
    "GENERATION_BUDGET_EXHAUSTED",
]


class FreshRegenerateResponseDto(BaseModel):
    """Controlled fresh-generation response with real latency/validation metadata and preserved fallback."""

    model_config = ConfigDict(extra="forbid")

    fresh_status: FreshGenerationStatus
    explanation: ExplanationDeliverableDto | None = None
    preserved_explanation: ExplanationDeliverableDto | None = None
    fallback_preserved: bool = False
    cache_status: Literal["FRESHLY_GENERATED", "PRECOMPUTED_CACHE", "FALLBACK_PRESERVED"]
    grounding_validation_status: Literal["PASSED", "FAILED", "NOT_RUN"]
    generation_latency_ms: float | None = None
    token_usage: TokenUsageDto | None = None
    model_identifier: str | None = None
    budget_used: int = Field(ge=0)
    budget_limit: int = Field(ge=0)
    budget_remaining: int = Field(ge=0)
    message: str


class ExplanationRequestDto(BaseModel):
    """Strict minimal request body; clients cannot pass prompts, facts, provenance, or models."""

    model_config = ConfigDict(extra="forbid")

    playback_context: PlaybackContext = PlaybackContext.ROUND_ACTIVE


class ExplanationDeliverableDto(BaseModel):
    """Public-safe delivered explanation response matching ExplanationService contract."""

    model_config = ConfigDict(extra="forbid")

    explanation_id: str
    match_id: str
    map_id: str | None = None
    round_id: str
    round_number: int = Field(ge=1)
    source_label: str
    delivery_status: ProductionDeliveryStatus
    generation_source: GenerationSource
    round_classification: RoundClassification | None = None
    primary_trigger: TriggerType | None = None
    additional_triggers: list[TriggerType] = Field(default_factory=list)
    insight_quality: InsightQuality | None = None
    headline: str | None = None
    explanation: str | None = None
    supporting_fact_ids: list[str] = Field(default_factory=list)
    supporting_event_ids: list[str] = Field(default_factory=list)
    model_identifier: str | None = None
    uncertainty_notice: str | None = None
    cache_hit: bool = False
    schema_version: str
    rule_version: str
    prompt_version: str
    renderer_version: str
    generated_at: datetime


class DemoShowcaseItemDto(BaseModel):
    """Explicitly labelled demo showcase entry (independent curated jumps)."""

    model_config = ConfigDict(extra="forbid")

    showcase_id: str
    title: str
    match_id: str
    map_id: str
    round_number: int = Field(ge=1)
    round_id: str
    category_label: str
    is_synthetic: bool


class DemoConfigDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_synthetic: bool
    source_label: str
    default_match_id: str
    default_map_id: str
    default_round_number: int = Field(ge=1)
    playback_speeds: list[float]
    buy_phase_window_seconds: int = Field(ge=5)
    supported_trigger_categories: list[TriggerType]
    evidence_limitations: list[str]
    showcase_scenarios: list[DemoShowcaseItemDto]


class EvaluationDimensionDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension_id: str
    name: str
    status: str
    denominator: int | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    notes: str


class EvaluationStatusDto(BaseModel):
    """Truthful methodology & evaluation report distinguishing pending studies from measured engineering checks."""

    model_config = ConfigDict(extra="forbid")

    disclosure: str
    professional_data_permission_status: str
    dimensions: list[EvaluationDimensionDto]


class RoundReviewMatchSummaryDto(BaseModel):
    """Completed-round aggregate review match (honestly separate from chronological replay)."""

    model_config = ConfigDict(extra="forbid")

    match_id: str
    dataset_id: str
    display_name: str
    review_mode: Literal["COMPLETED_ROUND_REVIEW"] = "COMPLETED_ROUND_REVIEW"
    chronological_replay_available: Literal[False] = False
    external_llm_permitted: Literal[False] = False
    is_synthetic: Literal[False] = False
    source_classification: str
    source_label: str
    source_attribution: str
    terms_url: str
    prohibited_uses: list[str]
    tournament_name: str | None = None
    match_date: str | None = None
    teams: list[TeamDto]
    maps: list[MapSummaryDto]
    supported_triggers: list[TriggerType]
    unevaluable_triggers: list[TriggerType]
    featured_round_number: int | None = None
    featured_round_reason: str | None = None
    upset_round_count: int = 0
    triggers_present: list[TriggerType] = Field(default_factory=list)
    capabilities: CapabilitySummaryDto
    explicit_clutch_events: CapabilityStatus


class RoundReviewRoundDto(BaseModel):
    """Completed-round aggregate review entry with deterministic explanation and explicit limits."""

    model_config = ConfigDict(extra="forbid")

    round_number: int = Field(ge=1)
    round_id: str
    replay_available: Literal[False] = False
    is_complete: bool
    attacking_team_id: str | None = None
    defending_team_id: str | None = None
    winner_team_id: str | None = None
    ending_reason: str | None = None
    score_before: dict[str, int]
    score_after: dict[str, int]
    team_equipment: list[TeamEquipmentStartDto]
    source_bank_totals: dict[str, int]
    round_classification: RoundClassification
    primary_trigger: TriggerType | None = None
    additional_triggers: list[TriggerType] = Field(default_factory=list)
    insight_quality: InsightQuality
    contextual_facts: list[PublicContextualFactDto] = Field(default_factory=list)
    delivery_status: ProductionDeliveryStatus
    generation_source: GenerationSource
    headline: str | None = None
    explanation: str | None = None
    supporting_fact_ids: list[str] = Field(default_factory=list)
    model_identifier: str | None = None
    uncertainty_notice: str | None = None
    limitations: list[str] = Field(default_factory=list)


class RoundReviewMapDetailDto(BaseModel):
    """Completed-round review response for one verified VCT Reference map."""

    model_config = ConfigDict(extra="forbid")

    match_id: str
    map_id: str
    map_name: str
    dataset_id: str
    display_name: str
    review_mode: Literal["COMPLETED_ROUND_REVIEW"] = "COMPLETED_ROUND_REVIEW"
    chronological_replay_available: Literal[False] = False
    external_llm_permitted: Literal[False] = False
    is_synthetic: Literal[False] = False
    source_classification: str
    source_label: str
    source_attribution: str
    terms_url: str
    prohibited_uses: list[str]
    tournament_name: str | None = None
    match_date: str | None = None
    final_score: dict[str, int]
    winner_team_id: str | None = None
    teams: list[TeamDto]
    roster: list[PlayerDto]
    supported_triggers: list[TriggerType]
    unevaluable_triggers: list[TriggerType]
    featured_round_number: int | None = None
    featured_round_reason: str | None = None
    upset_round_count: int = 0
    triggers_present: list[TriggerType] = Field(default_factory=list)
    rounds: list[RoundReviewRoundDto]


class GridDiscoveredTeamDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: str
    name: str
    short_name: str | None = None


class GridDiscoveredSeriesDto(BaseModel):
    """Read-only GRID Central Data series metadata mapped cleanly to review eligibility."""

    model_config = ConfigDict(extra="forbid")

    series_id: str
    tournament_name: str
    teams: list[GridDiscoveredTeamDto]
    scheduled_start: str | None = None
    match_status: str
    series_format: str | None = None
    review_available: bool = False
    review_match_id: str | None = None
    review_map_id: str | None = None
    review_status_label: str = "Round-level evidence unavailable"


class GridDiscoveryResponseDto(BaseModel):
    """Discovery catalogue returned safely without exposing credentials or faking event telemetry."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["verified", "not_configured", "rate_limited", "unavailable"]
    total_series_reported: int | None = None
    series: list[GridDiscoveredSeriesDto] = Field(default_factory=list)
    cached: bool = False
    fetched_at: str
    attribution: str
    message: str


IntegrationHealthState = Literal[
    "not_configured",
    "configured_untested",
    "verified",
    "quota_limited",
    "rate_limited",
    "unavailable",
]


class GeminiIntegrationStatusDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    configured: bool
    runtime_generation_enabled: bool
    fresh_generation_enabled: bool
    verification_state: IntegrationHealthState
    model_identifier: str | None = None
    last_verified_at: str | None = None
    last_latency_ms: float | None = None
    last_error: str | None = None
    fresh_budget_used: int = Field(ge=0)
    fresh_budget_limit: int = Field(ge=0)
    fresh_budget_remaining: int = Field(ge=0)


class GridIntegrationStatusDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    configured: bool
    discovery_enabled: bool
    verification_state: IntegrationHealthState
    last_verified_at: str | None = None
    last_series_count: int | None = None
    last_error: str | None = None
    available_capabilities: list[str]
    restricted_capabilities: list[str]


class EvidenceValidationStatusDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str
    rule_version: str
    validation_pipeline: str
    evaluation_scope: str
    automated_tests_summary: str


class ProfessionalDataStatusDto(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_attribution: str
    public_review_enabled: bool
    loaded_map_count: int = Field(ge=0)
    loaded_round_count: int = Field(ge=0)
    chronological_limitations: str


class IntegrationStatusResponseDto(BaseModel):
    """Real cached status of Gemini, GRID, grounding checks, and VCT Reference data."""

    model_config = ConfigDict(extra="forbid")

    gemini: GeminiIntegrationStatusDto
    grid: GridIntegrationStatusDto
    evidence_validation: EvidenceValidationStatusDto
    professional_data: ProfessionalDataStatusDto
