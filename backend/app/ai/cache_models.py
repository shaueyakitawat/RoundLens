"""Versioned explanation cache key components and serialized record schemas."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field

from .permissions import SourceProvenanceClass
from .schemas import NarrativePlan, ProductionExplanationResponse


class CacheKeyComponents(BaseModel):
    """Exact 11-dimension cache key specification for deterministic invalidation."""

    model_config = ConfigDict(extra="forbid")

    dataset_or_source_digest: str = Field(min_length=1)
    match_id: str = Field(min_length=1)
    round_id: str = Field(min_length=1)
    evidence_content_digest: str = Field(min_length=1)
    fact_schema_version: str = Field(min_length=1)
    trigger_rule_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    narrative_renderer_version: str = Field(min_length=1)
    model_identifier: str = Field(min_length=1)
    generation_config_digest: str = Field(min_length=1)
    permission_policy_version: str = Field(min_length=1)


def compute_generation_config_digest(
    *,
    provider_name: str,
    model_identifier: str,
    temperature: float = 0.0,
    mode: str = "NARRATIVE_PLAN",
    deterministic_only: bool = False,
) -> str:
    """Compute canonical SHA-256 digest of generation configuration affecting outputs."""
    payload = {
        "deterministic_only": deterministic_only,
        "mode": mode,
        "model_identifier": model_identifier,
        "provider_name": provider_name,
        "temperature": temperature,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compute_cache_key(components: CacheKeyComponents) -> str:
    """Hash all 11 versioned cache key dimensions into a deterministic SHA-256 key."""
    encoded = json.dumps(
        components.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class CachedExplanationRecord(BaseModel):
    """Atomic, versioned, permission-bound explanation record persisted on disk."""

    model_config = ConfigDict(extra="forbid")

    cache_key: str = Field(min_length=64, max_length=64)
    provenance_class: SourceProvenanceClass
    source_id: str = Field(min_length=1)
    dataset_identity: str = Field(min_length=1)
    match_id: str = Field(min_length=1)
    round_id: str = Field(min_length=1)
    evidence_content_digest: str = Field(min_length=64, max_length=64)
    key_components: CacheKeyComponents
    narrative_plan: NarrativePlan | None = None
    response: ProductionExplanationResponse
    written_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
