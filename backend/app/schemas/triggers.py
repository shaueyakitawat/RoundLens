"""Typed trigger evaluation and round classification schemas."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TriggerType(str, Enum):
    """Supported deterministic upset trigger categories."""

    ADVANTAGE_REVERSAL = "ADVANTAGE_REVERSAL"
    CLUTCH = "CLUTCH"
    ECONOMY_UPSET = "ECONOMY_UPSET"


class TriggerEvaluationStatus(str, Enum):
    """Independent per-rule evaluation outcome."""

    TRIGGERED = "TRIGGERED"
    NOT_TRIGGERED = "NOT_TRIGGERED"
    UNEVALUABLE = "UNEVALUABLE"


class RoundClassification(str, Enum):
    """Aggregate round classification across enabled triggers."""

    UPSET = "UPSET"
    NORMAL = "NORMAL"
    INDETERMINATE = "INDETERMINATE"


class ClutchCategory(str, Enum):
    """Distinguishes solo elimination clutches from objective and recovery-assisted cases."""

    CONVENTIONAL_ELIMINATION = "CONVENTIONAL_ELIMINATION"
    OBJECTIVE_BASED = "OBJECTIVE_BASED"
    RECOVERY_ASSISTED = "RECOVERY_ASSISTED"


class TriggerResult(BaseModel):
    """Deterministic evaluation output for one trigger rule on one round."""

    model_config = ConfigDict(extra="forbid")

    trigger_id: str
    round_id: str
    trigger_type: TriggerType
    evaluation_status: TriggerEvaluationStatus
    rule_version: str
    relevant_team_id: str | None = None
    qualifying_event_id: str | None = None
    decisive_event_ids: list[str] = Field(default_factory=list)
    supporting_fact_ids: list[str] = Field(default_factory=list)
    structured_trigger_details: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    reason_for_unevaluable: str | None = None
