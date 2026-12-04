"""Validate cached deliverables by reproducing their trusted rendering."""

from .cache_models import CachedExplanationRecord, compute_cache_key
from .narrative_renderer import render_production_fallback, render_production_narrative_plan
from .schemas import GenerationSource, ProductionDeliveryStatus
from app.schemas.triggers import TriggerEvaluationStatus


def validate_cached_deliverable(record, analysis, contract):
    response = record.response
    key = record.key_components
    errors = []
    additional = [r.trigger_type for r in analysis.individual_trigger_results
                  if r.evaluation_status == TriggerEvaluationStatus.TRIGGERED
                  and r.trigger_type != analysis.primary_trigger]
    if (record.cache_key != compute_cache_key(key)
        or record.match_id != key.match_id or record.round_id != key.round_id
        or record.evidence_content_digest != key.evidence_content_digest
        or response.match_id != analysis.match_id or response.map_id != analysis.map_id
        or response.round_id != analysis.round_id or response.round_number != analysis.round_number
        or response.round_classification != analysis.round_classification
        or response.primary_trigger != analysis.primary_trigger
        or response.additional_triggers != additional or response.insight_quality != analysis.insight_quality
        or response.schema_version != key.fact_schema_version or response.rule_version != key.trigger_rule_version
        or response.renderer_version != key.narrative_renderer_version
        or response.delivery_status != ProductionDeliveryStatus.READY):
        errors.append("Cached response identity, version, or classification mismatch.")
    if response.generation_source == GenerationSource.AI_NARRATIVE_PLAN:
        if (record.narrative_plan is None or response.model_identifier != key.model_identifier
            or response.prompt_version != key.prompt_version):
            return errors + ["AI cache requires its model and narrative plan."]
        rendered = render_production_narrative_plan(record.narrative_plan, contract)
    elif response.generation_source == GenerationSource.DETERMINISTIC_SUMMARY:
        if record.narrative_plan is not None or response.model_identifier is not None:
            return errors + ["Deterministic cache has invalid provenance labels."]
        rendered = render_production_fallback(contract)
    else:
        return errors + ["Unsupported cached generation source."]
    if (rendered.validation_errors or rendered.abstained
        or response.headline != rendered.headline or response.explanation != rendered.explanation
        or response.supporting_fact_ids != rendered.supporting_fact_ids
        or response.uncertainty_notice != rendered.uncertainty_notice
        or response.supporting_event_ids not in ([], rendered.supporting_event_ids)):
        errors.append("Cached response differs from its validated rendering.")
    return errors
