"""Compact evidence selection for qualifying upset rounds (no future-round leakage)."""

from __future__ import annotations

from app.schemas.facts import ContextualFact
from app.schemas.insights import EvidencePackage
from app.schemas.round import Round
from app.schemas.triggers import TriggerEvaluationStatus, TriggerResult, TriggerType

from .trigger_config import TriggerConfig

# Trigger-specific priority rankings (lower score = higher priority).
PRIORITY_MAP: dict[TriggerType, dict[str, int]] = {
    TriggerType.ADVANTAGE_REVERSAL: {
        "ADVANTAGE_PEAK": 1,
        "UNANSWERED_ELIMINATION_SEQUENCE": 2,
        "OBJECTIVE_WIN_AGAINST_NUMBERS": 3,
        "PARITY_RESTORED": 4,
        "ADVANTAGE_TRANSFERRED": 5,
        "SPIKE_PLANT_CONTEXT": 6,
        "OBJECTIVE_RESOLUTION": 7,
        "PLAYER_MULTI_KILL": 8,
        "RESURRECTION_IMPACT": 9,
        "OPENING_KILL": 10,
        "EQUIPMENT_DISPARITY": 11,
        "UNDER_EQUIPPED_KILL_WEAPONS": 12,
        "OBSERVED_WEAPON_CHANGE": 13,
        "CLUTCH_PERFORMANCE": 14,
        "TEMPORARY_DOWNED_STATE": 15,
    },
    TriggerType.CLUTCH: {
        "CLUTCH_PERFORMANCE": 1,
        "OBJECTIVE_RESOLUTION": 2,
        "SPIKE_PLANT_CONTEXT": 3,
        "UNANSWERED_ELIMINATION_SEQUENCE": 4,
        "PLAYER_MULTI_KILL": 5,
        "EQUIPMENT_DISPARITY": 6,
        "UNDER_EQUIPPED_KILL_WEAPONS": 7,
        "RESURRECTION_IMPACT": 8,
        "ADVANTAGE_PEAK": 9,
        "OPENING_KILL": 10,
        "OBSERVED_WEAPON_CHANGE": 11,
        "PARITY_RESTORED": 12,
        "ADVANTAGE_TRANSFERRED": 13,
        "OBJECTIVE_WIN_AGAINST_NUMBERS": 14,
        "TEMPORARY_DOWNED_STATE": 15,
    },
    TriggerType.ECONOMY_UPSET: {
        "EQUIPMENT_DISPARITY": 1,
        "UNDER_EQUIPPED_KILL_WEAPONS": 2,
        "UNANSWERED_ELIMINATION_SEQUENCE": 3,
        "PLAYER_MULTI_KILL": 4,
        "SPIKE_PLANT_CONTEXT": 5,
        "OBJECTIVE_RESOLUTION": 6,
        "OBSERVED_WEAPON_CHANGE": 7,
        "CLUTCH_PERFORMANCE": 8,
        "OPENING_KILL": 9,
        "ADVANTAGE_PEAK": 10,
        "RESURRECTION_IMPACT": 11,
        "PARITY_RESTORED": 12,
        "ADVANTAGE_TRANSFERRED": 13,
        "OBJECTIVE_WIN_AGAINST_NUMBERS": 14,
        "TEMPORARY_DOWNED_STATE": 15,
    },
}


def select_evidence_package(
    canonical_round: Round,
    *,
    primary_trigger: TriggerType,
    facts: list[ContextualFact],
    trigger_results: list[TriggerResult],
    team_labels: dict[str, str],
    player_labels: dict[str, str],
    config: TriggerConfig | None = None,
) -> EvidencePackage:
    """Select up to max_evidence_facts non-redundant facts tailored to primary_trigger."""
    cfg = config or TriggerConfig()
    ranks = PRIORITY_MAP[primary_trigger]
    winner_tid = canonical_round.winner_team_id
    triggered_set = {
        tr.trigger_type
        for tr in trigger_results
        if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED
    }

    def sort_key(f: ContextualFact) -> tuple[int, int, str]:
        base_rank = ranks.get(f.fact_type, 99)
        # Boost complementary facts belonging to secondary triggered categories (e.g. CLUTCH + ECONOMY_UPSET).
        if TriggerType.ECONOMY_UPSET in triggered_set and f.fact_type in (
            "EQUIPMENT_DISPARITY",
            "UNDER_EQUIPPED_KILL_WEAPONS",
        ):
            base_rank = min(base_rank, 3)
        if TriggerType.ADVANTAGE_REVERSAL in triggered_set and f.fact_type == "ADVANTAGE_PEAK":
            base_rank = min(base_rank, 3)
        # Demote losing-team streak/multi-kill facts below core winning turning-point/objective facts.
        if f.fact_type in ("UNANSWERED_ELIMINATION_SEQUENCE", "PLAYER_MULTI_KILL") and f.subject_team_id != winner_tid:
            base_rank += 8
        team_bias = 0 if f.subject_team_id == winner_tid else 1
        return (base_rank, team_bias, f.fact_id)

    sorted_facts = sorted(facts, key=sort_key)

    selected: list[ContextualFact] = []
    seen_event_sigs: set[tuple[str, ...]] = set()
    for fact in sorted_facts:
        # Guard against selecting duplicate facts that cite the exact same event set in the same category.
        ev_sig = (fact.relevance_category.value, *sorted(fact.supporting_event_ids))
        if fact.supporting_event_ids and ev_sig in seen_event_sigs:
            continue
        if fact.supporting_event_ids:
            seen_event_sigs.add(ev_sig)
        selected.append(fact)
        if len(selected) >= cfg.max_evidence_facts:
            break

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
        future_round_excluded=True,
    )
