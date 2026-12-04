"""Tests for Phase 4B strict provenance binding and fail-closed permission governance."""

from __future__ import annotations

import json
from pathlib import Path

from app.ai.permissions import (
    TRUSTED_SYNTHETIC_FIXTURE_SHA256,
    GovernanceAction,
    SourceProvenanceClass,
    VerifiedDatasetProvenance,
    bind_provenance_to_evidence,
    build_restricted_local_provenance,
    compute_evidence_digest,
    evaluate_permission_policy,
    verify_bound_provenance,
    verify_trusted_synthetic_fixture,
)


def _sample_digest(tag: str = "a") -> str:
    return compute_evidence_digest(
        match_id="match:SYNTH_4A_ADV_REV",
        round_id="round:SYNTH_4A_ADV_REV_R3",
        round_classification="UPSET",
        primary_trigger="ADVANTAGE_REVERSAL",
        insight_quality="MEANINGFUL_INSIGHT",
        facts_dump=[{"fact_id": f"f_{tag}"}],
    )


def test_trusted_synthetic_fixture_checksum_pinned_and_tamper_rejected(tmp_path: Path) -> None:
    prov = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")
    assert prov.provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE
    assert prov.fixture_sha256 == TRUSTED_SYNTHETIC_FIXTURE_SHA256["phase4a_synthetic_scenarios"]

    # Spoofed/tampered checksum fails closed even if caller passes synthetic key
    tampered = prov.model_copy(update={"fixture_sha256": "0" * 64})
    dec = evaluate_permission_policy(tampered, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE)
    assert dec.allowed is False
    assert dec.provenance_class == SourceProvenanceClass.UNKNOWN

    # Replacing file path with modified content fails closed
    alt = tmp_path / "tampered.json"
    alt.write_text(json.dumps({"fixture_label": "SYNTHETIC_NOT_REAL_MATCH", "match_id": "SYNTH_4A_ADV_REV"}))
    spoof = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios", path=alt)
    assert spoof.provenance_class == SourceProvenanceClass.UNKNOWN


def test_provenance_binding_rejects_cross_round_cross_match_and_digest_mutation() -> None:
    base = verify_trusted_synthetic_fixture("phase4a_synthetic_scenarios")
    digest_a = _sample_digest("a")
    digest_b = _sample_digest("b")

    bound = bind_provenance_to_evidence(
        base,
        match_id="match:SYNTH_4A_ADV_REV",
        round_id="round:SYNTH_4A_ADV_REV_R3",
        evidence_content_digest=digest_a,
    )
    assert bound.provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE

    # Exact match/round/digest passes
    ok = verify_bound_provenance(
        bound,
        match_id="match:SYNTH_4A_ADV_REV",
        round_id="round:SYNTH_4A_ADV_REV_R3",
        evidence_content_digest=digest_a,
        action=GovernanceAction.EXTERNAL_MODEL_INFERENCE,
    )
    assert ok.allowed is True

    # Cross-round reuse rejected
    wrong_round = verify_bound_provenance(
        bound,
        match_id="match:SYNTH_4A_ADV_REV",
        round_id="round:SYNTH_4A_OTHER_R9",
        evidence_content_digest=digest_a,
        action=GovernanceAction.EXTERNAL_MODEL_INFERENCE,
    )
    assert wrong_round.allowed is False

    # Cross-match reuse rejected
    wrong_match = verify_bound_provenance(
        bound,
        match_id="match:SYNTH_4A_ECO_UPSET",
        round_id="round:SYNTH_4A_ADV_REV_R3",
        evidence_content_digest=digest_a,
        action=GovernanceAction.EXTERNAL_MODEL_INFERENCE,
    )
    assert wrong_match.allowed is False

    # Content digest mutation rejected
    wrong_digest = verify_bound_provenance(
        bound,
        match_id="match:SYNTH_4A_ADV_REV",
        round_id="round:SYNTH_4A_ADV_REV_R3",
        evidence_content_digest=digest_b,
        action=GovernanceAction.EXTERNAL_MODEL_INFERENCE,
    )
    assert wrong_digest.allowed is False

    # Binding synthetic provenance onto foreign or restricted match ID fails closed
    restricted_bind = bind_provenance_to_evidence(
        base,
        match_id="match:112138727088677911",
        round_id="round:112138727088677911_r1",
        evidence_content_digest=digest_a,
    )
    assert restricted_bind.provenance_class == SourceProvenanceClass.UNKNOWN


def test_caller_inflated_approved_actions_and_unverified_local_endpoint_fail_closed() -> None:
    digest = _sample_digest("vct")
    vct = build_restricted_local_provenance(
        source_provider="vcthackathon",
        match_id="112138727088677911",
        round_id="round:r1",
        evidence_content_digest=digest,
    )
    # Caller attempts to inject EXTERNAL_MODEL_INFERENCE into approved_actions
    inflated = VerifiedDatasetProvenance(
        **{
            **vct.model_dump(),
            "approved_actions": [
                GovernanceAction.LOCAL_PROCESSING,
                GovernanceAction.EXTERNAL_MODEL_INFERENCE,
            ],
        }
    )
    dec_ext = verify_bound_provenance(
        inflated,
        match_id="112138727088677911",
        round_id="round:r1",
        evidence_content_digest=digest,
        action=GovernanceAction.EXTERNAL_MODEL_INFERENCE,
    )
    assert dec_ext.allowed is False
    assert dec_ext.provenance_class == SourceProvenanceClass.UNKNOWN

    # Loopback endpoint alone does NOT authorize restricted VCT local inference
    dec_loopback_unverified = verify_bound_provenance(
        vct,
        match_id="112138727088677911",
        round_id="round:r1",
        evidence_content_digest=digest,
        action=GovernanceAction.LOCAL_MODEL_INFERENCE,
        local_endpoint_url="http://127.0.0.1:11434",
        local_runtime_verified_no_egress=False,
    )
    assert dec_loopback_unverified.allowed is False
