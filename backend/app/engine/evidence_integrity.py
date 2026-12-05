"""Centralized evidence-integrity validator executed before quality gating and AI input."""

from __future__ import annotations

from app.schemas.capabilities import CapabilityStatus, DataCapability
from app.schemas.facts import (
    MANDATORY_CAPABILITIES_BY_FACT_TYPE,
    ContextualFact,
    EvidenceStatus,
    FactType,
)
from app.schemas.insights import EvidenceIntegritySummary
from app.schemas.round import Round
from app.schemas.state import RoundState

VALID_CAPABILITY_NAMES = set(DataCapability.model_fields.keys())


def _cap_verified_or_partial(status: CapabilityStatus) -> bool:
    return status in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL)


def _check_optional_field_capabilities(fact: ContextualFact, caps: DataCapability) -> list[str]:
    """Ensure optional populated fields do not claim values whose capability is not VERIFIED."""
    errors: list[str] = []
    p = fact.payload
    ts_ok = caps.reliable_timestamps == CapabilityStatus.VERIFIED
    wpn_ok = caps.kill_weapons == CapabilityStatus.VERIFIED
    wpn_partial_or_ok = _cap_verified_or_partial(caps.kill_weapons)

    if isinstance(p.fact_type, FactType):
        if p.fact_type == FactType.OPENING_KILL:
            if p.elapsed_seconds is not None and not ts_ok:
                errors.append("OPENING_KILL.elapsed_seconds set without VERIFIED reliable_timestamps.")
            if p.weapon_name is not None and not wpn_partial_or_ok:
                errors.append("OPENING_KILL.weapon_name set without kill_weapons capability.")
        elif p.fact_type == FactType.ADVANTAGE_PEAK:
            if p.elapsed_seconds is not None and not ts_ok:
                errors.append("ADVANTAGE_PEAK.elapsed_seconds set without VERIFIED reliable_timestamps.")
        elif p.fact_type == FactType.PARITY_RESTORED:
            if p.seconds_from_earliest_advantage is not None and not ts_ok:
                errors.append(
                    "PARITY_RESTORED.seconds_from_earliest_advantage set without VERIFIED reliable_timestamps."
                )
        elif p.fact_type == FactType.ADVANTAGE_TRANSFERRED:
            if p.elapsed_seconds is not None and not ts_ok:
                errors.append("ADVANTAGE_TRANSFERRED.elapsed_seconds set without VERIFIED reliable_timestamps.")
        elif p.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE:
            if (p.duration_seconds is not None or p.answering_kill_status is not None) and not ts_ok:
                errors.append(
                    "UNANSWERED_ELIMINATION_SEQUENCE timing populated without VERIFIED reliable_timestamps."
                )
        elif p.fact_type == FactType.PLAYER_MULTI_KILL:
            if p.span_seconds is not None and not ts_ok:
                errors.append("PLAYER_MULTI_KILL.span_seconds set without VERIFIED reliable_timestamps.")
        elif p.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS:
            if any(k.weapon_name is not None for k in p.kill_weapons) and not wpn_partial_or_ok:
                errors.append("UNDER_EQUIPPED_KILL_WEAPONS has weapon_name without kill_weapons support.")
            if p.verified_priced_kill_count > 0 and not (wpn_partial_or_ok and caps.starting_team_equipment_values in (CapabilityStatus.VERIFIED, CapabilityStatus.PARTIAL)):
                errors.append("UNDER_EQUIPPED_KILL_WEAPONS priced kills lack verified weapon/equipment capability.")
        elif p.fact_type == FactType.OBSERVED_WEAPON_CHANGE:
            if not wpn_ok and not wpn_partial_or_ok:
                errors.append("OBSERVED_WEAPON_CHANGE requires verified/partial kill_weapons.")
        elif p.fact_type == FactType.SPIKE_PLANT_CONTEXT:
            if p.elapsed_seconds is not None and not ts_ok:
                errors.append("SPIKE_PLANT_CONTEXT.elapsed_seconds set without VERIFIED reliable_timestamps.")
        elif p.fact_type == FactType.OBJECTIVE_RESOLUTION:
            if (
                p.plant_to_detonation_seconds is not None
                or p.plant_to_defuse_seconds is not None
                or p.estimated_seconds_remaining_at_final_defuse_start is not None
            ) and not ts_ok:
                errors.append("OBJECTIVE_RESOLUTION timings populated without VERIFIED reliable_timestamps.")
    return errors


def validate_facts_integrity(
    facts: list[ContextualFact],
    *,
    canonical_round: Round,
    round_state: RoundState,
    allowed_team_ids: set[str] | None = None,
) -> tuple[list[ContextualFact], EvidenceIntegritySummary]:
    """Validate every fact strictly against round scope, canonical events/states, and capabilities.

    Invalid facts are omitted and logged with structured rejection reasons before quality gating
    or AI serialization.
    """
    valid_facts: list[ContextualFact] = []
    rejected_reasons: dict[str, list[str]] = {}

    valid_event_ids = {ev.event_id: ev for ev in canonical_round.events}
    post_decision_ids = set(round_state.excluded_post_decision_event_ids)
    valid_state_ids = {snap.event_id for snap in round_state.complete_timeline()}
    caps = canonical_round.capabilities

    decided_seq = max(
        (ev.sequence_index for ev in canonical_round.events if ev.event_id in post_decision_ids),
        default=None,
    )
    min_post_seq = min(
        (ev.sequence_index for ev in canonical_round.events if ev.event_id in post_decision_ids),
        default=None,
    )

    all_single_round = True
    all_no_post_dec = True
    all_no_future = True
    all_caps_ok = True

    team_scope = allowed_team_ids or {
        tid for tid in (canonical_round.attacking_team_id, canonical_round.defending_team_id, round_state.team_a_id, round_state.team_b_id) if tid
    }

    for fact in facts:
        reasons: list[str] = []

        if fact.round_id != canonical_round.round_id:
            reasons.append(f"Round ID mismatch: {fact.round_id} != {canonical_round.round_id}")
            all_single_round = False

        if fact.evidence_status not in (EvidenceStatus.OBSERVED, EvidenceStatus.DERIVED):
            reasons.append(f"Disallowed evidence_status for deterministic evidence: {fact.evidence_status.value}")

        # Verify event provenance and absence of post-decision / future events
        for eid in fact.supporting_event_ids:
            if eid in post_decision_ids:
                reasons.append(f"Fact cites post-decision excluded event: {eid}")
                all_no_post_dec = False
                continue
            ev = valid_event_ids.get(eid)
            if ev is None:
                if f":{canonical_round.round_id}:" not in eid and not eid.startswith(f"ev:{canonical_round.round_id}"):
                    all_no_future = False
                reasons.append(f"Unresolvable supporting_event_id not in canonical round events: {eid}")
                continue
            if min_post_seq is not None and ev.sequence_index > min_post_seq and ev.event_id in post_decision_ids:
                reasons.append(f"Event {eid} occurs after round decision.")
                all_no_post_dec = False

        # Verify state provenance
        for sid in fact.supporting_state_ids:
            if sid not in valid_state_ids:
                reasons.append(f"Unresolvable supporting_state_id not in RoundState timeline: {sid}")

        # Verify supporting_data_paths belong strictly to current round
        for dp in fact.supporting_data_paths:
            if not dp.startswith(f"round:{canonical_round.round_id}."):
                reasons.append(f"Data path {dp!r} escapes current round scope {canonical_round.round_id!r}.")
                all_no_future = False

        # Verify subject_team_id belongs to this round's teams
        if fact.subject_team_id is not None and team_scope and fact.subject_team_id not in team_scope:
            reasons.append(f"Unknown subject_team_id {fact.subject_team_id!r} for round.")

        # Verify capability names exist cleanly (prevents silent mismatches like 'timestamps' vs 'reliable_timestamps')
        for cap_name in [*fact.required_capabilities, *fact.optional_capabilities_used]:
            if cap_name not in VALID_CAPABILITY_NAMES:
                reasons.append(f"Unknown capability identifier {cap_name!r} (not in DataCapability schema).")
                all_caps_ok = False

        # Verify mandatory capabilities for this FactType are VERIFIED (or PARTIAL where explicitly allowed)
        if fact.derivation_method == "explicit_source_clutch_notable" and fact.fact_type == FactType.CLUTCH_PERFORMANCE:
            mandatory: tuple[str, ...] = ("explicit_clutch_events", "verified_round_outcomes")
        elif fact.derivation_method == "explicit_source_multikill_notable" and fact.fact_type == FactType.PLAYER_MULTI_KILL:
            mandatory = ("explicit_clutch_events", "reliable_player_identities")
        elif (
            fact.derivation_method == "source_reported_team_loadout_comparison"
            and fact.fact_type == FactType.EQUIPMENT_DISPARITY
            and getattr(fact.payload, "valuation_method", None) == "SOURCE_LOADOUT_VALUE"
        ):
            mandatory = ("starting_team_equipment_values",)
        else:
            mandatory = MANDATORY_CAPABILITIES_BY_FACT_TYPE[fact.fact_type]

        for cap_name in mandatory:
            cap_val: CapabilityStatus = getattr(caps, cap_name)
            if cap_name == "starting_team_equipment_values" or (
                cap_name == "objective_events" and fact.derivation_method == "objective_round_outcome_only"
            ):
                if not _cap_verified_or_partial(cap_val):
                    reasons.append(f"Mandatory capability {cap_name} is {cap_val.value}.")
                    all_caps_ok = False
            elif cap_val != CapabilityStatus.VERIFIED:
                reasons.append(f"Mandatory capability {cap_name} is {cap_val.value} (VERIFIED required).")
                all_caps_ok = False

        # Verify declared required_capabilities & optional_capabilities_used
        for cap_name in fact.required_capabilities:
            if cap_name in VALID_CAPABILITY_NAMES:
                cap_val = getattr(caps, cap_name)
                allow_partial = cap_name in ("starting_team_equipment_values", "kill_weapons") or (
                    cap_name == "objective_events" and fact.derivation_method == "objective_round_outcome_only"
                )
                ok = _cap_verified_or_partial(cap_val) if allow_partial else (cap_val == CapabilityStatus.VERIFIED)
                if not ok:
                    reasons.append(f"Declared required capability {cap_name} is {cap_val.value}.")
                    all_caps_ok = False

        opt_errors = _check_optional_field_capabilities(fact, caps)
        if opt_errors:
            reasons.extend(opt_errors)
            all_caps_ok = False

        if reasons:
            rejected_reasons[fact.fact_id] = reasons
        else:
            valid_facts.append(fact)

    summary = EvidenceIntegritySummary(
        validated_fact_count=len(valid_facts),
        rejected_fact_count=len(rejected_reasons),
        rejected_reasons_by_fact_id=rejected_reasons,
        verified_single_round_scope=all_single_round,
        verified_no_post_decision_events=all_no_post_dec,
        verified_no_future_round_references=all_no_future,
        verified_capabilities_satisfied=all_caps_ok,
    )
    return valid_facts, summary
