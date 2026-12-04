"""Typed schemas and permission gates for Phase 4A AI explanation experiments."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.facts import EvidenceStatus, FactRelevanceCategory
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification, TriggerType


class DatasetClassification(str, Enum):
    """Permitted handling boundary for an input dataset."""

    SYNTHETIC_PERMITTED = "SYNTHETIC_PERMITTED"
    RESTRICTED_LOCAL_ONLY = "RESTRICTED_LOCAL_ONLY"
    PUBLIC_PERMITTED = "PUBLIC_PERMITTED"


class ExternalAiPermissionStatus(str, Enum):
    """Governance status for transmitting a dataset to an external AI API."""

    PERMITTED = "PERMITTED"
    PENDING_HUMAN_CONFIRMATION = "PENDING_HUMAN_CONFIRMATION"
    PROHIBITED = "PROHIBITED"


class PermissionGateResult(BaseModel):
    """Explicit result of checking whether external AI inference is permitted."""

    model_config = ConfigDict(extra="forbid")

    allowed: bool
    dataset_classification: DatasetClassification
    external_ai_processing: ExternalAiPermissionStatus
    reason: str


def check_external_ai_permission(
    *,
    dataset_classification: DatasetClassification,
    external_ai_processing: ExternalAiPermissionStatus,
) -> PermissionGateResult:
    """Enforce mandatory external AI transmission permissions before any API call."""
    if dataset_classification == DatasetClassification.RESTRICTED_LOCAL_ONLY:
        return PermissionGateResult(
            allowed=False,
            dataset_classification=dataset_classification,
            external_ai_processing=external_ai_processing,
            reason=(
                "Blocked: dataset is classified RESTRICTED_LOCAL_ONLY and cannot be "
                "transmitted to external AI providers."
            ),
        )
    if external_ai_processing != ExternalAiPermissionStatus.PERMITTED:
        return PermissionGateResult(
            allowed=False,
            dataset_classification=dataset_classification,
            external_ai_processing=external_ai_processing,
            reason=(
                f"Blocked: external_ai_processing permission is {external_ai_processing.value}; "
                "explicit PERMITTED status is required."
            ),
        )
    return PermissionGateResult(
        allowed=True,
        dataset_classification=dataset_classification,
        external_ai_processing=external_ai_processing,
        reason="Permitted: synthetic or explicitly cleared dataset may call external AI.",
    )


class ExplanationMode(str, Enum):
    """Experimental explanation generation strategies compared in Phase 4A."""

    FREEFORM_SYNTHESIS = "FREEFORM_SYNTHESIS"
    FACT_SELECTION_RENDER = "FACT_SELECTION_RENDER"


class AiClaim(BaseModel):
    """Single factual claim inside an AI explanation with explicit fact references."""

    model_config = ConfigDict(extra="forbid")

    text: str
    supporting_fact_ids: list[str] = Field(default_factory=list)


class AiExplanationOutput(BaseModel):
    """Required structured JSON output schema for grounded AI round explanations."""

    model_config = ConfigDict(extra="forbid")

    explanation: str
    used_fact_ids: list[str] = Field(default_factory=list)
    claims: list[AiClaim] = Field(default_factory=list)
    abstained: bool
    abstention_reason: str | None = None


class FactSelectionPlan(BaseModel):
    """Constrained second-approach schema where the LLM selects & frames verified facts."""

    model_config = ConfigDict(extra="forbid")

    selected_fact_ids: list[str] = Field(default_factory=list)
    headline: str
    relationship_type: Literal[
        "ADVANTAGE_REVERSAL_SEQUENCE",
        "OBJECTIVE_CLUTCH_SEQUENCE",
        "EQUIPMENT_DISPARITY_CONVERSION",
        "MIXED_CONTEXT",
        "ABSTAIN",
    ]
    abstained: bool
    abstention_reason: str | None = None


class LLMFactInput(BaseModel):
    """Compact deterministic fact record exposed to the LLM (no raw telemetry)."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str
    fact_type: str
    relevance_category: FactRelevanceCategory
    subject_team_id: str | None = None
    subject_player_id: str | None = None
    typed_values: dict[str, Any] = Field(default_factory=dict)
    evidence_status: EvidenceStatus
    limitations: list[str] = Field(default_factory=list)


class LLMInputContract(BaseModel):
    """Compact grounded contract passed to an LLM; excludes raw logs and future rounds."""

    model_config = ConfigDict(extra="forbid")

    dataset_classification: DatasetClassification
    synthetic_label: str | None = None
    round_id: str
    round_number: int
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
    future_round_excluded: Literal[True] = True


class ProviderResponse(BaseModel):
    """Raw output and exact telemetry returned by an AI provider call."""

    model_config = ConfigDict(extra="forbid")

    raw_text: str
    parsed_json: dict[str, Any] | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: float
    model_id: str
    provider_name: str


class ValidationResult(BaseModel):
    """Result of deterministic validation plus flagged human-review checks."""

    model_config = ConfigDict(extra="forbid")

    valid: bool
    errors: list[str] = Field(default_factory=list)
    rejected_reasons: list[str] = Field(default_factory=list)
    word_count: int
    sentence_count: int
    deterministic_checks: dict[str, bool] = Field(default_factory=dict)
    needs_human_review_checks: list[str] = Field(default_factory=list)


class DeliveryLabel(str, Enum):
    """Transparent provenance tag attached to any returned Phase 4A output."""

    GROUNDED_AI = "GROUNDED_AI"
    ABSTAINED = "ABSTAINED"
    DETERMINISTIC_SUMMARY = "DETERMINISTIC_SUMMARY"
    SILENT_NORMAL_ROUND = "SILENT_NORMAL_ROUND"
    BLOCKED_BY_PERMISSION = "BLOCKED_BY_PERMISSION"


class RetryExecutionResult(BaseModel):
    """Full audit trail across initial attempt, optional single retry, and fallback."""

    model_config = ConfigDict(extra="forbid")

    final_text: str | None = None
    delivery_label: DeliveryLabel
    abstained: bool
    abstention_reason: str | None = None
    attempts: int
    retried: bool
    rejected_outputs: list[dict[str, Any]] = Field(default_factory=list)
    final_output: AiExplanationOutput | None = None
    validation: ValidationResult | None = None
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_latency_ms: float = 0.0


class ExperimentComparisonRecord(BaseModel):
    """Side-by-side Phase 4A record comparing A (recap), B (deterministic), C (AI)."""

    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    scenario_title: str
    is_negative_control: bool
    expected_behavior: str
    round_classification: RoundClassification
    insight_quality: InsightQuality
    primary_trigger: TriggerType | None = None
    output_a_basic_recap: str
    output_b_deterministic_contextual: str
    output_c_grounded_ai: RetryExecutionResult | None = None
    output_d_constrained_selection: dict[str, Any] | None = None
    fact_count: int
    selected_fact_ids: list[str] = Field(default_factory=list)
