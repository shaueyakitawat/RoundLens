"""Base protocol and deterministic identifier helpers for source normalizers."""

from __future__ import annotations

import hashlib
from typing import Protocol

from app.schemas.match import Match

CANONICAL_SCHEMA_VERSION = "2.0.0"

# Verified map codename to human-readable VALORANT map name mapping.
MAP_CODENAME_TO_NAME: dict[str, str] = {
    "Ascent": "Ascent",
    "Duality": "Bind",
    "Bonsai": "Split",
    "Triad": "Haven",
    "Port": "Icebox",
    "Foxtrot": "Breeze",
    "Canyon": "Fracture",
    "Pitt": "Pearl",
    "Jam": "Lotus",
    "Juliett": "Sunset",
    "Infinity": "Abyss",
}


class NormalizationError(Exception):
    """Raised when source inputs cannot be parsed into canonical models."""


class BaseMatchNormalizer(Protocol):
    """Protocol separating upstream source adapters from canonical state engines."""

    source_provider: str

    def normalize(self, *args: object, **kwargs: object) -> Match:
        """Transform raw source payloads into a validated canonical Match."""
        ...


def stable_id(prefix: str, *parts: str | int) -> str:
    """Create a deterministic, human-readable stable identifier from source keys."""
    joined = ":".join(str(p).strip() for p in parts)
    return f"{prefix}:{joined}"


def stable_short_hash(text: str, length: int = 12) -> str:
    """Compute deterministic SHA-256 prefix for long/composite source identifiers."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]
