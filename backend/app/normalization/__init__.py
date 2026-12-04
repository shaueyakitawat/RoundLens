"""Source-independent normalization adapters and cross-validation."""

from .base import CANONICAL_SCHEMA_VERSION, MAP_CODENAME_TO_NAME, NormalizationError, stable_id
from .clock import NormalizedClock, normalize_event_clock, parse_duration_seconds
from .event_mapper import VERIFIED_WEAPON_GUIDS, map_vct_hackathon_event, resolve_kill_weapon
from .grid_open_access import GridOpenAccessNormalizer
from .validator import CrossValidationReport, cross_validate_match_states
from .vct_hackathon import VctHackathonNormalizer

__all__ = [
    "CANONICAL_SCHEMA_VERSION",
    "CrossValidationReport",
    "GridOpenAccessNormalizer",
    "MAP_CODENAME_TO_NAME",
    "NormalizationError",
    "NormalizedClock",
    "VERIFIED_WEAPON_GUIDS",
    "VctHackathonNormalizer",
    "cross_validate_match_states",
    "map_vct_hackathon_event",
    "normalize_event_clock",
    "parse_duration_seconds",
    "resolve_kill_weapon",
    "stable_id",
]
