"""Compact grounded input builders and system prompts for Phase 4A.1."""

from __future__ import annotations

import json
import re

from app.schemas.facts import ContextualFact
from app.schemas.insights import RoundAnalysisResult
from app.schemas.round import Round

from .permissions import (
    VerifiedDatasetProvenance,
    bind_provenance_to_evidence,
    compute_analysis_evidence_digest,
)
from .schemas import LLMFactInput, LLMInputContract

PROMPT_VERSION = "4b.1.0"

GROUNDED_SYSTEM_PROMPT = """You are RoundLens, an experimental VALORANT round-explanation assistant.
Explain WHY the winning team won this round in at most 2 concise sentences and at most 40 words total.

Hard grounding rules:
1. Use ONLY verified facts, entities, weapons, timings, and outcomes from the JSON input.
2. NEVER invent player names, tactical maneuvers (fakes, lurks, flanks, rotations, stacked sites, comms), player intent, or weapon acquisition provenance.
3. Reference exact supporting fact_id values in `used_fact_ids` and `claims[].supporting_fact_ids` matching ONLY the relevant claim.
4. Keep numbers, player kill counts, team equipment totals, weapons, durations, and objective outcomes bound to their exact players and teams.
5. Never describe an interrupted/stopped defuse as completed, and never call a round a solo clutch if RESURRECTION_IMPACT or teammate assistance applies.
6. If `insight_quality` is OUTCOME_ONLY or INSUFFICIENT_DATA, you MUST set `abstained=true`, `explanation=""`, `used_fact_ids=[]`, `claims=[]`, and explain why in `abstention_reason`.
Return valid JSON matching the requested schema only."""

NARRATIVE_PLAN_SYSTEM_PROMPT = """You are RoundLens in safe constrained narrative-planning mode.
DO NOT write prose or headlines. You must ONLY select verified `fact_id` values, choose the matching `relationship_type`, specify `narrative_order`, optionally flag one `emphasis_fact_id`, and choose an approved `template_id`.

Rules:
1. When eligible facts >= 2, select 2 or 3 distinct, non-redundant `fact_id` strings that form a causal explanation (always retaining mandatory disambiguating facts such as RESURRECTION_IMPACT, TEMPORARY_DOWNED_STATE, or OBJECTIVE_RESOLUTION when present).
2. `relationship_type` and `template_id` must genuinely correspond to the selected facts.
3. If `insight_quality` is OUTCOME_ONLY or INSUFFICIENT_DATA, set `abstained=true`, `selected_fact_ids=[]`, `narrative_order=[]`, `relationship_type="ABSTAIN"`, `template_id="ABSTAIN"`.
Return valid JSON matching the requested schema only."""


def sanitize_error_text(raw: str) -> str:
    """Redact credentials, API keys, local filesystem paths, and headers before logging/retries."""
    cleaned = re.sub(r"AIza[0-9A-Za-z_-]{15,}", "[REDACTED_KEY]", raw)
    cleaned = re.sub(r"(?:api[_-]?key|token|authorization)\s*[:=]\s*\S+", "[REDACTED_CREDENTIAL]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"/Users/[^\s'\"]+", "[REDACTED_PATH]", cleaned)
    return cleaned[:350]


def _compact_fact(fact: ContextualFact) -> LLMFactInput:
    return LLMFactInput(
        fact_id=fact.fact_id,
        fact_type=fact.fact_type,
        relevance_category=fact.relevance_category,
        subject_team_id=fact.subject_team_id,
        subject_player_id=fact.subject_player_id,
        payload=fact.payload,
        supporting_event_ids=list(fact.supporting_event_ids),
        evidence_status=fact.evidence_status,
        limitations=list(fact.limitations),
    )


def build_llm_input_contract(
    analysis: RoundAnalysisResult,
    *,
    provenance: VerifiedDatasetProvenance,
    canonical_round: Round | None = None,
    team_labels: dict[str, str] | None = None,
    player_labels: dict[str, str] | None = None,
) -> LLMInputContract:
    """Build compact grounded LLMInputContract strictly from verified analysis & provenance."""
    evidence = analysis.selected_evidence
    resolved_team_labels = dict(
        team_labels if team_labels is not None else (evidence.team_labels if evidence else {})
    )
    resolved_player_labels = dict(
        player_labels if player_labels is not None else (evidence.player_labels if evidence else {})
    )

    source_facts = list(evidence.selected_facts) if evidence is not None else list(analysis.contextual_facts)

    winning_team_id = canonical_round.winner_team_id if canonical_round else None
    losing_team_id: str | None = None
    if canonical_round and winning_team_id:
        candidates = [
            tid
            for tid in (canonical_round.attacking_team_id, canonical_round.defending_team_id)
            if tid and tid != winning_team_id
        ]
        if candidates:
            losing_team_id = candidates[0]
    if losing_team_id is None and winning_team_id and len(resolved_team_labels) == 2:
        others = [tid for tid in resolved_team_labels if tid != winning_team_id]
        if others:
            losing_team_id = others[0]

    limitations = list(evidence.limitations if evidence is not None else analysis.limitations)
    for issue in analysis.data_quality_issues:
        msg = f"{issue.issue_code}: {issue.explanation}"
        if msg not in limitations:
            limitations.append(msg)

    digest = compute_analysis_evidence_digest(
        analysis,
        canonical_round,
        team_labels=resolved_team_labels,
        player_labels=resolved_player_labels,
    )
    bound_provenance = bind_provenance_to_evidence(
        provenance,
        match_id=analysis.match_id,
        round_id=analysis.round_id,
        evidence_content_digest=digest,
    )

    integ = evidence.integrity_summary if evidence is not None else None
    return LLMInputContract(
        provenance=bound_provenance,
        provenance_class=bound_provenance.provenance_class,
        match_id=analysis.match_id,
        evidence_content_digest=digest,
        round_id=analysis.round_id,
        round_number=analysis.round_number,
        attacking_team_id=canonical_round.attacking_team_id if canonical_round else None,
        defending_team_id=canonical_round.defending_team_id if canonical_round else None,
        winning_team_id=winning_team_id,
        winning_team_name=resolved_team_labels.get(winning_team_id, winning_team_id)
        if winning_team_id
        else None,
        losing_team_id=losing_team_id,
        losing_team_name=resolved_team_labels.get(losing_team_id, losing_team_id)
        if losing_team_id
        else None,
        round_outcome_reason=canonical_round.ending_reason if canonical_round else None,
        round_classification=analysis.round_classification,
        insight_quality=analysis.insight_quality,
        primary_trigger=analysis.primary_trigger,
        team_labels=resolved_team_labels,
        player_labels=resolved_player_labels,
        facts=[_compact_fact(fact) for fact in source_facts],
        limitations=limitations,
        integrity_verified=bool(integ is not None and integ.rejected_fact_count == 0),
        verified_single_round_scope=bool(integ.verified_single_round_scope) if integ else False,
        verified_no_post_decision_events=bool(integ.verified_no_post_decision_events) if integ else False,
        verified_no_future_round_references=bool(integ.verified_no_future_round_references) if integ else False,
    )


def build_user_prompt(contract: LLMInputContract) -> str:
    """Serialize compact grounded facts for experimental free-form synthesis."""
    return (
        "Explain WHY the winning team won this round using ONLY the JSON evidence below "
        "(<= 2 sentences, <= 40 words), or abstain if insufficient.\n\n"
        f"{json.dumps(contract.model_dump(mode='json'), indent=2, ensure_ascii=True)}"
    )


def build_narrative_plan_user_prompt(contract: LLMInputContract) -> str:
    """Serialize compact grounded facts for safe constrained narrative planning."""
    return (
        "Select 2-3 key fact_ids, relationship_type, narrative_order, and template_id "
        "using ONLY the JSON evidence below (or abstain).\n\n"
        f"{json.dumps(contract.model_dump(mode='json'), indent=2, ensure_ascii=True)}"
    )


def build_retry_user_prompt(contract: LLMInputContract, errors: list[str]) -> str:
    """Construct sanitized targeted retry instruction after recoverable validation rejection."""
    bullet_errors = "\n".join(f"- {sanitize_error_text(err)}" for err in errors)
    return (
        "Your previous JSON output failed strict validation:\n"
        f"{bullet_errors}\n\n"
        "Regenerate compliant JSON strictly matching schema and verified evidence below, "
        "or set abstained=true if evidence cannot support a valid explanation.\n\n"
        f"{json.dumps(contract.model_dump(mode='json'), indent=2, ensure_ascii=True)}"
    )
