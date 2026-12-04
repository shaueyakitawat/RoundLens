"""Typed contextual fact registry schemas."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvidenceStatus(str, Enum):
    """Epistemic status separating deterministic facts from future model interpretation."""

    OBSERVED = "OBSERVED"
    DERIVED = "DERIVED"
    UNAVAILABLE = "UNAVAILABLE"


class FactRelevanceCategory(str, Enum):
    """Contextual intelligence family for a derived or observed fact."""

    OPENING = "OPENING"
    NUMERICAL_SWING = "NUMERICAL_SWING"
    UNANSWERED_RUN = "UNANSWERED_RUN"
    TIMING = "TIMING"
    INDIVIDUAL_CONTRIBUTION = "INDIVIDUAL_CONTRIBUTION"
    EQUIPMENT_WEAPON = "EQUIPMENT_WEAPON"
    OBJECTIVE = "OBJECTIVE"
    RESURRECTION_TEMP_STATE = "RESURRECTION_TEMP_STATE"


class ContextualFact(BaseModel):
    """Deterministic, source-referenced contextual fact for a completed round."""

    model_config = ConfigDict(extra="forbid")

    fact_id: str
    round_id: str
    fact_type: str
    subject_team_id: str | None = None
    subject_player_id: str | None = None
    typed_values: dict[str, Any] = Field(default_factory=dict)
    supporting_event_ids: list[str] = Field(default_factory=list)
    supporting_state_ids: list[str] = Field(default_factory=list)
    supporting_data_paths: list[str] = Field(default_factory=list)
    required_capabilities: list[str] = Field(default_factory=list)
    evidence_status: EvidenceStatus
    derivation_method: str
    limitations: list[str] = Field(default_factory=list)
    relevance_category: FactRelevanceCategory
