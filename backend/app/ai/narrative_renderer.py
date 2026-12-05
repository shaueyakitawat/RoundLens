"""Production deterministic narrative rendering for validated NarrativePlan and fallback paths."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.facts import FactType
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification

from .narrative_validation import (
    validate_production_narrative_plan,
    validate_rendered_production_explanation,
)
from .schemas import (
    LLMFactInput,
    LLMInputContract,
    NarrativePlan,
    NarrativeRelationshipType,
    NarrativeTemplateId,
)

NARRATIVE_RENDERER_VERSION = "5.0.0"


class RenderedNarrativeResult(BaseModel):
    """Rendered production headline, body, uncertainty notice, and cited supporting IDs."""

    model_config = ConfigDict(extra="forbid")

    headline: str | None = None
    explanation: str | None = None
    uncertainty_notice: str | None = None
    supporting_fact_ids: list[str] = Field(default_factory=list)
    supporting_event_ids: list[str] = Field(default_factory=list)
    abstained: bool = False
    validation_errors: list[str] = Field(default_factory=list)


def _team_label(contract: LLMInputContract, team_id: str | None) -> str | None:
    if not team_id:
        return None
    label = (contract.team_labels.get(team_id) or "").strip()
    if label:
        return label
    return team_id.removeprefix("team:")


def _player_label(contract: LLMInputContract, player_id: str | None) -> str | None:
    if not player_id:
        return None
    label = (contract.player_labels.get(player_id) or "").strip()
    if label:
        return label
    return player_id.removeprefix("player:")


def _collect_event_ids(facts: list[LLMFactInput]) -> list[str]:
    seen: list[str] = []
    for fact in facts:
        for eid in fact.supporting_event_ids:
            if eid and eid not in seen:
                seen.append(eid)
    return seen


def build_uncertainty_notice(
    contract: LLMInputContract,
    selected_facts: list[LLMFactInput],
) -> str | None:
    """Summarize verified evidence limitations or duel-weapon unavailability concisely without duplicates."""
    notices: list[str] = []

    def _add_unique(msg: str) -> None:
        clean = msg.strip().rstrip(".") + "."
        if clean not in notices and not any(clean[:-1] in existing for existing in notices):
            notices.append(clean)

    if contract.insight_quality == InsightQuality.LIMITED_EVIDENCE:
        for lim in contract.limitations:
            clean = lim.strip()
            if clean and not clean.startswith("UNVERIFIED_WEAPON:"):
                _add_unique(clean)
        if not notices:
            _add_unique("Telemetry for timing or kill weapons is incomplete.")

    for fact in selected_facts:
        if fact.fact_type == FactType.UNDER_EQUIPPED_KILL_WEAPONS:
            _add_unique("Individual opponent held weapons at the time of each duel are unavailable.")
            if getattr(fact.payload, "unknown_weapon_count", 0) > 0:
                _add_unique("At least one elimination weapon could not be resolved from GUID.")
        elif fact.fact_type == FactType.EQUIPMENT_DISPARITY:
            if getattr(fact.payload, "damaged_armor_uncertainty", False):
                _add_unique("Damaged armor above 25 shield is priced at nominal full armor value.")

    if not notices:
        return None
    return " ".join(notices)


def _find_fact(facts: list[LLMFactInput], fact_type: FactType, *, team_id: str | None = None) -> LLMFactInput | None:
    for f in facts:
        if f.fact_type == fact_type and (team_id is None or f.subject_team_id == team_id):
            return f
    if team_id is not None:
        return next((f for f in facts if f.fact_type == fact_type), None)
    return None


def _objective_phrase(obj_fact: LLMFactInput | None, *, include_plant: bool = False) -> str | None:
    if obj_fact is None:
        return None
    p = obj_fact.payload
    status = str(getattr(p, "objective_status", "")).upper()
    attempts = int(getattr(p, "defuse_attempts", 0) or 0)
    if status == "DEFUSED":
        return "completed the spike defuse"
    if status == "DETONATED":
        if attempts > 0:
            att_word = "attempt" if attempts == 1 else "attempts"
            return f"detonated the spike after {attempts} stopped defuse {att_word}"
        return "detonated the spike"
    if status in {"PLANTED", "DEFUSING", "STOPPED_BEFORE_PLANT"}:
        if attempts > 0:
            att_word = "attempt" if attempts == 1 else "attempts"
            return f"ended the round after {attempts} incomplete defuse {att_word}"
        if include_plant:
            return "planted the spike before closing out eliminations"
    return None


def _run_phrase(run_fact: LLMFactInput | None, winner: str) -> str | None:
    if run_fact is None:
        return None
    p = run_fact.payload
    cnt = int(getattr(p, "elimination_count", 0))
    dur = getattr(p, "duration_seconds", None)
    if dur is not None:
        return f"{winner} answered with {cnt} consecutive eliminations in {dur:.1f}s"
    return f"{winner} answered with {cnt} unanswered eliminations"


def _weapon_phrase(wpn_fact: LLMFactInput | None, winner: str) -> str | None:
    if wpn_fact is None:
        return None
    p = wpn_fact.payload
    total_kills = len(p.kill_weapons)  # type: ignore[union-attr]
    unknown_cnt = int(p.unknown_weapon_count)  # type: ignore[union-attr]
    weapons = sorted({e.weapon_name for e in p.kill_weapons if e.weapon_name})  # type: ignore[union-attr]
    if weapons and unknown_cnt == 0:
        return f"{winner} recorded {total_kills} {', '.join(weapons)} eliminations"
    if weapons:
        return f"{winner} recorded {total_kills} eliminations ({', '.join(weapons)}; partial weapon data)"
    return f"{winner} recorded {total_kills} eliminations (weapon data unavailable)"


def _compose_headline(
    contract: LLMInputContract,
    winner: str,
    selected: list[LLMFactInput],
    relationship_type: NarrativeRelationshipType,
    template_id: NarrativeTemplateId,
) -> str:
    rnd_num = contract.round_number
    adv = _team_label(contract, contract.losing_team_id)
    peak = _find_fact(selected, FactType.ADVANTAGE_PEAK)
    clutch = _find_fact(selected, FactType.CLUTCH_PERFORMANCE)
    obj = _find_fact(selected, FactType.OBJECTIVE_RESOLUTION)
    status = str(getattr(obj.payload, "objective_status", "")).upper() if obj else ""

    if template_id == NarrativeTemplateId.REVIVAL_REVERSAL or relationship_type == NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL:
        return f"{winner} reversed Round {rnd_num} deficit after revival"

    if template_id == NarrativeTemplateId.CLUTCH_OBJECTIVE_CONVERSION or (
        clutch is not None
        and (
            relationship_type in (NarrativeRelationshipType.OBJECTIVE_CLUTCH_SEQUENCE, NarrativeRelationshipType.MIXED_CONTEXT)
            or contract.primary_trigger and contract.primary_trigger.value == "CLUTCH"
        )
    ):
        opp = int(getattr(clutch.payload, "initial_opponent_count", 1)) if clutch else 1
        if status == "DEFUSED":
            return f"{winner} closed Round {rnd_num} via 1v{opp} defuse"
        if status == "DETONATED":
            return f"{winner} closed Round {rnd_num} via 1v{opp} detonation"
        return f"{winner} won Round {rnd_num} behind 1v{opp} clutch"

    if template_id == NarrativeTemplateId.ECONOMY_WEAPON_OBJECTIVE or relationship_type == NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION:
        return f"{winner} won Round {rnd_num} despite lower equipment buy"

    if peak is not None and adv:
        ls = getattr(peak.payload, "loser_surviving", None)
        ws = getattr(peak.payload, "winner_surviving", None)
        if ls is not None and ws is not None:
            return f"{winner} overturned {adv}'s {ls}v{ws} Round {rnd_num} lead"

    return f"{winner} overturned Round {rnd_num} deficit"


def _transfer_phrase(trans_fact: LLMFactInput | None, contract: LLMInputContract, winner: str) -> str | None:
    if trans_fact is None:
        return None
    p = trans_fact.payload
    who = _player_label(contract, getattr(p, "transferring_player_id", None)) or winner
    alive = getattr(p, "alive_after_transfer", {}) or {}
    w_tid = getattr(p, "winning_team_id", None) or contract.winning_team_id
    l_tid = getattr(p, "losing_team_id", None) or contract.losing_team_id
    if w_tid and l_tid and w_tid in alive and l_tid in alive:
        return f"{who} flipped the lead to {alive[w_tid]}v{alive[l_tid]}"
    return f"{who} flipped the player advantage"


def _build_candidate_bodies(
    contract: LLMInputContract,
    selected: list[LLMFactInput],
    relationship_type: NarrativeRelationshipType,
    template_id: NarrativeTemplateId,
) -> list[tuple[str, list[LLMFactInput]]]:
    """Generate ordered (body, rendered_facts) pairs matching exact cited facts."""
    winner = _team_label(contract, contract.winning_team_id) or "Winner"
    adv_team = _team_label(contract, contract.losing_team_id) or "the opponent"
    rnd_num = contract.round_number
    is_limited = contract.insight_quality == InsightQuality.LIMITED_EVIDENCE
    lim_suffix = " (limited telemetry)" if is_limited else ""

    peak = _find_fact(selected, FactType.ADVANTAGE_PEAK)
    rev = _find_fact(selected, FactType.RESURRECTION_IMPACT)
    clutch = _find_fact(selected, FactType.CLUTCH_PERFORMANCE)
    obj = _find_fact(selected, FactType.OBJECTIVE_RESOLUTION)
    disp = _find_fact(selected, FactType.EQUIPMENT_DISPARITY)
    wpn = _find_fact(selected, FactType.UNDER_EQUIPPED_KILL_WEAPONS)
    mk = _find_fact(selected, FactType.PLAYER_MULTI_KILL, team_id=contract.winning_team_id)
    run = _find_fact(selected, FactType.UNANSWERED_ELIMINATION_SEQUENCE, team_id=contract.winning_team_id)
    parity = _find_fact(selected, FactType.PARITY_RESTORED)
    trans = _find_fact(selected, FactType.ADVANTAGE_TRANSFERRED)

    def _dedup(facts_seq: list[LLMFactInput | None]) -> list[LLMFactInput]:
        out: list[LLMFactInput] = []
        seen: set[str] = set()
        for f in facts_seq:
            if f is not None and f.fact_id not in seen:
                out.append(f)
                seen.add(f.fact_id)
        return out

    candidates: list[tuple[str, list[LLMFactInput]]] = []

    # 1. Revival-assisted reversal (preserve subsequent contribution / lead flip + RESURRECTION_IMPACT)
    if rev is not None:
        rev_player = _player_label(contract, getattr(rev.payload, "revived_player_id", None)) or "a player"
        rev_kills = int(getattr(rev.payload, "subsequent_kills_by_revived_player", 0))
        rev_plant = bool(getattr(rev.payload, "subsequent_spike_plant_by_revived_player", False))
        lead_part = (
            f"Although {adv_team} built a {peak.payload.loser_surviving}v{peak.payload.winner_surviving} lead, "  # type: ignore[union-attr]
            if peak
            else ""
        )
        s1 = f"{lead_part}a revival restored {rev_player} before {winner} won Round {rnd_num}{lim_suffix}.".strip()
        s1 = s1[0].upper() + s1[1:]
        base_f = _dedup([peak, rev])
        run_text = _run_phrase(run, winner)
        trans_text = _transfer_phrase(trans, contract, winner)
        kw = "elimination" if rev_kills == 1 else "eliminations"

        if run_text and rev_kills > 0:
            candidates.append((f"{s1} {rev_player} added {rev_kills} post-revive {kw} as {run_text}.", _dedup([*base_f, run])))
        if trans_text and rev_kills > 0:
            candidates.append((f"{s1} {rev_player} added {rev_kills} post-revive {kw} and {trans_text}.", _dedup([*base_f, trans])))
        if rev_kills > 0 and rev_plant:
            candidates.append((f"{s1} {rev_player} planted the spike and added {rev_kills} post-revive {kw}.", base_f))
        if rev_kills > 0:
            candidates.append((f"{s1} {rev_player} added {rev_kills} post-revive {kw} in the comeback.", base_f))
        if trans_text:
            candidates.append((f"{s1} {trans_text} to close the round.", _dedup([*base_f, trans])))
        if run_text:
            candidates.append((f"{s1} {run_text}.", _dedup([*base_f, run])))
        candidates.append((s1, base_f))

    # 2. Clutch + objective conversion (must retain OBJECTIVE_RESOLUTION if present)
    elif clutch is not None:
        cplayer = _player_label(contract, getattr(clutch.payload, "clutch_player_id", None)) or winner
        opp = int(getattr(clutch.payload, "initial_opponent_count", 1))
        ckills = int(getattr(clutch.payload, "subsequent_clutch_player_kills", 0))
        obj_text = _objective_phrase(obj, include_plant=True)
        k_phrase = f" with {ckills} eliminations" if ckills > 0 else ""
        s1 = f"Facing a 1v{opp} deficit in Round {rnd_num}, {cplayer} converted the clutch{k_phrase} for {winner}{lim_suffix}."
        if obj_text:
            candidates.append((f"{s1} {winner} {obj_text} to seal the round.", _dedup([clutch, obj])))
            status = str(getattr(obj.payload, "objective_status", "")).upper() if obj else ""
            if status == "DEFUSED":
                kw = "kill" if ckills == 1 else "kills"
                candidates.append((f"Facing 1v{opp} in Round {rnd_num}, {cplayer} got {ckills} {kw} and {winner} completed the defuse{lim_suffix}.", _dedup([clutch, obj])))
        else:
            run_text = _run_phrase(run, winner)
            if run_text:
                candidates.append((f"{s1} {run_text}.", _dedup([clutch, run])))
            elif disp is not None:
                w_val = int(disp.payload.winner_equipment_value)  # type: ignore[union-attr]
                l_val = int(disp.payload.loser_equipment_value)  # type: ignore[union-attr]
                ratio = float(disp.payload.equipment_ratio)  # type: ignore[union-attr]
                candidates.append((f"{s1} {winner} also overcame a {w_val:,}-vs-{l_val:,} equipment deficit ({ratio}x).", _dedup([clutch, disp])))
            elif mk is not None:
                mk_p = _player_label(contract, getattr(mk.payload, "player_id", None)) or winner
                mk_c = int(getattr(mk.payload, "kill_count", 2))
                candidates.append((f"{s1} {mk_p} posted {mk_c} eliminations in the round.", _dedup([clutch, mk])))
            candidates.append((s1, [clutch]))

    # 3. Equipment disparity conversion
    elif disp is not None:
        w_val = int(disp.payload.winner_equipment_value)  # type: ignore[union-attr]
        l_val = int(disp.payload.loser_equipment_value)  # type: ignore[union-attr]
        ratio = float(disp.payload.equipment_ratio)  # type: ignore[union-attr]
        s1 = f"{winner} overcame a {w_val:,}-vs-{l_val:,} equipment deficit ({ratio}x) to win Round {rnd_num}{lim_suffix}."
        obj_text = _objective_phrase(obj)
        wpn_text = _weapon_phrase(wpn, winner)
        run_text = _run_phrase(run, winner)
        if wpn_text and obj_text:
            candidates.append((f"{s1} {wpn_text} and {obj_text}; enemy duel weapons unavailable.", _dedup([disp, wpn, obj])))
            candidates.append((f"{s1} {wpn_text} and {obj_text}.", _dedup([disp, wpn, obj])))
        elif wpn_text and run_text:
            candidates.append((f"{s1} {wpn_text}; enemy duel weapons unavailable.", _dedup([disp, wpn])))
            candidates.append((f"{s1} {wpn_text}.", _dedup([disp, wpn])))
        elif obj_text:
            candidates.append((f"{s1} {winner} {obj_text}.", _dedup([disp, obj])))
        elif mk is not None:
            mk_p = _player_label(contract, getattr(mk.payload, "player_id", None)) or winner
            mk_c = int(getattr(mk.payload, "kill_count", 2))
            candidates.append((f"{s1} {mk_p} recorded a {mk_c}-kill performance.", _dedup([disp, mk])))
        elif run_text:
            candidates.append((f"{s1} {run_text}.", _dedup([disp, run])))
        candidates.append((s1, [disp]))

    # 4. Standard advantage reversal (preserve decisive elimination / flip mechanism when present)
    elif peak is not None:
        ls = int(peak.payload.loser_surviving)  # type: ignore[union-attr]
        ws = int(peak.payload.winner_surviving)  # type: ignore[union-attr]
        s1 = f"Despite {adv_team} building a {ls}v{ws} lead, {winner} recovered to win Round {rnd_num}{lim_suffix}."
        run_text = _run_phrase(run, winner)
        obj_text = _objective_phrase(obj)
        trans_text = _transfer_phrase(trans, contract, winner)
        if run_text and obj_text:
            candidates.append((f"{s1} {run_text} and {obj_text}.", _dedup([peak, run, obj])))
        if run_text and trans_text:
            candidates.append((f"{s1} {run_text} as {trans_text}.", _dedup([peak, run, trans])))
        if run_text:
            candidates.append((f"{s1} {run_text}.", _dedup([peak, run])))
        if parity is not None and trans_text:
            candidates.append((f"{s1} {winner} restored parity before {trans_text}.", _dedup([peak, parity, trans])))
        if trans_text:
            candidates.append((f"{s1} {trans_text} to secure the comeback.", _dedup([peak, trans])))
        if obj_text:
            candidates.append((f"{s1} {winner} {obj_text}.", _dedup([peak, obj])))
        if parity is not None:
            candidates.append((f"{s1} {winner} restored numerical parity to close the round.", _dedup([peak, parity])))
        candidates.append((s1, [peak]))

    # Fallback single synthesis for unexpected mixed facts
    if not candidates:
        run_text = _run_phrase(run, winner)
        obj_text = _objective_phrase(obj)
        if run_text and obj_text:
            candidates.append((f"{winner} won Round {rnd_num}{lim_suffix}. {run_text} and {obj_text}.", _dedup([run, obj])))
        elif run_text:
            candidates.append((f"{run_text} to win Round {rnd_num}{lim_suffix}.", _dedup([run])))
        elif obj_text:
            candidates.append((f"{winner} {obj_text} to win Round {rnd_num}{lim_suffix}.", _dedup([obj])))

    return [(re.sub(r"\s+", " ", body).strip(), f_list) for body, f_list in candidates if body.strip()]


def render_production_narrative_plan(
    plan: NarrativePlan,
    contract: LLMInputContract,
) -> RenderedNarrativeResult:
    """Deterministically validate NarrativePlan and render crisp, bounded production prose."""
    plan_val = validate_production_narrative_plan(plan, contract)
    if not plan_val.valid:
        return RenderedNarrativeResult(abstained=False, validation_errors=plan_val.errors)
    if plan.abstained:
        return RenderedNarrativeResult(abstained=True, validation_errors=[])

    winner = _team_label(contract, contract.winning_team_id)
    if not winner:
        return RenderedNarrativeResult(validation_errors=["Missing verified winning team label."])

    fact_by_id = {f.fact_id: f for f in contract.facts}
    selected = [fact_by_id[fid] for fid in plan.narrative_order if fid in fact_by_id]
    supporting_ids = [f.fact_id for f in selected]
    supporting_events = _collect_event_ids(selected)
    notice = build_uncertainty_notice(contract, selected)
    headline = _compose_headline(contract, winner, selected, plan.relationship_type, plan.template_id)

    candidates = _build_candidate_bodies(contract, selected, plan.relationship_type, plan.template_id)
    last_errors: list[str] = ["No candidate rendered within 40-word / 2-sentence limits."]
    for body, used_facts in candidates:
        used_ids = [f.fact_id for f in used_facts] or supporting_ids
        used_events = _collect_event_ids(used_facts) if used_facts else supporting_events
        post_val = validate_rendered_production_explanation(
            headline=headline,
            explanation=body,
            supporting_fact_ids=used_ids,
            contract=contract,
        )
        if post_val.valid:
            return RenderedNarrativeResult(
                headline=headline,
                explanation=body,
                uncertainty_notice=build_uncertainty_notice(contract, used_facts or selected),
                supporting_fact_ids=used_ids,
                supporting_event_ids=used_events,
                abstained=False,
                validation_errors=[],
            )
        last_errors = post_val.errors

    return RenderedNarrativeResult(
        uncertainty_notice=notice,
        supporting_fact_ids=supporting_ids,
        supporting_event_ids=supporting_events,
        abstained=False,
        validation_errors=last_errors,
    )


def _select_deterministic_fallback_plan(contract: LLMInputContract) -> NarrativePlan | None:
    """Deterministically build a valid NarrativePlan when AI fails or deterministic mode runs."""
    if (
        contract.round_classification in {RoundClassification.NORMAL, RoundClassification.INDETERMINATE}
        or contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or not contract.facts
        or not contract.integrity_verified
    ):
        return None

    win_tid = contract.winning_team_id
    selected: list[LLMFactInput] = []
    seen_types: set[FactType] = set()

    def _add(ft: FactType, *, prefer_winner: bool = True) -> None:
        if len(selected) >= 3 or ft in seen_types:
            return
        cands = [f for f in contract.facts if f.fact_type == ft]
        if not cands:
            return
        if prefer_winner and win_tid:
            win_cands = [f for f in cands if f.subject_team_id == win_tid]
            if win_cands:
                cands = win_cands
        chosen = cands[0]
        selected.append(chosen)
        seen_types.add(ft)

    # Keep mandatory disambiguation first, then trigger core & conversion mechanism
    _add(FactType.RESURRECTION_IMPACT)
    _add(FactType.TEMPORARY_DOWNED_STATE)
    _add(FactType.ADVANTAGE_PEAK, prefer_winner=False)
    _add(FactType.CLUTCH_PERFORMANCE)
    _add(FactType.EQUIPMENT_DISPARITY)
    _add(FactType.UNDER_EQUIPPED_KILL_WEAPONS)
    _add(FactType.OBJECTIVE_RESOLUTION)
    _add(FactType.UNANSWERED_ELIMINATION_SEQUENCE)
    _add(FactType.PARITY_RESTORED)
    _add(FactType.PLAYER_MULTI_KILL)

    selected = selected[:3]
    if not selected:
        return None

    sel_types = {f.fact_type for f in selected}
    if FactType.RESURRECTION_IMPACT in sel_types:
        rel = NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL
        tmpl = NarrativeTemplateId.REVIVAL_REVERSAL
    elif FactType.CLUTCH_PERFORMANCE in sel_types:
        if sel_types & {
            FactType.OBJECTIVE_RESOLUTION,
            FactType.SPIKE_PLANT_CONTEXT,
            FactType.UNANSWERED_ELIMINATION_SEQUENCE,
        }:
            rel = NarrativeRelationshipType.OBJECTIVE_CLUTCH_SEQUENCE
            tmpl = NarrativeTemplateId.CLUTCH_OBJECTIVE_CONVERSION
        else:
            rel = NarrativeRelationshipType.MIXED_CONTEXT
            tmpl = NarrativeTemplateId.LIMITED_QUALIFIED
    elif FactType.EQUIPMENT_DISPARITY in sel_types:
        rel = NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION
        tmpl = NarrativeTemplateId.ECONOMY_WEAPON_OBJECTIVE
    elif FactType.ADVANTAGE_PEAK in sel_types:
        rel = NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE
        tmpl = NarrativeTemplateId.STANDARD_REVERSAL
    else:
        rel = NarrativeRelationshipType.MIXED_CONTEXT
        tmpl = NarrativeTemplateId.LIMITED_QUALIFIED

    if contract.insight_quality == InsightQuality.LIMITED_EVIDENCE and tmpl == NarrativeTemplateId.STANDARD_REVERSAL:
        tmpl = NarrativeTemplateId.LIMITED_QUALIFIED

    fids = [f.fact_id for f in selected]
    return NarrativePlan(
        selected_fact_ids=fids,
        relationship_type=rel,
        narrative_order=list(fids),
        emphasis_fact_id=fids[0],
        template_id=tmpl,
        abstained=False,
    )


def render_production_fallback(contract: LLMInputContract) -> RenderedNarrativeResult:
    """Deterministic production fallback returning clean prose or explicit abstention."""
    plan = _select_deterministic_fallback_plan(contract)
    if plan is None:
        return RenderedNarrativeResult(abstained=True, validation_errors=[])
    rendered = render_production_narrative_plan(plan, contract)
    if rendered.headline and rendered.explanation and not rendered.validation_errors:
        return rendered
    return RenderedNarrativeResult(
        abstained=True,
        uncertainty_notice=rendered.uncertainty_notice,
        validation_errors=rendered.validation_errors or ["Deterministic fallback abstained under bounds check."],
    )
