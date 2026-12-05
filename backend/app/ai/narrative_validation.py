"""Strict production NarrativePlan and post-render validation for Phase 4B."""

from __future__ import annotations

import re

from app.schemas.facts import FactType
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification, TriggerType

from .experimental_validator import (
    ALLOWED_CAPITALIZED_NON_PLAYER_WORDS,
    KNOWN_VALORANT_WEAPONS,
    UNSUPPORTED_SPECULATION_PATTERNS,
    count_words,
    split_sentences,
)
from .schemas import (
    LLMInputContract,
    NarrativePlan,
    NarrativeRelationshipType,
    NarrativeTemplateId,
    ValidationResult,
)

PRODUCTION_VALIDATOR_VERSION = "4b.1.0"


def _team_has_winning_conversion(fact_list, winning_team_id: str | None) -> bool:
    for f in fact_list:
        ft = f.fact_type
        if ft in {FactType.OBJECTIVE_RESOLUTION, FactType.CLUTCH_PERFORMANCE, FactType.PARITY_RESTORED}:
            if ft == FactType.OBJECTIVE_RESOLUTION:
                status = str(getattr(f.payload, "objective_status", "")).upper()
                if status in {"DEFUSED", "DETONATED"} or f.subject_team_id == winning_team_id:
                    return True
            else:
                return True
        elif ft in {FactType.UNANSWERED_ELIMINATION_SEQUENCE, FactType.ADVANTAGE_TRANSFERRED, FactType.PLAYER_MULTI_KILL}:
            if not winning_team_id or f.subject_team_id == winning_team_id:
                return True
    return False


def validate_production_narrative_plan(
    plan: NarrativePlan,
    contract: LLMInputContract,
) -> ValidationResult:
    """Strictly validate production NarrativePlan structure, causality, template, and disambiguation."""
    errors: list[str] = []
    checks: dict[str, bool] = {
        "abstention_respected": False,
        "fact_ids_valid": False,
        "count_requirement": False,
        "order_permutation_valid": False,
        "mandatory_disambiguation_retained": False,
        "relationship_compatible": False,
        "template_compatible": False,
    }

    insufficient = (
        contract.round_classification in {RoundClassification.NORMAL, RoundClassification.INDETERMINATE}
        or contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or not contract.facts
        or not contract.integrity_verified
    )

    if insufficient and not plan.abstained:
        errors.append(
            f"NarrativePlan must abstain for {contract.round_classification.value}/{contract.insight_quality.value}."
        )
    elif plan.abstained:
        if plan.selected_fact_ids or plan.narrative_order or plan.emphasis_fact_id is not None:
            errors.append("Abstained NarrativePlan must not include selected_fact_ids, narrative_order, or emphasis_fact_id.")
        if plan.relationship_type != NarrativeRelationshipType.ABSTAIN or plan.template_id != NarrativeTemplateId.ABSTAIN:
            errors.append("Abstained NarrativePlan must set relationship_type=ABSTAIN and template_id=ABSTAIN.")
        checks["abstention_respected"] = len(errors) == 0
        checks["fact_ids_valid"] = not plan.selected_fact_ids
        checks["count_requirement"] = True
        checks["order_permutation_valid"] = not plan.narrative_order
        checks["mandatory_disambiguation_retained"] = True
        checks["relationship_compatible"] = plan.relationship_type == NarrativeRelationshipType.ABSTAIN
        checks["template_compatible"] = plan.template_id == NarrativeTemplateId.ABSTAIN
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            rejected_reasons=list(errors),
            word_count=0,
            sentence_count=0,
            deterministic_checks=checks,
        )
    else:
        checks["abstention_respected"] = True

    if plan.relationship_type == NarrativeRelationshipType.ABSTAIN or plan.template_id == NarrativeTemplateId.ABSTAIN:
        errors.append("Non-abstained NarrativePlan cannot use ABSTAIN relationship or template.")

    fact_by_id = {f.fact_id: f for f in contract.facts}
    sel_ids = list(plan.selected_fact_ids)
    order_ids = list(plan.narrative_order)

    if not sel_ids:
        errors.append("selected_fact_ids cannot be empty when abstained=False.")
    elif len(set(sel_ids)) != len(sel_ids):
        errors.append("selected_fact_ids cannot contain duplicates.")
    bad_ids = [fid for fid in sel_ids if fid not in fact_by_id]
    if bad_ids:
        errors.append(f"Unknown selected_fact_ids referenced: {bad_ids}")
    checks["fact_ids_valid"] = bool(sel_ids) and len(set(sel_ids)) == len(sel_ids) and not bad_ids

    req_min = min(2, len(contract.facts))
    if not (req_min <= len(sel_ids) <= 3):
        errors.append(f"NarrativePlan must select {req_min}-3 facts (got {len(sel_ids)}).")
    else:
        checks["count_requirement"] = True

    if not order_ids or len(set(order_ids)) != len(order_ids) or set(order_ids) != set(sel_ids) or len(order_ids) != len(sel_ids):
        errors.append("narrative_order must be a duplicate-free permutation matching selected_fact_ids.")
    elif plan.emphasis_fact_id is not None and plan.emphasis_fact_id not in set(sel_ids):
        errors.append(f"emphasis_fact_id {plan.emphasis_fact_id!r} must be present in selected_fact_ids.")
    else:
        checks["order_permutation_valid"] = True

    selected = [fact_by_id[fid] for fid in order_ids if fid in fact_by_id]
    sel_types = {f.fact_type for f in selected}
    contract_types = {f.fact_type for f in contract.facts}

    # Mandatory disambiguators
    disambig_ok = True
    if FactType.RESURRECTION_IMPACT in contract_types and FactType.RESURRECTION_IMPACT not in sel_types:
        errors.append("Mandatory disambiguator RESURRECTION_IMPACT omitted from NarrativePlan.")
        disambig_ok = False
    if FactType.TEMPORARY_DOWNED_STATE in contract_types and FactType.TEMPORARY_DOWNED_STATE not in sel_types:
        errors.append("Mandatory disambiguator TEMPORARY_DOWNED_STATE omitted from NarrativePlan.")
        disambig_ok = False
    if (
        FactType.CLUTCH_PERFORMANCE in sel_types
        and FactType.OBJECTIVE_RESOLUTION in contract_types
        and FactType.OBJECTIVE_RESOLUTION not in sel_types
    ):
        errors.append("Clutch plan must retain OBJECTIVE_RESOLUTION when objective context is present.")
        disambig_ok = False
    checks["mandatory_disambiguation_retained"] = disambig_ok

    # Causal relationship validation (disallow association-as-causality / incomplete chains)
    rel_ok = True
    rt = plan.relationship_type
    win_tid = contract.winning_team_id

    if rt == NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE:
        if FactType.ADVANTAGE_PEAK not in sel_types or not _team_has_winning_conversion(selected, win_tid):
            errors.append(
                "ADVANTAGE_REVERSAL_SEQUENCE requires ADVANTAGE_PEAK plus a verified winning-team recovery/conversion fact."
            )
            rel_ok = False
    elif rt == NarrativeRelationshipType.OBJECTIVE_CLUTCH_SEQUENCE:
        has_win_clutch = any(
            f.fact_type == FactType.CLUTCH_PERFORMANCE and (not win_tid or f.subject_team_id == win_tid)
            for f in selected
        )
        has_conv = bool(sel_types & {FactType.OBJECTIVE_RESOLUTION, FactType.SPIKE_PLANT_CONTEXT}) or any(
            f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE and (not win_tid or f.subject_team_id == win_tid)
            for f in selected
        )
        if not (has_win_clutch and has_conv):
            errors.append(
                "OBJECTIVE_CLUTCH_SEQUENCE requires winning-team CLUTCH_PERFORMANCE and objective/run conversion."
            )
            rel_ok = False
    elif rt == NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION:
        has_disp = FactType.EQUIPMENT_DISPARITY in sel_types
        has_mech = bool(
            sel_types
            & {
                FactType.UNDER_EQUIPPED_KILL_WEAPONS,
                FactType.OBJECTIVE_RESOLUTION,
                FactType.OBSERVED_WEAPON_CHANGE,
                FactType.CLUTCH_PERFORMANCE,
                FactType.PLAYER_MULTI_KILL,
            }
        ) or any(
            f.fact_type == FactType.UNANSWERED_ELIMINATION_SEQUENCE and (not win_tid or f.subject_team_id == win_tid)
            for f in selected
        )
        if not (has_disp and has_mech):
            errors.append(
                "EQUIPMENT_DISPARITY_CONVERSION requires EQUIPMENT_DISPARITY plus verified weapon/objective/elimination conversion."
            )
            rel_ok = False
    elif rt == NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL:
        if FactType.RESURRECTION_IMPACT not in sel_types or not _team_has_winning_conversion(selected, win_tid):
            errors.append(
                "REVIVAL_ASSISTED_REVERSAL requires RESURRECTION_IMPACT plus verified recovery/conversion."
            )
            rel_ok = False
    elif rt == NarrativeRelationshipType.MIXED_CONTEXT:
        distinct_cats = {f.relevance_category for f in selected}
        if len(distinct_cats) < 2 or not _team_has_winning_conversion(selected, win_tid):
            errors.append("MIXED_CONTEXT requires >=2 relevance categories and a winning-team conversion fact.")
            rel_ok = False

    # Primary trigger coherence
    if contract.primary_trigger == TriggerType.ADVANTAGE_REVERSAL and FactType.ADVANTAGE_PEAK in contract_types:
        if FactType.ADVANTAGE_PEAK not in sel_types:
            errors.append("Primary trigger ADVANTAGE_REVERSAL requires ADVANTAGE_PEAK in selected_fact_ids.")
            rel_ok = False
    elif contract.primary_trigger == TriggerType.CLUTCH and FactType.CLUTCH_PERFORMANCE in contract_types:
        if FactType.CLUTCH_PERFORMANCE not in sel_types:
            errors.append("Primary trigger CLUTCH requires CLUTCH_PERFORMANCE in selected_fact_ids.")
            rel_ok = False
    elif contract.primary_trigger == TriggerType.ECONOMY_UPSET and FactType.EQUIPMENT_DISPARITY in contract_types:
        if FactType.EQUIPMENT_DISPARITY not in sel_types:
            errors.append("Primary trigger ECONOMY_UPSET requires EQUIPMENT_DISPARITY in selected_fact_ids.")
            rel_ok = False
    checks["relationship_compatible"] = rel_ok

    # Template compatibility
    tmpl_ok = True
    tid = plan.template_id
    has_any_limitations = bool(contract.limitations) or any(bool(f.limitations) for f in selected)
    if tid == NarrativeTemplateId.STANDARD_REVERSAL:
        if FactType.ADVANTAGE_PEAK not in sel_types or rt not in {
            NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE,
            NarrativeRelationshipType.MIXED_CONTEXT,
        }:
            errors.append("STANDARD_REVERSAL template requires ADVANTAGE_PEAK and reversal/mixed relationship.")
            tmpl_ok = False
        if sel_types & {FactType.RESURRECTION_IMPACT, FactType.TEMPORARY_DOWNED_STATE}:
            errors.append("STANDARD_REVERSAL cannot be used when revival/downed disambiguation is active.")
            tmpl_ok = False
    elif tid == NarrativeTemplateId.REVIVAL_REVERSAL:
        if not (sel_types & {FactType.RESURRECTION_IMPACT, FactType.TEMPORARY_DOWNED_STATE}):
            errors.append("REVIVAL_REVERSAL template requires RESURRECTION_IMPACT or TEMPORARY_DOWNED_STATE.")
            tmpl_ok = False
    elif tid == NarrativeTemplateId.CLUTCH_OBJECTIVE_CONVERSION:
        if FactType.CLUTCH_PERFORMANCE not in sel_types or rt not in {
            NarrativeRelationshipType.OBJECTIVE_CLUTCH_SEQUENCE,
            NarrativeRelationshipType.MIXED_CONTEXT,
        }:
            errors.append("CLUTCH_OBJECTIVE_CONVERSION template requires CLUTCH_PERFORMANCE and clutch relationship.")
            tmpl_ok = False
    elif tid == NarrativeTemplateId.ECONOMY_WEAPON_OBJECTIVE:
        if FactType.EQUIPMENT_DISPARITY not in sel_types or rt not in {
            NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION,
            NarrativeRelationshipType.MIXED_CONTEXT,
        }:
            errors.append("ECONOMY_WEAPON_OBJECTIVE template requires EQUIPMENT_DISPARITY and economy relationship.")
            tmpl_ok = False
    elif tid == NarrativeTemplateId.LIMITED_QUALIFIED:
        if contract.insight_quality != InsightQuality.LIMITED_EVIDENCE and not has_any_limitations:
            errors.append("LIMITED_QUALIFIED template requires LIMITED_EVIDENCE or explicit fact limitations.")
            tmpl_ok = False
    checks["template_compatible"] = tmpl_ok

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        rejected_reasons=list(errors),
        word_count=0,
        sentence_count=0,
        deterministic_checks=checks,
    )


def validate_rendered_production_explanation(
    *,
    headline: str | None,
    explanation: str | None,
    supporting_fact_ids: list[str],
    contract: LLMInputContract,
) -> ValidationResult:
    """Validate final rendered headline & explanation strictly against production bounds."""
    errors: list[str] = []
    checks: dict[str, bool] = {
        "non_empty": False,
        "word_limit": False,
        "sentence_limit": False,
        "uncertainty_retained": False,
        "objective_semantics_clean": False,
        "entity_and_speculation_clean": False,
    }

    if not headline or not headline.strip() or not explanation or not explanation.strip():
        errors.append("Rendered production explanation requires non-empty headline and body.")
        return ValidationResult(
            valid=False,
            errors=errors,
            rejected_reasons=list(errors),
            word_count=0,
            sentence_count=0,
            deterministic_checks=checks,
        )

    body = explanation.strip()
    words = count_words(body)
    sentences = split_sentences(body)
    checks["non_empty"] = True
    checks["word_limit"] = words <= 40
    checks["sentence_limit"] = 1 <= len(sentences) <= 2
    if not checks["word_limit"]:
        errors.append(f"Rendered explanation exceeds 40 words (got {words}).")
    if not checks["sentence_limit"]:
        errors.append(f"Rendered explanation must be 1-2 sentences (got {len(sentences)}).")

    low = body.lower()
    if contract.insight_quality == InsightQuality.LIMITED_EVIDENCE:
        if not any(tok in low for tok in ("limited", "partial", "unavailable")):
            errors.append("LIMITED_EVIDENCE explanation must explicitly state uncertainty.")
        else:
            checks["uncertainty_retained"] = True
    else:
        checks["uncertainty_retained"] = True

    # Objective wording safety: never emit awkward/ambiguous resolved "(defusing)"
    obj_ok = True
    if "resolved the objective (defusing)" in low or re.search(r"\bdefusing\b", low):
        errors.append("Rendered explanation cannot state incomplete 'defusing' as objective resolution.")
        obj_ok = False
    reason_up = (contract.round_outcome_reason or "").upper()
    fact_statuses = " ".join(
        str(getattr(f.payload, "objective_status", ""))
        for f in contract.facts
        if f.fact_type == FactType.OBJECTIVE_RESOLUTION
    ).upper()
    if re.search(r"\bdefused\b", low) and not (
        reason_up in {"DEFUSE", "DEFUSED", "SPIKE_DEFUSE"} or "DEFUSED" in fact_statuses
    ):
        errors.append("Rendered text claimed 'defused' without verified DEFUSED objective state.")
        obj_ok = False
    if re.search(r"\bdetonated\b", low) and not (
        reason_up in {"DETONATE", "DETONATED"} or "DETONATED" in fact_statuses
    ):
        errors.append("Rendered text claimed 'detonated' without verified DETONATED objective state.")
        obj_ok = False
    checks["objective_semantics_clean"] = obj_ok

    # Speculative phrases or unrecognized entity check
    clean_entities = True
    for pat, label in UNSUPPORTED_SPECULATION_PATTERNS:
        if re.search(pat, f"{headline} {body}".lower()):
            errors.append(f"Rendered text contains disallowed speculation ({label}).")
            clean_entities = False
    if any(re.search(p, low) for p in (r"\blower-priced than opponent", r"\bcheaper than opponent", r"\bsolo clutch\b" if any(f.fact_type == FactType.RESURRECTION_IMPACT for f in contract.facts) else r"(?!x)x")):
        errors.append("Rendered text contains unverified matchup or solo-clutch claim.")
        clean_entities = False

    known_entities = (
        ALLOWED_CAPITALIZED_NON_PLAYER_WORDS
        | KNOWN_VALORANT_WEAPONS
        | {n.lower() for n in contract.team_labels.values() if n}
        | {part.lower() for n in contract.team_labels.values() if n for part in re.findall(r"[A-Za-z0-9_-]+", n)}
        | {n.lower() for n in contract.player_labels.values() if n}
        | {part.lower() for n in contract.player_labels.values() if n for part in re.findall(r"[A-Za-z0-9_-]+", n)}
        | {"facing", "despite", "although", "after", "in", "winning", "losing"}
    )
    for token in re.findall(r"\b[A-Z][A-Za-z0-9_-]{1,}\b", f"{headline} {body}"):
        if token.lower() not in known_entities:
            errors.append(f"Unknown capitalized entity in rendered text: {token!r}")
            clean_entities = False
    checks["entity_and_speculation_clean"] = clean_entities

    if not supporting_fact_ids:
        errors.append("Rendered production explanation must cite supporting_fact_ids.")

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        rejected_reasons=list(errors),
        word_count=words,
        sentence_count=len(sentences),
        deterministic_checks=checks,
    )
