"""Finite-state machine for player life-state transitions (ALIVE, DOWNED, ELIMINATED, UNKNOWN)."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.capabilities import DataQualityIssue, IssueSeverity
from app.schemas.events import CanonicalEventType, Event
from app.schemas.state import PlayerLifeState, StateQuality


@dataclass
class LifeStateTracker:
    """Tracks per-player life states and team surviving/active counts conservatively."""

    team_a_id: str
    team_b_id: str
    player_teams: dict[str, str]
    states: dict[str, PlayerLifeState] = field(init=False)
    quality: StateQuality = StateQuality.RELIABLE

    def __post_init__(self) -> None:
        self.states = {pid: PlayerLifeState.ALIVE for pid in sorted(self.player_teams)}

    def apply_event(self, event: Event, round_number: int) -> list[DataQualityIssue]:
        """Apply a single competitive event and return any data-quality issues triggered."""
        issues: list[DataQualityIssue] = []

        if event.event_type == CanonicalEventType.KILL:
            target = event.target_player_id
            if not target or target not in self.states:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="UNKNOWN_PLAYER",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"KILL references unknown target player {target!r}",
                        affected_capabilities=["reliable_alive_states", "ordered_kills"],
                    )
                )
                return issues

            cur = self.states[target]
            if cur == PlayerLifeState.ELIMINATED:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="DUPLICATE_KILL",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"Player {target} eliminated again while already ELIMINATED",
                        affected_capabilities=["reliable_alive_states", "ordered_kills"],
                    )
                )
            elif cur == PlayerLifeState.UNKNOWN:
                self.states[target] = PlayerLifeState.ELIMINATED
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"Player {target} eliminated from UNKNOWN state",
                        affected_capabilities=["reliable_alive_states"],
                    )
                )
            else:
                self.states[target] = PlayerLifeState.ELIMINATED

        elif event.event_type == CanonicalEventType.PLAYER_REVIVED:
            target = event.target_player_id
            if not target or target not in self.states:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="AMBIGUOUS_REVIVAL",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"PLAYER_REVIVED references unknown target player {target!r}",
                        affected_capabilities=["reliable_alive_states", "resurrection_handling"],
                    )
                )
                return issues

            if self.states[target] != PlayerLifeState.ELIMINATED:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="AMBIGUOUS_REVIVAL",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"PLAYER_REVIVED target {target} was {self.states[target].value}, expected ELIMINATED",
                        affected_capabilities=["reliable_alive_states", "resurrection_handling"],
                    )
                )
            self.states[target] = PlayerLifeState.ALIVE

        elif event.event_type == CanonicalEventType.PLAYER_DOWNED:
            target = event.target_player_id
            if not target or target not in self.states:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="UNKNOWN_PLAYER",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"PLAYER_DOWNED references unknown target player {target!r}",
                        affected_capabilities=["reliable_alive_states", "temporary_life_state_handling"],
                    )
                )
                return issues

            if self.states[target] != PlayerLifeState.ALIVE:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"PLAYER_DOWNED target {target} was {self.states[target].value}, expected ALIVE",
                        affected_capabilities=["reliable_alive_states", "temporary_life_state_handling"],
                    )
                )
            else:
                self.states[target] = PlayerLifeState.DOWNED

        elif event.event_type == CanonicalEventType.PLAYER_RECOVERED:
            target = event.target_player_id
            if not target or target not in self.states:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="UNKNOWN_PLAYER",
                        severity=IssueSeverity.ERROR,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"PLAYER_RECOVERED references unknown target player {target!r}",
                        affected_capabilities=["reliable_alive_states", "temporary_life_state_handling"],
                    )
                )
                return issues

            if self.states[target] != PlayerLifeState.DOWNED:
                self.quality = StateQuality.UNCERTAIN
                issues.append(
                    DataQualityIssue(
                        issue_code="INVALID_STATE_TRANSITION",
                        severity=IssueSeverity.WARNING,
                        affected_round=round_number,
                        affected_event=event.event_id,
                        explanation=f"PLAYER_RECOVERED target {target} was {self.states[target].value}, expected DOWNED",
                        affected_capabilities=["reliable_alive_states", "temporary_life_state_handling"],
                    )
                )
            else:
                self.states[target] = PlayerLifeState.ALIVE

        return issues

    def mark_player_unknown(self, player_id: str) -> None:
        """Explicitly mark a player UNKNOWN and degrade tracker quality."""
        self.states[player_id] = PlayerLifeState.UNKNOWN
        self.quality = StateQuality.UNCERTAIN

    def counts(self) -> tuple[int | None, int | None, int | None, int | None, int | None]:
        """Return (team_a_surviving, team_b_surviving, team_a_active, team_b_active, advantage)."""
        if any(state == PlayerLifeState.UNKNOWN for state in self.states.values()):
            return None, None, None, None, None

        a_surv = 0
        b_surv = 0
        a_act = 0
        b_act = 0
        for pid, state in self.states.items():
            tid = self.player_teams.get(pid)
            is_active = state == PlayerLifeState.ALIVE
            is_surviving = state in (PlayerLifeState.ALIVE, PlayerLifeState.DOWNED)
            if tid == self.team_a_id:
                a_surv += int(is_surviving)
                a_act += int(is_active)
            elif tid == self.team_b_id:
                b_surv += int(is_surviving)
                b_act += int(is_active)
        return a_surv, b_surv, a_act, b_act, a_surv - b_surv

    def grouped_player_ids(self) -> tuple[list[str], list[str], list[str], list[str]]:
        """Return sorted lists of (alive, downed, eliminated, unknown) player IDs."""
        alive: list[str] = []
        downed: list[str] = []
        eliminated: list[str] = []
        unknown: list[str] = []
        for pid in sorted(self.states):
            st = self.states[pid]
            if st == PlayerLifeState.ALIVE:
                alive.append(pid)
            elif st == PlayerLifeState.DOWNED:
                downed.append(pid)
            elif st == PlayerLifeState.ELIMINATED:
                eliminated.append(pid)
            else:
                unknown.append(pid)
        return alive, downed, eliminated, unknown
