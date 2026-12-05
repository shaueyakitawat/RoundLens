"""Centralized dataset governance, provenance verification, evidence binding, and AI permission policy."""

from __future__ import annotations

import hashlib
import ipaddress
import json
from enum import Enum
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field

REPO_ROOT = Path(__file__).resolve().parents[3]
TRUSTED_SYNTHETIC_FIXTURES: dict[str, Path] = {
    "phase4a_synthetic_scenarios": (
        REPO_ROOT / "backend" / "tests" / "fixtures" / "synthetic_phase4a_scenarios.json"
    ),
    "phase2_synthetic_bundle": (
        REPO_ROOT / "backend" / "tests" / "fixtures" / "synthetic_match_bundle.json"
    ),
    "phase5_synthetic_exhibition_replay": (
        REPO_ROOT / "backend" / "tests" / "fixtures" / "synthetic_exhibition_replay.json"
    ),
}
TRUSTED_SYNTHETIC_FIXTURE_SHA256: dict[str, str] = {
    "phase4a_synthetic_scenarios": "bdc6cd2d2e70e40bce5e8d2e134a3564e74e9fbadbe9f65844e417f42e094aa6",
    "phase2_synthetic_bundle": "a307f0836a0c5f77b4c4a03adb8e1d7741090c3265638f9bbd14177b2cf10a5a",
    "phase5_synthetic_exhibition_replay": "7136105a9640aa196add57928d73a44e1364d9d7d161f30da5f616f9be8bba98",
}
TRUSTED_VCT_REFERENCE_SNAPSHOTS: dict[str, Path] = {
    "vct_reference_754730_283266": (
        REPO_ROOT / "data" / "real_review" / "vct_reference_754730_283266.json"
    ),
    "vct_reference_754734_283277": (
        REPO_ROOT / "data" / "real_review" / "vct_reference_754734_283277.json"
    ),
    "vct_reference_754731_283270": (
        REPO_ROOT / "data" / "real_review" / "vct_reference_754731_283270.json"
    ),
    "vct_reference_754733_283275": (
        REPO_ROOT / "data" / "real_review" / "vct_reference_754733_283275.json"
    ),
}
TRUSTED_VCT_REFERENCE_SNAPSHOT_SHA256: dict[str, str] = {
    "vct_reference_754730_283266": "17f7c35b21404c72d919f8b58d4e089eef08861305021b1842972809ac233f28",
    "vct_reference_754734_283277": "4a1beb49045bf55573844e55ebde0e8b1c2c0c2fde557c2d2d520523968d058e",
    "vct_reference_754731_283270": "a1e3772d34152ea8b541fb62f7db4845b3f573244dcd275db712c6e8367c2735",
    "vct_reference_754733_283275": "9e636b3cf3c02d765564bb7dd86c71acaf68e34b7f9523584da9cde22741e637",
}
REAL_RESTRICTED_MATCH_IDS = {"112138727088677911"}
PERMISSION_POLICY_VERSION = "5.0.0"


class SourceProvenanceClass(str, Enum):
    """Trusted backend-determined provenance classification (never caller-spoofable)."""

    TRUSTED_SYNTHETIC_FIXTURE = "TRUSTED_SYNTHETIC_FIXTURE"
    VCT_REFERENCE_ROUND_LEVEL = "VCT_REFERENCE_ROUND_LEVEL"
    VCT_HACKATHON_RESTRICTED = "VCT_HACKATHON_RESTRICTED"
    GRID_OPEN_ACCESS_RESTRICTED = "GRID_OPEN_ACCESS_RESTRICTED"
    UNKNOWN = "UNKNOWN"


class GovernanceAction(str, Enum):
    """Distinct permission-gated actions enforced across RoundLens."""

    LOCAL_PROCESSING = "LOCAL_PROCESSING"
    LOCAL_MODEL_INFERENCE = "LOCAL_MODEL_INFERENCE"
    EXTERNAL_MODEL_INFERENCE = "EXTERNAL_MODEL_INFERENCE"
    PUBLIC_DISPLAY = "PUBLIC_DISPLAY"
    DERIVED_DATA_PUBLICATION = "DERIVED_DATA_PUBLICATION"
    CACHE_PERSISTENCE = "CACHE_PERSISTENCE"


class VerifiedDatasetProvenance(BaseModel):
    """Backend-verified provenance token bound to dataset, match, round, and content digest."""

    model_config = ConfigDict(extra="forbid")

    provenance_class: SourceProvenanceClass
    source_id: str = Field(min_length=1)
    source_identity: str = ""
    dataset_identity: str = ""
    fixture_key: str | None = None
    fixture_sha256: str | None = None
    verified_match_ids: list[str] = Field(default_factory=list)
    match_identity: str | None = None
    round_identity: str | None = None
    evidence_content_digest: str | None = None
    approved_actions: list[GovernanceAction] = Field(default_factory=list)
    revoked: bool = False
    verification_note: str


class PolicyDecision(BaseModel):
    """Auditable permission decision for a requested governance action."""

    model_config = ConfigDict(extra="forbid")

    allowed: bool
    action: GovernanceAction
    provenance_class: SourceProvenanceClass
    reason: str
    restrictions: list[str] = Field(default_factory=list)


def server_approved_actions(
    provenance_class: SourceProvenanceClass,
    *,
    local_runtime_verified_no_egress: bool = False,
) -> list[GovernanceAction]:
    """Return authoritative policy-permitted actions (never read from caller claims)."""
    if provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
        return [
            GovernanceAction.LOCAL_PROCESSING,
            GovernanceAction.LOCAL_MODEL_INFERENCE,
            GovernanceAction.EXTERNAL_MODEL_INFERENCE,
            GovernanceAction.PUBLIC_DISPLAY,
            GovernanceAction.DERIVED_DATA_PUBLICATION,
            GovernanceAction.CACHE_PERSISTENCE,
        ]
    if provenance_class == SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL:
        return [
            GovernanceAction.LOCAL_PROCESSING,
            GovernanceAction.PUBLIC_DISPLAY,
            GovernanceAction.DERIVED_DATA_PUBLICATION,
            GovernanceAction.CACHE_PERSISTENCE,
        ]
    if provenance_class == SourceProvenanceClass.VCT_HACKATHON_RESTRICTED:
        actions = [
            GovernanceAction.LOCAL_PROCESSING,
            GovernanceAction.CACHE_PERSISTENCE,
        ]
        if local_runtime_verified_no_egress:
            actions.append(GovernanceAction.LOCAL_MODEL_INFERENCE)
        return actions
    return []


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a fixture or metadata artifact."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compute_evidence_digest(
    *,
    match_id: str,
    round_id: str,
    map_id: str | None = None,
    round_classification: str,
    primary_trigger: str | None = None,
    additional_triggers: list[str] | None = None,
    insight_quality: str,
    facts_dump: list[dict[str, Any]],
    issues_dump: list[dict[str, Any]] | None = None,
    winner_team_id: str | None = None,
    ending_reason: str | None = None,
    round_is_complete: bool | None = None,
    trigger_results_dump: list[dict[str, Any]] | None = None,
    limitations: list[str] | None = None,
    team_labels: dict[str, str] | None = None,
    player_labels: dict[str, str] | None = None,
) -> str:
    """Compute canonical SHA-256 digest of all deterministic evidence, labels, and round outcomes."""
    canonical_payload = {
        "match_id": match_id,
        "map_id": map_id,
        "round_id": round_id,
        "round_classification": round_classification,
        "primary_trigger": primary_trigger,
        "additional_triggers": sorted(additional_triggers or []),
        "insight_quality": insight_quality,
        "winner_team_id": winner_team_id,
        "ending_reason": ending_reason,
        "round_is_complete": round_is_complete,
        "trigger_results": trigger_results_dump or [],
        "limitations": sorted(limitations or []),
        "team_labels": dict(sorted((team_labels or {}).items())),
        "player_labels": dict(sorted((player_labels or {}).items())),
        "facts": facts_dump,
        "issues": issues_dump or [],
    }
    encoded = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compute_analysis_evidence_digest(
    analysis: Any,
    canonical_round: Any | None = None,
    *,
    team_labels: dict[str, str] | None = None,
    player_labels: dict[str, str] | None = None,
) -> str:
    """Compute deterministic SHA-256 content digest covering analysis, labels, and round outcome."""
    evidence = getattr(analysis, "selected_evidence", None)
    facts_source = (
        list(evidence.selected_facts)
        if evidence is not None
        else list(getattr(analysis, "contextual_facts", []))
    )
    facts_dump = [f.model_dump(mode="json") if hasattr(f, "model_dump") else dict(f) for f in facts_source]
    issues_dump = [
        i.model_dump(mode="json") if hasattr(i, "model_dump") else dict(i)
        for i in list(getattr(analysis, "data_quality_issues", []))
    ]
    trig_dump = [
        {
            "trigger_type": str(getattr(getattr(t, "trigger_type", ""), "value", getattr(t, "trigger_type", ""))),
            "evaluation_status": str(getattr(getattr(t, "evaluation_status", ""), "value", getattr(t, "evaluation_status", ""))),
            "rule_version": str(getattr(t, "rule_version", "")),
        }
        for t in list(getattr(analysis, "individual_trigger_results", []))
    ]
    resolved_teams = (
        dict(team_labels)
        if team_labels is not None
        else dict(getattr(evidence, "team_labels", {}) or {})
    )
    resolved_players = (
        dict(player_labels)
        if player_labels is not None
        else dict(getattr(evidence, "player_labels", {}) or {})
    )
    resolved_limitations = list(getattr(evidence, "limitations", None) or getattr(analysis, "limitations", []) or [])
    primary_trig = getattr(analysis, "primary_trigger", None)
    extra_trigs = list(getattr(analysis, "additional_triggers", []))
    map_id = getattr(canonical_round, "map_id", None) if canonical_round is not None else getattr(analysis, "map_id", None)
    return compute_evidence_digest(
        match_id=str(getattr(analysis, "match_id", "")),
        round_id=str(getattr(analysis, "round_id", "")),
        map_id=map_id,
        round_classification=str(getattr(getattr(analysis, "round_classification", ""), "value", getattr(analysis, "round_classification", ""))),
        primary_trigger=str(getattr(primary_trig, "value", primary_trig)) if primary_trig else None,
        additional_triggers=[str(getattr(t, "value", t)) for t in extra_trigs],
        insight_quality=str(getattr(getattr(analysis, "insight_quality", ""), "value", getattr(analysis, "insight_quality", ""))),
        facts_dump=facts_dump,
        issues_dump=issues_dump,
        winner_team_id=getattr(canonical_round, "winner_team_id", None) if canonical_round is not None else None,
        ending_reason=getattr(canonical_round, "ending_reason", None) if canonical_round is not None else None,
        round_is_complete=getattr(canonical_round, "is_complete", None) if canonical_round is not None else None,
        trigger_results_dump=trig_dump,
        limitations=resolved_limitations,
        team_labels=resolved_teams,
        player_labels=resolved_players,
    )


def _normalize_match_key(match_id: str) -> str:
    return match_id.removeprefix("match:")


def _match_in_verified_set(match_id: str, verified_ids: list[str]) -> bool:
    norm = _normalize_match_key(match_id)
    return any(_normalize_match_key(mid) == norm for mid in verified_ids)


def _is_real_restricted_match(match_id: str) -> bool:
    return _normalize_match_key(match_id) in REAL_RESTRICTED_MATCH_IDS


def verify_trusted_synthetic_fixture(fixture_key: str, *, path: Path | None = None) -> VerifiedDatasetProvenance:
    """Resolve and verify provenance from the controlled, checksum-pinned synthetic registry."""
    expected_path = TRUSTED_SYNTHETIC_FIXTURES.get(fixture_key)
    expected_sha256 = TRUSTED_SYNTHETIC_FIXTURE_SHA256.get(fixture_key)
    if expected_path is None or expected_sha256 is None:
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=fixture_key,
            verification_note=f"Unregistered fixture key {fixture_key!r}; failing closed as UNKNOWN.",
        )

    resolved = (path or expected_path).resolve()
    if resolved != expected_path.resolve() or not resolved.exists():
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=fixture_key,
            verification_note=(
                f"Path mismatch or missing file for trusted fixture {fixture_key!r}: failing closed."
            ),
        )

    actual_sha256 = compute_file_sha256(resolved)
    if actual_sha256 != expected_sha256:
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=fixture_key,
            verification_note=(
                f"Checksum mismatch for trusted synthetic fixture {fixture_key!r}; failing closed."
            ),
        )

    raw_text = resolved.read_text(encoding="utf-8")
    payload = json.loads(raw_text)
    fixture_label = str(payload.get("fixture_label") or "")
    if "SYNTHETIC" not in fixture_label or "NOT_REAL_MATCH" not in fixture_label:
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=fixture_key,
            verification_note="Fixture missing mandatory synthetic non-real-match provenance marker.",
        )

    match_ids: list[str] = []
    if "scenarios" in payload:
        for sc in payload["scenarios"]:
            mid = str((sc.get("bundle") or {}).get("match_id") or "")
            if mid:
                match_ids.append(mid)
    elif payload.get("match_id"):
        match_ids.append(str(payload["match_id"]))

    if any(_is_real_restricted_match(mid) for mid in match_ids):
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.VCT_HACKATHON_RESTRICTED,
            source_id=fixture_key,
            verification_note="Real professional match ID detected inside candidate synthetic fixture.",
        )

    return VerifiedDatasetProvenance(
        provenance_class=SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE,
        source_id=f"synthetic:{fixture_key}",
        source_identity=f"synthetic_registry:{fixture_key}",
        dataset_identity=f"{fixture_key}@{actual_sha256[:12]}",
        fixture_key=fixture_key,
        fixture_sha256=actual_sha256,
        verified_match_ids=match_ids,
        approved_actions=server_approved_actions(SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE),
        verification_note="Verified against checksum-pinned controlled synthetic fixture registry.",
    )


def verify_vct_reference_snapshot(
    snapshot_key: str, *, path: Path | None = None
) -> VerifiedDatasetProvenance:
    """Resolve and verify checksum-pinned VCT Reference completed-round review snapshot."""
    expected_path = TRUSTED_VCT_REFERENCE_SNAPSHOTS.get(snapshot_key)
    expected_sha256 = TRUSTED_VCT_REFERENCE_SNAPSHOT_SHA256.get(snapshot_key)
    if expected_path is None or expected_sha256 is None:
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=snapshot_key,
            verification_note=f"Unregistered VCT Reference key {snapshot_key!r}; failing closed.",
        )
    resolved = (path or expected_path).resolve()
    if resolved != expected_path.resolve() or not resolved.exists():
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=snapshot_key,
            verification_note=f"Missing or mismatched path for VCT Reference snapshot {snapshot_key!r}.",
        )
    actual_sha256 = compute_file_sha256(resolved)
    if actual_sha256 != expected_sha256:
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=snapshot_key,
            verification_note=f"Checksum mismatch for VCT Reference snapshot {snapshot_key!r}; failing closed.",
        )
    payload = json.loads(resolved.read_text(encoding="utf-8"))
    if str(payload.get("fixture_label") or "") != "VCT_REFERENCE_ROUND_LEVEL_NOT_SYNTHETIC":
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=snapshot_key,
            verification_note="Snapshot missing mandatory VCT_REFERENCE_ROUND_LEVEL_NOT_SYNTHETIC marker.",
        )
    raw_mid = str((payload.get("match") or {}).get("match_id") or "")
    if not raw_mid or _is_real_restricted_match(raw_mid):
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=snapshot_key,
            verification_note="Missing or restricted match identity in VCT Reference snapshot.",
        )
    match_id = f"match:vctref:{raw_mid}"
    return VerifiedDatasetProvenance(
        provenance_class=SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL,
        source_id=f"vctref:{snapshot_key}",
        source_identity="vct-reference.com/dataset",
        dataset_identity=f"{snapshot_key}@{actual_sha256[:12]}",
        fixture_key=snapshot_key,
        fixture_sha256=actual_sha256,
        verified_match_ids=[match_id],
        approved_actions=server_approved_actions(SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL),
        verification_note=(
            "Verified VCT Reference completed-round snapshot (Legal Jibber Jabber informational display "
            "with attribution permitted; external LLM inference denied)."
        ),
    )


def build_restricted_local_provenance(
    *,
    source_provider: str,
    match_id: str,
    round_id: str | None = None,
    evidence_content_digest: str | None = None,
) -> VerifiedDatasetProvenance:
    """Construct verified provenance for restricted professional telemetry."""
    if "grid" in source_provider.lower():
        p_class = SourceProvenanceClass.GRID_OPEN_ACCESS_RESTRICTED
    elif "vct" in source_provider.lower() or match_id in REAL_RESTRICTED_MATCH_IDS:
        p_class = SourceProvenanceClass.VCT_HACKATHON_RESTRICTED
    else:
        p_class = SourceProvenanceClass.UNKNOWN
    return VerifiedDatasetProvenance(
        provenance_class=p_class,
        source_id=f"{source_provider}:{match_id}",
        source_identity=source_provider,
        dataset_identity=f"{source_provider}:{match_id}",
        verified_match_ids=[match_id] if p_class != SourceProvenanceClass.UNKNOWN else [],
        match_identity=match_id if (round_id is not None and evidence_content_digest is not None) else None,
        round_identity=round_id if (round_id is not None and evidence_content_digest is not None) else None,
        evidence_content_digest=evidence_content_digest,
        approved_actions=server_approved_actions(p_class),
        verification_note="Restricted upstream source provenance; external AI and raw redistribution denied.",
    )


def bind_provenance_to_evidence(
    provenance: VerifiedDatasetProvenance,
    *,
    match_id: str,
    round_id: str,
    evidence_content_digest: str,
) -> VerifiedDatasetProvenance:
    """Bind a verified provenance token to an exact match, round, and evidence content digest."""
    if provenance.revoked or provenance.provenance_class == SourceProvenanceClass.UNKNOWN:
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=provenance.source_id,
            revoked=provenance.revoked,
            verification_note="Cannot bind UNKNOWN or revoked provenance; failing closed.",
        )

    # Preserve mismatch instead of overwriting an already-bound token from a different match/round/digest.
    if (
        (provenance.match_identity is not None and provenance.match_identity != match_id)
        or (provenance.round_identity is not None and provenance.round_identity != round_id)
        or (
            provenance.evidence_content_digest is not None
            and provenance.evidence_content_digest != evidence_content_digest
        )
    ):
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.UNKNOWN,
            source_id=provenance.source_id,
            source_identity=provenance.source_identity,
            dataset_identity=provenance.dataset_identity,
            match_identity=provenance.match_identity,
            round_identity=provenance.round_identity,
            evidence_content_digest=provenance.evidence_content_digest,
            verification_note=(
                "Evidence binding mismatch against pre-bound match_identity/round_identity/digest; "
                "failing closed."
            ),
        )

    if provenance.provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
        if not provenance.fixture_key or not provenance.fixture_sha256:
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note="Synthetic provenance lacks fixture_key/checksum.",
            )
        rechecked = verify_trusted_synthetic_fixture(provenance.fixture_key)
        if (
            rechecked.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE
            or rechecked.fixture_sha256 != provenance.fixture_sha256
        ):
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note="Synthetic fixture checksum re-verification failed during evidence binding.",
            )
        if _is_real_restricted_match(match_id) or not _match_in_verified_set(match_id, rechecked.verified_match_ids):
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note=(
                    f"Match {match_id!r} is not part of verified fixture {provenance.fixture_key!r}; failing closed."
                ),
            )
        return rechecked.model_copy(
            update={
                "match_identity": match_id,
                "round_identity": round_id,
                "evidence_content_digest": evidence_content_digest,
                "approved_actions": server_approved_actions(SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE),
                "verification_note": f"Bound synthetic provenance to {match_id}/{round_id}.",
            }
        )

    if provenance.provenance_class == SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL:
        if not provenance.fixture_key or not provenance.fixture_sha256:
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note="VCT Reference provenance lacks snapshot key/checksum.",
            )
        rechecked = verify_vct_reference_snapshot(provenance.fixture_key)
        if (
            rechecked.provenance_class != SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL
            or rechecked.fixture_sha256 != provenance.fixture_sha256
        ):
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note="VCT Reference snapshot checksum re-verification failed; failing closed.",
            )
        if _is_real_restricted_match(match_id) or not _match_in_verified_set(match_id, rechecked.verified_match_ids):
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note=f"Match {match_id!r} outside verified VCT Reference snapshot; failing closed.",
            )
        return rechecked.model_copy(
            update={
                "match_identity": match_id,
                "round_identity": round_id,
                "evidence_content_digest": evidence_content_digest,
                "approved_actions": server_approved_actions(SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL),
                "verification_note": f"Bound VCT Reference provenance to {match_id}/{round_id}.",
            }
        )

    if provenance.provenance_class == SourceProvenanceClass.VCT_HACKATHON_RESTRICTED:
        if provenance.verified_match_ids and not _match_in_verified_set(match_id, provenance.verified_match_ids):
            return VerifiedDatasetProvenance(
                provenance_class=SourceProvenanceClass.UNKNOWN,
                source_id=provenance.source_id,
                verification_note=(
                    f"Match {match_id!r} does not match restricted provenance verified_match_ids; failing closed."
                ),
            )
        return provenance.model_copy(
            update={
                "source_identity": provenance.source_identity or "vcthackathon-data",
                "dataset_identity": provenance.dataset_identity or f"vcthackathon:{match_id}",
                "match_identity": match_id,
                "round_identity": round_id,
                "evidence_content_digest": evidence_content_digest,
                "approved_actions": server_approved_actions(SourceProvenanceClass.VCT_HACKATHON_RESTRICTED),
                "verification_note": f"Bound restricted provenance to {match_id}/{round_id}.",
            }
        )

    return VerifiedDatasetProvenance(
        provenance_class=SourceProvenanceClass.UNKNOWN,
        source_id=provenance.source_id,
        verification_note="Unsupported provenance class for binding; failing closed.",
    )


def validate_local_endpoint_url(base_url: str) -> tuple[bool, str]:
    """Ensure local runtime endpoint uses loopback IP/hostname."""
    parsed = urlparse(base_url.strip())
    if parsed.scheme not in {"http", "https"}:
        return False, f"Invalid local URL scheme: {parsed.scheme!r}."
    host = (parsed.hostname or "").lower()
    if host == "localhost":
        return True, "Verified loopback hostname localhost."
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_loopback:
            return True, f"Verified loopback IP {host}."
        return False, f"Blocked non-loopback host {host!r} for restricted local model inference."
    except ValueError:
        return False, f"Blocked external/remote hostname {host!r} for local model inference."


def verify_bound_provenance(
    provenance: VerifiedDatasetProvenance | None,
    *,
    match_id: str,
    round_id: str,
    evidence_content_digest: str,
    action: GovernanceAction,
    local_endpoint_url: str | None = None,
    local_runtime_verified_no_egress: bool = False,
) -> PolicyDecision:
    """Verify full match/round/digest provenance binding before enforcing action policy."""
    return evaluate_permission_policy(
        provenance,
        action=action,
        local_endpoint_url=local_endpoint_url,
        local_runtime_verified_no_egress=local_runtime_verified_no_egress,
        expected_match_id=match_id,
        expected_round_id=round_id,
        expected_evidence_digest=evidence_content_digest,
        require_evidence_binding=True,
    )


def evaluate_permission_policy(
    provenance: VerifiedDatasetProvenance | None,
    *,
    action: GovernanceAction,
    local_endpoint_url: str | None = None,
    local_runtime_verified_no_egress: bool = False,
    expected_match_id: str | None = None,
    expected_round_id: str | None = None,
    expected_evidence_digest: str | None = None,
    require_evidence_binding: bool = False,
) -> PolicyDecision:
    """Enforce centralized fail-closed permission policy across AI, cache, and publication."""
    if provenance is None or provenance.revoked or provenance.provenance_class == SourceProvenanceClass.UNKNOWN:
        return PolicyDecision(
            allowed=False,
            action=action,
            provenance_class=SourceProvenanceClass.UNKNOWN,
            reason="Blocked: unknown, revoked, or unverified dataset provenance (fail closed).",
        )

    p_class = provenance.provenance_class

    # Never allow caller-inflated approved_actions to override policy; fail closed if spoofed.
    allowed_server_set = set(
        server_approved_actions(
            p_class,
            local_runtime_verified_no_egress=local_runtime_verified_no_egress,
        )
    )
    if provenance.approved_actions and not set(provenance.approved_actions).issubset(
        set(
            server_approved_actions(
                p_class,
                local_runtime_verified_no_egress=(
                    local_runtime_verified_no_egress
                    or GovernanceAction.LOCAL_MODEL_INFERENCE in provenance.approved_actions
                ),
            )
        )
    ):
        return PolicyDecision(
            allowed=False,
            action=action,
            provenance_class=SourceProvenanceClass.UNKNOWN,
            reason="Blocked: caller-supplied approved_actions exceeds server policy for source class.",
        )
    if provenance.approved_actions and action not in allowed_server_set:
        return PolicyDecision(
            allowed=False,
            action=action,
            provenance_class=p_class,
            reason=f"Blocked: action {action.value} is not permitted for {p_class.value}.",
        )

    if require_evidence_binding:
        if (
            not provenance.match_identity
            or not provenance.round_identity
            or not provenance.evidence_content_digest
            or not provenance.dataset_identity
            or not provenance.source_identity
        ):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason="Blocked: unbound provenance token missing match/round/evidence digest binding.",
            )
        if expected_match_id is not None and provenance.match_identity != expected_match_id:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason=(
                    f"Blocked: provenance bound to match {provenance.match_identity!r}, "
                    f"not {expected_match_id!r}."
                ),
            )
        if expected_round_id is not None and provenance.round_identity != expected_round_id:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason=(
                    f"Blocked: provenance bound to round {provenance.round_identity!r}, "
                    f"not {expected_round_id!r}."
                ),
            )
        if (
            expected_evidence_digest is not None
            and provenance.evidence_content_digest != expected_evidence_digest
        ):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason="Blocked: provenance evidence_content_digest does not match canonical round evidence.",
            )

    if p_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
        if not provenance.fixture_key or not provenance.fixture_sha256:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason="Blocked: synthetic provenance lacks verified fixture digest.",
            )
        rechecked = verify_trusted_synthetic_fixture(provenance.fixture_key)
        if (
            rechecked.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE
            or rechecked.fixture_sha256 != provenance.fixture_sha256
        ):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason="Blocked: synthetic fixture checksum/registry verification failed.",
            )
        target_match = expected_match_id or provenance.match_identity
        if target_match is not None and (
            _is_real_restricted_match(target_match)
            or not _match_in_verified_set(target_match, rechecked.verified_match_ids)
        ):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason=(
                    f"Blocked: match {target_match!r} is outside verified synthetic fixture "
                    f"{provenance.fixture_key!r}."
                ),
            )
        if action == GovernanceAction.LOCAL_MODEL_INFERENCE and local_endpoint_url:
            ok_local, msg = validate_local_endpoint_url(local_endpoint_url)
            if not ok_local:
                return PolicyDecision(
                    allowed=False,
                    action=action,
                    provenance_class=p_class,
                    reason=msg,
                )
        return PolicyDecision(
            allowed=True,
            action=action,
            provenance_class=p_class,
            reason="Permitted: checksum-pinned synthetic fixture from controlled registry.",
        )

    if p_class == SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL:
        if not provenance.fixture_key or not provenance.fixture_sha256:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason="Blocked: VCT Reference provenance lacks verified snapshot digest.",
            )
        rechecked = verify_vct_reference_snapshot(provenance.fixture_key)
        if (
            rechecked.provenance_class != SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL
            or rechecked.fixture_sha256 != provenance.fixture_sha256
        ):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason="Blocked: VCT Reference snapshot checksum verification failed.",
            )
        target_match = expected_match_id or provenance.match_identity
        if target_match is not None and (
            _is_real_restricted_match(target_match)
            or not _match_in_verified_set(target_match, rechecked.verified_match_ids)
        ):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=SourceProvenanceClass.UNKNOWN,
                reason=f"Blocked: match {target_match!r} outside verified VCT Reference snapshot.",
            )
        if action in (GovernanceAction.EXTERNAL_MODEL_INFERENCE, GovernanceAction.LOCAL_MODEL_INFERENCE):
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=p_class,
                reason=(
                    f"Blocked: {action.value} is not authorized under VCT Reference Terms / "
                    "Riot Legal Jibber Jabber (unresolved upstream VLR/Riot AI rights)."
                ),
            )
        return PolicyDecision(
            allowed=True,
            action=action,
            provenance_class=p_class,
            reason=(
                "Permitted for non-commercial informational round review with vct-reference.com and "
                "Riot Legal Jibber Jabber attribution (no betting/gambling/fantasy/financial use)."
            ),
            restrictions=[
                "non_commercial_only",
                "no_betting_gambling_fantasy_financial",
                "requires_vct_reference_and_legal_jibber_jabber_attribution",
            ],
        )

    if p_class == SourceProvenanceClass.GRID_OPEN_ACCESS_RESTRICTED:
        return PolicyDecision(
            allowed=False,
            action=action,
            provenance_class=p_class,
            reason="Blocked: GRID Open Access historical download unauthorized (HTTP 403 / no active entitlement).",
        )

    # VCT_HACKATHON_RESTRICTED: developer approval does NOT equal data-owner authorization
    if action == GovernanceAction.LOCAL_PROCESSING:
        return PolicyDecision(
            allowed=True,
            action=action,
            provenance_class=p_class,
            reason="Permitted strictly in local gitignored workspace for development research.",
            restrictions=["keep_out_of_git", "no_raw_redistribution", "no_player_images"],
        )

    if action == GovernanceAction.LOCAL_MODEL_INFERENCE:
        if not local_endpoint_url:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=p_class,
                reason="Blocked: local model inference requires verified loopback endpoint URL.",
            )
        ok_local, msg = validate_local_endpoint_url(local_endpoint_url)
        if not ok_local:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=p_class,
                reason=msg,
            )
        if not local_runtime_verified_no_egress:
            return PolicyDecision(
                allowed=False,
                action=action,
                provenance_class=p_class,
                reason=(
                    "Blocked: loopback URL alone does not verify non-forwarding local runtime isolation "
                    "for restricted VCT telemetry (local_runtime_verified_no_egress=False)."
                ),
                restrictions=["requires_verified_non_forwarding_local_runtime"],
            )
        return PolicyDecision(
            allowed=True,
            action=action,
            provenance_class=p_class,
            reason="Permitted strictly on verified non-forwarding local loopback runtime.",
            restrictions=["no_external_forwarding", "keep_outputs_local_restricted"],
        )

    if action == GovernanceAction.CACHE_PERSISTENCE:
        return PolicyDecision(
            allowed=True,
            action=action,
            provenance_class=p_class,
            reason="Permitted only inside gitignored local data/restricted/cache/.",
            restrictions=["gitignored_data_restricted_only"],
        )

    if action == GovernanceAction.EXTERNAL_MODEL_INFERENCE:
        return PolicyDecision(
            allowed=False,
            action=action,
            provenance_class=p_class,
            reason=(
                "Blocked: vcthackathon-data lacks explicit post-hackathon data-owner authorization "
                "for external LLM processing (developer approval cannot override owner rights)."
            ),
        )

    # PUBLIC_DISPLAY / DERIVED_DATA_PUBLICATION
    return PolicyDecision(
        allowed=False,
        action=action,
        provenance_class=p_class,
        reason=(
            "Blocked for direct derived-evidence publication while legal display scope & attribution "
            "remediation remains pending under Riot Legal Jibber Jabber."
        ),
    )
