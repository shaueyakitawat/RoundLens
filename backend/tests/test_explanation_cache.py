"""Tests for Phase 4B versioned, permission-bound atomic file explanation cache."""

from __future__ import annotations

import json
from pathlib import Path

from app.ai.cache import FileExplanationCache
from app.ai.cache_models import CacheKeyComponents, compute_cache_key, compute_generation_config_digest
from app.ai.permissions import (
    PERMISSION_POLICY_VERSION,
    SourceProvenanceClass,
    bind_provenance_to_evidence,
    build_restricted_local_provenance,
    compute_evidence_digest,
    verify_trusted_synthetic_fixture,
)
from app.ai.schemas import GenerationSource, ProductionDeliveryStatus, ProductionExplanationResponse
from app.schemas.facts import FACT_SCHEMA_VERSION
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification, TriggerType


def _make_key_components(**overrides: str) -> CacheKeyComponents:
    digest = compute_evidence_digest(
        match_id="match:SYNTH_4A_ADV_REV",
        round_id="round:r3",
        round_classification="UPSET",
        primary_trigger="ADVANTAGE_REVERSAL",
        insight_quality="MEANINGFUL_INSIGHT",
        facts_dump=[{"fact_id": "f1"}],
    )
    defaults = {
        "dataset_or_source_digest": "a" * 64,
        "match_id": "match:SYNTH_4A_ADV_REV",
        "round_id": "round:r3",
        "evidence_content_digest": digest,
        "fact_schema_version": FACT_SCHEMA_VERSION,
        "trigger_rule_version": "1.0.0",
        "prompt_version": "4b.1.0",
        "narrative_renderer_version": "4b.2.0+4b.1.0",
        "model_identifier": "gemini-2.5-flash",
        "generation_config_digest": compute_generation_config_digest(
            provider_name="gemini",
            model_identifier="gemini-2.5-flash",
        ),
        "permission_policy_version": PERMISSION_POLICY_VERSION,
    }
    defaults.update(overrides)
    return CacheKeyComponents(**defaults)


def _sample_response(components: CacheKeyComponents) -> ProductionExplanationResponse:
    return ProductionExplanationResponse(
        explanation_id="exp_001",
        match_id=components.match_id,
        map_id="map:1",
        round_id=components.round_id,
        round_number=3,
        round_classification=RoundClassification.UPSET,
        primary_trigger=TriggerType.ADVANTAGE_REVERSAL,
        additional_triggers=[],
        insight_quality=InsightQuality.MEANINGFUL_INSIGHT,
        headline="Citadel overturned Vanguard's 5v3 Round 3 lead",
        explanation="Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 3.",
        supporting_fact_ids=["f1"],
        supporting_event_ids=["e1"],
        delivery_status=ProductionDeliveryStatus.READY,
        generation_source=GenerationSource.AI_NARRATIVE_PLAN,
        model_identifier=components.model_identifier,
        uncertainty_notice=None,
        cache_hit=False,
        schema_version=components.fact_schema_version,
        rule_version=components.trigger_rule_version,
        prompt_version=components.prompt_version,
        renderer_version=components.narrative_renderer_version,
    )


def test_cache_invalidation_across_all_version_and_evidence_dimensions() -> None:
    base = _make_key_components()
    base_key = compute_cache_key(base)
    assert compute_cache_key(_make_key_components()) == base_key

    mutations = {
        "dataset_or_source_digest": "b" * 64,
        "evidence_content_digest": "c" * 64,
        "fact_schema_version": "2.9.9",
        "trigger_rule_version": "1.1.0",
        "prompt_version": "4b.2.0",
        "narrative_renderer_version": "4b.3.0",
        "model_identifier": "gemini-2.5-pro",
        "generation_config_digest": "d" * 64,
        "permission_policy_version": "4b.3.0",
    }
    for field, new_val in mutations.items():
        mutated = _make_key_components(**{field: new_val})
        assert compute_cache_key(mutated) != base_key, f"Field {field} did not invalidate cache key"


def test_atomic_write_read_corrupt_recovery_and_namespace_isolation(tmp_path: Path) -> None:
    syn_dir = tmp_path / "synthetic_cache"
    res_dir = tmp_path / "restricted_cache"
    cache = FileExplanationCache(synthetic_dir=syn_dir, restricted_dir=res_dir)

    base_prov = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")
    kc = _make_key_components()
    bound = bind_provenance_to_evidence(
        base_prov,
        match_id=kc.match_id,
        round_id=kc.round_id,
        evidence_content_digest=kc.evidence_content_digest,
    )
    resp = _sample_response(kc)

    ok, _, written_path = cache.write(provenance=bound, key_components=kc, response=resp)
    assert ok is True and written_path is not None
    assert written_path.parent == syn_dir.resolve()
    assert not list(syn_dir.glob("*.tmp"))

    hit = cache.read(provenance=bound, key_components=kc)
    assert hit.status == "HIT"
    assert hit.record is not None
    assert hit.record.response.cache_hit is True
    assert hit.record.response.headline == resp.headline

    # Restricted provenance writes strictly to restricted_dir, never synthetic_dir
    vct_prov = build_restricted_local_provenance(
        source_provider="vcthackathon",
        match_id="112138727088677911",
        round_id="round:vct_r1",
        evidence_content_digest=kc.evidence_content_digest,
    )
    kc_vct = _make_key_components(match_id="112138727088677911", round_id="round:vct_r1")
    ok_vct, _, vct_path = cache.write(
        provenance=vct_prov,
        key_components=kc_vct,
        response=_sample_response(kc_vct).model_copy(
            update={"generation_source": GenerationSource.DETERMINISTIC_SUMMARY, "model_identifier": None}
        ),
    )
    assert ok_vct is True and vct_path is not None
    assert vct_path.parent == res_dir.resolve()
    assert vct_path.parent != syn_dir.resolve()

    # Corrupt cache file cleanly invalidates instead of raising
    written_path.write_text("{corrupt-json", encoding="utf-8")
    corrupt_lookup = cache.read(provenance=bound, key_components=kc)
    assert corrupt_lookup.status == "CORRUPT_OR_INVALIDATED"

    # Tampering provenance on read returns PERMISSION_DENIED
    tampered_prov = bound.model_copy(update={"evidence_content_digest": "f" * 64})
    denied = cache.read(provenance=tampered_prov, key_components=kc)
    assert denied.status == "PERMISSION_DENIED"
    assert denied.record is None
    assert SourceProvenanceClass.VCT_HACKATHON_RESTRICTED.value != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE.value
