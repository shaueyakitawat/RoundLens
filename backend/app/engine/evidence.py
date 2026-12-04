"""Two-stage evidence selection with mandatory disambiguating context (max_evidence_facts preserved)."""

from __future__ import annotations

from app.schemas.facts import ContextualFact, FactType
from app.schemas.insights import EvidenceIntegritySummary, EvidencePackage
from app.schemas.round import Round
from app.schemas.triggers import TriggerEvaluationStatus, TriggerResult, TriggerType

from .trigger_config import TriggerConfig

PRIORITY_MAP: dict[TriggerType, dict[FactType, int]] = {
    TriggerType.ADVANTAGE_REVERSAL: {
        FactType.ADVANTAGE_PEAK: 1,
        FactType.UNANSWERED_ELIMINATION_SEQUENCE: 2,
        FactType.OBJECTIVE_WIN_AGAINST_NUMBERS: 3,
        FactType.PARITY_RESTORED: 4,
        FactType.ADVANTAGE_TRANSFERRED: 5,
        FactType.RESURRECTION_IMPACT: 6,
        FactType.OBJECTIVE_RESOLUTION: 7,
        FactType.SPIKE_PLANT_CONTEXT: 8,
        FactType.TEMPORARY_DOWNED_STATE: 9,
        FactType.PLAYER_MULTI_KILL: 10,
        FactType.OPENING_KILL: 11,
        FactType.EQUIPMENT_DISPARITY: 12,
        FactType.UNDER_EQUIPPED_KILL_WEAPONS: 13,
        FactType.OBSERVED_WEAPON_CHANGE: 14,
        FactType.CLUTCH_PERFORMANCE: 15,
    },
    TriggerType.CLUTCH: {
        FactType.CLUTCH_PERFORMANCE: 1,
        FactType.OBJECTIVE_RESOLUTION: 2,
        FactType.RESURRECTION_IMPACT: 3,
        FactType.TEMPORARY_DOWNED_STATE: 4,
        FactType.SPIKE_PLANT_CONTEXT: 5,
        FactType.UNANSWERED_ELIMINATION_SEQUENCE: 6,
        FactType.EQUIPMENT_DISPARITY: 7,
        FactType.UNDER_EQUIPPED_KILL_WEAPONS: 8,
        FactType.PLAYER_MULTI_KILL: 9,
        FactType.ADVANTAGE_PEAK: 10,
        FactType.OPENING_KILL: 11,
        FactType.OBSERVED_WEAPON_CHANGE: 12,
        FactType.PARITY_RESTORED: 13,
        FactType.ADVANTAGE_TRANSFERRED: 14,
        FactType.OBJECTIVE_WIN_AGAINST_NUMBERS: 15,
    },
    TriggerType.ECONOMY_UPSET: {
        FactType.EQUIPMENT_DISPARITY: 1,
        FactType.UNDER_EQUIPPED_KILL_WEAPONS: 2,
        FactType.OBJECTIVE_RESOLUTION: 3,
        FactType.UNANSWERED_ELIMINATION_SEQUENCE: 4,
        FactType.PLAYER_MULTI_KILL: 5,
        FactType.SPIKE_PLANT_CONTEXT: 6,
        FactType.OBSERVED_WEAPON_CHANGE: 7,
        FactType.CLUTCH_PERFORMANCE: 8,
        FactType.RESURRECTION_IMPACT: 9,
        FactType.TEMPORARY_DOWNED_STATE: 10,
        FactType.OPENING_KILL: 11,
        FactType.ADVANTAGE_PEAK: 12,
        FactType.PARITY_RESTORED: 13,
        FactType.ADVANTAGE_TRANSFERRED: 14,
        FactType.OBJECTIVE_WIN_AGAINST_NUMBERS: 15,
    },
}


def _select_mandatory_disambiguators(
    facts: list[ContextualFact],
    *,
    primary_trigger: TriggerType,
    triggered_set: set[TriggerType],
    winner_tid: str | None,
) -> list[ContextualFact]:
    """Identify mandatory disambiguating context before general relevance filling."""
    mandatory: list[ContextualFact] = []
    seen_ids: set[str] = set()

    def _add(fact: ContextualFact | None) -> None:
        if fact is not None and fact.fact_id not in seen_ids:
            seen_ids.add(fact.fact_id)
            mandatory.append(fact)

    # 1. Primary trigger core fact(s)
    if primary_trigger == TriggerType.CLUTCH:
        _add(next((f for f in facts if f.fact_type == FactType.CLUTCH_PERFORMANCE), None))
    elif primary_trigger == TriggerType.ADVANTAGE_REVERSAL:
        _add(next((f for f in facts if f.fact_type == FactType.ADVANTAGE_PEAK), None))
    elif primary_trigger == TriggerType.ECONOMY_UPSET:
        _add(next((f for f in facts if f.fact_type == FactType.EQUIPMENT_DISPARITY), None))
        _add(next((f for f in facts if f.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS), None))

    # 2. Mandatory disambiguating resurrection / temporary-state facts (winner or recovery-relevant)
    for f in facts:
        if f.fact_type == FactType.RESURRECTION_IMPACT and (
            f.subject_team_id == winner_tid or primary_trigger in (TriggerType.ADVANTAGE_REVERSAL, TriggerType.CLUTCH)
        ):
            _add(f)
        if f.fact_type == FactType.TEMPORARY_DOWNED_STATE and (
            f.subject_team_id == winner_tid or primary_trigger in (TriggerType.ADVANTAGE_REVERSAL, TriggerType.CLUTCH)
        ):
            _add(f)

    # 3. Objective resolution (guards against defuse-attempt vs completion & captures detonation/defuse win)
    _add(next((f for f in facts if f.fact_type == FactType.OBJECTIVE_RESOLUTION), None))
    _add(next((f for f in facts if f.fact_type == FactType.OBJECTIVE_WIN_AGAINST_NUMBERS), None))

    # 4. Secondary trigger anchors when multiple triggers fired
    if TriggerType.ECONOMY_UPSET in triggered_set and primary_trigger != TriggerType.ECONOMY_UPSET:
        _add(next((f for f in facts if f.fact_type == FactType.EQUIPMENT_DISPARITY), None))
        _add(next((f for f in facts if f.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS), None))
    if TriggerType.ADVANTAGE_REVERSAL in triggered_set and primary_trigger != TriggerType.ADVANTAGE_REVERSAL:
        _add(next((f for f in facts if f.fact_type == FactType.ADVANTAGE_PEAK), None))

    # 5. Initial-to-resulting state turning-point anchor for advantage reversal
    if primary_trigger == TriggerType.ADVANTAGE_REVERSAL:
        _add(next((f for f in facts if f.fact_type == FactType.PARITY_RESTORED), None))
        winner_runs = [
            f
            for f in facts
            if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE and f.subject_team_id == winner_tid
        ]
        if winner_runs:
            # Pick largest winning unanswered run cleanly instead of arbitrary first
            best_run = max(winner_runs, key=lambda rf: rf.payload.elimination_count)  # type: ignore[union-attr]
            _add(best_run)

    return mandatory


def select_evidence_package(
    canonical_round: Round,
    *,
    primary_trigger: TriggerType,
    facts: list[ContextualFact],
    trigger_results: list[TriggerResult],
    team_labels: dict[str, str],
    player_labels: dict[str, str],
    integrity_summary: EvidenceIntegritySummary | None = None,
    config: TriggerConfig | None = None,
) -> EvidencePackage:
    """Select up to max_evidence_facts prioritizing mandatory disambiguators then relevance."""
    cfg = config or TriggerConfig()
    ranks = PRIORITY_MAP[primary_trigger]
    winner_tid = canonical_round.winner_team_id
    triggered_set = {
        tr.trigger_type
        for tr in trigger_results
        if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED
    }

    mandatory = _select_mandatory_disambiguators(
        facts,
        primary_trigger=primary_trigger,
        triggered_set=triggered_set,
        winner_tid=winner_tid,
    )

    def sort_key(f: ContextualFact) -> tuple[int, int, str]:
        base_rank = ranks.get(f.fact_type, 99)
        if TriggerType.ECONOMY_UPSET in triggered_set and f.fact_type in (
            FactType.EQUIPMENT_DISPARITY,
            FactType.UNDER_EQUIPPED_KILL_WEAPONS,
        ):
            base_rank = min(base_rank, 3)
        if TriggerType.ADVANTAGE_REVERSAL in triggered_set and f.fact_type == FactType.ADVANTAGE_PEAK:
            base_rank = min(base_rank, 3)
        if (
            f.fact_type in (FactType.UNANSWERED_ELIMINATION_SEQUENCE, FactType.PLAYER_MULTI_KILL)
            and f.subject_team_id != winner_tid
        ):
            base_rank += 8
        team_bias = 0 if f.subject_team_id == winner_tid else 1
        return (base_rank, team_bias, f.fact_id)

    selected: list[ContextualFact] = []
    selected_ids: set[str] = set()
    seen_event_sigs: set[tuple[str, ...]] = set()

    for fact in mandatory:
        if len(selected) >= cfg.max_evidence_facts:
            break
        ev_sig = (fact.relevance_category.value, *sorted(fact.supporting_event_ids))
        if fact.supporting_event_ids and ev_sig in seen_event_sigs:
            continue
        if fact.supporting_event_ids:
            seen_event_sigs.add(ev_sig)
        selected.append(fact)
        selected_ids.add(fact.fact_id)

    for fact in sorted(facts, key=sort_key):
        if len(selected) >= cfg.max_evidence_facts:
            break
        if fact.fact_id in selected_ids:
            continue
        ev_sig = (fact.relevance_category.value, *sorted(fact.supporting_event_ids))
        if fact.supporting_event_ids and ev_sig in seen_event_sigs:
            continue
        if fact.supporting_event_ids:
            seen_event_sigs.add(ev_sig)
        selected.append(fact)
        selected_ids.add(fact.fact_id)

    limitations: list[str] = []
    for tr in trigger_results:
        for lim in tr.limitations:
            if lim not in limitations:
                limitations.append(lim)
    for fact in selected:
        for lim in fact.limitations:
            if lim not in limitations:
                limitations.append(lim)

    return EvidencePackage(
        round_id=canonical_round.round_id,
        primary_trigger=primary_trigger,
        selected_fact_ids=[f.fact_id for f in selected],
        selected_facts=selected,
        team_labels=dict(team_labels),
        player_labels=dict(player_labels),
        limitations=limitations,
        integrity_summary=integrity_summary,
    )
