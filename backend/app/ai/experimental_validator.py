"""Deterministic Output A/B renderers, Phase 4A validation checks, and max-1-retry runner."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from app.schemas.insights import InsightQuality
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification

from .prompts import (
    GROUNDED_SYSTEM_PROMPT,
    build_retry_user_prompt,
    build_user_prompt,
)
from .provider import BaseAiProvider, PermissionDeniedError, ProviderExecutionError
from .schemas import (
    AiExplanationOutput,
    DeliveryLabel,
    ExternalAiPermissionStatus,
    FactSelectionPlan,
    LLMFactInput,
    LLMInputContract,
    ProviderResponse,
    RetryExecutionResult,
    ValidationResult,
    check_external_ai_permission,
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
}

UNSUPPORTED_SPECULATION_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bfaked?\b", "speculative tactic ('fake')"),
    (r"\bfake rotate\b", "speculative tactic ('fake rotate')"),
    (r"\bintentional(?:ly)?\b", "unsupported player intent ('intentionally')"),
    (r"\bwanted to\b", "unsupported player intent ('wanted to')"),
    (r"\bdecided to\b", "unsupported player intent ('decided to')"),
    (r"\bexpected\b", "unsupported player expectation ('expected')"),
    (r"\bmisread\b", "unsupported tactical reading ('misread')"),
    (r"\boutsmarted\b", "unsupported tactical characterization ('outsmarted')"),
    (r"\bpanicked\b", "unsupported psychological state ('panicked')"),
    (r"\bover[- ]?rotated\b", "unsupported positional rotation ('over-rotated')"),
    (r"\bbad comms\b", "unsupported comms claim ('bad comms')"),
    (r"\blucked out\b", "unsupported subjective commentary ('lucked out')"),
    (r"\bnext round\b", "disallowed future-round reference ('next round')"),
    (r"\bfuture round\b", "disallowed future-round reference ('future round')"),
    (r"\bfollowing round\b", "disallowed future-round reference ('following round')"),
)


def count_words(text: str) -> int:
    """Count non-whitespace word tokens consistently across checks."""
    stripped = text.strip()
    if not stripped:
        return 0
    return len(re.findall(r"\S+", stripped))


def split_sentences(text: str) -> list[str]:
    """Split explanation text into sentences while preserving decimals like 3.8s."""
    stripped = text.strip()
    if not stripped:
        return []
    parts = re.split(r"[.!?]+(?:\s+|$)", stripped)
    return [p.strip() for p in parts if p.strip()]


def _collect_allowed_numbers_and_weapons(
    contract: LLMInputContract,
) -> tuple[set[str], set[str], set[str]]:
    allowed_numbers: set[str] = {str(contract.round_number)}
    allowed_weapons: set[str] = set()
    allowed_tokens: set[str] = set()

    def _walk(val: Any) -> None:
        if isinstance(val, bool):
            return
        if isinstance(val, int):
            allowed_numbers.add(str(val))
            allowed_numbers.add(f"{val:,}")
        elif isinstance(val, float):
            allowed_numbers.add(str(val))
            allowed_numbers.add(f"{val:.1f}")
            allowed_numbers.add(f"{val:.2f}")
            if val.is_integer():
                allowed_numbers.add(str(int(val)))
        elif isinstance(val, str):
            low = val.lower()
            for weapon in KNOWN_VALORANT_WEAPONS:
                if re.search(rf"\b{re.escape(weapon)}\b", low):
                    allowed_weapons.add(weapon)
            for num in re.findall(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", val):
                allowed_numbers.add(num)
                allowed_numbers.add(num.replace(",", ""))
        elif isinstance(val, dict):
            for k, v in val.items():
                allowed_tokens.add(str(k).lower())
                _walk(v)
        elif isinstance(val, list):
            for item in val:
                _walk(item)

    for fact in contract.facts:
        if fact.fact_type == "CLUTCH_PERFORMANCE":
            allowed_numbers.add("1")
        _walk(fact.typed_values)

    return allowed_numbers, allowed_weapons, allowed_tokens


def _extract_numeric_tokens(text: str, contract: LLMInputContract) -> list[str]:
    cleaned = text
    for name in list(contract.team_labels.values()) + list(contract.player_labels.values()):
        if name:
            cleaned = re.sub(re.escape(name), " ", cleaned, flags=re.IGNORECASE)
    # Strip known IDs if referenced directly
    cleaned = re.sub(r"\b(?:fact|round|match|team|player)[_-]?[A-Za-z0-9_-]*\b", " ", cleaned)
    nums: list[str] = []
    # Expand NvM patterns (e.g., 5v3, 1v2) into individual numbers
    for a, b in re.findall(r"\b(\d+)v(\d+)\b", cleaned):
        nums.extend([a, b])
    cleaned = re.sub(r"\b\d+v\d+\b", " ", cleaned)
    # Strip trailing 's' / 'x' unit suffix on numbers (e.g., 4.0s, 0.22x)
    nums.extend(re.findall(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)(?=[sx]?\b)", cleaned))
    return nums


def validate_ai_output(
    raw_or_parsed: dict[str, Any] | str,
    contract: LLMInputContract,
) -> tuple[AiExplanationOutput | None, ValidationResult]:
    """Validate structured AI explanation output strictly against supplied RoundLens facts."""
    errors: list[str] = []
    checks: dict[str, bool] = {
        "schema_valid": False,
        "sentence_limit": False,
        "word_limit": False,
        "fact_ids_valid": False,
        "abstention_respected": False,
        "winner_orientation": False,
        "numeric_consistency": False,
        "weapon_consistency": False,
        "objective_consistency": False,
        "no_unsupported_speculation": False,
    }
    needs_human_review = [
        "nuanced_paraphrase_faithfulness",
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

    # Abstention expectation when round is insufficient or outcome-only
    insufficient_round = (
        contract.insight_quality
        in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or contract.round_classification == RoundClassification.INDETERMINATE
        or len(contract.facts) == 0
    )

    if insufficient_round and not output.abstained:
        errors.append(
            f"Round quality is {contract.insight_quality.value} ({contract.round_classification.value}); "
            "model must abstain rather than generate an explanation."
        )
    elif output.abstained and explanation:
        errors.append("Abstained responses must set explanation to an empty string.")
    elif output.abstained and not (output.abstention_reason or "").strip():
        errors.append("Abstained responses must provide a non-empty abstention_reason.")
    else:
        checks["abstention_respected"] = True

    if output.abstained:
        checks["sentence_limit"] = len(sentences) == 0
        checks["word_limit"] = word_count == 0
        checks["fact_ids_valid"] = len(output.used_fact_ids) == 0 and len(output.claims) == 0
        if not checks["fact_ids_valid"]:
            errors.append("Abstained responses must leave used_fact_ids and claims empty.")
        checks["winner_orientation"] = True
        checks["numeric_consistency"] = True
        checks["weapon_consistency"] = True
        checks["objective_consistency"] = True
        checks["no_unsupported_speculation"] = True
        valid = len(errors) == 0
        return output, ValidationResult(
            valid=valid,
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

    # Fact ID provenance checks
    valid_fact_ids = {f.fact_id for f in contract.facts}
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
    unknown_ids = sorted(fid for fid in referenced_ids if fid not in valid_fact_ids)
    if unknown_ids:
        fact_errors.append(f"Unknown or out-of-round fact_ids referenced: {unknown_ids}")
    if fact_errors:
        errors.extend(fact_errors)
    else:
        checks["fact_ids_valid"] = True

    combined_text = " ".join([explanation] + [c.text for c in output.claims])
    combined_low = combined_text.lower()

    # Winner / loser orientation checks
    win_name = (contract.winning_team_name or "").strip().lower()
    lose_name = (contract.losing_team_name or "").strip().lower()
    winner_ok = True
    if lose_name:
        reversed_patterns = [
            rf"\b{re.escape(lose_name)}\s+(?:won|took|secured|closed|defeated)\b",
            rf"\b{re.escape(win_name)}\s+lost\b" if win_name else r"$^",
            rf"\bdefeated\s+{re.escape(win_name)}\b" if win_name else r"$^",
        ]
        for pat in reversed_patterns:
            if re.search(pat, combined_low):
                errors.append(
                    f"Winner/loser orientation reversed: text implies {contract.losing_team_name} won."
                )
                winner_ok = False
                break
    checks["winner_orientation"] = winner_ok

    # Numeric and weapon checks
    allowed_numbers, allowed_weapons, _ = _collect_allowed_numbers_and_weapons(contract)
    found_nums = _extract_numeric_tokens(combined_text, contract)
    bad_nums = [
        n
        for n in found_nums
        if n not in allowed_numbers and n.replace(",", "") not in allowed_numbers
    ]
    if bad_nums:
        errors.append(f"Unverified numeric values not present in supplied facts: {bad_nums}")
    else:
        checks["numeric_consistency"] = True

    mentioned_weapons = {
        w for w in KNOWN_VALORANT_WEAPONS if re.search(rf"\b{re.escape(w)}\b", combined_low)
    }
    bad_weapons = sorted(w for w in mentioned_weapons if w not in allowed_weapons)
    if bad_weapons:
        errors.append(f"Unverified weapon names not supported by facts: {bad_weapons}")
    else:
        checks["weapon_consistency"] = True

    # Objective attempt vs completion checks
    ending_reason = (contract.round_outcome_reason or "").upper()
    obj_facts = [
        f
        for f in contract.facts
        if f.fact_type in {"OBJECTIVE_RESOLUTION", "SPIKE_PLANT_CONTEXT", "OBJECTIVE_WIN_AGAINST_NUMBERS"}
    ]
    fact_statuses = " ".join(
        str(f.typed_values.get("objective_status", ""))
        + " "
        + str(f.typed_values.get("ending_reason", ""))
        for f in obj_facts
    ).upper()
    objective_ok = True
    if re.search(r"\bdefus(?:e|ed|ing)\b", combined_low):
        # Allow explicitly stating defuse attempt was stopped/failed, reject claiming completed defuse
        defuse_completed = ending_reason in {"DEFUSE", "DEFUSED"} or "DEFUSED" in fact_statuses
        negated_defuse = re.search(
            r"\b(?:denied|stopped|interrupted|before|without|incomplete|attempt(?:ed)?)\s+(?:a\s+|the\s+)?defus",
            combined_low,
        ) or re.search(r"\bdefuse\s+(?:attempt|was\s+stopped|failed|incomplete)", combined_low)
        if not defuse_completed and not negated_defuse:
            errors.append(
                "Claimed spike defuse completion, but round facts do not verify a completed defuse."
            )
            objective_ok = False
    if re.search(r"\b(?:detonated|exploded)\b", combined_low):
        detonate_completed = (
            ending_reason in {"DETONATE", "DETONATED", "EXPLODED"}
            or "DETONATED" in fact_statuses
            or "EXPLODED" in fact_statuses
        )
        if not detonate_completed:
            errors.append(
                "Claimed spike detonation, but round facts do not verify detonation."
            )
            objective_ok = False
    checks["objective_consistency"] = objective_ok

    # Resurrection / solo clutch consistency check
    has_res = any(f.fact_type in {"RESURRECTION_IMPACT", "TEMPORARY_DOWNED_STATE"} for f in contract.facts)
    if has_res and re.search(r"\bsolo\s+clutch\b", combined_low):
        errors.append(
            "Claimed 'solo clutch' despite resurrection/temporary downed state fact requiring multi-player context."
        )

    # Unsupported speculation / tactical invention / future-round reference
    spec_hits = [
        label for pat, label in UNSUPPORTED_SPECULATION_PATTERNS if re.search(pat, combined_low)
    ]
    if spec_hits:
        errors.append(f"Unsupported tactical/speculative/future-round phrasing: {spec_hits}")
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


def render_basic_recap(
    contract: LLMInputContract,
    *,
    canonical_round: Round | None = None,
) -> str:
    """Output A: deterministic scoreboard + basic kill sequence only (no contextual facts)."""
    winner = contract.winning_team_name or contract.winning_team_id or "Winning team"
    reason_map = {
        "ELIMINATED": "by eliminating the opposing squad",
        "DETONATED": "via spike detonation",
        "DEFUSED": "by defusing the spike",
        "TIME_EXPIRED": "as round time expired",
    }
    outcome_phrase = reason_map.get(
        (contract.round_outcome_reason or "").upper(),
        f"({contract.round_outcome_reason})" if contract.round_outcome_reason else "",
    )
    if canonical_round is not None:
        kill_count = sum(1 for ev in canonical_round.events if ev.event_type.value == "PLAYER_DIED")
        kill_clause = f" {kill_count} eliminations were recorded." if kill_count else ""
    else:
        kill_clause = ""
    return f"Round {contract.round_number}: {winner} won {outcome_phrase}.{kill_clause}".replace(
        "  ", " "
    ).strip()


def _format_fact_clause(fact: LLMFactInput, contract: LLMInputContract) -> str | None:
    tv = fact.typed_values
    tlabels = contract.team_labels
    plabels = contract.player_labels
    ft = fact.fact_type

    if ft == "ADVANTAGE_PEAK":
        adv_team = tlabels.get(str(tv.get("losing_team_id", "")), tv.get("losing_team_id", "Opponent"))
        dis_team = tlabels.get(str(tv.get("winning_team_id", "")), tv.get("winning_team_id", "Winner"))
        return (
            f"{adv_team} built a {tv.get('loser_surviving')}v{tv.get('winner_surviving')} "
            f"player advantage over {dis_team}"
        )
    if ft == "UNANSWERED_ELIMINATION_SEQUENCE":
        team = tlabels.get(str(tv.get("team_id", fact.subject_team_id or "")), "The winning team")
        kills = tv.get("elimination_count")
        dur = tv.get("duration_seconds")
        if dur is not None:
            return f"{team} answered with {kills} unanswered eliminations in {dur:.1f}s"
        return f"{team} scored {kills} unanswered eliminations"
    if ft == "PARITY_RESTORED":
        counts = tv.get("alive_at_parity") or {}
        if counts:
            sample = next(iter(counts.values()))
            return f"parity was restored at {sample}v{sample}"
        return "numerical parity was restored"
    if ft == "ADVANTAGE_TRANSFERRED":
        player = plabels.get(str(tv.get("transferring_player_id", "")), "a player")
        return f"{player} flipped the man-advantage"
    if ft == "CLUTCH_PERFORMANCE":
        player = plabels.get(str(tv.get("clutch_player_id", fact.subject_player_id or "")), "A surviving player")
        opp = tv.get("initial_opponent_count") or tv.get("opponent_count")
        kills = tv.get("subsequent_clutch_player_kills")
        return f"{player} converted a 1v{opp} situation with {kills} clutch eliminations"
    if ft == "SPIKE_PLANT_CONTEXT":
        counts = tv.get("surviving_counts_at_plant") or {}
        att_id = str(tv.get("planting_team_id", ""))
        if counts and att_id in counts:
            other_counts = [v for k, v in counts.items() if k != att_id]
            def_alive = other_counts[0] if other_counts else "?"
            return f"the spike was planted at {counts[att_id]}v{def_alive}"
        return "the spike was planted"
    if ft == "OBJECTIVE_RESOLUTION":
        outcome = str(tv.get("objective_status") or tv.get("ending_reason") or "").lower()
        winner = tlabels.get(str(fact.subject_team_id or ""), contract.winning_team_name or "the winner")
        return f"{winner} resolved the round via {outcome or 'the objective'}"
    if ft == "EQUIPMENT_DISPARITY":
        wval = tv.get("winner_equipment_value")
        lval = tv.get("loser_equipment_value")
        ratio = tv.get("equipment_ratio")
        return f"overcame a loadout disparity ({wval:,} vs {lval:,} credits; {ratio}x)"
    if ft == "UNDER_EQUIPPED_KILL_WEAPONS":
        kill_entries = tv.get("kill_weapons") or []
        weapons = sorted({str(e["weapon_name"]) for e in kill_entries if e.get("weapon_name")})
        kills = len(kill_entries)
        unknown_cnt = tv.get("unknown_weapon_count", 0)
        if weapons and not unknown_cnt:
            return f"converted {kills} eliminations using {', '.join(weapons)}"
        if weapons and unknown_cnt:
            return f"converted {kills} eliminations ({', '.join(weapons)}; {unknown_cnt} weapon unknown)"
        return f"converted {kills} eliminations (weapon attribution incomplete)"
    if ft == "PLAYER_MULTI_KILL":
        player = plabels.get(str(tv.get("player_id", fact.subject_player_id or "")), "A player")
        return f"{player} recorded {tv.get('kill_count')} eliminations"
    if ft == "RESURRECTION_IMPACT":
        target = plabels.get(str(tv.get("revived_player_id", "")), "a fallen teammate")
        return f"a revival restored {target} to active play"
    if ft == "OPENING_KILL":
        killer = plabels.get(str(tv.get("killer_id", "")), "an opener")
        weapon = tv.get("weapon_name")
        return f"{killer} opened with a kill" + (f" ({weapon})" if weapon else "")
    return None


def render_contextual_deterministic_summary(contract: LLMInputContract) -> str:
    """Output B: deterministic template summary built strictly from selected contextual facts."""
    if (
        contract.round_classification == RoundClassification.INDETERMINATE
        or contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or not contract.facts
    ):
        return (
            f"Abstained ({contract.insight_quality.value}): contextual facts are insufficient to "
            f"explain why Round {contract.round_number} flipped."
        )

    winner = contract.winning_team_name or contract.winning_team_id or "The winning team"
    clauses: list[str] = []
    priority_order = [
        "ADVANTAGE_PEAK",
        "EQUIPMENT_DISPARITY",
        "CLUTCH_PERFORMANCE",
        "UNANSWERED_ELIMINATION_SEQUENCE",
        "UNDER_EQUIPPED_KILL_WEAPONS",
        "SPIKE_PLANT_CONTEXT",
        "RESURRECTION_IMPACT",
        "PARITY_RESTORED",
        "OBJECTIVE_RESOLUTION",
        "PLAYER_MULTI_KILL",
    ]
    fact_by_type = {f.fact_type: f for f in contract.facts}
    ordered_facts = [fact_by_type[ft] for ft in priority_order if ft in fact_by_type]
    for fact in contract.facts:
        if fact not in ordered_facts:
            ordered_facts.append(fact)

    for fact in ordered_facts[:3]:
        clause = _format_fact_clause(fact, contract)
        if clause:
            clauses.append(clause)

    if not clauses:
        return (
            f"Abstained: {len(contract.facts)} facts existed for Round {contract.round_number}, "
            "but none yielded a renderable mechanism."
        )
    summary = f"{winner} won Round {contract.round_number}: {'; '.join(clauses)}."
    if count_words(summary) > 40:
        summary = f"{winner} won Round {contract.round_number}: {'; '.join(clauses[:2])}."
    return summary


def render_selected_facts_explanation(
    plan: FactSelectionPlan,
    contract: LLMInputContract,
) -> tuple[str | None, list[str]]:
    """Render deterministic text from a FactSelectionPlan after verifying fact_ids & headline."""
    if plan.abstained:
        return None, []
    valid_ids = {f.fact_id: f for f in contract.facts}
    unknown = [fid for fid in plan.selected_fact_ids if fid not in valid_ids]
    if unknown or not plan.selected_fact_ids:
        return None, [f"Invalid or empty selected_fact_ids: {unknown}"]

    headline = plan.headline.strip().rstrip(".")
    if count_words(headline) > 12:
        return None, [f"Headline exceeds 12 words: {count_words(headline)}"]

    clauses = [
        c for c in (_format_fact_clause(valid_ids[fid], contract) for fid in plan.selected_fact_ids[:3]) if c
    ]
    text = f"{headline}. {'; '.join(clauses).capitalize()}." if clauses else f"{headline}."
    if count_words(text) > 40:
        text = f"{headline}. {clauses[0].capitalize()}." if clauses else f"{headline}."
    return text, []


def run_with_single_retry(
    *,
    contract: LLMInputContract,
    provider: BaseAiProvider,
    external_ai_processing: ExternalAiPermissionStatus,
    max_retries: int = 1,
    system_prompt: str = GROUNDED_SYSTEM_PROMPT,
) -> RetryExecutionResult:
    """Execute grounded AI synthesis with permission gate, strict validator, <=1 retry, and fallback."""
    if contract.round_classification == RoundClassification.NORMAL:
        return RetryExecutionResult(
            final_text=None,
            delivery_label=DeliveryLabel.SILENT_NORMAL_ROUND,
            abstained=False,
            abstention_reason="Normal round: remain silent without unsolicited AI explanation.",
            attempts=0,
            retried=False,
        )

    perm = check_external_ai_permission(
        dataset_classification=contract.dataset_classification,
        external_ai_processing=external_ai_processing,
    )
    if not perm.allowed and provider.provider_name != "local_ollama":
        raise PermissionDeniedError(perm.reason)

    allowed_retries = min(1, max(0, max_retries))
    rejected_outputs: list[dict[str, Any]] = []
    total_in = 0
    total_out = 0
    total_ms = 0.0

    current_prompt = build_user_prompt(contract)
    last_validation: ValidationResult | None = None
    last_output: AiExplanationOutput | None = None

    for attempt_idx in range(1 + allowed_retries):
        try:
            resp: ProviderResponse = provider.generate_structured(
                system_prompt=system_prompt,
                user_prompt=current_prompt,
                response_schema=AiExplanationOutput,
            )
        except ProviderExecutionError as exc:
            rejected_outputs.append(
                {
                    "attempt": attempt_idx + 1,
                    "provider_error": str(exc),
                }
            )
            if attempt_idx < allowed_retries:
                current_prompt = build_retry_user_prompt(
                    contract, [f"Previous provider call failed: {exc}"]
                )
                continue
            fallback_text = render_contextual_deterministic_summary(contract)
            is_abstain_only = contract.insight_quality in {
                InsightQuality.OUTCOME_ONLY,
                InsightQuality.INSUFFICIENT_DATA,
            }
            return RetryExecutionResult(
                final_text=None if is_abstain_only else fallback_text,
                delivery_label=(
                    DeliveryLabel.ABSTAINED
                    if is_abstain_only
                    else DeliveryLabel.DETERMINISTIC_SUMMARY
                ),
                abstained=is_abstain_only,
                abstention_reason=f"Provider execution failed after {attempt_idx + 1} attempts: {exc}",
                attempts=attempt_idx + 1,
                retried=attempt_idx > 0,
                rejected_outputs=rejected_outputs,
                total_input_tokens=total_in,
                total_output_tokens=total_out,
                total_latency_ms=round(total_ms, 2),
            )

        total_in += resp.input_tokens or 0
        total_out += resp.output_tokens or 0
        total_ms += resp.latency_ms

        payload: dict[str, Any] | str = (
            resp.parsed_json if resp.parsed_json is not None else resp.raw_text
        )
        parsed_out, validation = validate_ai_output(payload, contract)
        last_validation = validation
        last_output = parsed_out

        if validation.valid and parsed_out is not None:
            if parsed_out.abstained:
                return RetryExecutionResult(
                    final_text=None,
                    delivery_label=DeliveryLabel.ABSTAINED,
                    abstained=True,
                    abstention_reason=parsed_out.abstention_reason,
                    attempts=attempt_idx + 1,
                    retried=attempt_idx > 0,
                    rejected_outputs=rejected_outputs,
                    final_output=parsed_out,
                    validation=validation,
                    total_input_tokens=total_in,
                    total_output_tokens=total_out,
                    total_latency_ms=round(total_ms, 2),
                )
            return RetryExecutionResult(
                final_text=parsed_out.explanation.strip(),
                delivery_label=DeliveryLabel.GROUNDED_AI,
                abstained=False,
                attempts=attempt_idx + 1,
                retried=attempt_idx > 0,
                rejected_outputs=rejected_outputs,
                final_output=parsed_out,
                validation=validation,
                total_input_tokens=total_in,
                total_output_tokens=total_out,
                total_latency_ms=round(total_ms, 2),
            )

        rejected_outputs.append(
            {
                "attempt": attempt_idx + 1,
                "raw_text": resp.raw_text,
                "parsed_json": resp.parsed_json,
                "errors": list(validation.errors),
            }
        )
        if attempt_idx < allowed_retries:
            current_prompt = build_retry_user_prompt(contract, validation.errors)

    # Retry exhausted -> never leave invalid AI text; fall back deterministically or abstain
    is_insufficient = (
        contract.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        or contract.round_classification == RoundClassification.INDETERMINATE
        or not contract.facts
    )
    fallback = None if is_insufficient else render_contextual_deterministic_summary(contract)
    return RetryExecutionResult(
        final_text=fallback,
        delivery_label=(
            DeliveryLabel.ABSTAINED if is_insufficient else DeliveryLabel.DETERMINISTIC_SUMMARY
        ),
        abstained=is_insufficient,
        abstention_reason=(
            f"AI output rejected after {1 + allowed_retries} attempt(s): {last_validation.errors if last_validation else []}"
        ),
        attempts=1 + allowed_retries,
        retried=allowed_retries > 0,
        rejected_outputs=rejected_outputs,
        final_output=last_output,
        validation=last_validation,
        total_input_tokens=total_in,
        total_output_tokens=total_out,
        total_latency_ms=round(total_ms, 2),
    )
