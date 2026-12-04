"""Hardened Phase 4A.1 validation, safe narrative-plan rendering, fallback, and metrics runner."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from pydantic import ValidationError

from app.schemas.events import CanonicalEventType, EventCategory
from app.schemas.facts import FactType
from app.schemas.insights import InsightQuality
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification

from .permissions import GovernanceAction, evaluate_permission_policy
from .prompts import (
    GROUNDED_SYSTEM_PROMPT,
    NARRATIVE_PLAN_SYSTEM_PROMPT,
    build_narrative_plan_user_prompt,
    build_retry_user_prompt,
    build_user_prompt,
    sanitize_error_text,
)
from .provider import BaseAiProvider, PermissionDeniedError, ProviderExecutionError
from .schemas import (
    AiExplanationOutput,
    DeliverableExplanation,
    DeliveryLabel,
    DiagnosticAudit,
    ExecutionOutcome,
    ExperimentExecutionMetrics,
    LLMFactInput,
    LLMInputContract,
    NarrativePlan,
    NarrativeRelationshipType,
    NarrativeTemplateId,
    ProviderResponse,
    ValidationResult,
)

KNOWN_VALORANT_WEAPONS = {
    "classic",
    "shorty",
    "frenzy",
    "ghost",
    "sheriff",
    "stinger",
    "spectre",
    "bucky",
    "judge",
    "bulldog",
    "guardian",
    "phantom",
    "vandal",
    "marshal",
    "outlaw",
    "operator",
    "ares",
    "odin",
    "melee",
    "knife",
    "ultimate",
}

ALLOWED_CAPITALIZED_NON_PLAYER_WORDS = {
    "a",
    "after",
    "against",
    "an",
    "and",
    "as",
    "at",
    "because",
    "before",
    "despite",
    "during",
    "even",
    "following",
    "for",
    "from",
    "in",
    "into",
    "it",
    "limited",
    "no",
    "only",
    "over",
    "post",
    "round",
    "since",
    "spike",
    "that",
    "the",
    "their",
    "then",
    "they",
    "this",
    "through",
    "to",
    "under",
    "upon",
    "while",
    "with",
    "without",
}

UNSUPPORTED_SPECULATION_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bfaked?\b", "speculative tactic ('fake')"),
    (r"\bfake rotate\b", "speculative tactic ('fake rotate')"),
    (r"\bintentional(?:ly)?\b", "unsupported player intent ('intentionally')"),
    (r"\bwanted to\b", "unsupported player intent ('wanted to')"),
    (r"\bdecided to\b", "unsupported player intent ('decided to')"),
    (r"\bexpected\b", "unsupported player expectation ('expected')"),
    (r"\bmisread\b", "unsupported tactical reading ('misread')"),
    (r"\bread the play\b", "unsupported tactical characterization ('read the play')"),
    (r"\boutsmarted\b", "unsupported tactical characterization ('outsmarted')"),
    (r"\boutcalled\b", "unsupported tactical call ('outcalled')"),
    (r"\bpanicked\b", "unsupported psychological state ('panicked')"),
    (r"\bover[- ]?rotated?\b", "unsupported rotation inference ('over-rotated')"),
    (r"\bbad comms\b", "unsupported comms claim ('bad comms')"),
    (r"\blucked out\b", "unsupported subjective commentary ('lucked out')"),
    (r"\bbaited\b", "unsupported tactical inference ('baited')"),
    (r"\blurked\b", "unsupported positional tactic ('lurked')"),
    (r"\bflank(?:ed|ing)?\b", "unsupported positional inference ('flank')"),
    (r"\bstacked\b", "unsupported defensive setup ('stacked')"),
    (r"\bgambled\b", "unsupported strategic guess ('gambled')"),
    (r"\bthought they\b", "unsupported mental-state claim ('thought they')"),
    (r"\bsaved for next\b", "disallowed future-round economic intent"),
    (r"\bnext round\b", "disallowed future-round reference ('next round')"),
    (r"\bfuture round\b", "disallowed future-round reference ('future round')"),
    (r"\bfollowing round\b", "disallowed future-round reference ('following round')"),
)


def count_words(text: str) -> int:
    """Count non-whitespace tokens consistently."""
    stripped = text.strip()
    return len(re.findall(r"\S+", stripped)) if stripped else 0


def split_sentences(text: str) -> list[str]:
    """Split explanation text into sentences while preserving decimals like 3.8s."""
    stripped = text.strip()
    if not stripped:
        return []
    return [p.strip() for p in re.split(r"[.!?]+(?:\s+|$)", stripped) if p.strip()]


def _team_name(contract: LLMInputContract, team_id: str | None) -> str | None:
    if not team_id:
        return None
    return contract.team_labels.get(team_id)


def _player_name(contract: LLMInputContract, player_id: str | None) -> str | None:
    if not player_id:
        return None
    return contract.player_labels.get(player_id)


def _collect_fact_bindings(contract: LLMInputContract) -> dict[str, Any]:
    """Build exact entity-bound truth tables from validated typed fact payloads."""
    allowed_numbers: set[str] = {str(contract.round_number)}
    allowed_durations: set[str] = set()
    player_weapons: dict[str, set[str]] = {}
    player_kill_counts: dict[str, set[int]] = {}
    player_plant_ids: set[str] = set()
    allowed_weapons: set[str] = set()
    fact_by_id: dict[str, LLMFactInput] = {f.fact_id: f for f in contract.facts}

    def _add_num(val: int | float | None, *, is_duration: bool = False) -> None:
        if val is None or isinstance(val, bool):
            return
        if isinstance(val, int):
            allowed_numbers.add(str(val))
            allowed_numbers.add(f"{val:,}")
            if is_duration:
                allowed_durations.add(str(val))
        else:
            for s in (str(val), f"{val:.1f}", f"{val:.2f}"):
                allowed_numbers.add(s)
                if is_duration:
                    allowed_durations.add(s)
            if float(val).is_integer():
                ival = str(int(val))
                allowed_numbers.add(ival)
                if is_duration:
                    allowed_durations.add(ival)

    for fact in contract.facts:
        p = fact.payload
        ft = fact.fact_type
        if ft == FactType.OPENING_KILL:
            _add_num(p.elapsed_seconds, is_duration=False)  # type: ignore[union-attr]
            if p.weapon_name:  # type: ignore[union-attr]
                wlow = p.weapon_name.lower()  # type: ignore[union-attr]
                allowed_weapons.add(wlow)
                player_weapons.setdefault(p.killer_id, set()).add(wlow)  # type: ignore[union-attr]
            player_kill_counts.setdefault(p.killer_id, set()).add(1)  # type: ignore[union-attr]
        elif ft == FactType.ADVANTAGE_PEAK:
            _add_num(p.loser_surviving)  # type: ignore[union-attr]
            _add_num(p.winner_surviving)  # type: ignore[union-attr]
            _add_num(p.advantage_margin)  # type: ignore[union-attr]
            _add_num(p.earliest_loser_surviving)  # type: ignore[union-attr]
            _add_num(p.earliest_winner_surviving)  # type: ignore[union-attr]
            _add_num(p.elapsed_seconds, is_duration=False)  # type: ignore[union-attr]
        elif ft == FactType.PARITY_RESTORED:
            if p.alive_at_parity:  # type: ignore[union-attr]
                for v in p.alive_at_parity.values():  # type: ignore[union-attr]
                    _add_num(v)
            _add_num(p.seconds_from_earliest_advantage, is_duration=True)  # type: ignore[union-attr]
        elif ft == FactType.ADVANTAGE_TRANSFERRED:
            for v in p.alive_after_transfer.values():  # type: ignore[union-attr]
                _add_num(v)
            _add_num(p.elapsed_seconds, is_duration=False)  # type: ignore[union-attr]
        elif ft == FactType.OBJECTIVE_WIN_AGAINST_NUMBERS:
            for v in p.final_competitive_counts.values():  # type: ignore[union-attr]
                _add_num(v)
        elif ft == FactType.UNANSWERED_ELIMINATION_SEQUENCE:
            _add_num(p.elimination_count)  # type: ignore[union-attr]
            _add_num(p.duration_seconds, is_duration=True)  # type: ignore[union-attr]
            _add_num(p.answering_kill_window_seconds, is_duration=True)  # type: ignore[union-attr]
            _add_num(p.seconds_to_next_opposing_kill, is_duration=True)  # type: ignore[union-attr]
            if p.alive_before:  # type: ignore[union-attr]
                for v in p.alive_before.values():  # type: ignore[union-attr]
                    _add_num(v)
            if p.alive_after:  # type: ignore[union-attr]
                for v in p.alive_after.values():  # type: ignore[union-attr]
                    _add_num(v)
            per_k: dict[str, int] = {}
            for kid, wname in zip(p.killer_ids, p.weapons or [None] * len(p.killer_ids)):  # type: ignore[union-attr]
                per_k[kid] = per_k.get(kid, 0) + 1
                if wname:
                    wlow = wname.lower()
                    allowed_weapons.add(wlow)
                    player_weapons.setdefault(kid, set()).add(wlow)
            for kid, cnt in per_k.items():
                player_kill_counts.setdefault(kid, set()).add(cnt)
        elif ft == FactType.PLAYER_MULTI_KILL:
            _add_num(p.kill_count)  # type: ignore[union-attr]
            _add_num(p.span_seconds, is_duration=True)  # type: ignore[union-attr]
            player_kill_counts.setdefault(p.player_id, set()).add(p.kill_count)  # type: ignore[union-attr]
            for wname in p.weapons:  # type: ignore[union-attr]
                if wname:
                    wlow = wname.lower()
                    allowed_weapons.add(wlow)
                    player_weapons.setdefault(p.player_id, set()).add(wlow)  # type: ignore[union-attr]
        elif ft == FactType.CLUTCH_PERFORMANCE:
            allowed_numbers.add("1")
            _add_num(p.opponent_count)  # type: ignore[union-attr]
            _add_num(p.initial_opponent_count)  # type: ignore[union-attr]
            _add_num(p.subsequent_clutch_player_kills)  # type: ignore[union-attr]
            _add_num(p.objective_interaction_count)  # type: ignore[union-attr]
            player_kill_counts.setdefault(p.clutch_player_id, set()).add(  # type: ignore[union-attr]
                p.subsequent_clutch_player_kills  # type: ignore[union-attr]
            )
        elif ft == FactType.EQUIPMENT_DISPARITY:
            _add_num(p.winner_equipment_value)  # type: ignore[union-attr]
            _add_num(p.loser_equipment_value)  # type: ignore[union-attr]
            _add_num(p.equipment_ratio)  # type: ignore[union-attr]
            _add_num(abs(p.equipment_value_difference))  # type: ignore[union-attr]
            for wname in [*p.winner_starting_weapons, *p.loser_starting_weapons]:  # type: ignore[union-attr]
                if wname:
                    allowed_weapons.add(wname.lower())
        elif ft == FactType.UNDER_EQUIPPED_KILL_WEAPONS:
            _add_num(len(p.kill_weapons))  # type: ignore[union-attr]
            _add_num(p.verified_priced_kill_count)  # type: ignore[union-attr]
            _add_num(p.lower_priced_kill_count)  # type: ignore[union-attr]
            _add_num(p.unknown_weapon_count)  # type: ignore[union-attr]
            for entry in p.kill_weapons:  # type: ignore[union-attr]
                if entry.weapon_name:
                    wlow = entry.weapon_name.lower()
                    allowed_weapons.add(wlow)
                    player_weapons.setdefault(entry.killer_id, set()).add(wlow)
        elif ft == FactType.OBSERVED_WEAPON_CHANGE:
            allowed_weapons.add(p.observed_kill_weapon.lower())  # type: ignore[union-attr]
            player_weapons.setdefault(p.player_id, set()).add(p.observed_kill_weapon.lower())  # type: ignore[union-attr]
            for w in p.starting_weapons:  # type: ignore[union-attr]
                allowed_weapons.add(w.lower())
        elif ft == FactType.SPIKE_PLANT_CONTEXT:
            _add_num(p.elapsed_seconds, is_duration=False)  # type: ignore[union-attr]
            if p.planter_id:  # type: ignore[union-attr]
                player_plant_ids.add(p.planter_id)  # type: ignore[union-attr]
            if p.surviving_counts_at_plant:  # type: ignore[union-attr]
                for v in p.surviving_counts_at_plant.values():  # type: ignore[union-attr]
                    _add_num(v)
        elif ft == FactType.OBJECTIVE_RESOLUTION:
            _add_num(p.defuse_attempts)  # type: ignore[union-attr]
            _add_num(p.defuse_interruptions)  # type: ignore[union-attr]
            _add_num(p.defuse_checkpoints)  # type: ignore[union-attr]
            _add_num(p.plant_to_detonation_seconds, is_duration=True)  # type: ignore[union-attr]
            _add_num(p.plant_to_defuse_seconds, is_duration=True)  # type: ignore[union-attr]
            if p.estimated_seconds_remaining_at_final_defuse_start is not None:  # type: ignore[union-attr]
                _add_num(abs(p.estimated_seconds_remaining_at_final_defuse_start), is_duration=True)  # type: ignore[union-attr]
        elif ft == FactType.RESURRECTION_IMPACT:
            _add_num(p.subsequent_kills_by_revived_player)  # type: ignore[union-attr]
            player_kill_counts.setdefault(p.revived_player_id, set()).add(  # type: ignore[union-attr]
                p.subsequent_kills_by_revived_player  # type: ignore[union-attr]
            )
            if p.alive_before:  # type: ignore[union-attr]
                for v in p.alive_before.values():  # type: ignore[union-attr]
                    _add_num(v)
            if p.alive_after:  # type: ignore[union-attr]
                for v in p.alive_after.values():  # type: ignore[union-attr]
                    _add_num(v)

    return {
        "allowed_numbers": allowed_numbers,
        "allowed_durations": allowed_durations,
        "allowed_weapons": allowed_weapons,
        "player_weapons": player_weapons,
        "player_kill_counts": player_kill_counts,
        "player_plant_ids": player_plant_ids,
        "fact_by_id": fact_by_id,
    }


def _extract_numeric_tokens(text: str, contract: LLMInputContract) -> list[str]:
    cleaned = text
    for name in list(contract.team_labels.values()) + list(contract.player_labels.values()):
        if name:
            cleaned = re.sub(rf"\b{re.escape(name)}\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(?:fact|round|match|team|player)[_-]?[A-Za-z0-9_-]*\b", " ", cleaned)
    nums: list[str] = []
    for a, b in re.findall(r"\b(\d+)v(\d+)\b", cleaned):
        nums.extend([a, b])
    cleaned = re.sub(r"\b\d+v\d+\b", " ", cleaned)
    nums.extend(re.findall(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)(?=[sx]?\b)", cleaned))
    return nums


def validate_ai_output(
    raw_or_parsed: dict[str, Any] | str,
    contract: LLMInputContract,
) -> tuple[AiExplanationOutput | None, ValidationResult]:
    """Validate experimental free-form AI JSON output with fact-bound relationship checks."""
    errors: list[str] = []
    checks: dict[str, bool] = {
        "schema_valid": False,
        "sentence_limit": False,
        "word_limit": False,
        "fact_ids_valid": False,
        "abstention_respected": False,
        "winner_orientation": False,
        "advantage_orientation": False,
        "numeric_consistency": False,
        "duration_binding": False,
        "weapon_binding": False,
        "player_entity_binding": False,
        "team_equipment_binding": False,
        "objective_consistency": False,
        "claim_relevance_and_alignment": False,
        "no_unsupported_speculation": False,
    }
    needs_human_review = [
        "nuanced_paraphrase_faithfulness",
        "novel_speculative_phrasings_beyond_patterns",
        "explanatory_value_over_recap",
        "fan_readability",
    ]

    parsed_dict: dict[str, Any] | None = None
    if isinstance(raw_or_parsed, dict):
        parsed_dict = raw_or_parsed
    elif isinstance(raw_or_parsed, str):
        try:
            loaded = json.loads(raw_or_parsed)
            if isinstance(loaded, dict):
                parsed_dict = loaded
            else:
                errors.append("Output JSON must be an object.")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON payload: {exc}")

    if parsed_dict is None:
        return None, ValidationResult(
            valid=False,
            errors=errors or ["Missing JSON object payload."],
            rejected_reasons=list(errors or ["Missing JSON object payload."]),
            word_count=0,
            sentence_count=0,
            deterministic_checks=checks,
            needs_human_review_checks=needs_human_review,
        )

    try:
        output = AiExplanationOutput.model_validate(parsed_dict)
        checks["schema_valid"] = True
    except ValidationError as exc:
        errors.append(f"Schema validation failed: {exc.errors()[0]['msg']}")
        return None, ValidationResult(
            valid=False,
            errors=errors,
            rejected_reasons=list(errors),
            word_count=0,
            sentence_count=0,
            deterministic_checks=checks,
            needs_human_review_checks=needs_human_review,
        )

    explanation = output.explanation.strip()
    word_count = count_words(explanation)
    sentences = split_sentences(explanation)
    sentence_count = len(sentences)

    insufficient_round = (
        contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or contract.round_classification == RoundClassification.INDETERMINATE
        or not contract.facts
        or not contract.integrity_verified
    )

    if insufficient_round and not output.abstained:
        errors.append(
            f"Round quality is {contract.insight_quality.value} ({contract.round_classification.value}); must abstain."
        )
    elif output.abstained and explanation:
        errors.append("Abstained responses must set explanation to empty string.")
    elif output.abstained and not (output.abstention_reason or "").strip():
        errors.append("Abstained responses must provide non-empty abstention_reason.")
    else:
        checks["abstention_respected"] = True

    if output.abstained:
        checks["sentence_limit"] = len(sentences) == 0
        checks["word_limit"] = word_count == 0
        checks["fact_ids_valid"] = len(output.used_fact_ids) == 0 and len(output.claims) == 0
        if not checks["fact_ids_valid"]:
            errors.append("Abstained responses must leave used_fact_ids and claims empty.")
        for key in (
            "winner_orientation",
            "advantage_orientation",
            "numeric_consistency",
            "duration_binding",
            "weapon_binding",
            "player_entity_binding",
            "team_equipment_binding",
            "objective_consistency",
            "claim_relevance_and_alignment",
            "no_unsupported_speculation",
        ):
            checks[key] = True
        return output, ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            rejected_reasons=list(errors),
            word_count=word_count,
            sentence_count=sentence_count,
            deterministic_checks=checks,
            needs_human_review_checks=needs_human_review,
        )

    # Active non-abstained checks
    if sentence_count == 0 or sentence_count > 2:
        errors.append(f"Explanation must contain 1-2 sentences (got {sentence_count}).")
    else:
        checks["sentence_limit"] = True

    if word_count == 0 or word_count > 40:
        errors.append(f"Explanation exceeds 40-word budget (got {word_count} words).")
    else:
        checks["word_limit"] = True

    bindings = _collect_fact_bindings(contract)
    fact_by_id: dict[str, LLMFactInput] = bindings["fact_by_id"]

    # Fact ID check
    referenced_ids = set(output.used_fact_ids)
    for claim in output.claims:
        referenced_ids.update(claim.supporting_fact_ids)
    fact_errors: list[str] = []
    if not output.used_fact_ids:
        fact_errors.append("used_fact_ids cannot be empty when abstained=false.")
    if not output.claims:
        fact_errors.append("claims cannot be empty when abstained=false.")
    for claim in output.claims:
        if not claim.supporting_fact_ids:
            fact_errors.append(f"Claim missing supporting_fact_ids: {claim.text!r}")
    unknown_ids = sorted(fid for fid in referenced_ids if fid not in fact_by_id)
    if unknown_ids:
        fact_errors.append(f"Unknown or out-of-round fact_ids referenced: {unknown_ids}")
    if fact_errors:
        errors.extend(fact_errors)
    else:
        checks["fact_ids_valid"] = True

    combined_texts = [explanation, *(c.text for c in output.claims)]
    combined_text = " ".join(combined_texts)
    combined_low = combined_text.lower()
    clauses = [cl.strip() for t in combined_texts for cl in re.split(r"[.;,!]+", t) if cl.strip()]

    # Winner / loser orientation check
    win_name = (contract.winning_team_name or "").strip().lower()
    lose_name = (contract.losing_team_name or "").strip().lower()
    winner_ok = True
    if lose_name:
        rev_pats = [
            rf"\b{re.escape(lose_name)}\s+(?:won|took|secured|closed|defeated)\b",
            rf"\b{re.escape(win_name)}\s+lost\b" if win_name else r"$^",
            rf"\bdefeated\s+{re.escape(win_name)}\b" if win_name else r"$^",
        ]
        if any(re.search(p, combined_low) for p in rev_pats):
            errors.append(f"Winner/loser orientation reversed: implies {contract.losing_team_name} won.")
            winner_ok = False
    checks["winner_orientation"] = winner_ok

    # Advantage peak orientation check (e.g. losing team held 5v3, winning team cannot be said to have led 5v3 or loser overcome 5v3)
    adv_ok = True
    peak_fact = next((f for f in contract.facts if f.fact_type == FactType.ADVANTAGE_PEAK), None)
    if peak_fact and win_name and lose_name:
        l_surv = peak_fact.payload.loser_surviving  # type: ignore[union-attr]
        w_surv = peak_fact.payload.winner_surviving  # type: ignore[union-attr]
        ratio_pat = rf"(?:{l_surv}v{w_surv}|{w_surv}v{l_surv})"
        if re.search(rf"\b{re.escape(win_name)}\s+(?:led|held|built)\b[^.!?]*\b{ratio_pat}\b", combined_low):
            errors.append(f"Reversed advantage orientation: {contract.winning_team_name} trailed in {l_surv}v{w_surv}.")
            adv_ok = False
        if re.search(rf"\b{re.escape(lose_name)}\s+(?:overcame|overturned|erased|reversed)\b", combined_low):
            errors.append(f"Reversed advantage orientation: {contract.losing_team_name} lost the lead, not overcame it.")
            adv_ok = False
    checks["advantage_orientation"] = adv_ok

    # Numeric consistency
    found_nums = _extract_numeric_tokens(combined_text, contract)
    bad_nums = [
        n
        for n in found_nums
        if n not in bindings["allowed_numbers"] and n.replace(",", "") not in bindings["allowed_numbers"]
    ]
    if bad_nums:
        errors.append(f"Unverified numeric values not present in supplied facts: {bad_nums}")
    else:
        checks["numeric_consistency"] = True

    # Duration vs round-timestamp check
    dur_ok = True
    for dval in re.findall(r"\b(?:in|over|within)\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds)\b", combined_low):
        if dval not in bindings["allowed_durations"] and f"{float(dval):.1f}" not in bindings["allowed_durations"]:
            errors.append(f"Timestamp or invalid value {dval}s framed as a duration.")
            dur_ok = False
    checks["duration_binding"] = dur_ok

    # Player name allowlist check & player-bound kill-count / weapon checks
    known_players_by_low = {name.lower(): pid for pid, name in contract.player_labels.items() if name}
    known_teams_low = {name.lower() for name in contract.team_labels.values() if name}
    allowed_caps = (
        ALLOWED_CAPITALIZED_NON_PLAYER_WORDS
        | KNOWN_VALORANT_WEAPONS
        | known_teams_low
        | set(known_players_by_low.keys())
    )
    player_entity_ok = True
    for word in re.findall(r"\b[A-Z][A-Za-z0-9_-]{1,}\b", combined_text):
        wlow = word.lower()
        if wlow not in allowed_caps:
            errors.append(f"Unsupported player/entity name not in round labels: {word!r}")
            player_entity_ok = False

    # Per-clause player -> kill_count & player -> weapon binding checks
    weapon_ok = True
    for cl in clauses:
        cl_low = cl.lower()
        cl_players = [
            (pname_low, pid)
            for pname_low, pid in known_players_by_low.items()
            if re.search(rf"\b{re.escape(pname_low)}\b", cl_low)
        ]
        cl_weapons = [
            w for w in KNOWN_VALORANT_WEAPONS if re.search(rf"\b{re.escape(w)}\b", cl_low)
        ]
        for w in cl_weapons:
            if w not in bindings["allowed_weapons"]:
                errors.append(f"Unverified weapon {w!r} not in verified facts.")
                weapon_ok = False
        if len(cl_players) == 1 and cl_weapons:
            pname_low, pid = cl_players[0]
            allowed_pw = bindings["player_weapons"].get(pid, set())
            for w in cl_weapons:
                if w not in allowed_pw:
                    errors.append(f"Weapon {w!r} attributed to {pname_low!r}, not supported by player's facts.")
                    weapon_ok = False
        if len(cl_players) == 1:
            pname_low, pid = cl_players[0]
            for kstr in re.findall(r"\b(\d+)\s+(?:kills?|eliminations?)\b", cl_low):
                kint = int(kstr)
                allowed_kc = bindings["player_kill_counts"].get(pid, set())
                if allowed_kc and kint not in allowed_kc:
                    errors.append(
                        f"Kill count {kint} attributed to {pname_low!r} conflicts with verified counts {sorted(allowed_kc)}."
                    )
                    player_entity_ok = False
    checks["player_entity_binding"] = player_entity_ok
    checks["weapon_binding"] = weapon_ok

    # Team -> equipment total binding check
    eq_ok = True
    eq_fact = next((f for f in contract.facts if f.fact_type == FactType.EQUIPMENT_DISPARITY), None)
    if eq_fact and win_name and lose_name:
        w_val = eq_fact.payload.winner_equipment_value  # type: ignore[union-attr]
        l_val = eq_fact.payload.loser_equipment_value  # type: ignore[union-attr]
        w_num_pat = rf"(?:{w_val:,}|{w_val})"
        l_num_pat = rf"(?:{l_val:,}|{l_val})"
        if (
            re.search(rf"\b{re.escape(lose_name)}\b(?:\s*\(|\s+spent|\s+had|\s+held|\s+with|\s+on|\s+at)?\s*{w_num_pat}\b", combined_low)
            or re.search(rf"\b{w_num_pat}\s+(?:credits\s+)?(?:for|from|by)\s+{re.escape(lose_name)}\b", combined_low)
        ):
            errors.append(f"Winning team equipment value {w_val:,} misassigned to {contract.losing_team_name}.")
            eq_ok = False
        if (
            re.search(rf"\b{re.escape(win_name)}\b(?:\s*\(|\s+spent|\s+had|\s+held|\s+with|\s+on|\s+at)?\s*{l_num_pat}\b", combined_low)
            or re.search(rf"\b{l_num_pat}\s+(?:credits\s+)?(?:for|from|by)\s+{re.escape(win_name)}\b", combined_low)
        ):
            errors.append(f"Losing team equipment value {l_val:,} misassigned to {contract.winning_team_name}.")
            eq_ok = False
        for cl in clauses:
            cl_low = cl.lower()
            has_win = bool(re.search(rf"\b{re.escape(win_name)}\b", cl_low))
            has_lose = bool(re.search(rf"\b{re.escape(lose_name)}\b", cl_low))
            if has_win and not has_lose and re.search(rf"\b{l_num_pat}\b", cl):
                errors.append(f"Losing team equipment value {l_val:,} misassigned to {contract.winning_team_name}.")
                eq_ok = False
            if has_lose and not has_win and re.search(rf"\b{w_num_pat}\b", cl):
                errors.append(f"Winning team equipment value {w_val:,} misassigned to {contract.losing_team_name}.")
                eq_ok = False
    checks["team_equipment_binding"] = eq_ok

    # Objective consistency & objective actor check
    ending_reason = (contract.round_outcome_reason or "").upper()
    obj_facts = [
        f
        for f in contract.facts
        if f.fact_type
        in {
            FactType.OBJECTIVE_RESOLUTION,
            FactType.SPIKE_PLANT_CONTEXT,
            FactType.OBJECTIVE_WIN_AGAINST_NUMBERS,
        }
    ]
    fact_statuses = " ".join(
        str(getattr(f.payload, "objective_status", "")) + " " + str(getattr(f.payload, "ending_reason", ""))
        for f in obj_facts
    ).upper()
    objective_ok = True
    if re.search(r"\bdefus(?:e|ed|ing)\b", combined_low):
        defuse_completed = ending_reason in {"DEFUSE", "DEFUSED", "SPIKE_DEFUSE"} or "DEFUSED" in fact_statuses
        negated = re.search(
            r"\b(?:denied|stopped|interrupted|before|without|incomplete|attempt(?:ed)?)\s+(?:a\s+|the\s+)?defus",
            combined_low,
        ) or re.search(r"\bdefuse\s+(?:attempt|was\s+stopped|failed|incomplete)", combined_low)
        if not defuse_completed and not negated:
            errors.append("Claimed completed spike defuse without verified defuse completion.")
            objective_ok = False
    if re.search(r"\b(?:detonated|exploded)\b", combined_low):
        if not (ending_reason in {"DETONATE", "DETONATED", "EXPLODED"} or "DETONATED" in fact_statuses):
            errors.append("Claimed spike detonation without verified detonation.")
            objective_ok = False
    if bindings["player_plant_ids"]:
        for cl in clauses:
            cl_low = cl.lower()
            if re.search(r"\bplanted\b", cl_low):
                cl_players = [
                    pid
                    for pname_low, pid in known_players_by_low.items()
                    if re.search(rf"\b{re.escape(pname_low)}\b", cl_low)
                ]
                for pid in cl_players:
                    if pid not in bindings["player_plant_ids"]:
                        errors.append(f"Attributed spike plant to {pid!r}, not matching verified planter.")
                        objective_ok = False
    checks["objective_consistency"] = objective_ok

    # Resurrection / solo clutch guard
    has_res = any(
        f.fact_type in {FactType.RESURRECTION_IMPACT, FactType.TEMPORARY_DOWNED_STATE}
        for f in contract.facts
    )
    if has_res and re.search(r"\bsolo\s+clutch\b", combined_low):
        errors.append("Claimed 'solo clutch' despite resurrection/temporary downed context.")

    # Claim relevance + alignment between explanation and claims
    rel_ok = True
    exp_low = explanation.lower()
    for claim in output.claims:
        c_low = claim.text.lower()
        c_facts = [fact_by_id[fid] for fid in claim.supporting_fact_ids if fid in fact_by_id]
        c_types = {f.fact_type for f in c_facts}
        if re.search(r"\b(?:defus|detonat|explod|plant)", c_low) and not (
            c_types
            & {
                FactType.OBJECTIVE_RESOLUTION,
                FactType.SPIKE_PLANT_CONTEXT,
                FactType.OBJECTIVE_WIN_AGAINST_NUMBERS,
                FactType.CLUTCH_PERFORMANCE,
            }
        ):
            errors.append(f"Claim mentions spike/objective outcome without citing objective fact: {claim.text!r}")
            rel_ok = False
        if (
            re.search(r"\b(?:equipment|credits|disparity|loadout)", c_low)
            or any(re.search(rf"\b{re.escape(w)}\b", c_low) for w in KNOWN_VALORANT_WEAPONS)
        ) and not (
            c_types
            & {
                FactType.EQUIPMENT_DISPARITY,
                FactType.UNDER_EQUIPPED_KILL_WEAPONS,
                FactType.OBSERVED_WEAPON_CHANGE,
                FactType.OPENING_KILL,
                FactType.PLAYER_MULTI_KILL,
                FactType.UNANSWERED_ELIMINATION_SEQUENCE,
            }
        ):
            errors.append(f"Claim mentions weapons/equipment without citing weapon/equipment fact: {claim.text!r}")
            rel_ok = False
        if re.search(r"\b(?:resurrect|reviv)", c_low) and FactType.RESURRECTION_IMPACT not in c_types:
            errors.append(f"Claim mentions revival without citing RESURRECTION_IMPACT: {claim.text!r}")
            rel_ok = False
        # Alignment check: claim content entities must overlap explanation text
        claim_entities = [
            n
            for n in [*known_players_by_low.keys(), *known_teams_low]
            if re.search(rf"\b{re.escape(n)}\b", c_low)
        ]
        claim_words = {
            w
            for w in re.findall(r"[a-z]{4,}", c_low)
            if w not in {"that", "with", "this", "from", "round", "team", "won"}
        }
        if claim_entities and not any(re.search(rf"\b{re.escape(ent)}\b", exp_low) for ent in claim_entities):
            errors.append(f"Claim entity {claim_entities} missing from explanation text.")
            rel_ok = False
        elif claim_words and not any(w in exp_low for w in claim_words):
            errors.append(f"Claim text disconnected from actual explanation: {claim.text!r}")
            rel_ok = False
    checks["claim_relevance_and_alignment"] = rel_ok

    # Speculative phrasing
    spec_hits = [
        label for pat, label in UNSUPPORTED_SPECULATION_PATTERNS if re.search(pat, combined_low)
    ]
    if spec_hits:
        errors.append(f"Unsupported speculative/future-round phrasing: {spec_hits}")
    else:
        checks["no_unsupported_speculation"] = True

    return output, ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        rejected_reasons=list(errors),
        word_count=word_count,
        sentence_count=sentence_count,
        deterministic_checks=checks,
        needs_human_review_checks=needs_human_review,
    )


def validate_narrative_plan(
    plan: NarrativePlan,
    contract: LLMInputContract,
) -> ValidationResult:
    """Strictly validate NarrativePlan (selected facts, relationship, order, mandatory disambiguation)."""
    errors: list[str] = []
    checks: dict[str, bool] = {
        "schema_valid": True,
        "fact_ids_valid": False,
        "count_requirement": False,
        "mandatory_disambiguation_retained": False,
        "relationship_compatible": False,
        "abstention_respected": False,
    }
    valid_by_id = {f.fact_id: f for f in contract.facts}
    insufficient = (
        contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or contract.round_classification == RoundClassification.INDETERMINATE
        or not contract.facts
        or not contract.integrity_verified
    )

    if insufficient and not plan.abstained:
        errors.append("NarrativePlan must abstain when insight quality is insufficient.")
    else:
        checks["abstention_respected"] = True

    if plan.abstained:
        checks["fact_ids_valid"] = not plan.selected_fact_ids
        checks["count_requirement"] = True
        checks["mandatory_disambiguation_retained"] = True
        checks["relationship_compatible"] = plan.relationship_type == NarrativeRelationshipType.ABSTAIN
        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            rejected_reasons=list(errors),
            word_count=0,
            sentence_count=0,
            deterministic_checks=checks,
            needs_human_review_checks=["template_fluency"],
        )

    sel_ids = plan.selected_fact_ids
    if len(set(sel_ids)) != len(sel_ids):
        errors.append("selected_fact_ids must contain distinct facts.")
    bad_ids = [fid for fid in sel_ids if fid not in valid_by_id]
    if bad_ids or not sel_ids:
        errors.append(f"Invalid or empty selected_fact_ids: {bad_ids}")
    else:
        checks["fact_ids_valid"] = True

    req_min = 2 if len(contract.facts) >= 2 else 1
    if not (req_min <= len(sel_ids) <= 3):
        errors.append(f"NarrativePlan must select {req_min}-3 facts (got {len(sel_ids)}).")
    else:
        checks["count_requirement"] = True

    sel_facts = [valid_by_id[fid] for fid in sel_ids if fid in valid_by_id]
    sel_types = {f.fact_type for f in sel_facts}

    # Check mandatory disambiguation retention when present in contract
    disambig_ok = True
    has_res = any(f.fact_type == FactType.RESURRECTION_IMPACT for f in contract.facts)
    if has_res and FactType.RESURRECTION_IMPACT not in sel_types:
        errors.append("NarrativePlan omitted mandatory RESURRECTION_IMPACT disambiguator.")
        disambig_ok = False
    checks["mandatory_disambiguation_retained"] = disambig_ok

    # Relationship compatibility
    rel_ok = True
    rt = plan.relationship_type
    if rt == NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE and not (
        sel_types & {FactType.ADVANTAGE_PEAK, FactType.PARITY_RESTORED, FactType.UNANSWERED_ELIMINATION_SEQUENCE}
    ):
        errors.append("ADVANTAGE_REVERSAL_SEQUENCE requires numerical reversal facts.")
        rel_ok = False
    elif rt == NarrativeRelationshipType.OBJECTIVE_CLUTCH_SEQUENCE and not (
        FactType.CLUTCH_PERFORMANCE in sel_types
        and (sel_types & {FactType.OBJECTIVE_RESOLUTION, FactType.SPIKE_PLANT_CONTEXT, FactType.UNANSWERED_ELIMINATION_SEQUENCE})
    ):
        errors.append("OBJECTIVE_CLUTCH_SEQUENCE requires CLUTCH_PERFORMANCE + objective/clutch sequence fact.")
        rel_ok = False
    elif rt == NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION and not (
        FactType.EQUIPMENT_DISPARITY in sel_types
    ):
        errors.append("EQUIPMENT_DISPARITY_CONVERSION requires EQUIPMENT_DISPARITY.")
        rel_ok = False
    elif rt == NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL and not (
        FactType.RESURRECTION_IMPACT in sel_types
    ):
        errors.append("REVIVAL_ASSISTED_REVERSAL requires RESURRECTION_IMPACT.")
        rel_ok = False
    checks["relationship_compatible"] = rel_ok

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        rejected_reasons=list(errors),
        word_count=0,
        sentence_count=0,
        deterministic_checks=checks,
        needs_human_review_checks=["template_fluency"],
    )


def render_basic_recap(
    contract: LLMInputContract,
    *,
    canonical_round: Round | None = None,
) -> str:
    """Output A: credible scoreboard + chronological competitive kill-feed baseline."""
    winner = _team_name(contract, contract.winning_team_id) or contract.winning_team_id or "Winner"
    loser = _team_name(contract, contract.losing_team_id) or contract.losing_team_id
    reason_map = {
        "ELIMINATED": "ELIMINATION",
        "ELIMINATE": "ELIMINATION",
        "DETONATED": "DETONATION",
        "DETONATE": "DETONATION",
        "DEFUSED": "DEFUSE",
        "DEFUSE": "DEFUSE",
        "SPIKE_DEFUSE": "DEFUSE",
        "TIME_EXPIRED": "TIME_EXPIRED",
    }
    outcome = reason_map.get((contract.round_outcome_reason or "").upper(), contract.round_outcome_reason or "WIN")
    header = (
        f"Round {contract.round_number} ({winner} def. {loser} via {outcome})"
        if loser
        else f"Round {contract.round_number} ({winner} won via {outcome})"
    )

    if canonical_round is None:
        return f"{header}."

    kills = [
        ev
        for ev in sorted(canonical_round.events, key=lambda e: (e.sequence_index, e.event_id))
        if ev.event_type == CanonicalEventType.KILL
        and ev.event_category == EventCategory.COMPETITIVE
        and ev.actor_player_id
        and ev.target_player_id
        and ev.actor_player_id != ev.target_player_id
        and not (ev.weapon_id and str(ev.weapon_id).startswith("hazard:"))
    ]
    if not kills:
        return f"{header}: 0 eliminations recorded."

    kill_items: list[str] = []
    for ke in kills:
        kname = _player_name(contract, ke.actor_player_id) or ke.actor_player_id
        vname = _player_name(contract, ke.target_player_id) or ke.target_player_id
        wpart = f" ({ke.weapon_name})" if ke.weapon_name else ""
        kill_items.append(f"{kname}{wpart} -> {vname}")

    recap = f"{header}: {', '.join(kill_items)}."
    if count_words(recap) > 40:
        kept = []
        for item in kill_items:
            candidate = f"{header}: {', '.join([*kept, item])} ({len(kill_items)} total kills)."
            if count_words(candidate) <= 40:
                kept.append(item)
            else:
                break
        recap = f"{header}: {', '.join(kept)} ({len(kill_items)} total kills)."
    return recap


def _format_fact_clause(fact: LLMFactInput, contract: LLMInputContract) -> str | None:
    """Format one verified contextual fact cleanly without guessed substitutions."""
    p = fact.payload
    ft = fact.fact_type

    if ft == FactType.ADVANTAGE_PEAK:
        adv_team = _team_name(contract, p.losing_team_id)  # type: ignore[union-attr]
        dis_team = _team_name(contract, p.winning_team_id)  # type: ignore[union-attr]
        if not adv_team or not dis_team:
            return None
        return f"{adv_team} built a {p.loser_surviving}v{p.winner_surviving} player lead over {dis_team}"  # type: ignore[union-attr]

    if ft == FactType.UNANSWERED_ELIMINATION_SEQUENCE:
        team = _team_name(contract, p.team_id)  # type: ignore[union-attr]
        if not team:
            return None
        if p.duration_seconds is not None:  # type: ignore[union-attr]
            return f"{team} answered with {p.elimination_count} eliminations in {p.duration_seconds:.1f}s"  # type: ignore[union-attr]
        return f"{team} scored {p.elimination_count} unanswered eliminations"  # type: ignore[union-attr]

    if ft == FactType.PARITY_RESTORED:
        counts = p.alive_at_parity or {}  # type: ignore[union-attr]
        w_cnt = counts.get(contract.winning_team_id or "")
        l_cnt = counts.get(contract.losing_team_id or "")
        if w_cnt is not None and l_cnt is not None:
            return f"restoring parity at {w_cnt}v{l_cnt}"
        if len(counts) == 2:
            vals = list(counts.values())
            return f"restoring parity at {vals[0]}v{vals[1]}"
        return "restoring numerical parity"

    if ft == FactType.ADVANTAGE_TRANSFERRED:
        player = _player_name(contract, p.transferring_player_id)  # type: ignore[union-attr]
        w_cnt = p.alive_after_transfer.get(p.winning_team_id)  # type: ignore[union-attr]
        l_cnt = p.alive_after_transfer.get(p.losing_team_id)  # type: ignore[union-attr]
        who = player or _team_name(contract, p.winning_team_id) or p.winning_team_id  # type: ignore[union-attr]
        return f"{who} flipped the lead to {w_cnt}v{l_cnt}"

    if ft == FactType.CLUTCH_PERFORMANCE:
        player = _player_name(contract, p.clutch_player_id)  # type: ignore[union-attr]
        if not player:
            return None
        opp = p.initial_opponent_count  # type: ignore[union-attr]
        kills = p.subsequent_clutch_player_kills  # type: ignore[union-attr]
        if kills > 0:
            return f"{player} converted a 1v{opp} with {kills} clutch eliminations"
        return f"{player} converted a 1v{opp} clutch"

    if ft == FactType.SPIKE_PLANT_CONTEXT:
        counts = p.surviving_counts_at_plant or {}  # type: ignore[union-attr]
        att_id = p.planting_team_id or ""  # type: ignore[union-attr]
        if counts and att_id in counts:
            other = next((v for k, v in counts.items() if k != att_id), None)
            if other is not None:
                return f"planted the spike at {counts[att_id]}v{other}"
        return "planted the spike"

    if ft == FactType.OBJECTIVE_RESOLUTION:
        status = p.objective_status.upper()  # type: ignore[union-attr]
        if status == "DEFUSED":
            return "completed the spike defuse"
        if status == "DETONATED":
            if p.defuse_attempts > 0:  # type: ignore[union-attr]
                return f"detonated the spike after {p.defuse_attempts} stopped defuse attempt(s)"  # type: ignore[union-attr]
            return "detonated the spike"
        return f"resolved the objective ({status.lower()})"

    if ft == FactType.EQUIPMENT_DISPARITY:
        return (
            f"overcame a {p.winner_equipment_value:,}-vs-{p.loser_equipment_value:,} credit "  # type: ignore[union-attr]
            f"loadout gap ({p.equipment_ratio}x)"  # type: ignore[union-attr]
        )

    if ft == FactType.UNDER_EQUIPPED_KILL_WEAPONS:
        weapons = sorted({e.weapon_name for e in p.kill_weapons if e.weapon_name})  # type: ignore[union-attr]
        kcnt = len(p.kill_weapons)  # type: ignore[union-attr]
        if weapons and p.unknown_weapon_count == 0:  # type: ignore[union-attr]
            return f"scored {kcnt} eliminations with {', '.join(weapons)}"
        if weapons:
            return f"scored {kcnt} eliminations ({', '.join(weapons)}; partial weapon data)"
        return f"scored {kcnt} eliminations (weapon data unavailable)"

    if ft == FactType.RESURRECTION_IMPACT:
        target = _player_name(contract, p.revived_player_id)  # type: ignore[union-attr]
        if not target:
            return None
        return f"a revival restored {target} before the comeback"

    if ft == FactType.PLAYER_MULTI_KILL:
        player = _player_name(contract, p.player_id)  # type: ignore[union-attr]
        if not player:
            return None
        return f"{player} recorded {p.kill_count} eliminations"  # type: ignore[union-attr]

    return None


def _pick_best_facts_for_summary(contract: LLMInputContract) -> list[LLMFactInput]:
    """Select best non-overlapping winner-aligned facts without arbitrary dict overwriting."""
    winner_tid = contract.winning_team_id
    ordered: list[LLMFactInput] = []
    used_types: set[FactType] = set()

    # Keep mandatory disambiguators + core trigger anchors first
    def _pick(ft: FactType, *, prefer_winner: bool = True, max_by: Any = None) -> None:
        cands = [f for f in contract.facts if f.fact_type == ft]
        if not cands:
            return
        if prefer_winner and winner_tid:
            win_cands = [f for f in cands if f.subject_team_id == winner_tid]
            if win_cands:
                cands = win_cands
        chosen = max(cands, key=max_by) if max_by else cands[0]
        if chosen.fact_type not in used_types:
            used_types.add(chosen.fact_type)
            ordered.append(chosen)

    _pick(FactType.ADVANTAGE_PEAK, prefer_winner=False)
    _pick(FactType.EQUIPMENT_DISPARITY)
    _pick(FactType.CLUTCH_PERFORMANCE)
    _pick(FactType.RESURRECTION_IMPACT)
    _pick(
        FactType.UNANSWERED_ELIMINATION_SEQUENCE,
        max_by=lambda f: f.payload.elimination_count,  # type: ignore[union-attr]
    )
    _pick(FactType.UNDER_EQUIPPED_KILL_WEAPONS)
    _pick(FactType.PARITY_RESTORED)
    _pick(FactType.OBJECTIVE_RESOLUTION)
    return ordered


def _finalize_rendered_text(
    text: str,
    *,
    is_limited: bool,
) -> tuple[str | None, bool]:
    """Enforce <=40w / <=2s post-render and preserve uncertainty on LIMITED_EVIDENCE."""
    clean = re.sub(r"\s+", " ", text).strip()
    if is_limited and "limited" not in clean.lower() and "unavailable" not in clean.lower() and "partial" not in clean.lower():
        clean = f"{clean.rstrip('.')} (limited telemetry)."
    if count_words(clean) > 40 or not (1 <= len(split_sentences(clean)) <= 2):
        return None, False
    return clean, True


def render_contextual_deterministic_summary(contract: LLMInputContract) -> str | None:
    """Output B & Fallback: strict <=40w, <=2s factual rendering (returns None to abstain)."""
    if (
        contract.round_classification == RoundClassification.INDETERMINATE
        or contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or not contract.facts
        or not contract.integrity_verified
    ):
        return None

    winner = _team_name(contract, contract.winning_team_id)
    if not winner:
        return None

    best_facts = _pick_best_facts_for_summary(contract)
    clauses: list[str] = []
    for fact in best_facts:
        c = _format_fact_clause(fact, contract)
        if c:
            clauses.append(c)

    if not clauses:
        return None

    is_limited = contract.insight_quality == InsightQuality.LIMITED_EVIDENCE
    # Try up to 3 clauses, shrinking down cleanly if word budget > 40
    for n_clauses in (3, 2, 1):
        sub = clauses[:n_clauses]
        if not sub:
            continue
        if len(sub) >= 2:
            body = f"{winner} won Round {contract.round_number}: {sub[0]}; {'; '.join(sub[1:])}."
        else:
            body = f"{winner} won Round {contract.round_number}: {sub[0]}."
        final_text, ok = _finalize_rendered_text(body, is_limited=is_limited)
        if ok and final_text:
            return final_text
    return None


def render_narrative_plan(
    plan: NarrativePlan,
    contract: LLMInputContract,
) -> tuple[str | None, str | None, list[str]]:
    """Deterministically render both headline & explanation from verified NarrativePlan."""
    val = validate_narrative_plan(plan, contract)
    if not val.valid:
        return None, None, val.errors
    if plan.abstained:
        return None, None, []

    winner = _team_name(contract, contract.winning_team_id)
    if not winner:
        return None, None, ["Missing verified winning team label for rendering."]

    fact_map = {f.fact_id: f for f in contract.facts}
    order_ids = plan.narrative_order or plan.selected_fact_ids
    selected = [fact_map[fid] for fid in order_ids if fid in fact_map]

    headline_map = {
        NarrativeRelationshipType.ADVANTAGE_REVERSAL_SEQUENCE: f"{winner} overturned Round {contract.round_number} deficit",
        NarrativeRelationshipType.OBJECTIVE_CLUTCH_SEQUENCE: f"{winner} closed Round {contract.round_number} clutch",
        NarrativeRelationshipType.EQUIPMENT_DISPARITY_CONVERSION: f"{winner} won Round {contract.round_number} on lower buy",
        NarrativeRelationshipType.REVIVAL_ASSISTED_REVERSAL: f"{winner} reversed Round {contract.round_number} post-revive",
        NarrativeRelationshipType.MIXED_CONTEXT: f"{winner} won Round {contract.round_number} upset",
    }
    headline = headline_map.get(plan.relationship_type, f"{winner} won Round {contract.round_number}")

    clauses = [c for c in (_format_fact_clause(f, contract) for f in selected) if c]
    if not clauses:
        return None, None, ["No renderable verified clauses for selected facts."]

    is_limited = contract.insight_quality == InsightQuality.LIMITED_EVIDENCE
    for k in range(len(clauses), 0, -1):
        sub = clauses[:k]
        if len(sub) == 1:
            candidate = f"{headline}. {sub[0][0].upper() + sub[0][1:]}."
        else:
            joined = f"{sub[0][0].upper() + sub[0][1:]}, {'; '.join(sub[1:])}."
            candidate = f"{headline}. {joined}"
        rendered, ok = _finalize_rendered_text(candidate, is_limited=is_limited)
        if ok and rendered:
            return headline, rendered, []
    return None, None, ["Rendered NarrativePlan exceeded 40-word / 2-sentence limits."]


def _enforce_policy_for_provider(contract: LLMInputContract, provider: BaseAiProvider) -> None:
    """Enforce centralized permission policy strictly for both external & local providers."""
    is_external = getattr(provider, "is_external", True)
    action = (
        GovernanceAction.EXTERNAL_MODEL_INFERENCE
        if is_external
        else GovernanceAction.LOCAL_MODEL_INFERENCE
    )
    endpoint = None if is_external else getattr(provider, "base_url", None)
    decision = evaluate_permission_policy(
        contract.provenance,
        action=action,
        local_endpoint_url=endpoint,
    )
    if not decision.allowed:
        raise PermissionDeniedError(decision.reason)


def _should_pre_abstain(
    contract: LLMInputContract,
    *,
    allow_negative_control_probe: bool,
) -> tuple[bool, str | None, DeliveryLabel]:
    """Return early zero-API-call outcome for normal or insufficient rounds."""
    if contract.round_classification == RoundClassification.NORMAL:
        return True, "Normal round: remain silent without unsolicited AI explanation.", DeliveryLabel.SILENT_NORMAL_ROUND
    insufficient = (
        contract.round_classification == RoundClassification.INDETERMINATE
        or contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or not contract.facts
        or not contract.integrity_verified
    )
    if insufficient and not allow_negative_control_probe:
        return (
            True,
            f"Pre-abstained ({contract.insight_quality.value}): zero unnecessary provider calls.",
            DeliveryLabel.ABSTAINED,
        )
    return False, None, DeliveryLabel.GROUNDED_AI


def run_with_single_retry(
    *,
    contract: LLMInputContract,
    provider: BaseAiProvider,
    max_retries: int = 1,
    system_prompt: str = GROUNDED_SYSTEM_PROMPT,
    allow_negative_control_probe: bool = False,
) -> ExecutionOutcome:
    """Execute experimental free-form grounded synthesis with policy gate, retry cap, and metrics."""
    t_start = time.perf_counter()
    metrics = ExperimentExecutionMetrics()
    diagnostics = DiagnosticAudit()

    pre_stop, pre_reason, pre_label = _should_pre_abstain(
        contract, allow_negative_control_probe=allow_negative_control_probe
    )
    if pre_stop:
        if pre_label == DeliveryLabel.ABSTAINED:
            metrics.abstention_count = 1
        metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return ExecutionOutcome(
            deliverable=DeliverableExplanation(
                text=None,
                delivery_label=pre_label,
                abstained=(pre_label == DeliveryLabel.ABSTAINED),
                abstention_reason=pre_reason,
                uncertainty_preserved=True,
            ),
            metrics=metrics,
            diagnostics=diagnostics,
        )

    _enforce_policy_for_provider(contract, provider)

    allowed_retries = min(1, max(0, max_retries))
    current_prompt = build_user_prompt(contract)
    last_validation: ValidationResult | None = None

    for attempt_idx in range(1 + allowed_retries):
        metrics.attempts = attempt_idx + 1
        metrics.provider_request_count += 1
        metrics.retried = attempt_idx > 0
        try:
            resp: ProviderResponse = provider.generate_structured(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                response_schema=AiExplanationOutput,
            )
        except PermissionDeniedError:
            raise
        except ProviderExecutionError as exc:
            err_msg = sanitize_error_text(str(exc))
            diagnostics.sanitized_errors.append(err_msg)
            diagnostics.rejected_outputs.append(
                {"attempt": attempt_idx + 1, "provider_error": err_msg, "retryable": exc.is_retryable}
            )
            metrics.rejected_response_count += 1
            if exc.is_retryable and attempt_idx < allowed_retries:
                current_prompt = build_retry_user_prompt(contract, [f"Previous transient provider error: {err_msg}"])
                continue
            break

        metrics.provider_latency_ms = round(metrics.provider_latency_ms + resp.latency_ms, 2)
        if attempt_idx > 0:
            metrics.retry_latency_ms = round(metrics.retry_latency_ms + resp.latency_ms, 2)
        metrics.input_tokens += resp.input_tokens or 0
        metrics.output_tokens += resp.output_tokens or 0
        metrics.thoughts_tokens += resp.thoughts_tokens or 0
        metrics.total_tokens += resp.total_tokens or ((resp.input_tokens or 0) + (resp.output_tokens or 0))

        t_val = time.perf_counter()
        payload: dict[str, Any] | str = resp.parsed_json if resp.parsed_json is not None else resp.raw_text
        parsed_out, validation = validate_ai_output(payload, contract)
        metrics.validation_latency_ms = round(
            metrics.validation_latency_ms + (time.perf_counter() - t_val) * 1000.0, 2
        )
        last_validation = validation
        diagnostics.validation = validation

        if validation.valid and parsed_out is not None:
            if parsed_out.abstained:
                metrics.abstention_count += 1
                metrics.accepted_response_count += 1
                metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                return ExecutionOutcome(
                    deliverable=DeliverableExplanation(
                        text=None,
                        delivery_label=DeliveryLabel.ABSTAINED,
                        abstained=True,
                        abstention_reason=parsed_out.abstention_reason,
                        uncertainty_preserved=True,
                    ),
                    metrics=metrics,
                    diagnostics=diagnostics,
                    final_structured_output=parsed_out,
                )
            exp_text = parsed_out.explanation.strip()
            metrics.accepted_response_count += 1
            metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            return ExecutionOutcome(
                deliverable=DeliverableExplanation(
                    text=exp_text,
                    delivery_label=DeliveryLabel.GROUNDED_AI,
                    abstained=False,
                    uncertainty_preserved=(contract.insight_quality != InsightQuality.LIMITED_EVIDENCE),
                    word_count=validation.word_count,
                    sentence_count=validation.sentence_count,
                ),
                metrics=metrics,
                diagnostics=diagnostics,
                final_structured_output=parsed_out,
            )

        metrics.rejected_response_count += 1
        metrics.failed_attempts_latency_ms = round(metrics.failed_attempts_latency_ms + resp.latency_ms, 2)
        diagnostics.rejected_outputs.append(
            {
                "attempt": attempt_idx + 1,
                "raw_text": resp.raw_text,
                "parsed_json": resp.parsed_json,
                "errors": list(validation.errors),
            }
        )
        if attempt_idx < allowed_retries:
            current_prompt = build_retry_user_prompt(contract, validation.errors)

    # Deterministic fallback (abstain cleanly if fallback cannot validate)
    t_rend = time.perf_counter()
    fallback_text = render_contextual_deterministic_summary(contract)
    metrics.rendering_latency_ms = round((time.perf_counter() - t_rend) * 1000.0, 2)
    if fallback_text is None:
        metrics.abstention_count += 1
        metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return ExecutionOutcome(
            deliverable=DeliverableExplanation(
                text=None,
                delivery_label=DeliveryLabel.ABSTAINED,
                abstained=True,
                abstention_reason="Fallback deterministic renderer abstained due to insufficient verifiable content.",
                uncertainty_preserved=True,
            ),
            metrics=metrics,
            diagnostics=diagnostics,
        )

    metrics.fallback_count += 1
    metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    return ExecutionOutcome(
        deliverable=DeliverableExplanation(
            text=fallback_text,
            delivery_label=DeliveryLabel.DETERMINISTIC_SUMMARY,
            abstained=False,
            abstention_reason=(
                f"AI rejected or failed; served verified deterministic fallback. Last errors: {last_validation.errors if last_validation else diagnostics.sanitized_errors}"
            ),
            uncertainty_preserved=True,
            word_count=count_words(fallback_text),
            sentence_count=len(split_sentences(fallback_text)),
        ),
        metrics=metrics,
        diagnostics=diagnostics,
    )


def run_narrative_plan(
    *,
    contract: LLMInputContract,
    provider: BaseAiProvider,
    max_retries: int = 1,
    allow_negative_control_probe: bool = False,
) -> ExecutionOutcome:
    """Execute safe production-candidate NarrativePlan selection + deterministic rendering."""
    t_start = time.perf_counter()
    metrics = ExperimentExecutionMetrics()
    diagnostics = DiagnosticAudit()

    pre_stop, pre_reason, pre_label = _should_pre_abstain(
        contract, allow_negative_control_probe=allow_negative_control_probe
    )
    if pre_stop:
        if pre_label == DeliveryLabel.ABSTAINED:
            metrics.abstention_count = 1
        metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return ExecutionOutcome(
            deliverable=DeliverableExplanation(
                text=None,
                delivery_label=pre_label,
                abstained=(pre_label == DeliveryLabel.ABSTAINED),
                abstention_reason=pre_reason,
                uncertainty_preserved=True,
            ),
            metrics=metrics,
            diagnostics=diagnostics,
        )

    _enforce_policy_for_provider(contract, provider)

    allowed_retries = min(1, max(0, max_retries))
    current_prompt = build_narrative_plan_user_prompt(contract)

    for attempt_idx in range(1 + allowed_retries):
        metrics.attempts = attempt_idx + 1
        metrics.provider_request_count += 1
        metrics.retried = attempt_idx > 0
        try:
            resp: ProviderResponse = provider.generate_structured(
                system_prompt=NARRATIVE_PLAN_SYSTEM_PROMPT,
                user_prompt=current_prompt,
                response_schema=NarrativePlan,
            )
        except PermissionDeniedError:
            raise
        except ProviderExecutionError as exc:
            err_msg = sanitize_error_text(str(exc))
            diagnostics.sanitized_errors.append(err_msg)
            diagnostics.rejected_outputs.append(
                {"attempt": attempt_idx + 1, "provider_error": err_msg, "retryable": exc.is_retryable}
            )
            metrics.rejected_response_count += 1
            if exc.is_retryable and attempt_idx < allowed_retries:
                current_prompt = build_retry_user_prompt(contract, [f"Previous transient provider error: {err_msg}"])
                continue
            break

        metrics.provider_latency_ms = round(metrics.provider_latency_ms + resp.latency_ms, 2)
        if attempt_idx > 0:
            metrics.retry_latency_ms = round(metrics.retry_latency_ms + resp.latency_ms, 2)
        metrics.input_tokens += resp.input_tokens or 0
        metrics.output_tokens += resp.output_tokens or 0
        metrics.thoughts_tokens += resp.thoughts_tokens or 0
        metrics.total_tokens += resp.total_tokens or ((resp.input_tokens or 0) + (resp.output_tokens or 0))

        t_val = time.perf_counter()
        try:
            raw_obj = resp.parsed_json if resp.parsed_json is not None else json.loads(resp.raw_text)
            plan = NarrativePlan.model_validate(raw_obj)
        except Exception as exc:
            err_s = sanitize_error_text(str(exc))
            metrics.validation_latency_ms = round(
                metrics.validation_latency_ms + (time.perf_counter() - t_val) * 1000.0, 2
            )
            metrics.rejected_response_count += 1
            metrics.failed_attempts_latency_ms = round(metrics.failed_attempts_latency_ms + resp.latency_ms, 2)
            diagnostics.rejected_outputs.append({"attempt": attempt_idx + 1, "raw_text": resp.raw_text, "errors": [err_s]})
            if attempt_idx < allowed_retries:
                current_prompt = build_retry_user_prompt(contract, [err_s])
            continue

        val = validate_narrative_plan(plan, contract)
        metrics.validation_latency_ms = round(
            metrics.validation_latency_ms + (time.perf_counter() - t_val) * 1000.0, 2
        )
        diagnostics.validation = val

        if not val.valid:
            metrics.rejected_response_count += 1
            metrics.failed_attempts_latency_ms = round(metrics.failed_attempts_latency_ms + resp.latency_ms, 2)
            diagnostics.rejected_outputs.append(
                {"attempt": attempt_idx + 1, "parsed_json": resp.parsed_json, "errors": list(val.errors)}
            )
            if attempt_idx < allowed_retries:
                current_prompt = build_retry_user_prompt(contract, val.errors)
            continue

        if plan.abstained:
            metrics.abstention_count += 1
            metrics.accepted_response_count += 1
            metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
            return ExecutionOutcome(
                deliverable=DeliverableExplanation(
                    text=None,
                    delivery_label=DeliveryLabel.ABSTAINED,
                    abstained=True,
                    abstention_reason=plan.abstention_reason,
                    uncertainty_preserved=True,
                ),
                metrics=metrics,
                diagnostics=diagnostics,
                final_structured_output=plan,
            )

        t_rend = time.perf_counter()
        headline, rendered_text, rend_errs = render_narrative_plan(plan, contract)
        metrics.rendering_latency_ms = round(
            metrics.rendering_latency_ms + (time.perf_counter() - t_rend) * 1000.0, 2
        )
        if rend_errs or not rendered_text:
            metrics.rejected_response_count += 1
            diagnostics.rejected_outputs.append({"attempt": attempt_idx + 1, "errors": rend_errs})
            if attempt_idx < allowed_retries:
                current_prompt = build_retry_user_prompt(contract, rend_errs)
            continue

        metrics.accepted_response_count += 1
        metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return ExecutionOutcome(
            deliverable=DeliverableExplanation(
                text=rendered_text,
                headline=headline,
                delivery_label=DeliveryLabel.DETERMINISTIC_NARRATIVE_PLAN,
                abstained=False,
                uncertainty_preserved=True,
                word_count=count_words(rendered_text),
                sentence_count=len(split_sentences(rendered_text)),
            ),
            metrics=metrics,
            diagnostics=diagnostics,
            final_structured_output=plan,
        )

    t_rend = time.perf_counter()
    fallback_text = render_contextual_deterministic_summary(contract)
    metrics.rendering_latency_ms = round(metrics.rendering_latency_ms + (time.perf_counter() - t_rend) * 1000.0, 2)
    if fallback_text is None:
        metrics.abstention_count += 1
        metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return ExecutionOutcome(
            deliverable=DeliverableExplanation(
                text=None,
                delivery_label=DeliveryLabel.ABSTAINED,
                abstained=True,
                abstention_reason="Narrative plan and deterministic fallback both abstained.",
                uncertainty_preserved=True,
            ),
            metrics=metrics,
            diagnostics=diagnostics,
        )

    metrics.fallback_count += 1
    metrics.end_to_end_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    return ExecutionOutcome(
        deliverable=DeliverableExplanation(
            text=fallback_text,
            delivery_label=DeliveryLabel.DETERMINISTIC_SUMMARY,
            abstained=False,
            abstention_reason="NarrativePlan rejected/failed; served verified deterministic fallback.",
            uncertainty_preserved=True,
            word_count=count_words(fallback_text),
            sentence_count=len(split_sentences(fallback_text)),
        ),
        metrics=metrics,
        diagnostics=diagnostics,
    )
