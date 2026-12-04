"""Unit tests for LifeStateTracker finite-state transitions."""

from __future__ import annotations

from app.engine.life_state import LifeStateTracker
from app.schemas.events import CanonicalEventType, Event
from app.schemas.state import PlayerLifeState, StateQuality


def _ev(idx: int, etype: CanonicalEventType, target: str | None = None, actor: str | None = None) -> Event:
    return Event(
        event_id=f"ev:{idx}",
        round_id="r:1",
        sequence_index=idx,
        event_type=etype,
        target_player_id=target,
        actor_player_id=actor,
        source_event_type=etype.value,
        source_reference=f"test#{idx}",
    )


def _tracker() -> LifeStateTracker:
    pt = {f"a{i}": "team_a" for i in range(1, 6)}
    pt.update({f"b{i}": "team_b" for i in range(1, 6)})
    return LifeStateTracker(team_a_id="team_a", team_b_id="team_b", player_teams=pt)


def test_standard_kill_and_duplicate_kill_protection() -> None:
    t = _tracker()
    assert t.counts() == (5, 5, 5, 5, 0)
    issues = t.apply_event(_ev(0, CanonicalEventType.KILL, target="b1", actor="a1"), 1)
    assert issues == []
    assert t.counts() == (5, 4, 5, 4, 1)

    dup_issues = t.apply_event(_ev(1, CanonicalEventType.KILL, target="b1", actor="a2"), 1)
    assert [i.issue_code for i in dup_issues] == ["DUPLICATE_KILL"]
    assert t.quality == StateQuality.UNCERTAIN
    assert t.counts() == (5, 4, 5, 4, 1)


def test_sage_resurrection_and_kill_after_resurrection() -> None:
    t = _tracker()
    t.apply_event(_ev(0, CanonicalEventType.KILL, target="a2", actor="b1"), 20)
    assert t.counts() == (4, 5, 4, 5, -1)

    # Actor a1 (Sage) revives target a2 (Derke).
    rev_issues = t.apply_event(_ev(1, CanonicalEventType.PLAYER_REVIVED, target="a2", actor="a1"), 20)
    assert rev_issues == []
    assert t.states["a2"] == PlayerLifeState.ALIVE
    assert t.counts() == (5, 5, 5, 5, 0)

    # Resurrected player can be legitimately eliminated again.
    k2_issues = t.apply_event(_ev(2, CanonicalEventType.KILL, target="a2", actor="b2"), 20)
    assert k2_issues == []
    assert t.counts() == (4, 5, 4, 5, -1)

    # Reviving an already alive player triggers AMBIGUOUS_REVIVAL.
    bad_rev = t.apply_event(_ev(3, CanonicalEventType.PLAYER_REVIVED, target="a3", actor="a1"), 20)
    assert [i.issue_code for i in bad_rev] == ["AMBIGUOUS_REVIVAL"]
    assert t.quality == StateQuality.UNCERTAIN


def test_kayo_downed_recovered_and_ambiguous_states() -> None:
    t = _tracker()
    d_issues = t.apply_event(_ev(0, CanonicalEventType.PLAYER_DOWNED, target="b1", actor="a1"), 7)
    assert d_issues == []
    assert t.states["b1"] == PlayerLifeState.DOWNED
    # Surviving count includes downed player (5), while active combat-capable count drops to 4.
    assert t.counts() == (5, 5, 5, 4, 0)

    r_issues = t.apply_event(_ev(1, CanonicalEventType.PLAYER_RECOVERED, target="b1", actor="b2"), 7)
    assert r_issues == []
    assert t.states["b1"] == PlayerLifeState.ALIVE
    assert t.counts() == (5, 5, 5, 5, 0)

    # Recovering a player who wasn't DOWNED flags INVALID_STATE_TRANSITION.
    bad_rec = t.apply_event(_ev(2, CanonicalEventType.PLAYER_RECOVERED, target="b2", actor="b3"), 7)
    assert [i.issue_code for i in bad_rec] == ["INVALID_STATE_TRANSITION"]
    assert t.quality == StateQuality.UNCERTAIN


def test_unknown_player_degrades_counts_to_none() -> None:
    t = _tracker()
    t.mark_player_unknown("a1")
    assert t.quality == StateQuality.UNCERTAIN
    assert t.counts() == (None, None, None, None, None)

    unk_kill = t.apply_event(_ev(0, CanonicalEventType.KILL, target="missing_id", actor="b1"), 1)
    assert [i.issue_code for i in unk_kill] == ["UNKNOWN_PLAYER"]
