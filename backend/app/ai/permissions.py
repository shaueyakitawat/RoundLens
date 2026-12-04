"""Centralized dataset governance, provenance verification, and AI permission policy."""

from __future__ import annotations

import hashlib
import ipaddress
import json
from enum import Enum
from pathlib import Path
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
}
REAL_RESTRICTED_MATCH_IDS = {"112138727088677911"}


class SourceProvenanceClass(str, Enum):
    """Trusted backend-determined provenance classification (never caller-spoofable)."""

    TRUSTED_SYNTHETIC_FIXTURE = "TRUSTED_SYNTHETIC_FIXTURE"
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
    """Backend-verified provenance token required by all inference and serialization entrypoints."""

    model_config = ConfigDict(extra="forbid")

    provenance_class: SourceProvenanceClass
    source_id: str = Field(min_length=1)
    fixture_key: str | None = None
    fixture_sha256: str | None = None
    verified_match_ids: list[str] = Field(default_factory=list)
    verification_note: str


class PolicyDecision(BaseModel):
    """Auditable permission decision for a requested governance action."""

    model_config = ConfigDict(extra="forbid")

    allowed: bool
    action: GovernanceAction
    provenance_class: SourceProvenanceClass
    reason: str
    restrictions: list[str] = Field(default_factory=list)


def compute_file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a fixture or metadata artifact."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_trusted_synthetic_fixture(fixture_key: str, *, path: Path | None = None) -> VerifiedDatasetProvenance:
    """Resolve and verify provenance from the controlled synthetic fixture registry only."""
    expected_path = TRUSTED_SYNTHETIC_FIXTURES.get(fixture_key)
    if expected_path is None:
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

    if any(mid in REAL_RESTRICTED_MATCH_IDS for mid in match_ids):
        return VerifiedDatasetProvenance(
            provenance_class=SourceProvenanceClass.VCT_HACKATHON_RESTRICTED,
            source_id=fixture_key,
            verification_note="Real professional match ID detected inside candidate synthetic fixture.",
        )

    return VerifiedDatasetProvenance(
        provenance_class=SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE,
        source_id=f"synthetic:{fixture_key}",
        fixture_key=fixture_key,
        fixture_sha256=compute_file_sha256(resolved),
        verified_match_ids=match_ids,
        verification_note="Verified against controlled synthetic fixture registry.",
    )


def build_restricted_local_provenance(*, source_provider: str, match_id: str) -> VerifiedDatasetProvenance:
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
        verified_match_ids=[match_id],
        verification_note="Restricted upstream source provenance; external AI and raw redistribution denied.",
    )


def validate_local_endpoint_url(base_url: str) -> tuple[bool, str]:
    """Ensure local runtime endpoint is strictly loopback and cannot forward remotely."""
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


def evaluate_permission_policy(
    provenance: VerifiedDatasetProvenance | None,
    *,
    action: GovernanceAction,
    local_endpoint_url: str | None = None,
) -> PolicyDecision:
    """Enforce centralized fail-closed permission policy for all AI and data actions."""
    if provenance is None or provenance.provenance_class == SourceProvenanceClass.UNKNOWN:
        return PolicyDecision(
            allowed=False,
            action=action,
            provenance_class=SourceProvenanceClass.UNKNOWN,
            reason="Blocked: unknown or unverified dataset provenance (fail closed).",
        )

    p_class = provenance.provenance_class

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
                reason="Blocked: synthetic fixture digest/registry verification failed.",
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
            reason="Permitted: verified synthetic fixture from controlled registry.",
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
        return PolicyDecision(
            allowed=ok_local,
            action=action,
            provenance_class=p_class,
            reason=(
                "Permitted strictly on verified local loopback runtime (zero external egress)."
                if ok_local
                else msg
            ),
            restrictions=["no_external_forwarding", "keep_outputs_local_restricted"],
        )

    if action == GovernanceAction.CACHE_PERSISTENCE:
        return PolicyDecision(
            allowed=True,
            action=action,
            provenance_class=p_class,
            reason="Permitted only inside gitignored local data/restricted/ cache.",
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
