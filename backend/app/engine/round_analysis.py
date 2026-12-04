"""End-to-end deterministic round analysis orchestrator with integrity gating."""

from __future__ import annotations

from app.schemas.insights import EvidencePackage, RoundAnalysisResult
from app.schemas.match import Map, Match
from app.schemas.round import Round
from app.schemas.state import RoundState
from app.schemas.triggers import RoundClassification

from .contextual_facts import extract_contextual_facts
from .evidence import select_evidence_package
from .evidence_integrity import validate_facts_integrity
from .insight_quality import evaluate_insight_quality
from .round_state import reconstruct_round_state
from .trigger_config import TriggerConfig
from .upset_detector import evaluate_round_triggers


def analyze_round(
    *,
    match_id: str,
    canonical_map: Map,
    canonical_round: Round,
    round_state: RoundState,
    team_labels: dict[str, str],
    config: TriggerConfig | None = None,
) -> RoundAnalysisResult:
    """Run triggers -> fact extraction -> integrity validator -> selection -> quality gate."""
    cfg = config or TriggerConfig()
    player_teams = {p.player_id: p.team_id for p in canonical_map.players}
    player_labels = {p.player_id: p.display_name for p in canonical_map.players}

    trigger_results, classification, primary_trigger, incomplete_cov = evaluate_round_triggers(
        canonical_round,
        round_state,
        player_teams=player_teams,
        config=cfg,
    )

    if classification == RoundClassification.NORMAL:
        quality, reason, eligible = evaluate_insight_quality(
            canonical_round,
            classification=classification,
            primary_trigger=None,
            evidence=None,
        )
        return RoundAnalysisResult(
            match_id=match_id,
            map_id=canonical_map.map_id,
            round_id=canonical_round.round_id,
            round_number=canonical_round.round_number,
            rule_version=cfg.rule_version,
            detector_config_fingerprint=cfg.config_fingerprint,
            round_classification=classification,
            incomplete_trigger_coverage=False,
            individual_trigger_results=trigger_results,
            primary_trigger=None,
            contextual_facts=[],
            rejected_facts={},
            selected_evidence=None,
            insight_quality=quality,
            insight_quality_reason=reason,
            eligible_for_ai_explanation=eligible,
            limitations=[],
            data_quality_issues=list(round_state.data_quality_issues),
        )

    if classification == RoundClassification.INDETERMINATE or primary_trigger is None:
        reasons = [
            f"{tr.trigger_type.value}: {tr.reason_for_unevaluable}"
            for tr in trigger_results
            if tr.reason_for_unevaluable
        ]
        quality, reason, eligible = evaluate_insight_quality(
            canonical_round,
            classification=classification,
            primary_trigger=None,
            evidence=None,
        )
        return RoundAnalysisResult(
            match_id=match_id,
            map_id=canonical_map.map_id,
            round_id=canonical_round.round_id,
            round_number=canonical_round.round_number,
            rule_version=cfg.rule_version,
            detector_config_fingerprint=cfg.config_fingerprint,
            round_classification=classification,
            incomplete_trigger_coverage=True,
            individual_trigger_results=trigger_results,
            primary_trigger=None,
            contextual_facts=[],
            rejected_facts={},
            selected_evidence=None,
            insight_quality=quality,
            insight_quality_reason=reason,
            eligible_for_ai_explanation=eligible,
            limitations=reasons,
            data_quality_issues=list(round_state.data_quality_issues),
        )

    raw_facts = extract_contextual_facts(
        canonical_round,
        round_state,
        trigger_results=trigger_results,
        player_teams=player_teams,
        config=cfg,
    )

    valid_facts, integrity_summary = validate_facts_integrity(
        raw_facts,
        canonical_round=canonical_round,
        round_state=round_state,
        allowed_team_ids=set(team_labels.keys()),
    )

    fact_ids_by_cat = {
        "ADVANTAGE_REVERSAL": [
            f.fact_id
            for f in valid_facts
            if f.fact_type.value
            in (
                "ADVANTAGE_PEAK",
                "PARITY_RESTORED",
                "ADVANTAGE_TRANSFERRED",
                "UNANSWERED_ELIMINATION_SEQUENCE",
                "OBJECTIVE_WIN_AGAINST_NUMBERS",
            )
        ],
        "CLUTCH": [
            f.fact_id
            for f in valid_facts
            if f.fact_type.value
            in ("CLUTCH_PERFORMANCE", "SPIKE_PLANT_CONTEXT", "OBJECTIVE_RESOLUTION")
        ],
        "ECONOMY_UPSET": [
            f.fact_id
            for f in valid_facts
            if f.fact_type.value
            in ("EQUIPMENT_DISPARITY", "UNDER_EQUIPPED_KILL_WEAPONS", "OBSERVED_WEAPON_CHANGE")
        ],
    }
    updated_triggers = [
        tr.model_copy(
            update={"supporting_fact_ids": fact_ids_by_cat.get(tr.trigger_type.value, [])}
        )
        if tr.evaluation_status.value == "TRIGGERED"
        else tr
        for tr in trigger_results
    ]

    evidence: EvidencePackage = select_evidence_package(
        canonical_round,
        primary_trigger=primary_trigger,
        facts=valid_facts,
        trigger_results=updated_triggers,
        team_labels=team_labels,
        player_labels=player_labels,
        integrity_summary=integrity_summary,
        config=cfg,
    )

    quality, q_reason, eligible = evaluate_insight_quality(
        canonical_round,
        classification=classification,
        primary_trigger=primary_trigger,
        evidence=evidence,
    )

    return RoundAnalysisResult(
        match_id=match_id,
        map_id=canonical_map.map_id,
        round_id=canonical_round.round_id,
        round_number=canonical_round.round_number,
        rule_version=cfg.rule_version,
        detector_config_fingerprint=cfg.config_fingerprint,
        round_classification=classification,
        incomplete_trigger_coverage=incomplete_cov,
        individual_trigger_results=updated_triggers,
        primary_trigger=primary_trigger,
        contextual_facts=valid_facts,
        rejected_facts=integrity_summary.rejected_reasons_by_fact_id,
        selected_evidence=evidence if eligible else None,
        insight_quality=quality,
        insight_quality_reason=q_reason,
        eligible_for_ai_explanation=eligible,
        limitations=evidence.limitations,
        data_quality_issues=list(round_state.data_quality_issues),
    )


def analyze_match(
    match: Match,
    *,
    round_states_by_round_id: dict[str, RoundState] | None = None,
    config: TriggerConfig | None = None,
) -> list[RoundAnalysisResult]:
    """Analyze every round across all maps in a canonical Match."""
    cfg = config or TriggerConfig()
    team_labels = {t.team_id: t.name for t in match.teams}
    team_a_id, team_b_id = match.teams[0].team_id, match.teams[1].team_id
    results: list[RoundAnalysisResult] = []

    for cmap in match.maps:
        player_teams = {p.player_id: p.team_id for p in cmap.players}
        for rnd in cmap.rounds:
            rstate = (round_states_by_round_id or {}).get(rnd.round_id)
            if rstate is None:
                rstate = reconstruct_round_state(
                    rnd,
                    player_teams=player_teams,
                    team_a_id=team_a_id,
                    team_b_id=team_b_id,
                )
            results.append(
                analyze_round(
                    match_id=match.match_id,
                    canonical_map=cmap,
                    canonical_round=rnd,
                    round_state=rstate,
                    team_labels=team_labels,
                    config=cfg,
                )
            )
    return results
