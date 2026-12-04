"""Deterministic finite-state machine for spike objective progression."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.capabilities import DataQualityIssue, IssueSeverity
from app.schemas.events import CanonicalEventType, Event
from app.schemas.state import ObjectiveStateRecord, SpikeObjectiveState


@dataclass
class ObjectiveStateTracker:
    """Tracks spike objective transitions strictly from verified telemetry events."""

    status: SpikeObjectiveState = SpikeObjectiveState.NOT_PLANTED
    plant_event_id: str | None = None
    plant_site: str | None = None
    plant_elapsed_seconds: float | None = None
    defuse_event_ids: list[str] = field(default_factory=list)
    defused_elapsed_seconds: float | None = None
    detonation_elapsed_seconds: float | None = None
    objective_state_at_decision: SpikeObjectiveState = SpikeObjectiveState.NOT_PLANTED
    surviving_counts_at_plant: dict[str, int] | None = None
    surviving_counts_at_defuse: dict[str, int] | None = None
    is_derived: bool = False
    supporting_event_ids: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def apply_event(
        self,
        event: Event,
        *,
        round_number: int,
        ending_reason: str | None,
        surviving_by_team: dict[str, int] | None,
    ) -> list[DataQualityIssue]:
        """Advance objective state machine for one competitive event."""
        issues: list[DataQualityIssue] = []
        etype = event.event_type

        if etype == CanonicalEventType.SPIKE_PLANT_STARTED:
            if self.status in (SpikeObjectiveState.NOT_PLANTED, SpikeObjectiveState.PLANTING):
                self.status = SpikeObjectiveState.PLANTING
                self.supporting_event_ids.append(event.event_id)
            else:
                self.status = SpikeObjectiveState.UNKNOWN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"SPIKE_PLANT_STARTED observed from {self.status.value}",
                        affected_capabilities=["objective_events"],
                    )
                )

        elif etype == CanonicalEventType.SPIKE_PLANT_STOPPED:
            if self.status == SpikeObjectiveState.PLANTING:
                self.status = SpikeObjectiveState.NOT_PLANTED
                self.supporting_event_ids.append(event.event_id)
            elif self.status != SpikeObjectiveState.PLANTED:
                self.notes.append(f"plant_stopped_from_{self.status.value}")

        elif etype == CanonicalEventType.SPIKE_PLANTED:
            self.status = SpikeObjectiveState.PLANTED
            self.plant_event_id = event.event_id
            self.plant_site = event.spike_site
            self.plant_elapsed_seconds = event.elapsed_seconds
            self.surviving_counts_at_plant = surviving_by_team
            self.supporting_event_ids.append(event.event_id)

        elif etype in (
            CanonicalEventType.SPIKE_DEFUSE_STARTED,
            CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT,
        ):
            self.defuse_event_ids.append(event.event_id)
            self.supporting_event_ids.append(event.event_id)
            if self.status in (SpikeObjectiveState.PLANTED, SpikeObjectiveState.DEFUSING):
                self.status = SpikeObjectiveState.DEFUSING
            else:
                self.status = SpikeObjectiveState.UNKNOWN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"{etype.value} observed before verified SPIKE_PLANTED (state={self.status.value})",
                        affected_capabilities=["objective_events"],
                    )
                )

        elif etype == CanonicalEventType.SPIKE_DEFUSE_STOPPED:
            self.defuse_event_ids.append(event.event_id)
            self.supporting_event_ids.append(event.event_id)
            if self.status == SpikeObjectiveState.DEFUSING:
                self.status = SpikeObjectiveState.PLANTED

        elif etype == CanonicalEventType.SPIKE_DEFUSED:
            self.defuse_event_ids.append(event.event_id)
            self.supporting_event_ids.append(event.event_id)
            if self.status in (SpikeObjectiveState.PLANTED, SpikeObjectiveState.DEFUSING):
                self.status = SpikeObjectiveState.DEFUSED
                self.defused_elapsed_seconds = event.elapsed_seconds
                self.surviving_counts_at_defuse = surviving_by_team
            else:
                self.status = SpikeObjectiveState.UNKNOWN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"SPIKE_DEFUSED observed from {self.status.value}",
                        affected_capabilities=["objective_events"],
                    )
                )

        elif etype == CanonicalEventType.SPIKE_DETONATED:
            self.supporting_event_ids.append(event.event_id)
            if self.status in (SpikeObjectiveState.PLANTED, SpikeObjectiveState.DEFUSING):
                self.status = SpikeObjectiveState.DETONATED
                self.detonation_elapsed_seconds = event.elapsed_seconds
            else:
                self.status = SpikeObjectiveState.UNKNOWN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"SPIKE_DETONATED observed from {self.status.value}",
                        affected_capabilities=["objective_events"],
                    )
                )

        elif etype == CanonicalEventType.ROUND_DECIDED:
            cause = str(event.metadata.get("cause") or ending_reason or "").upper()
            if cause in ("SPIKE_DEFUSE", "DEFUSE", "DEFUSED"):
                if self.status in (SpikeObjectiveState.PLANTED, SpikeObjectiveState.DEFUSING):
                    self.status = SpikeObjectiveState.DEFUSED
                    self.defused_elapsed_seconds = event.elapsed_seconds
                    self.surviving_counts_at_defuse = surviving_by_team
                    self.is_derived = True
                    self.supporting_event_ids.append(event.event_id)
                    self.notes.append(f"defused_derived_from_round_decided_cause_{cause}")
                elif self.status != SpikeObjectiveState.DEFUSED:
                    self.status = SpikeObjectiveState.UNKNOWN
                    issues.append(
                        DataQualityIssue(
                            issue_code="INVALID_STATE_TRANSITION",
                            severity=IssueSeverity.ERROR,
                            affected_round=round_number,
                            affected_event=event.event_id,
                            explanation=f"ROUND_DECIDED cause={cause} without planted spike (state={self.status.value})",
                            affected_capabilities=["objective_events"],
                        )
                    )
            elif cause in ("DETONATE", "DETONATED") and self.status in (
                SpikeObjectiveState.PLANTED,
                SpikeObjectiveState.DEFUSING,
            ):
                self.status = SpikeObjectiveState.DETONATED
                self.detonation_elapsed_seconds = event.elapsed_seconds
                self.is_derived = True
                self.supporting_event_ids.append(event.event_id)
                self.notes.append(f"detonated_derived_from_round_decided_cause_{cause}")

            self.objective_state_at_decision = self.status

        return issues

    def to_record(self) -> ObjectiveStateRecord:
        """Return immutable ObjectiveStateRecord snapshot."""
        return ObjectiveStateRecord(
            status=self.status,
            plant_event_id=self.plant_event_id,
            plant_site=self.plant_site,
            plant_elapsed_seconds=self.plant_elapsed_seconds,
            defuse_event_ids=list(self.defuse_event_ids),
            defused_elapsed_seconds=self.defused_elapsed_seconds,
            detonation_elapsed_seconds=self.detonation_elapsed_seconds,
            objective_state_at_decision=self.objective_state_at_decision,
            surviving_counts_at_plant=self.surviving_counts_at_plant,
            surviving_counts_at_defuse=self.surviving_counts_at_defuse,
            is_derived=self.is_derived,
            supporting_event_ids=list(self.supporting_event_ids),
            notes=list(self.notes),
        )
