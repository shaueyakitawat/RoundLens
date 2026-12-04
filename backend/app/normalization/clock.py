"""Pause-adjusted clock parsing and round-relative elapsed time normalization."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class NormalizedClock:
    """Normalized time values derived without fabricating missing clocks."""

    elapsed_seconds: float | None
    active_elapsed_seconds: float | None
    raw_omitting_pauses: float | None
    raw_included_pauses: float | None
    wall_time: str | None
    inconsistent: bool = False
    invalid_format: bool = False


def parse_duration_checked(value: object) -> tuple[float | None, bool]:
    """Parse duration into non-negative finite float seconds, returning (value, invalid_flag)."""
    if value is None:
        return None, False
    if isinstance(value, bool):
        return None, True
    if isinstance(value, (int, float)):
        parsed = float(value)
        if not math.isfinite(parsed) or parsed < 0.0:
            return None, True
        return round(parsed, 3), False
    if isinstance(value, str):
        raw_s = value.strip()
        if not raw_s:
            return None, False
        num_part = raw_s[:-1] if raw_s.endswith("s") else ""
        if not num_part:
            return None, True
        try:
            parsed = float(num_part)
        except ValueError:
            return None, True
        if not math.isfinite(parsed) or parsed < 0.0:
            return None, True
        return round(parsed, 3), False
    return None, True


def parse_duration_seconds(value: object) -> float | None:
    """Parse a valid finite non-negative server duration string/number (rejecting bool/NaN/Inf)."""
    parsed, _ = parse_duration_checked(value)
    return parsed


def normalize_event_clock(
    metadata: dict[str, object],
    *,
    round_start_seconds: float | None,
    active_start_seconds: float | None,
    is_post_active_start: bool,
) -> NormalizedClock:
    """Compute non-negative round-relative and active-phase-relative elapsed seconds."""
    event_time = metadata.get("eventTime")
    if not isinstance(event_time, dict):
        event_time = {}

    raw_omit, invalid_omit = parse_duration_checked(event_time.get("omittingPauses"))
    raw_incl, invalid_incl = parse_duration_checked(event_time.get("includedPauses"))
    wall_time = metadata.get("wallTime")
    wall_str = str(wall_time) if isinstance(wall_time, str) and wall_time else None

    if raw_omit is None:
        return NormalizedClock(
            elapsed_seconds=None,
            active_elapsed_seconds=None,
            raw_omitting_pauses=None,
            raw_included_pauses=raw_incl,
            wall_time=wall_str,
            inconsistent=invalid_omit or invalid_incl,
            invalid_format=invalid_omit or invalid_incl,
        )

    inconsistent = invalid_incl
    elapsed: float | None = None
    if round_start_seconds is not None:
        delta = round(raw_omit - round_start_seconds, 3)
        if delta < -0.05:
            inconsistent = True
            elapsed = None
        else:
            elapsed = max(0.0, delta)

    active_elapsed: float | None = None
    if active_start_seconds is not None and is_post_active_start:
        act_delta = round(raw_omit - active_start_seconds, 3)
        if act_delta < -0.05:
            inconsistent = True
            active_elapsed = None
        else:
            active_elapsed = max(0.0, act_delta)

    return NormalizedClock(
        elapsed_seconds=elapsed,
        active_elapsed_seconds=active_elapsed,
        raw_omitting_pauses=raw_omit,
        raw_included_pauses=raw_incl,
        wall_time=wall_str,
        inconsistent=inconsistent,
        invalid_format=invalid_incl,
    )
