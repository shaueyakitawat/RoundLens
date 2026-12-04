"""Deployable verified synthetic explanation artifact export and cold-start hydration."""

from __future__ import annotations

import hashlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .cache import FileExplanationCache
from .cache_models import CachedExplanationRecord, compute_generation_config_digest
from .cache_validation import validate_cached_deliverable
from .narrative_renderer import NARRATIVE_RENDERER_VERSION
from .narrative_validation import PRODUCTION_VALIDATOR_VERSION
from .permissions import (
    REAL_RESTRICTED_MATCH_IDS,
    SourceProvenanceClass,
    VerifiedDatasetProvenance,
    bind_provenance_to_evidence,
    compute_analysis_evidence_digest,
    PERMISSION_POLICY_VERSION,
)
from .prompts import PROMPT_VERSION, build_llm_input_contract
from app.schemas.facts import FACT_SCHEMA_VERSION
from .schemas import GenerationSource, ProductionDeliveryStatus

ARTIFACT_MANIFEST_VERSION = "5.0.0"


class DeployableArtifactEntry(BaseModel):
    """Checksummed synthetic explanation artifact entry."""

    model_config = ConfigDict(extra="forbid")

    cache_key: str = Field(min_length=64, max_length=64)
    filename: str = Field(min_length=1)
    file_sha256: str = Field(min_length=64, max_length=64)
    match_id: str = Field(min_length=1)
    round_id: str = Field(min_length=1)
    evidence_content_digest: str = Field(min_length=64, max_length=64)
    generation_source: GenerationSource
    model_identifier: str | None = None


class DeployableArtifactManifest(BaseModel):
    """Controlled deployable synthetic artifact bundle manifest."""

    model_config = ConfigDict(extra="forbid")

    manifest_version: str = ARTIFACT_MANIFEST_VERSION
    dataset_classification: str = "SYNTHETIC_PERMITTED"
    public_display_label: str = "SYNTHETIC REPLAY — DEMONSTRATION DATA"
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    entries: list[DeployableArtifactEntry] = Field(default_factory=list)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def export_synthetic_artifacts(
    *,
    source_cache: FileExplanationCache,
    export_dir: Path,
) -> DeployableArtifactManifest:
    """Export validated synthetic-only cache entries into a deployable directory with SHA-256 manifest."""
    entries: list[DeployableArtifactEntry] = []
    if not source_cache.synthetic_dir.exists():
        manifest = DeployableArtifactManifest(entries=[])
        _atomic_write_text(export_dir / "manifest.json", manifest.model_dump_json(indent=2))
        return manifest

    for file_path in sorted(source_cache.synthetic_dir.glob("*.json")):
        try:
            record = CachedExplanationRecord.model_validate_json(file_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError):
            continue

        norm_mid = record.match_id.removeprefix("match:")
        if (
            record.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE
            or norm_mid in REAL_RESTRICTED_MATCH_IDS
            or record.response.delivery_status != ProductionDeliveryStatus.READY
            or "rejected_outputs" in file_path.read_text(encoding="utf-8")
        ):
            continue

        clean_record = record.model_copy(
            update={"response": record.response.model_copy(update={"cache_hit": False})}
        )
        serialized = clean_record.model_dump_json(indent=2)
        filename = f"{clean_record.cache_key}.json"
        target_file = export_dir / filename
        _atomic_write_text(target_file, serialized)
        sha = hashlib.sha256(target_file.read_bytes()).hexdigest()
        entries.append(
            DeployableArtifactEntry(
                cache_key=clean_record.cache_key,
                filename=filename,
                file_sha256=sha,
                match_id=clean_record.match_id,
                round_id=clean_record.round_id,
                evidence_content_digest=clean_record.evidence_content_digest,
                generation_source=clean_record.response.generation_source,
                model_identifier=clean_record.response.model_identifier,
            )
        )

    manifest = DeployableArtifactManifest(entries=entries)
    _atomic_write_text(export_dir / "manifest.json", manifest.model_dump_json(indent=2))
    return manifest


def import_deployable_synthetic_artifacts(
    *,
    artifact_dir: Path,
    target_cache: FileExplanationCache,
    registered_rounds: dict[tuple[str, str], tuple[Any, Any, VerifiedDatasetProvenance]],
) -> dict[str, int]:
    """Validate checksums, evidence digests, plans, and prose before hydrating fresh cache."""
    stats = {"imported": 0, "skipped_existing": 0, "rejected": 0}
    manifest_path = artifact_dir / "manifest.json"
    if not manifest_path.exists():
        return stats

    try:
        manifest = DeployableArtifactManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValidationError):
        stats["rejected"] += 1
        return stats

    if (manifest.manifest_version != ARTIFACT_MANIFEST_VERSION
        or manifest.dataset_classification != "SYNTHETIC_PERMITTED"):
        stats["rejected"] += len(manifest.entries) or 1
        return stats

    for entry in manifest.entries:
        entry_path = (artifact_dir / entry.filename).resolve()
        if entry_path.parent != artifact_dir.resolve() or not entry_path.exists():
            stats["rejected"] += 1
            continue

        actual_sha = hashlib.sha256(entry_path.read_bytes()).hexdigest()
        if actual_sha != entry.file_sha256:
            stats["rejected"] += 1
            continue

        try:
            record = CachedExplanationRecord.model_validate_json(entry_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError):
            stats["rejected"] += 1
            continue

        if (
            record.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE
            or record.cache_key != entry.cache_key
            or record.match_id != entry.match_id
            or record.round_id != entry.round_id
            or record.evidence_content_digest != entry.evidence_content_digest
            or record.response.generation_source != entry.generation_source
            or record.response.model_identifier != entry.model_identifier
            or record.match_id.removeprefix("match:") in REAL_RESTRICTED_MATCH_IDS
        ):
            stats["rejected"] += 1
            continue

        target_pair = registered_rounds.get((record.match_id, record.round_id))
        if target_pair is None:
            stats["rejected"] += 1
            continue

        canonical_round, analysis, base_provenance = target_pair
        server_digest = compute_analysis_evidence_digest(analysis, canonical_round)
        if server_digest != record.evidence_content_digest:
            stats["rejected"] += 1
            continue

        bound_prov = bind_provenance_to_evidence(
            base_provenance,
            match_id=record.match_id,
            round_id=record.round_id,
            evidence_content_digest=server_digest,
        )
        if bound_prov.provenance_class != SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
            stats["rejected"] += 1
            continue

        contract = build_llm_input_contract(
            analysis,
            provenance=bound_prov,
            canonical_round=canonical_round,
        )
        if (record.source_id != bound_prov.source_id
            or record.dataset_identity != bound_prov.dataset_identity
            or record.key_components.dataset_or_source_digest != bound_prov.fixture_sha256
            or record.key_components.fact_schema_version != FACT_SCHEMA_VERSION
            or record.key_components.trigger_rule_version != analysis.rule_version
            or record.key_components.prompt_version != PROMPT_VERSION
            or record.key_components.narrative_renderer_version != f"{NARRATIVE_RENDERER_VERSION}+{PRODUCTION_VALIDATOR_VERSION}"
            or record.key_components.permission_policy_version != PERMISSION_POLICY_VERSION
            or record.key_components.generation_config_digest != compute_generation_config_digest(
                provider_name="gemini", model_identifier=record.key_components.model_identifier,
                temperature=0.0, mode="NARRATIVE_PLAN", deterministic_only=False,
            )
            or record.response.generation_source != GenerationSource.AI_NARRATIVE_PLAN
            or validate_cached_deliverable(record, analysis, contract)):
            stats["rejected"] += 1
            continue

        dest = target_cache.entry_path(SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE, record.cache_key)
        if dest is not None and dest.exists():
            stats["skipped_existing"] += 1
            continue

        ok, _, _ = target_cache.write(
            provenance=bound_prov,
            key_components=record.key_components,
            response=record.response,
            narrative_plan=record.narrative_plan,
        )
        if ok:
            stats["imported"] += 1
        else:
            stats["rejected"] += 1

    return stats
