"""Deterministic Insight Quality Gate separating detection from explanation value."""

from __future__ import annotations

from app.schemas.capabilities import CapabilityStatus
from app.schemas.facts import ContextualFact
from app.schemas.insights import EvidencePackage, InsightQuality
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification, TriggerType


def evaluate_insight_quality(
    canonical_round: Round,
    *,
    classification: RoundClassification,
    primary_trigger: TriggerType | None,
    evidence: EvidencePackage | None,
    all_facts: list[ContextualFact],
) -> tuple[InsightQuality, str, bool]:
    """Classify whether verified evidence supports a meaningful fan explanation.

    Returns (InsightQuality, transparent_reason, eligible_for_ai_explanation).
    Never equates raw fact count with explanatory value.
    """
    if classification == RoundClassification.NORMAL:
        return (
            InsightQuality.OUTCOME_ONLY,
            "Normal round: remain silent without unsolicited AI explanation.",
            False,
        )

    if classification == RoundClassification.INDETERMINATE or primary_trigger is None:
        return (
            InsightQuality.INSUFFICIENT_DATA,
            "Round classification indeterminate due to missing or unreliable trigger inputs; abstain.",
            False,
        )

    if evidence is None or not evidence.selected_facts:
        return (
            InsightQuality.INSUFFICIENT_DATA,
            "No verified supporting facts available for triggered upset; abstain.",
            False,
        )

    fact_types = {f.fact_type for f in evidence.selected_facts} | {f.fact_type for f in all_facts}
    caps = canonical_round.capabilities

    has_unanswered = "UNANSWERED_ELIMINATION_SEQUENCE" in fact_types
    has_parity_or_transfer = bool({"PARITY_RESTORED", "ADVANTAGE_TRANSFERRED"} & fact_types)
    has_obj_context = bool(
        {"SPIKE_PLANT_CONTEXT", "OBJECTIVE_RESOLUTION", "OBJECTIVE_WIN_AGAINST_NUMBERS"} & fact_types
    )
    has_under_weapons = "UNDER_EQUIPPED_KILL_WEAPONS" in fact_types
    has_weapon_change = "OBSERVED_WEAPON_CHANGE" in fact_types
    has_multikill = "PLAYER_MULTI_KILL" in fact_types
    has_res_contribution = any(
        f.fact_type == "RESURRECTION_IMPACT"
        and (
            f.typed_values.get("subsequent_kills_by_revived_player", 0) > 0
            or f.typed_values.get("subsequent_spike_plant_by_revived_player")
            or f.typed_values.get("subsequent_defuse_action_by_revived_player")
        )
        for f in all_facts
    )

    mechanism_reasons: list[str] = []
    if primary_trigger == TriggerType.ADVANTAGE_REVERSAL:
        if has_unanswered:
            mechanism_reasons.append("unanswered elimination sequence erasing numerical deficit")
        if has_obj_context and ("OBJECTIVE_WIN_AGAINST_NUMBERS" in fact_types or has_parity_or_transfer):
            mechanism_reasons.append("objective/parity turning-point context")
        if has_res_contribution:
            mechanism_reasons.append("post-resurrection player contribution")
        if has_multikill and has_parity_or_transfer:
            mechanism_reasons.append("individual multi-kill driving parity restoration")

    elif primary_trigger == TriggerType.CLUTCH:
        clutch_fact = next((f for f in all_facts if f.fact_type == "CLUTCH_PERFORMANCE"), None)
        clutch_kills = clutch_fact.typed_values.get("subsequent_clutch_player_kills", 0) if clutch_fact else 0
        if has_obj_context and (clutch_kills > 0 or has_unanswered or has_res_contribution):
            mechanism_reasons.append("clutch actions paired with post-plant/defuse objective context")
        elif clutch_kills >= 2 and (has_unanswered or has_multikill):
            mechanism_reasons.append("multi-kill clutch sequence")
        elif has_obj_context and clutch_fact and clutch_fact.typed_values.get("objective_interaction_count", 0) > 0:
            mechanism_reasons.append("objective-driven clutch resolution")

    elif primary_trigger == TriggerType.ECONOMY_UPSET:
        if has_under_weapons and (has_obj_context or has_unanswered or has_weapon_change or has_multikill):
            mechanism_reasons.append("lower-priced kill weapons paired with objective/sequence context")
        elif has_under_weapons:
            mechanism_reasons.append("verified lower-priced weapon eliminations")
        elif has_obj_context:
            mechanism_reasons.append("objective execution overcoming equipment deficit")

    if not mechanism_reasons:
        return (
            InsightQuality.OUTCOME_ONLY,
            f"Only trigger/outcome facts present for {primary_trigger.value} without a verified contextual mechanism; suppress.",
            False,
        )

    # Check if key supporting dimensions are degraded/partial.
    limited_reasons: list[str] = []
    if caps.reliable_timestamps != CapabilityStatus.VERIFIED:
        limited_reasons.append("timestamps partial/unavailable")
    if caps.kill_weapons != CapabilityStatus.VERIFIED:
        limited_reasons.append("some kill weapons unresolved")
    if primary_trigger == TriggerType.ECONOMY_UPSET and caps.starting_team_equipment_values == CapabilityStatus.PARTIAL:
        limited_reasons.append("partial damaged-armor valuation")

    if limited_reasons:
        return (
            InsightQuality.LIMITED_EVIDENCE,
            f"Supported mechanism ({'; '.join(mechanism_reasons)}), qualified by: {', '.join(limited_reasons)}.",
            True,
        )

    return (
        InsightQuality.MEANINGFUL_INSIGHT,
        f"Meaningful contextual relationships verified: {'; '.join(mechanism_reasons)}.",
        True,
    )
