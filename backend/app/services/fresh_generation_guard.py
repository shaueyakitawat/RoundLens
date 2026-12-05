"""Process-local, ephemeral file-backed budget/cooldown guard and provider status tracker."""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

ProviderHealthState = Literal[
    "not_configured",
    "configured_untested",
    "verified",
    "quota_limited",
    "rate_limited",
    "unavailable",
]


def _utc_today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _utc_iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class BudgetReservationOutcome:
    allowed: bool
    reason: Literal["ok", "client_cooldown", "round_cooldown", "budget_exhausted"]
    retry_after_seconds: int
    budget_used: int
    budget_limit: int
    budget_remaining: int


@dataclass
class ProviderVerificationSnapshot:
    gemini_state: ProviderHealthState
    gemini_model_id: str | None = None
    gemini_last_verified_at: str | None = None
    gemini_last_latency_ms: float | None = None
    gemini_last_error: str | None = None
    grid_state: ProviderHealthState = "not_configured"
    grid_last_verified_at: str | None = None
    grid_last_error: str | None = None
    grid_last_series_count: int | None = None


class FreshGenerationGuard:
    """Thread-safe daily budget + per-client/per-round cooldown + real provider health state."""

    def __init__(
        self,
        *,
        state_path: Path,
        daily_budget: int,
        client_cooldown_seconds: int,
        round_cooldown_seconds: int,
        gemini_configured: bool,
        gemini_runtime_enabled: bool,
        gemini_model_id: str | None,
        grid_configured: bool,
        grid_discovery_enabled: bool = False,
    ) -> None:
        self._lock = threading.Lock()
        self._state_path = state_path
        self._daily_budget = max(0, daily_budget)
        self._client_cooldown = max(0, client_cooldown_seconds)
        self._round_cooldown = max(0, round_cooldown_seconds)
        self._utc_date = _utc_today_str()
        self._budget_used = 0
        self._client_last_at: dict[str, float] = {}
        self._round_last_at: dict[tuple[str, str, int], float] = {}

        if not gemini_configured:
            init_gemini: ProviderHealthState = "not_configured"
        elif not gemini_runtime_enabled:
            init_gemini = "unavailable"
        else:
            init_gemini = "configured_untested"

        if not grid_configured:
            init_grid: ProviderHealthState = "not_configured"
        elif not grid_discovery_enabled:
            init_grid = "unavailable"
        else:
            init_grid = "configured_untested"
        self._status = ProviderVerificationSnapshot(
            gemini_state=init_gemini,
            gemini_model_id=gemini_model_id if gemini_configured else None,
            grid_state=init_grid,
        )
        self._load_persisted_state()

    def _load_persisted_state(self) -> None:
        try:
            if not self._state_path.exists():
                return
            payload = json.loads(self._state_path.read_text(encoding="utf-8"))
            if payload.get("utc_date") == self._utc_date:
                used = int(payload.get("used", 0))
                self._budget_used = max(0, used)
        except Exception:
            # Corrupt budget file degrades safely without blocking app startup
            return

    def _persist_state_locked(self) -> None:
        try:
            self._state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._state_path.with_name(f".{self._state_path.name}.{os.getpid()}.tmp")
            payload = {
                "utc_date": self._utc_date,
                "used": self._budget_used,
                "budget_limit": self._daily_budget,
                "updated_at": _utc_iso_now(),
            }
            tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            os.replace(tmp, self._state_path)
        except Exception:
            return

    def _roll_utc_date_locked(self) -> None:
        today = _utc_today_str()
        if today != self._utc_date:
            self._utc_date = today
            self._budget_used = 0
            self._persist_state_locked()

    def try_reserve(
        self,
        *,
        client_key: str,
        match_id: str,
        map_id: str,
        round_number: int,
        requested_attempts: int = 1,
    ) -> BudgetReservationOutcome:
        """Atomically check cooldowns + daily budget and reserve provider attempt slot(s)."""
        now = time.monotonic()
        round_key = (match_id, map_id, round_number)
        attempts = max(1, requested_attempts)
        with self._lock:
            self._roll_utc_date_locked()
            remaining = max(0, self._daily_budget - self._budget_used)

            if self._client_cooldown > 0 and client_key in self._client_last_at:
                elapsed = now - self._client_last_at[client_key]
                if elapsed < self._client_cooldown:
                    wait_s = max(1, int(self._client_cooldown - elapsed + 0.999))
                    return BudgetReservationOutcome(
                        allowed=False,
                        reason="client_cooldown",
                        retry_after_seconds=wait_s,
                        budget_used=self._budget_used,
                        budget_limit=self._daily_budget,
                        budget_remaining=remaining,
                    )

            if self._round_cooldown > 0 and round_key in self._round_last_at:
                elapsed = now - self._round_last_at[round_key]
                if elapsed < self._round_cooldown:
                    wait_s = max(1, int(self._round_cooldown - elapsed + 0.999))
                    return BudgetReservationOutcome(
                        allowed=False,
                        reason="round_cooldown",
                        retry_after_seconds=wait_s,
                        budget_used=self._budget_used,
                        budget_limit=self._daily_budget,
                        budget_remaining=remaining,
                    )

            if (self._budget_used + attempts) > self._daily_budget:
                return BudgetReservationOutcome(
                    allowed=False,
                    reason="budget_exhausted",
                    retry_after_seconds=0,
                    budget_used=self._budget_used,
                    budget_limit=self._daily_budget,
                    budget_remaining=remaining,
                )

            self._budget_used += attempts
            self._client_last_at[client_key] = now
            self._round_last_at[round_key] = now
            self._persist_state_locked()
            return BudgetReservationOutcome(
                allowed=True,
                reason="ok",
                retry_after_seconds=0,
                budget_used=self._budget_used,
                budget_limit=self._daily_budget,
                budget_remaining=max(0, self._daily_budget - self._budget_used),
            )

    def try_reserve_global_provider_call(self, *, requested_attempts: int = 1) -> BudgetReservationOutcome:
        """Enforce global daily provider call budget for uncached runtime explanation dispatches."""
        attempts = max(1, requested_attempts)
        with self._lock:
            self._roll_utc_date_locked()
            remaining = max(0, self._daily_budget - self._budget_used)
            if (self._budget_used + attempts) > self._daily_budget:
                return BudgetReservationOutcome(
                    allowed=False,
                    reason="budget_exhausted",
                    retry_after_seconds=0,
                    budget_used=self._budget_used,
                    budget_limit=self._daily_budget,
                    budget_remaining=remaining,
                )
            self._budget_used += attempts
            self._persist_state_locked()
            return BudgetReservationOutcome(
                allowed=True,
                reason="ok",
                retry_after_seconds=0,
                budget_used=self._budget_used,
                budget_limit=self._daily_budget,
                budget_remaining=max(0, self._daily_budget - self._budget_used),
            )

    def reconcile_provider_attempts(
        self,
        *,
        reserved_attempts: int,
        actual_attempts: int,
        provider_dispatched: bool,
        client_key: str | None = None,
        match_id: str | None = None,
        map_id: str | None = None,
        round_number: int | None = None,
    ) -> None:
        """Adjust reserved count to match actual upstream calls; never refund once dispatched."""
        with self._lock:
            self._roll_utc_date_locked()
            if not provider_dispatched and actual_attempts == 0:
                refund = max(0, reserved_attempts)
                self._budget_used = max(0, self._budget_used - refund)
                if client_key is not None:
                    self._client_last_at.pop(client_key, None)
                if match_id is not None and map_id is not None and round_number is not None:
                    self._round_last_at.pop((match_id, map_id, round_number), None)
                self._persist_state_locked()
                return
            delta = actual_attempts - reserved_attempts
            if delta > 0:
                self._budget_used += delta
                self._persist_state_locked()

    def refund_unused_slot(self, *, client_key: str, match_id: str, map_id: str, round_number: int) -> None:
        """Return slot cleanly only when zero external provider calls were actually dispatched."""
        self.reconcile_provider_attempts(
            reserved_attempts=1,
            actual_attempts=0,
            provider_dispatched=False,
            client_key=client_key,
            match_id=match_id,
            map_id=map_id,
            round_number=round_number,
        )

    def budget_counts(self) -> tuple[int, int, int]:
        with self._lock:
            self._roll_utc_date_locked()
            rem = max(0, self._daily_budget - self._budget_used)
            return self._budget_used, self._daily_budget, rem

    def record_gemini_success(self, *, model_id: str | None, latency_ms: float | None) -> None:
        with self._lock:
            self._status.gemini_state = "verified"
            self._status.gemini_model_id = model_id or self._status.gemini_model_id
            self._status.gemini_last_verified_at = _utc_iso_now()
            self._status.gemini_last_latency_ms = latency_ms
            self._status.gemini_last_error = None

    def record_gemini_failure(self, *, state: ProviderHealthState, reason: str) -> None:
        with self._lock:
            self._status.gemini_state = state
            self._status.gemini_last_error = reason[:200]

    def record_grid_success(self, *, series_count: int) -> None:
        with self._lock:
            self._status.grid_state = "verified"
            self._status.grid_last_verified_at = _utc_iso_now()
            self._status.grid_last_series_count = series_count
            self._status.grid_last_error = None

    def record_grid_failure(self, *, state: ProviderHealthState, reason: str) -> None:
        with self._lock:
            self._status.grid_state = state
            self._status.grid_last_error = reason[:200]

    def verification_snapshot(self) -> ProviderVerificationSnapshot:
        with self._lock:
            return ProviderVerificationSnapshot(**self._status.__dict__)
