"""Unit tests for Insight Quality Gate classifications and abstention rules."""

from __future__ import annotations

from app.engine.insight_quality import evaluate_insight_quality
from app.schemas.capabilities import CapabilityStatus, DataCapability
from app.schemas.facts import ContextualFact, EvidenceStatus, FactRelevanceCategory
from app.schemas.insights import EvidencePackage, InsightQuality
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification, TriggerType


def _fact(fid: str, ftype: str, cat: FactRelevanceCategory, vals: dict | None = None) -> ContextualFact:
    return ContextualFact(
        fact_id=fid,
        round_id="r:1",
        fact_type=ftype,
        typed_values=vals or {},
        supporting_event_ids=["e1"],
        required_capabilities=["ordered_kills"],
        evidence_status=EvidenceStatus.DERIVED,
        derivation_method="test",
        relevance_category=cat,
    )


def _pkg(facts: list[ContextualFact], trigger: TriggerType = TriggerType.ADVANTAGE_REVERSAL) -> EvidencePackage:
    return EvidencePackage(
        round_id="r:1",
        primary_trigger=trigger,
        selected_fact_ids=[f.fact_id for f in facts],
        selected_facts=facts,
    )


def test_quality_gate_meaningful_limited_outcome_only_and_insufficient() -> None:
    full_caps = DataCapability(
        ordered_kills=CapabilityStatus.VERIFIED,
        reliable_alive_states=CapabilityStatus.VERIFIED,
        reliable_timestamps=CapabilityStatus.VERIFIED,
        kill_weapons=CapabilityStatus.VERIFIED,
        starting_team_equipment_values=CapabilityStatus.VERIFIED,
    )
    rnd = Round(round_id="r:1", round_number=1, map_id="m:1", capabilities=full_caps)

    # 1. Rich mechanism -> MEANINGFUL_INSIGHT
    rich_facts = [
        _fact("f1", "ADVANTAGE_PEAK", FactRelevanceCategory.NUMERICAL_SWING),
        _fact("f2", "UNANSWERED_ELIMINATION_SEQUENCE", FactRelevanceCategory.UNANSWERED_RUN),
    ]
    q, _, elig = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg(rich_facts),
        all_facts=rich_facts,
    )
    assert q == InsightQuality.MEANINGFUL_INSIGHT and elig is True

    # 2. Missing timestamps -> LIMITED_EVIDENCE
    no_ts_rnd = rnd.model_copy(update={"capabilities": full_caps.model_copy(update={"reliable_timestamps": CapabilityStatus.MISSING})})
    q_lim, reason_lim, elig_lim = evaluate_insight_quality(
        no_ts_rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg(rich_facts),
        all_facts=rich_facts,
    )
    assert q_lim == InsightQuality.LIMITED_EVIDENCE and elig_lim is True
    assert "timestamps" in reason_lim

    # 3. Multiple redundant non-mechanism facts -> OUTCOME_ONLY (do not manufacture MEANINGFUL_INSIGHT!)
    shallow_facts = [
        _fact("f1", "ADVANTAGE_PEAK", FactRelevanceCategory.NUMERICAL_SWING),
        _fact("f2", "OPENING_KILL", FactRelevanceCategory.OPENING),
        _fact("f3", "TEMPORARY_DOWNED_STATE", FactRelevanceCategory.RESURRECTION_TEMP_STATE),
    ]
    q_out, _, elig_out = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        evidence=_pkg(shallow_facts),
        all_facts=shallow_facts,
    )
    assert q_out == InsightQuality.OUTCOME_ONLY and elig_out is False

    # 4. Indeterminate round -> INSUFFICIENT_DATA, never eligible
    q_ind, _, elig_ind = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.INDETERMINATE,
        primary_trigger=None,
        evidence=None,
        all_facts=[],
    )
    assert q_ind == InsightQuality.INSUFFICIENT_DATA and elig_ind is False

    # 5. Normal round -> silent (not eligible)
    q_norm, _, elig_norm = evaluate_insight_quality(
        rnd,
        classification=RoundClassification.NORMAL,
        primary_trigger=None,
        evidence=None,
        all_facts=[],
    )
    assert q_norm == InsightQuality.OUTCOME_ONLY and elig_norm is False
