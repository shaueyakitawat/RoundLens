"""Compact grounded input builders and system prompts for Phase 4A."""

from __future__ import annotations

import json
from typing import Iterable

from app.schemas.facts import ContextualFact
from app.schemas.insights import RoundAnalysisResult
from app.schemas.round import Round

from .schemas import (
    DatasetClassification,
    LLMFactInput,
    LLMInputContract,
)

GROUNDED_SYSTEM_PROMPT = """You are RoundLens, a strictly factual VALORANT round-explanation assistant.
Your job is to explain WHY the winning team won this unexpected round in at most 2 concise sentences and at most 40 words total.

Hard grounding rules:
1. Use ONLY the verified deterministic facts, team/player labels, and round outcome supplied in the JSON input.
2. Do NOT speculate about tactics, coaching strategy, team comms, player intent, map positions, callouts, or credit acquisition unless explicitly present in the supplied facts.
3. Reference exact supporting fact_id strings from input `facts` in `used_fact_ids` and in every entry of `claims[].supporting_fact_ids`.
4. Only claim an objective outcome (e.g. spike defused or detonated) if an objective completion fact explicitly supports it; never upgrade a defuse attempt or stop into a completed defuse.
5. Never describe a round as a solo clutch if a teammate revival or temporary downed state fact shows teammate intervention unless the supplied facts explicitly support it.
6. If `insight_quality` is OUTCOME_ONLY or INSUFFICIENT_DATA, or the supplied facts are too incomplete or ambiguous to explain WHY the winner won, you MUST abstain: set `abstained=true`, `explanation=""`, `used_fact_ids=[]`, `claims=[]`, and explain the gap in `abstention_reason`.
7. Never mention future rounds or data outside the current round.
Return valid JSON matching the requested schema only."""

FACT_SELECTION_SYSTEM_PROMPT = """You are RoundLens in constrained fact-selection mode.
Select 2 to 3 key `fact_id` values from input `facts` that best explain WHY the winning team won this round, specify the `relationship_type`, and write a short factual `headline` (at most 12 words) using ONLY supplied entities, weapons, and numbers.
If `insight_quality` is OUTCOME_ONLY or INSUFFICIENT_DATA, or supplied facts cannot explain why the winner won, set `abstained=true`, `selected_fact_ids=[]`, `headline=""`, `relationship_type="ABSTAIN"`, and set `abstention_reason`.
Return valid JSON matching the requested schema only."""


def _compact_fact(fact: ContextualFact) -> LLMFactInput:
    return LLMFactInput(
        fact_id=fact.fact_id,
        fact_type=fact.fact_type,
        relevance_category=fact.relevance_category,
        subject_team_id=fact.subject_team_id,
        subject_player_id=fact.subject_player_id,
        typed_values=fact.typed_values,
        evidence_status=fact.evidence_status,
        limitations=list(fact.limitations),
    )


def build_llm_input_contract(
    analysis: RoundAnalysisResult,
    *,
    canonical_round: Round | None = None,
    team_labels: dict[str, str] | None = None,
    player_labels: dict[str, str] | None = None,
    dataset_classification: DatasetClassification = DatasetClassification.SYNTHETIC_PERMITTED,
    synthetic_label: str | None = None,
    override_facts: Iterable[ContextualFact] | None = None,
) -> LLMInputContract:
    """Build the compact grounded LLMInputContract without raw logs or future rounds."""
    evidence = analysis.selected_evidence
    resolved_team_labels = dict(
        team_labels if team_labels is not None else (evidence.team_labels if evidence else {})
    )
    resolved_player_labels = dict(
        player_labels if player_labels is not None else (evidence.player_labels if evidence else {})
    )

    if override_facts is not None:
        source_facts = list(override_facts)
    elif evidence is not None:
        source_facts = list(evidence.selected_facts)
    else:
        source_facts = list(analysis.contextual_facts)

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

    return LLMInputContract(
        dataset_classification=dataset_classification,
        synthetic_label=synthetic_label,
        round_id=analysis.round_id,
        round_number=analysis.round_number,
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
        future_round_excluded=True,
    )


def build_user_prompt(contract: LLMInputContract) -> str:
    """Serialize compact grounded facts into the user prompt for free-form grounded synthesis."""
    return (
        "Explain WHY the winning team won this round using ONLY the JSON evidence below "
        "(<= 2 sentences, <= 40 words), or abstain if evidence is insufficient.\n\n"
        f"{json.dumps(contract.model_dump(mode='json'), indent=2, ensure_ascii=True)}"
    )


def build_fact_selection_user_prompt(contract: LLMInputContract) -> str:
    """Serialize compact grounded facts for constrained fact-selection + deterministic render."""
    return (
        "Select 2-3 key fact_ids, identify the relationship_type, and write a <= 12-word factual "
        "headline using ONLY the JSON evidence below (or abstain if insufficient).\n\n"
        f"{json.dumps(contract.model_dump(mode='json'), indent=2, ensure_ascii=True)}"
    )


def build_retry_user_prompt(contract: LLMInputContract, errors: list[str]) -> str:
    """Construct targeted retry instruction after validation rejection (max 1 retry)."""
    bullet_errors = "\n".join(f"- {err}" for err in errors)
    return (
        "Your previous JSON output failed strict grounding/constraint validation for these reasons:\n"
        f"{bullet_errors}\n\n"
        "Regenerate compliant JSON using ONLY the verified evidence below. "
        "Keep explanation <= 2 sentences and <= 40 words, cite valid supporting fact_ids for every claim, "
        "preserve exact winner/loser and numeric values, or set abstained=true if the evidence cannot support a valid explanation.\n\n"
        f"{json.dumps(contract.model_dump(mode='json'), indent=2, ensure_ascii=True)}"
    )
