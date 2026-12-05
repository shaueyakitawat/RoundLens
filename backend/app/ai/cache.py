"""Atomic, permission-bound, isolated file cache for versioned production explanations."""

from __future__ import annotations

import os
import tempfile
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Literal

from pydantic import ValidationError

from .cache_models import CachedExplanationRecord, CacheKeyComponents, compute_cache_key
from .permissions import (
    REPO_ROOT,
    GovernanceAction,
    SourceProvenanceClass,
    VerifiedDatasetProvenance,
    verify_bound_provenance,
)
from .schemas import NarrativePlan, ProductionExplanationResponse


@dataclass(frozen=True)
class CacheLookupResult:
    """Outcome of a permission-verified file cache lookup."""

    status: Literal["HIT", "MISS", "PERMISSION_DENIED", "CORRUPT_OR_INVALIDATED"]
    cache_key: str
    record: CachedExplanationRecord | None = None
    reason: str = ""


class FileExplanationCache:
    """File-backed versioned explanation cache separating synthetic and restricted storage."""

    def __init__(
        self,
        *,
        synthetic_dir: Path | None = None,
        restricted_dir: Path | None = None,
    ) -> None:
        self.synthetic_dir = (
            synthetic_dir if synthetic_dir is not None else REPO_ROOT / "evaluation" / "cache" / "synthetic"
        ).resolve()
        self.restricted_dir = (
            restricted_dir if restricted_dir is not None else REPO_ROOT / "data" / "restricted" / "cache"
        ).resolve()
        if self.synthetic_dir == self.restricted_dir:
            raise ValueError("synthetic_dir and restricted_dir must stay strictly separated.")

        self._registry_lock = threading.Lock()
        self._key_locks: dict[str, threading.Lock] = {}

    @contextmanager
    def key_lock(self, cache_key: str) -> Iterator[None]:
        """Serialize same-key cache generation/writes across concurrent workers in-process."""
        with self._registry_lock:
            lock = self._key_locks.setdefault(cache_key, threading.Lock())
        with lock:
            yield

    def _storage_dir_for_provenance(self, provenance_class: SourceProvenanceClass) -> Path | None:
        if provenance_class == SourceProvenanceClass.TRUSTED_SYNTHETIC_FIXTURE:
            return self.synthetic_dir
        if provenance_class == SourceProvenanceClass.VCT_HACKATHON_RESTRICTED:
            return self.restricted_dir
        if provenance_class == SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL:
            return self.restricted_dir / "vct_reference"
        return None

    def entry_path(self, provenance_class: SourceProvenanceClass, cache_key: str) -> Path | None:
        """Resolve isolated cache file path for provenance class and key."""
        base = self._storage_dir_for_provenance(provenance_class)
        if base is None:
            return None
        return base / f"{cache_key}.json"

    def read(
        self,
        *,
        provenance: VerifiedDatasetProvenance,
        key_components: CacheKeyComponents,
    ) -> CacheLookupResult:
        """Enforce bound provenance permissions and integrity before returning cached response."""
        cache_key = compute_cache_key(key_components)
        decision = verify_bound_provenance(
            provenance,
            match_id=key_components.match_id,
            round_id=key_components.round_id,
            evidence_content_digest=key_components.evidence_content_digest,
            action=GovernanceAction.CACHE_PERSISTENCE,
        )
        if not decision.allowed:
            return CacheLookupResult(
                status="PERMISSION_DENIED",
                cache_key=cache_key,
                reason=decision.reason,
            )

        path = self.entry_path(provenance.provenance_class, cache_key)
        if path is None:
            return CacheLookupResult(
                status="PERMISSION_DENIED",
                cache_key=cache_key,
                reason=f"No permitted cache directory for {provenance.provenance_class.value}.",
            )
        if not path.exists():
            return CacheLookupResult(status="MISS", cache_key=cache_key, reason="Cache file absent.")

        try:
            raw = path.read_text(encoding="utf-8")
            record = CachedExplanationRecord.model_validate_json(raw)
        except (OSError, ValueError, ValidationError) as exc:
            return CacheLookupResult(
                status="CORRUPT_OR_INVALIDATED",
                cache_key=cache_key,
                reason=f"Corrupt or schema-incompatible cache entry ({type(exc).__name__}); invalidated.",
            )

        if (
            record.cache_key != cache_key
            or record.match_id != key_components.match_id
            or record.round_id != key_components.round_id
            or record.evidence_content_digest != key_components.evidence_content_digest
            or record.provenance_class != provenance.provenance_class
            or record.source_id != provenance.source_id
            or record.dataset_identity != provenance.dataset_identity
            or record.key_components != key_components
        ):
            return CacheLookupResult(
                status="CORRUPT_OR_INVALIDATED",
                cache_key=cache_key,
                reason="Cache record metadata or provenance binding mismatch; invalidated.",
            )

        cached_resp = record.response.model_copy(update={"cache_hit": True})
        return CacheLookupResult(
            status="HIT",
            cache_key=cache_key,
            record=record.model_copy(update={"response": cached_resp}),
            reason="Verified versioned cache hit.",
        )

    def write(
        self,
        *,
        provenance: VerifiedDatasetProvenance,
        key_components: CacheKeyComponents,
        response: ProductionExplanationResponse,
        narrative_plan: NarrativePlan | None = None,
    ) -> tuple[bool, str, Path | None]:
        """Atomically persist verified explanation entry into its provenance-isolated directory."""
        cache_key = compute_cache_key(key_components)
        decision = verify_bound_provenance(
            provenance,
            match_id=key_components.match_id,
            round_id=key_components.round_id,
            evidence_content_digest=key_components.evidence_content_digest,
            action=GovernanceAction.CACHE_PERSISTENCE,
        )
        if not decision.allowed:
            return False, decision.reason, None

        path = self.entry_path(provenance.provenance_class, cache_key)
        if path is None:
            return False, f"No permitted cache directory for {provenance.provenance_class.value}.", None

        path.parent.mkdir(parents=True, exist_ok=True)
        stored_response = response.model_copy(update={"cache_hit": False})
        record = CachedExplanationRecord(
            cache_key=cache_key,
            provenance_class=provenance.provenance_class,
            source_id=provenance.source_id,
            dataset_identity=provenance.dataset_identity,
            match_id=key_components.match_id,
            round_id=key_components.round_id,
            evidence_content_digest=key_components.evidence_content_digest,
            key_components=key_components,
            narrative_plan=narrative_plan,
            response=stored_response,
        )

        fd, tmp_name = tempfile.mkstemp(prefix=f".{cache_key}.", suffix=".tmp", dir=str(path.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(record.model_dump_json(indent=2))
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        return True, f"Persisted cache record {cache_key[:12]}.", path
