"""Deterministic Insight Quality Gate validating factual relationships inside selected evidence."""

from __future__ import annotations

from app.schemas.capabilities import CapabilityStatus
from app.schemas.facts import FactType
from app.schemas.insights import EvidencePackage, InsightQuality
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification, TriggerType


def evaluate_insight_quality(
    canonical_round: Round,
    *,
    classification: RoundClassification,
    primary_trigger: TriggerType | None,
    evidence: EvidencePackage | None,
) -> tuple[InsightQuality, str, bool]:
    """Classify whether verified selected_evidence supports a meaningful explanation.

    Evaluates strictly ``evidence.selected_facts`` (never hidden unselected facts)
    and verifies team attribution, chronology, and causal relevance rather than mere tag presence.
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
            "No integrity-verified evidence facts available for triggered upset; abstain.",
            False,
        )

    if evidence.integrity_summary is not None and (
        not evidence.integrity_summary.verified_single_round_scope
        or not evidence.integrity_summary.verified_no_post_decision_events
        or not evidence.integrity_summary.verified_no_future_round_references
    ):
        return (
            InsightQuality.INSUFFICIENT_DATA,
            "Selected evidence failed round-scope or provenance integrity checks; abstain.",
            False,
        )

    winner_tid = canonical_round.winner_team_id
    if not winner_tid:
        return (
            InsightQuality.INSUFFICIENT_DATA,
            "Missing verified winning team identity; abstain.",
            False,
        )

    selected = evidence.selected_facts
    event_seq = {ev.event_id: ev.sequence_index for ev in canonical_round.events}
    caps = canonical_round.capabilities

    def _event_seqs(fact_event_ids: list[str]) -> list[int]:
        return [event_seq[eid] for eid in fact_event_ids if eid in event_seq]

    mechanism_reasons: list[str] = []

    if primary_trigger == TriggerType.ADVANTAGE_REVERSAL:
        peak_fact = next(
            (
                f
                for f in selected
                if f.fact_type == FactType.ADVANTAGE_PEAK
                and f.payload.winning_team_id == winner_tid  # type: ignore[union-attr]
            ),
            None,
        )
        if peak_fact is not None:
            peak_seqs = _event_seqs(peak_fact.supporting_event_ids)
            earliest_deficit_seq = min(peak_seqs) if peak_seqs else None
            deficit_margin = peak_fact.payload.advantage_margin  # type: ignore[union-attr]

            # Winner unanswered sequence must occur AFTER the earliest qualifying deficit state.
            winner_reversal_runs = [
                f
                for f in selected
                if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE
                and f.payload.team_id == winner_tid  # type: ignore[union-attr]
                and (
                    earliest_deficit_seq is None
                    or max(_event_seqs(f.supporting_event_ids) or [-1]) > earliest_deficit_seq
                )
            ]
            parity_fact = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.PARITY_RESTORED
                    and f.subject_team_id == winner_tid
                    and (
                        earliest_deficit_seq is None
                        or min(_event_seqs(f.supporting_event_ids) or [999999]) > earliest_deficit_seq
                    )
                ),
                None,
            )
            transfer_fact = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.ADVANTAGE_TRANSFERRED
                    and f.payload.winning_team_id == winner_tid  # type: ignore[union-attr]
                    and (
                        earliest_deficit_seq is None
                        or min(_event_seqs(f.supporting_event_ids) or [999999]) > earliest_deficit_seq
                    )
                ),
                None,
            )
            obj_against_nums = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.OBJECTIVE_WIN_AGAINST_NUMBERS
                    and f.subject_team_id == winner_tid
                ),
                None,
            )
            revive_contrib = [
                f
                for f in selected
                if f.fact_type == FactType.RESURRECTION_IMPACT
                and f.subject_team_id == winner_tid
                and (
                    earliest_deficit_seq is None
                    or max(_event_seqs(f.supporting_event_ids) or [-1]) > earliest_deficit_seq
                )
                and (
                    f.payload.subsequent_kills_by_revived_player > 0  # type: ignore[union-attr]
                    or f.payload.subsequent_spike_plant_by_revived_player  # type: ignore[union-attr]
                    or f.payload.subsequent_defuse_action_by_revived_player  # type: ignore[union-attr]
                )
            ]

            if winner_reversal_runs and (parity_fact or transfer_fact):
                top_run = max(winner_reversal_runs, key=lambda r: r.payload.elimination_count)  # type: ignore[union-attr]
                mechanism_reasons.append(
                    f"winning team erased {deficit_margin}-player deficit via "
                    f"{top_run.payload.elimination_count}-kill unanswered run and restored/flipped advantage"  # type: ignore[union-attr]
                )
            elif winner_reversal_runs and any(
                k_seq > (earliest_deficit_seq or -1)
                for r in winner_reversal_runs
                for k_seq in _event_seqs(r.supporting_event_ids)
            ):
                # Materially reduced deficit via winner eliminations after falling behind
                top_run = max(winner_reversal_runs, key=lambda r: r.payload.elimination_count)  # type: ignore[union-attr]
                if parity_fact or transfer_fact or top_run.payload.elimination_count >= deficit_margin:  # type: ignore[union-attr]
                    mechanism_reasons.append(
                        f"winning team answered {deficit_margin}-player deficit with "
                        f"{top_run.payload.elimination_count} post-deficit eliminations"  # type: ignore[union-attr]
                    )
            if obj_against_nums is not None:
                mechanism_reasons.append(
                    f"winning team converted {obj_against_nums.payload.ending_reason or 'objective'} while trailing in survivors"  # type: ignore[union-attr]
                )
            if revive_contrib and (parity_fact or transfer_fact or winner_reversal_runs):
                mechanism_reasons.append(
                    "post-resurrection teammate contribution helped overturn numerical deficit"
                )

    elif primary_trigger == TriggerType.CLUTCH:
        clutch_fact = next(
            (
                f
                for f in selected
                if f.fact_type == FactType.CLUTCH_PERFORMANCE
                and f.payload.winning_team_id == winner_tid  # type: ignore[union-attr]
            ),
            None,
        )
        if clutch_fact is not None:
            cp = clutch_fact.payload
            clutch_start_seqs = _event_seqs(clutch_fact.supporting_state_ids)
            clutch_start_seq = min(clutch_start_seqs) if clutch_start_seqs else None
            clutch_event_set = set(clutch_fact.supporting_event_ids)

            obj_res = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.OBJECTIVE_RESOLUTION
                    and f.subject_team_id == winner_tid
                    and f.payload.objective_status in ("DEFUSED", "DETONATED")  # type: ignore[union-attr]
                ),
                None,
            )
            winner_clutch_runs = [
                f
                for f in selected
                if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE
                and f.payload.team_id == winner_tid  # type: ignore[union-attr]
                and (
                    set(f.supporting_event_ids) & clutch_event_set
                    or (
                        clutch_start_seq is not None
                        and max(_event_seqs(f.supporting_event_ids) or [-1]) > clutch_start_seq
                    )
                )
            ]
            clutch_multikill = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.PLAYER_MULTI_KILL
                    and f.payload.player_id == cp.clutch_player_id  # type: ignore[union-attr]
                    and (
                        set(f.supporting_event_ids) & clutch_event_set
                        or (
                            clutch_start_seq is not None
                            and max(_event_seqs(f.supporting_event_ids) or [-1]) > clutch_start_seq
                        )
                    )
                ),
                None,
            )

            if cp.subsequent_clutch_player_kills > 0 and obj_res is not None:  # type: ignore[union-attr]
                mechanism_reasons.append(
                    f"1v{cp.initial_opponent_count} clutch ({cp.subsequent_clutch_player_kills} post-clutch kills) "  # type: ignore[union-attr]
                    f"combined with {obj_res.payload.objective_status} resolution"  # type: ignore[union-attr]
                )
            elif cp.subsequent_clutch_player_kills >= 2 and (winner_clutch_runs or clutch_multikill):  # type: ignore[union-attr]
                mechanism_reasons.append(
                    f"1v{cp.initial_opponent_count} multi-kill clutch sequence ({cp.subsequent_clutch_player_kills} kills)"  # type: ignore[union-attr]
                )
            elif cp.objective_interaction_count > 0 and obj_res is not None:  # type: ignore[union-attr]
                mechanism_reasons.append(
                    f"1v{cp.initial_opponent_count} objective-driven clutch ({obj_res.payload.objective_status})"  # type: ignore[union-attr]
                )
            elif clutch_fact.derivation_method == "explicit_source_clutch_notable":
                if obj_res is not None:
                    mechanism_reasons.append(
                        f"1v{cp.initial_opponent_count} clutch notable paired with {obj_res.payload.objective_status} resolution"  # type: ignore[union-attr]
                    )
                elif any(
                    f.fact_type == FactType.EQUIPMENT_DISPARITY
                    and f.payload.winning_team_id == winner_tid  # type: ignore[union-attr]
                    and f.payload.winner_equipment_value < f.payload.loser_equipment_value  # type: ignore[union-attr]
                    for f in selected
                ):
                    mechanism_reasons.append(
                        f"1v{cp.initial_opponent_count} clutch notable paired with verified team equipment disparity"
                    )
                elif any(
                    f.fact_type == FactType.PLAYER_MULTI_KILL
                    and f.payload.player_id == cp.clutch_player_id  # type: ignore[union-attr]
                    for f in selected
                ):
                    mechanism_reasons.append(
                        f"1v{cp.initial_opponent_count} clutch notable paired with matching player multi-kill"
                    )

    elif primary_trigger == TriggerType.ECONOMY_UPSET:
        disparity_fact = next(
            (
                f
                for f in selected
                if f.fact_type == FactType.EQUIPMENT_DISPARITY
                and f.payload.winning_team_id == winner_tid  # type: ignore[union-attr]
                and f.payload.winner_equipment_value < f.payload.loser_equipment_value  # type: ignore[union-attr]
            ),
            None,
        )
        if disparity_fact is not None:
            under_weapons = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS
                    and f.payload.team_id == winner_tid  # type: ignore[union-attr]
                ),
                None,
            )
            obj_res = next(
                (
                    f
                    for f in selected
                    if f.fact_type == FactType.OBJECTIVE_RESOLUTION
                    and f.subject_team_id == winner_tid
                    and f.payload.objective_status in ("DEFUSED", "DETONATED")  # type: ignore[union-attr]
                ),
                None,
            )
            winner_runs = [
                f
                for f in selected
                if f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE
                and f.payload.team_id == winner_tid  # type: ignore[union-attr]
            ]

            if under_weapons is not None:
                uw = under_weapons.payload
                priced_kills = uw.verified_priced_kill_count  # type: ignore[union-attr]
                if priced_kills >= 1 and (obj_res is not None or winner_runs):
                    mechanism_reasons.append(
                        f"{priced_kills} verified priced weapon elimination(s) under {disparity_fact.payload.equipment_ratio}x equipment ratio paired with objective/run conversion"  # type: ignore[union-attr]
                    )
                elif priced_kills >= 1:
                    mechanism_reasons.append(
                        f"{priced_kills} verified priced weapon elimination(s) under team equipment disparity"
                    )
                elif len(uw.kill_weapons) >= 2 and obj_res is not None:  # type: ignore[union-attr]
                    mechanism_reasons.append(
                        f"{len(uw.kill_weapons)} eliminations (weapon pricing incomplete) paired with {obj_res.payload.objective_status}"  # type: ignore[union-attr]
                    )
            elif obj_res is not None and (
                obj_res.payload.objective_status == "DEFUSED"  # type: ignore[union-attr]
                or (
                    obj_res.payload.objective_status == "DETONATED"  # type: ignore[union-attr]
                    and winner_tid == canonical_round.attacking_team_id
                )
            ):
                mechanism_reasons.append(
                    f"under-equipped objective resolution ({obj_res.payload.objective_status}) against stronger buy"  # type: ignore[union-attr]
                )
            elif any(
                f.fact_type == FactType.CLUTCH_PERFORMANCE and f.subject_team_id == winner_tid
                for f in selected
            ):
                mechanism_reasons.append("under-equipped round win paired with verified clutch notable")
            elif any(
                f.fact_type == FactType.PLAYER_MULTI_KILL and f.subject_team_id == winner_tid
                for f in selected
            ):
                mechanism_reasons.append("under-equipped round win paired with verified winner multi-kill notable")

    if not mechanism_reasons:
        return (
            InsightQuality.OUTCOME_ONLY,
            f"Selected evidence for {primary_trigger.value} lacks a verified causal relationship explaining how {winner_tid} won; suppress.",
            False,
        )

    limited_reasons: list[str] = []
    if caps.reliable_timestamps != CapabilityStatus.VERIFIED:
        limited_reasons.append("reliable_timestamps partial/unavailable")
    if caps.kill_weapons != CapabilityStatus.VERIFIED:
        limited_reasons.append("some kill weapons unresolved")
    if (
        primary_trigger == TriggerType.ECONOMY_UPSET
        and caps.starting_team_equipment_values == CapabilityStatus.PARTIAL
    ):
        limited_reasons.append("partial damaged-armor valuation")

    if limited_reasons:
        return (
            InsightQuality.LIMITED_EVIDENCE,
            f"Verified relationship ({'; '.join(mechanism_reasons)}), qualified by: {', '.join(limited_reasons)}.",
            True,
        )

    return (
        InsightQuality.MEANINGFUL_INSIGHT,
        f"Verified contextual relationships: {'; '.join(mechanism_reasons)}.",
        True,
    )
