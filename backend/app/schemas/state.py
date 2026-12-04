"""Deterministic round-state, life-state, and objective-state schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from .capabilities import DataQualityIssue


class PlayerLifeState(str, Enum):
    """Explicit finite-state model for player combat availability."""

    ALIVE = "ALIVE"
    DOWNED = "DOWNED"
    ELIMINATED = "ELIMINATED"
    UNKNOWN = "UNKNOWN"


class SpikeObjectiveState(str, Enum):
    """Explicit finite-state model for spike objective progression."""

    NOT_PLANTED = "NOT_PLANTED"
    PLANTING = "PLANTING"
    PLANTED = "PLANTED"
    DEFUSING = "DEFUSING"
    DEFUSED = "DEFUSED"
    DETONATED = "DETONATED"
    UNKNOWN = "UNKNOWN"


class StateQuality(str, Enum):
    """Reliability level of a reconstructed state snapshot."""

    RELIABLE = "RELIABLE"
    UNCERTAIN = "UNCERTAIN"
    INCOMPLETE = "INCOMPLETE"


class StateSnapshot(BaseModel):
    """Point-in-time state snapshot immediately after an event (or at round start)."""

    model_config = ConfigDict(extra="forbid")

    round_id: str
    event_id: str
    sequence_index: int = Field(ge=-1)
    elapsed_seconds: float | None = None
    current_phase: str
    alive_player_ids: list[str] = Field(default_factory=list)
    downed_player_ids: list[str] = Field(default_factory=list)
    eliminated_player_ids: list[str] = Field(default_factory=list)
    unknown_player_ids: list[str] = Field(default_factory=list)
    player_states: dict[str, PlayerLifeState] = Field(default_factory=dict)
    team_a_surviving_count: int | None = None
    team_b_surviving_count: int | None = None
    team_a_active_count: int | None = None
    team_b_active_count: int | None = None
    numerical_advantage: int | None = None
    spike_status: SpikeObjectiveState = SpikeObjectiveState.NOT_PLANTED
    spike_site: str | None = None
    attacking_team_id: str | None = None
    defending_team_id: str | None = None
    round_decided: bool = False
    state_quality: StateQuality = StateQuality.RELIABLE
    data_quality_issues: list[DataQualityIssue] = Field(default_factory=list)


class ObjectiveStateRecord(BaseModel):
    """Structured audit summary of objective transitions in a round."""

    model_config = ConfigDict(extra="forbid")

    status: SpikeObjectiveState = SpikeObjectiveState.NOT_PLANTED
    plant_event_id: str | None = None
    plant_site: str | None = None
    plant_elapsed_seconds: float | None = None
    defuse_event_ids: list[str] = Field(default_factory=list)
    defused_elapsed_seconds: float | None = None
    detonation_elapsed_seconds: float | None = None
    objective_state_at_decision: SpikeObjectiveState = SpikeObjectiveState.NOT_PLANTED
    surviving_counts_at_plant: dict[str, int] | None = None
    surviving_counts_at_defuse: dict[str, int] | None = None
    is_derived: bool = False
    supporting_event_ids: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class AdvantagePeak(BaseModel):
    """Largest verified numerical advantage held by a team during unresolved play."""

    model_config = ConfigDict(extra="forbid")

    team_id: str
    advantage: int
    snapshot_event_id: str
    sequence_index: int
    team_surviving: int
    opponent_surviving: int


class UncertaintyInterval(BaseModel):
    """Span of sequence indices during which state reconstruction was uncertain."""

    model_config = ConfigDict(extra="forbid")

    start_sequence_index: int
    end_sequence_index: int
    reasons: list[str] = Field(default_factory=list)


class RoundState(BaseModel):
    """Complete deterministic state reconstruction for one canonical round."""

    model_config = ConfigDict(extra="forbid")

    round_id: str
    team_a_id: str
    team_b_id: str
    initial_snapshot: StateSnapshot
    snapshots: list[StateSnapshot] = Field(default_factory=list)
    objective_state: ObjectiveStateRecord = Field(default_factory=ObjectiveStateRecord)
    excluded_post_decision_event_ids: list[str] = Field(default_factory=list)
    data_quality_issues: list[DataQualityIssue] = Field(default_factory=list)
    overall_state_quality: StateQuality = StateQuality.RELIABLE

    # Private lazy lookup indexes (never serialized; auto-invalidated if snapshots mutate).
    _index_sig: tuple[int, str, str] | None = PrivateAttr(default=None)
    _snap_by_event_id: dict[str, StateSnapshot] = PrivateAttr(default_factory=dict)
    _pos_by_event_id: dict[str, int] = PrivateAttr(default_factory=dict)

    def _ensure_indexes(self) -> None:
        sig = (
            len(self.snapshots),
            self.initial_snapshot.event_id,
            self.snapshots[-1].event_id if self.snapshots else "",
        )
        if self._index_sig == sig:
            return
        snap_map: dict[str, StateSnapshot] = {self.initial_snapshot.event_id: self.initial_snapshot}
        pos_map: dict[str, int] = {self.initial_snapshot.event_id: 0}
        for i, snap in enumerate(self.snapshots, start=1):
            snap_map[snap.event_id] = snap
            pos_map[snap.event_id] = i
        self._snap_by_event_id = snap_map
        self._pos_by_event_id = pos_map
        self._index_sig = sig

    def complete_timeline(self) -> list[StateSnapshot]:
        """Return ordered timeline beginning with initial_snapshot followed by post-event snapshots."""
        return [self.initial_snapshot, *self.snapshots]

    def position_of(self, event_id: str) -> int | None:
        """Return 0-based position in complete_timeline() in O(1), or None if absent."""
        self._ensure_indexes()
        return self._pos_by_event_id.get(event_id)

    def state_before(self, event_id: str) -> StateSnapshot | None:
        """Return the snapshot immediately preceding event_id in O(1), or None if not found."""
        self._ensure_indexes()
        pos = self._pos_by_event_id.get(event_id)
        if pos is None:
            return None
        if pos <= 1:
            return self.initial_snapshot
        return self.snapshots[pos - 2]

    def state_after(self, event_id: str) -> StateSnapshot | None:
        """Return the snapshot immediately after event_id in O(1), or None if not found."""
        self._ensure_indexes()
        if event_id == self.initial_snapshot.event_id:
            return None
        return self._snap_by_event_id.get(event_id)

    def state_at(self, event_id: str) -> StateSnapshot | None:
        """Return the snapshot matching event_id (including initial_snapshot) in O(1)."""
        self._ensure_indexes()
        return self._snap_by_event_id.get(event_id)

    def final_competitive_state(self) -> StateSnapshot:
        """Return the final competitive snapshot (at or before round_decided)."""
        for s in self.snapshots:
            if s.round_decided:
                return s
        return self.snapshots[-1] if self.snapshots else self.initial_snapshot

    def largest_verified_advantage(self, team_id: str) -> AdvantagePeak | None:
        """Return the peak surviving-player advantage held by team_id while round was unresolved and reliable."""
        if team_id not in (self.team_a_id, self.team_b_id):
            return None

        best: AdvantagePeak | None = None
        for snap in (self.initial_snapshot, *self.snapshots):
            if snap.round_decided or snap.state_quality != StateQuality.RELIABLE:
                continue
            if snap.team_a_surviving_count is None or snap.team_b_surviving_count is None:
                continue
            if team_id == self.team_a_id:
                own, opp = snap.team_a_surviving_count, snap.team_b_surviving_count
            else:
                own, opp = snap.team_b_surviving_count, snap.team_a_surviving_count
            diff = own - opp
            if diff > 0 and (best is None or diff > best.advantage):
                best = AdvantagePeak(
                    team_id=team_id,
                    advantage=diff,
                    snapshot_event_id=snap.event_id,
                    sequence_index=snap.sequence_index,
                    team_surviving=own,
                    opponent_surviving=opp,
                )
        return best

    def uncertainty_intervals(self) -> list[UncertaintyInterval]:
        """Return contiguous intervals where snapshot state_quality was not RELIABLE."""
        intervals: list[UncertaintyInterval] = []
        current_start: int | None = None
        current_end: int | None = None
        reasons: list[str] = []

        for snap in (self.initial_snapshot, *self.snapshots):
            if snap.state_quality != StateQuality.RELIABLE:
                if current_start is None:
                    current_start = snap.sequence_index
                current_end = snap.sequence_index
                for issue in snap.data_quality_issues:
                    if issue.issue_code not in reasons:
                        reasons.append(issue.issue_code)
            elif current_start is not None and current_end is not None:
                intervals.append(
                    UncertaintyInterval(
                        start_sequence_index=current_start,
                        end_sequence_index=current_end,
                        reasons=reasons,
                    )
                )
                current_start = None
                current_end = None
                reasons = []

        if current_start is not None and current_end is not None:
            intervals.append(
                UncertaintyInterval(
                    start_sequence_index=current_start,
                    end_sequence_index=current_end,
                    reasons=reasons,
                )
            )
        return intervals
