"""Insight quality gate, evidence package, and round analysis output schemas."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .capabilities import DataQualityIssue
from .facts import ContextualFact
from .triggers import RoundClassification, TriggerResult, TriggerType


class InsightQuality(str, Enum):
    """Determines whether extracted round evidence can support a meaningful fan insight."""

    MEANINGFUL_INSIGHT = "MEANINGFUL_INSIGHT"
    LIMITED_EVIDENCE = "LIMITED_EVIDENCE"
    OUTCOME_ONLY = "OUTCOME_ONLY"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class EvidencePackage(BaseModel):
    """Compact, trusted, completed-round evidence package for downstream Phase 4A/4B synthesis."""

    model_config = ConfigDict(extra="forbid")

    round_id: str
    primary_trigger: TriggerType
    selected_fact_ids: list[str] = Field(default_factory=list)
    selected_facts: list[ContextualFact] = Field(default_factory=list)
    team_labels: dict[str, str] = Field(default_factory=dict)
    player_labels: dict[str, str] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    future_round_excluded: Literal[True] = True


class RoundAnalysisResult(BaseModel):
    """Complete Phase 3 deterministic analysis result for one canonical round."""

    model_config = ConfigDict(extra="forbid")

    match_id: str
    map_id: str
    round_id: str
    round_number: int = Field(ge=1)
    rule_version: str
    round_classification: RoundClassification
    incomplete_trigger_coverage: bool = False
    individual_trigger_results: list[TriggerResult] = Field(default_factory=list)
    primary_trigger: TriggerType | None = None
    contextual_facts: list[ContextualFact] = Field(default_factory=list)
    selected_evidence: EvidencePackage | None = None
    insight_quality: InsightQuality
    insight_quality_reason: str
    eligible_for_ai_explanation: bool = False
    limitations: list[str] = Field(default_factory=list)
    data_quality_issues: list[DataQualityIssue] = Field(default_factory=list)
