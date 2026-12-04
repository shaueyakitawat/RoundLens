"""Unit tests for ObjectiveStateTracker finite-state machine."""

from __future__ import annotations

from app.engine.objective_state import ObjectiveStateTracker
from app.schemas.events import CanonicalEventType, Event
from app.schemas.state import SpikeObjectiveState


def _ev(idx: int, etype: CanonicalEventType, elapsed: float = 10.0, cause: str | None = None) -> Event:
    return Event(
        event_id=f"ev:{idx}",
        round_id="r:1",
        sequence_index=idx,
        elapsed_seconds=elapsed,
        event_type=etype,
        source_event_type=etype.value,
        source_reference=f"test#{idx}",
        metadata={"cause": cause} if cause else {},
    )


def test_plant_defuse_checkpoint_vs_completed_defuse() -> None:
    obj = ObjectiveStateTracker()
    obj.apply_event(_ev(0, CanonicalEventType.SPIKE_PLANT_STARTED, 30.0), round_number=1, ending_reason=None, surviving_by_team={"a": 5, "b": 5})
    assert obj.status == SpikeObjectiveState.PLANTING

    obj.apply_event(_ev(1, CanonicalEventType.SPIKE_PLANT_STOPPED, 31.0), round_number=1, ending_reason=None, surviving_by_team={"a": 5, "b": 5})
    assert obj.status == SpikeObjectiveState.NOT_PLANTED

    obj.apply_event(_ev(2, CanonicalEventType.SPIKE_PLANTED, 40.0), round_number=1, ending_reason=None, surviving_by_team={"a": 3, "b": 2})
    assert obj.status == SpikeObjectiveState.PLANTED
    assert obj.plant_event_id == "ev:2"

    obj.apply_event(_ev(3, CanonicalEventType.SPIKE_DEFUSE_STARTED, 50.0), round_number=1, ending_reason=None, surviving_by_team={"a": 0, "b": 1})
    obj.apply_event(_ev(4, CanonicalEventType.SPIKE_DEFUSE_CHECKPOINT, 53.5), round_number=1, ending_reason=None, surviving_by_team={"a": 0, "b": 1})
    # Checkpoint must NOT be treated as DEFUSED.
    assert obj.status == SpikeObjectiveState.DEFUSING

    obj.apply_event(_ev(5, CanonicalEventType.SPIKE_DEFUSE_STOPPED, 54.0), round_number=1, ending_reason=None, surviving_by_team={"a": 0, "b": 1})
    assert obj.status == SpikeObjectiveState.PLANTED

    obj.apply_event(_ev(6, CanonicalEventType.SPIKE_DEFUSED, 60.0), round_number=1, ending_reason=None, surviving_by_team={"a": 0, "b": 1})
    assert obj.status == SpikeObjectiveState.DEFUSED
    assert obj.defused_elapsed_seconds == 60.0


def test_defender_elimination_win_does_not_infer_defused() -> None:
    obj = ObjectiveStateTracker()
    obj.apply_event(_ev(0, CanonicalEventType.SPIKE_PLANTED, 40.0), round_number=1, ending_reason="ELIMINATION", surviving_by_team={"a": 4, "b": 4})
    obj.apply_event(_ev(1, CanonicalEventType.ROUND_DECIDED, 60.0, cause="ELIMINATION"), round_number=1, ending_reason="ELIMINATION", surviving_by_team={"a": 0, "b": 2})
    assert obj.status == SpikeObjectiveState.PLANTED
    assert obj.objective_state_at_decision == SpikeObjectiveState.PLANTED


def test_detonation_and_missing_plant_error() -> None:
    obj = ObjectiveStateTracker()
    obj.apply_event(_ev(0, CanonicalEventType.SPIKE_PLANTED, 40.0), round_number=1, ending_reason="DETONATE", surviving_by_team={"a": 2, "b": 2})
    obj.apply_event(_ev(1, CanonicalEventType.SPIKE_DETONATED, 85.0), round_number=1, ending_reason="DETONATE", surviving_by_team={"a": 1, "b": 0})
    assert obj.status == SpikeObjectiveState.DETONATED

    bad_obj = ObjectiveStateTracker()
    issues = bad_obj.apply_event(_ev(0, CanonicalEventType.SPIKE_DEFUSED, 20.0), round_number=2, ending_reason="SPIKE_DEFUSE", surviving_by_team={"a": 5, "b": 5})
    assert bad_obj.status == SpikeObjectiveState.UNKNOWN
    assert [i.issue_code for i in issues] == ["INVALID_STATE_TRANSITION"]
