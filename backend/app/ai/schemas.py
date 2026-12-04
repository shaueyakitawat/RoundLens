"""Typed AI schemas, validated contracts, safe narrative plans, and separated metrics."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.facts import (
    ContextualFactPayload,
    EvidenceStatus,
    FactRelevanceCategory,
    FactType,
)
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification, TriggerType

from .permissions import SourceProvenanceClass, VerifiedDatasetProvenance


class ExplanationMode(str, Enum):
    """Experimental vs production-candidate explanation strategies."""

    FREEFORM_SYNTHESIS = "FREEFORM_SYNTHESIS"
    NARRATIVE_PLAN_RENDER = "NARRATIVE_PLAN_RENDER"


class NarrativeRelationshipType(str, Enum):
    """Approved causal relationship types selectable by NarrativePlan."""

    ADVANTAGE_REVERSAL_SEQUENCE = "ADVANTAGE_REVERSAL_SEQUENCE"
    OBJECTIVE_CLUTCH_SEQUENCE = "OBJECTIVE_CLUTCH_SEQUENCE"
    EQUIPMENT_DISPARITY_CONVERSION = "EQUIPMENT_DISPARITY_CONVERSION"
    REVIVAL_ASSISTED_REVERSAL = "REVIVAL_ASSISTED_REVERSAL"
    MIXED_CONTEXT = "MIXED_CONTEXT"
    ABSTAIN = "ABSTAIN"


class NarrativeTemplateId(str, Enum):
    """Approved deterministic sentence templates (model cannot inject free-form text)."""

    STANDARD_REVERSAL = "STANDARD_REVERSAL"
    CLUTCH_OBJECTIVE_CONVERSION = "CLUTCH_OBJECTIVE_CONVERSION"
    ECONOMY_WEAPON_OBJECTIVE = "ECONOMY_WEAPON_OBJECTIVE"
    REVIVAL_REVERSAL = "REVIVAL_REVERSAL"
    LIMITED_QUALIFIED = "LIMITED_QUALIFIED"
    ABSTAIN = "ABSTAIN"


class AiClaim(BaseModel):
    """Single factual claim inside experimental free-form AI explanation."""

    model_config = ConfigDict(extra="forbid")

    text: str
    supporting_fact_ids: list[str] = Field(default_factory=list)


class AiExplanationOutput(BaseModel):
    """Structured JSON output schema for experimental free-form AI explanations."""

    model_config = ConfigDict(extra="forbid")

    explanation: str
    used_fact_ids: list[str] = Field(default_factory=list)
    claims: list[AiClaim] = Field(default_factory=list)
    abstained: bool
    abstention_reason: str | None = None


class NarrativePlan(BaseModel):
    """Safe production-candidate schema: zero free-form model prose or headlines."""

    model_config = ConfigDict(extra="forbid")

    selected_fact_ids: list[str] = Field(default_factory=list)
    relationship_type: NarrativeRelationshipType
    narrative_order: list[str] = Field(default_factory=list)
    emphasis_fact_id: str | None = None
    template_id: NarrativeTemplateId
    abstained: bool
    abstention_reason: str | None = None

    @model_validator(mode="after")
    def _check_plan_invariants(self) -> NarrativePlan:
        if self.abstained:
            if self.selected_fact_ids or self.narrative_order:
                raise ValueError("Abstained NarrativePlan cannot select facts or ordering.")
            return self
        if self.relationship_type == NarrativeRelationshipType.ABSTAIN or self.template_id == NarrativeTemplateId.ABSTAIN:
            raise ValueError("Non-abstained NarrativePlan cannot use ABSTAIN relationship/template.")
        if self.narrative_order and set(self.narrative_order) != set(self.selected_fact_ids):
            raise ValueError("narrative_order must contain exact selected_fact_ids.")
        if self.emphasis_fact_id and self.emphasis_fact_id not in self.selected_fact_ids:
            raise ValueError("emphasis_fact_id must belong to selected_fact_ids.")
        return self


class LLMFactInput(BaseModel):
    """Compact deterministic fact record exposed to AI; reuses discriminated payload schemas."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str
    fact_type: FactType
    relevance_category: FactRelevanceCategory
    subject_team_id: str | None = None
    subject_player_id: str | None = None
    payload: ContextualFactPayload
    supporting_event_ids: list[str] = Field(default_factory=list)
    evidence_status: EvidenceStatus
    limitations: list[str] = Field(default_factory=list)


class LLMInputContract(BaseModel):
    """Trusted grounded input contract bound to verified provenance & integrity invariants."""

    model_config = ConfigDict(extra="forbid")

    provenance: VerifiedDatasetProvenance
    provenance_class: SourceProvenanceClass
    match_id: str = ""
    evidence_content_digest: str = ""
    round_id: str
    round_number: int
    attacking_team_id: str | None = None
    defending_team_id: str | None = None
    winning_team_id: str | None = None
    winning_team_name: str | None = None
    losing_team_id: str | None = None
    losing_team_name: str | None = None
    round_outcome_reason: str | None = None
    round_classification: RoundClassification
    insight_quality: InsightQuality
    primary_trigger: TriggerType | None = None
    team_labels: dict[str, str] = Field(default_factory=dict)
    player_labels: dict[str, str] = Field(default_factory=dict)
    facts: list[LLMFactInput] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    integrity_verified: bool
    verified_single_round_scope: bool
    verified_no_post_decision_events: bool
    verified_no_future_round_references: bool


class ProviderResponse(BaseModel):
    """Raw output and usage telemetry returned by one provider call."""

    model_config = ConfigDict(extra="forbid")

    raw_text: str
    parsed_json: dict[str, Any] | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    thoughts_tokens: int | None = None
    total_tokens: int | None = None
    latency_ms: float
    model_id: str
    provider_name: str


class ValidationResult(BaseModel):
    """Explicit deterministic checks vs checks requiring human judgment."""

    model_config = ConfigDict(extra="forbid")

    valid: bool
    errors: list[str] = Field(default_factory=list)
    rejected_reasons: list[str] = Field(default_factory=list)
    word_count: int
    sentence_count: int
    deterministic_checks: dict[str, bool] = Field(default_factory=dict)
    needs_human_review_checks: list[str] = Field(default_factory=list)


class DeliveryLabel(str, Enum):
    """Provenance label for delivered explanation (strictly separate from private diagnostics)."""

    GROUNDED_AI = "GROUNDED_AI"
    DETERMINISTIC_NARRATIVE_PLAN = "DETERMINISTIC_NARRATIVE_PLAN"
    ABSTAINED = "ABSTAINED"
    DETERMINISTIC_SUMMARY = "DETERMINISTIC_SUMMARY"
    SILENT_NORMAL_ROUND = "SILENT_NORMAL_ROUND"
    BLOCKED_BY_PERMISSION = "BLOCKED_BY_PERMISSION"


class DeliverableExplanation(BaseModel):
    """Public/spectator-facing deliverable output (never holds rejected AI drafts)."""

    model_config = ConfigDict(extra="forbid")

    text: str | None = None
    headline: str | None = None
    delivery_label: DeliveryLabel
    abstained: bool
    abstention_reason: str | None = None
    uncertainty_preserved: bool = True
    word_count: int = 0
    sentence_count: int = 0


class ExperimentExecutionMetrics(BaseModel):
    """Granular performance, failure, retry, validation, and usage telemetry."""

    model_config = ConfigDict(extra="forbid")

    provider_request_count: int = 0
    attempts: int = 0
    retried: bool = False
    rejected_response_count: int = 0
    accepted_response_count: int = 0
    abstention_count: int = 0
    fallback_count: int = 0
    provider_latency_ms: float = 0.0
    failed_attempts_latency_ms: float = 0.0
    retry_latency_ms: float = 0.0
    validation_latency_ms: float = 0.0
    rendering_latency_ms: float = 0.0
    end_to_end_latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    thoughts_tokens: int = 0
    total_tokens: int = 0


class DiagnosticAudit(BaseModel):
    """Private diagnostic audit kept separate from deliverable payloads."""

    model_config = ConfigDict(extra="forbid")

    rejected_outputs: list[dict[str, Any]] = Field(default_factory=list)
    validation: ValidationResult | None = None
    sanitized_errors: list[str] = Field(default_factory=list)


class ExecutionOutcome(BaseModel):
    """Full Phase 4A.1 execution result cleanly separating deliverable from private diagnostics."""

    model_config = ConfigDict(extra="forbid")

    deliverable: DeliverableExplanation
    metrics: ExperimentExecutionMetrics
    diagnostics: DiagnosticAudit
    final_structured_output: AiExplanationOutput | NarrativePlan | None = None


class ProductionDeliveryStatus(str, Enum):
    """Production delivery outcome state returned by ExplanationService."""

    READY = "READY"
    SILENT_NORMAL_ROUND = "SILENT_NORMAL_ROUND"
    ABSTAINED = "ABSTAINED"
    BLOCKED_BY_PERMISSION = "BLOCKED_BY_PERMISSION"
    UNAVAILABLE = "UNAVAILABLE"


class GenerationSource(str, Enum):
    """Truthful provenance of how headline/explanation text was produced."""

    AI_NARRATIVE_PLAN = "AI_NARRATIVE_PLAN"
    DETERMINISTIC_SUMMARY = "DETERMINISTIC_SUMMARY"
    NONE = "NONE"


class ProductionExplanationResponse(BaseModel):
    """Clean, permission-compliant production DTO without internal diagnostics or secrets."""

    model_config = ConfigDict(extra="forbid")

    explanation_id: str = Field(min_length=1)
    match_id: str = Field(min_length=1)
    map_id: str | None = None
    round_id: str = Field(min_length=1)
    round_number: int = Field(ge=1)
    round_classification: RoundClassification
    primary_trigger: TriggerType | None = None
    additional_triggers: list[TriggerType] = Field(default_factory=list)
    insight_quality: InsightQuality
    headline: str | None = None
    explanation: str | None = None
    supporting_fact_ids: list[str] = Field(default_factory=list)
    supporting_event_ids: list[str] = Field(default_factory=list)
    delivery_status: ProductionDeliveryStatus
    generation_source: GenerationSource
    model_identifier: str | None = None
    uncertainty_notice: str | None = None
    cache_hit: bool = False
    schema_version: str = Field(min_length=1)
    rule_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    renderer_version: str = Field(min_length=1)
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ServiceExecutionMetrics(BaseModel):
    """Internal latency, token usage, retry, fallback, and cache metrics for ExplanationService."""

    model_config = ConfigDict(extra="forbid")

    cache_lookup_attempted: bool = False
    cache_hit: bool = False
    cache_written: bool = False
    cache_read_rejected: bool = False
    provider_request_count: int = 0
    attempts: int = 0
    retried: bool = False
    rejected_response_count: int = 0
    fallback_used: bool = False
    abstained: bool = False
    provider_latency_ms: float = 0.0
    validation_latency_ms: float = 0.0
    rendering_latency_ms: float = 0.0
    end_to_end_latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    thoughts_tokens: int = 0
    total_tokens: int = 0


class ServiceExecutionResult(BaseModel):
    """Complete ExplanationService envelope isolating public response from internal diagnostics."""

    model_config = ConfigDict(extra="forbid")

    response: ProductionExplanationResponse
    metrics: ServiceExecutionMetrics
    diagnostics: DiagnosticAudit
    cache_key: str | None = None
    narrative_plan: NarrativePlan | None = None
