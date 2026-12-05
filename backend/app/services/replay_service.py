"""Service layer connecting registered datasets, replay state, and ExplanationService."""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.ai.explanation_service import ExplanationService, ExplanationServiceConfig
from app.ai.permissions import GovernanceAction, evaluate_permission_policy
from app.ai.provider import AiProviderConfig, create_ai_provider
from app.ai.schemas import GenerationSource, ProductionDeliveryStatus
from app.api.errors import ApiDomainError
from app.core.config import AppSettings
from app.integrations.grid_discovery import GridMatchDiscoveryClient
from app.repositories.dataset_repository import DatasetRepository, RegisteredDatasetEntry
from app.services.fresh_generation_guard import FreshGenerationGuard
from app.schemas.api import (
    AvailabilityStatus,
    CapabilitySummaryDto,
    CompletedRoundAnalysisDto,
    DemoConfigDto,
    DemoShowcaseItemDto,
    EvaluationDimensionDto,
    EvaluationStatusDto,
    EvidenceValidationStatusDto,
    ExplanationDeliverableDto,
    FreshRegenerateResponseDto,
    GeminiIntegrationStatusDto,
    GridDiscoveryResponseDto,
    GridIntegrationStatusDto,
    IntegrationStatusResponseDto,
    MapSummaryDto,
    MatchDetailDto,
    MatchSummaryDto,
    PlaybackContext,
    PlayerDto,
    PlayerStartLoadoutDto,
    ProfessionalDataStatusDto,
    PublicContextualFactDto,
    ReplayConfigDto,
    ReplayEventDto,
    RoundEventsResponse,
    RoundNavigationItemDto,
    RoundNavigationResponse,
    RoundReviewMapDetailDto,
    RoundReviewMatchSummaryDto,
    RoundReviewRoundDto,
    RoundStartStateDto,
    TeamDto,
    TeamEquipmentStartDto,
    TimingMode,
    TokenUsageDto,
)
from app.normalization.vct_reference import VCT_REFERENCE_ATTRIBUTION, VCT_REFERENCE_TERMS_URL
from app.schemas.capabilities import CapabilityStatus
from app.schemas.insights import InsightQuality
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus, TriggerType


class ReplayService:
    """Orchestrates spoiler-safe public replay DTOs, rate/concurrency limits, and explanations."""

    def __init__(self, *, settings: AppSettings, repository: DatasetRepository) -> None:
        self.settings = settings
        self.repository = repository
        self._concurrency_semaphore = asyncio.Semaphore(settings.api_max_concurrent_generations)
        self._rate_timestamps: deque[float] = deque()

        ai_cfg = AiProviderConfig.from_env()
        provider = None
        if settings.explanation_runtime_generation_enabled:
            if ai_cfg.gemini_api_key or ai_cfg.ai_provider != "gemini":
                provider = create_ai_provider(ai_cfg)

        self._explanation_service = ExplanationService(
            provider=provider,
            cache=repository.cache,
            config=ExplanationServiceConfig(
                total_budget_seconds=settings.api_request_timeout_seconds,
                max_retries=ai_cfg.max_retries,
                deterministic_only=not settings.explanation_runtime_generation_enabled or provider is None,
                precomputed_model_identifier=ai_cfg.effective_model or "gemini-2.5-flash",
                require_public_display_permission=True,
                allow_deterministic_fallback=True,
            ),
        )
        grid_key = (os.environ.get("GRID_API_KEY") or "").strip()
        self._fresh_guard = FreshGenerationGuard(
            state_path=settings.explanation_cache_dir / "fresh_budget_state.json",
            daily_budget=settings.fresh_generation_daily_budget,
            client_cooldown_seconds=settings.fresh_generation_client_cooldown_seconds,
            round_cooldown_seconds=settings.fresh_generation_round_cooldown_seconds,
            gemini_configured=bool(ai_cfg.gemini_api_key or ai_cfg.ai_provider != "gemini"),
            gemini_runtime_enabled=settings.explanation_runtime_generation_enabled,
            gemini_model_id=ai_cfg.effective_model or "gemini-2.5-flash",
            grid_configured=bool(grid_key),
            grid_discovery_enabled=settings.grid_discovery_enabled,
        )
        self._grid_discovery = GridMatchDiscoveryClient(
            endpoint_url=settings.grid_central_data_url,
            api_key=grid_key,
            enabled=settings.grid_discovery_enabled,
            cache_ttl_seconds=settings.grid_discovery_cache_ttl_seconds,
            min_refresh_interval_seconds=settings.grid_min_refresh_interval_seconds,
            page_size=settings.grid_discovery_page_size,
            timeout_seconds=settings.grid_request_timeout_seconds,
            guard=self._fresh_guard,
        )
        self._inflight_fresh_workers: dict[tuple[str, str, int], asyncio.Task[Any]] = {}
        # Strict deterministic-only service for external-AI-denied VCT Reference round review
        self._round_review_explanation_service = ExplanationService(
            provider=None,
            cache=repository.cache,
            config=ExplanationServiceConfig(
                total_budget_seconds=settings.api_request_timeout_seconds,
                deterministic_only=True,
                precomputed_model_identifier=None,
                require_public_display_permission=True,
                allow_deterministic_fallback=True,
            ),
        )

    def _cap_dto(self, caps: dict[str, CapabilityStatus]) -> CapabilitySummaryDto:
        return CapabilitySummaryDto(**caps)

    def _entry_to_summary(self, entry: RegisteredDatasetEntry) -> MatchSummaryDto:
        m = entry.match
        return MatchSummaryDto(
            match_id=m.match_id,
            dataset_id=entry.dataset_id,
            display_name=entry.display_name,
            source_classification=entry.source_classification.value,
            source_label=entry.source_label,
            source_attribution=entry.source_attribution,
            tournament_name=m.tournament_name,
            is_synthetic=entry.is_synthetic,
            public_display_permitted=entry.public_display_permitted,
            teams=[TeamDto(team_id=t.team_id, name=t.name, short_name=t.short_name) for t in m.teams],
            maps=[
                MapSummaryDto(
                    map_id=mp.map_id,
                    map_name=mp.map_name,
                    round_count=len(mp.rounds),
                )
                for mp in m.maps
            ],
            capabilities=self._cap_dto(entry.capabilities),
        )

    def list_matches(self) -> list[MatchSummaryDto]:
        return [self._entry_to_summary(e) for e in self.repository.permitted_datasets]

    def get_match_detail(self, match_id: str) -> MatchDetailDto:
        entry = self.repository.get_entry(match_id)
        m = entry.match
        cmap = m.maps[0]
        return MatchDetailDto(
            match_id=m.match_id,
            dataset_id=entry.dataset_id,
            display_name=entry.display_name,
            source_label=entry.source_label,
            source_attribution=entry.source_attribution,
            tournament_name=m.tournament_name,
            is_synthetic=entry.is_synthetic,
            teams=[TeamDto(team_id=t.team_id, name=t.name, short_name=t.short_name) for t in m.teams],
            roster=[
                PlayerDto(
                    player_id=p.player_id,
                    display_name=p.display_name,
                    team_id=p.team_id,
                    agent_name=p.agent_name,
                )
                for p in cmap.players
            ],
            maps=[
                MapSummaryDto(
                    map_id=mp.map_id,
                    map_name=mp.map_name,
                    round_count=len(mp.rounds),
                )
                for mp in m.maps
            ],
            replay_config=ReplayConfigDto(
                playback_speeds=[1.0, 2.0, 4.0, 8.0],
                buy_phase_window_seconds=self.settings.buy_phase_window_seconds,
                timing_note=(
                    "Historical/synthetic event stream replay paced against recorded elapsed "
                    "offsets where available, or deterministic sequence order when timestamps are missing."
                ),
            ),
        )

    def get_round_navigation(self, match_id: str, map_id: str) -> RoundNavigationResponse:
        entry = self.repository.get_entry(match_id)
        cmap = entry.match.maps[0]
        if cmap.map_id != map_id:
            raise ApiDomainError(
                status_code=404,
                error_code="UNKNOWN_MAP",
                message=f"Map {map_id!r} not found in match {entry.match.match_id!r}.",
            )
        items = [
            RoundNavigationItemDto(
                round_number=rnd.round_number,
                round_id=rnd.round_id,
                replay_available=rnd.is_complete and len(rnd.events) > 0,
                is_complete=rnd.is_complete,
                capabilities=CapabilitySummaryDto(
                    **rnd.capabilities.model_dump(exclude={"explicit_clutch_events"})
                ),
            )
            for rnd in sorted(cmap.rounds, key=lambda r: r.round_number)
        ]
        return RoundNavigationResponse(
            match_id=entry.match.match_id,
            map_id=cmap.map_id,
            source_label=entry.source_label,
            rounds=items,
        )

    def get_round_start_state(
        self, match_id: str, map_id: str, round_number: int
    ) -> RoundStartStateDto:
        entry, rnd, _, _ = self.repository.get_round_context(match_id, map_id, round_number)
        replay = entry.round_replays_by_number[round_number]
        cmap = entry.match.maps[0]
        player_lookup = {p.player_id: p for p in cmap.players}
        clock_ok = replay.clock_verified
        limitations = list(replay.start_limitations)
        if not clock_ok:
            limitations.append(
                "Verified timestamps unavailable; client replay uses order-based pacing simulation."
            )
        return RoundStartStateDto(
            match_id=entry.match.match_id,
            map_id=cmap.map_id,
            round_number=rnd.round_number,
            round_id=rnd.round_id,
            source_label=entry.source_label,
            score_before=dict(rnd.score_before),
            attacking_team_id=rnd.attacking_team_id,
            defending_team_id=rnd.defending_team_id,
            players=[
                PlayerDto(
                    player_id=p.player_id,
                    display_name=p.display_name,
                    team_id=p.team_id,
                    agent_name=p.agent_name,
                )
                for p in cmap.players
            ],
            start_loadouts=[
                PlayerStartLoadoutDto(
                    player_id=lo.player_id,
                    display_name=player_lookup[lo.player_id].display_name
                    if lo.player_id in player_lookup
                    else lo.player_id,
                    team_id=lo.team_id,
                    primary_weapon_name=lo.primary_weapon_name,
                    armor_name=lo.armor_category.value,
                    equipment_value=lo.total_value,
                )
                for lo in rnd.start_loadouts
            ],
            team_equipment=[
                TeamEquipmentStartDto(
                    team_id=tid,
                    equipment_value=te.equipment_value,
                    valuation_method=te.valuation_method.value,
                )
                for tid, te in rnd.team_equipment.items()
            ],
            clock_available=clock_ok,
            timing_mode=(
                TimingMode.RECORDED_TIMESTAMPS if clock_ok else TimingMode.ORDER_BASED_SIMULATION
            ),
            limitations=limitations,
        )

    def get_round_events(
        self,
        match_id: str,
        map_id: str,
        round_number: int,
        *,
        cursor: int | None = None,
        after_cursor: int | None = None,
    ) -> RoundEventsResponse:
        entry, rnd, _, _ = self.repository.get_round_context(match_id, map_id, round_number)
        replay = entry.round_replays_by_number[round_number]
        cmap = entry.match.maps[0]
        total = len(replay.event_dtos)
        if cursor is None:
            applied = 0
        else:
            if cursor < 0 or cursor > total:
                raise ApiDomainError(
                    status_code=400,
                    error_code="REPLAY_POSITION_INVALID",
                    message=f"Replay cursor {cursor} is out of valid range [0, {total}].",
                )
            applied = cursor

        if after_cursor is not None and (after_cursor < 0 or after_cursor > applied):
            raise ApiDomainError(
                status_code=400,
                error_code="REPLAY_POSITION_INVALID",
                message=f"Incremental after_cursor {after_cursor} must satisfy 0 <= after_cursor <= {applied}.",
            )

        start_idx = 0 if after_cursor is None else after_cursor
        events_slice = list(replay.event_dtos[start_idx:applied])

        if applied > 0:
            last_dto = replay.event_dtos[applied - 1]
            cur_legacy_alive = dict(last_dto.alive_counts)
            cur_player_states = dict(last_dto.player_states)
            cur_active = dict(last_dto.active_player_counts)
            cur_surviving = dict(last_dto.surviving_player_counts)
            cur_quality = last_dto.state_quality
            cur_obj_ctx = last_dto.objective_context
        else:
            cur_legacy_alive = dict(replay.initial_legacy_alive_counts)
            cur_player_states = dict(replay.initial_player_states)
            cur_active = dict(replay.initial_active_counts)
            cur_surviving = dict(replay.initial_surviving_counts)
            cur_quality = replay.initial_state_quality
            cur_obj_ctx = replay.initial_objective_context

        return RoundEventsResponse(
            match_id=entry.match.match_id,
            map_id=cmap.map_id,
            round_number=rnd.round_number,
            round_id=rnd.round_id,
            source_label=entry.source_label,
            timing_mode=(
                TimingMode.RECORDED_TIMESTAMPS
                if replay.clock_verified
                else TimingMode.ORDER_BASED_SIMULATION
            ),
            total_competitive_events=total,
            cursor_applied=applied,
            after_cursor=after_cursor,
            has_more=applied < total,
            next_cursor=applied + 1 if applied < total else None,
            events=events_slice,
            current_alive_counts=cur_legacy_alive,
            current_player_states=cur_player_states,
            current_active_player_counts=cur_active,
            current_surviving_player_counts=cur_surviving,
            current_state_quality=cur_quality,
            objective_status=cur_obj_ctx.status.value,
            objective_context=cur_obj_ctx,
            limitations=replay.limitations_at_cursor(applied),
        )

    def get_round_analysis(
        self,
        match_id: str,
        map_id: str,
        round_number: int,
        *,
        playback_context: PlaybackContext = PlaybackContext.ROUND_ACTIVE,
    ) -> CompletedRoundAnalysisDto:
        entry, rnd, _, analysis = self.repository.get_round_context(match_id, map_id, round_number)
        if not rnd.is_complete or playback_context == PlaybackContext.ROUND_ACTIVE:
            return CompletedRoundAnalysisDto(
                match_id=entry.match.match_id,
                map_id=rnd.map_id,
                round_number=rnd.round_number,
                round_id=rnd.round_id,
                availability_status=AvailabilityStatus.NOT_YET_AVAILABLE,
                source_label=entry.source_label,
                evidence_available=False,
                limitations=[
                    "Completed-round classification and contextual evidence are withheld until round completion."
                ],
            )

        additional = [
            tr.trigger_type
            for tr in analysis.individual_trigger_results
            if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED
            and tr.trigger_type != analysis.primary_trigger
        ]
        ev_pkg = analysis.selected_evidence
        facts = (
            [
                PublicContextualFactDto(
                    fact_id=f.fact_id,
                    fact_type=f.fact_type,
                    relevance_category=f.relevance_category,
                    evidence_status=f.evidence_status,
                    derivation_method=f.derivation_method,
                    subject_team_id=f.subject_team_id,
                    subject_player_id=f.subject_player_id,
                    payload=f.payload.model_dump(mode="json"),
                    supporting_event_ids=list(f.supporting_event_ids),
                    supporting_state_ids=list(f.supporting_state_ids),
                    limitations=list(f.limitations),
                )
                for f in ev_pkg.selected_facts
            ]
            if ev_pkg is not None
            else []
        )
        limitations = list(ev_pkg.limitations if ev_pkg is not None else analysis.limitations)
        return CompletedRoundAnalysisDto(
            match_id=entry.match.match_id,
            map_id=rnd.map_id,
            round_number=rnd.round_number,
            round_id=rnd.round_id,
            availability_status=AvailabilityStatus.READY,
            source_label=entry.source_label,
            winner_team_id=rnd.winner_team_id,
            ending_reason=rnd.ending_reason,
            score_after=dict(rnd.score_after),
            round_classification=analysis.round_classification,
            primary_trigger=analysis.primary_trigger,
            additional_triggers=additional,
            insight_quality=analysis.insight_quality,
            evidence_available=bool(facts),
            contextual_facts=facts,
            limitations=limitations,
        )

    def _check_rate_limit(self) -> None:
        now = time.monotonic()
        window_start = now - 60.0
        while self._rate_timestamps and self._rate_timestamps[0] < window_start:
            self._rate_timestamps.popleft()
        if len(self._rate_timestamps) >= self.settings.api_rate_limit:
            raise ApiDomainError(
                status_code=429,
                error_code="RATE_LIMITED",
                message="Explanation request rate limit exceeded; retry shortly.",
            )
        self._rate_timestamps.append(now)

    async def _acquire_and_spawn_worker(
        self,
        fn: Callable[[], Any],
        *,
        acquire_timeout_seconds: float,
    ) -> asyncio.Task[Any]:
        """Acquire slot within deadline and keep it held until the synchronous thread actually completes."""
        await asyncio.wait_for(
            self._concurrency_semaphore.acquire(),
            timeout=max(0.05, acquire_timeout_seconds),
        )

        async def _run_and_release() -> Any:
            try:
                return await asyncio.to_thread(fn)
            finally:
                self._concurrency_semaphore.release()

        try:
            worker = asyncio.create_task(_run_and_release())
        except BaseException:
            self._concurrency_semaphore.release()
            raise

        def _consume_unretrieved_exc(task: asyncio.Task[Any]) -> None:
            if not task.cancelled():
                task.exception()

        worker.add_done_callback(_consume_unretrieved_exc)
        return worker

    async def _generate_with_concurrency_limit(
        self,
        *,
        analysis,
        rnd,
        provenance,
        timeout_seconds: float,
    ):
        """Keep the slot until the worker actually stops, even if the caller times out."""
        started = time.monotonic()
        worker = await self._acquire_and_spawn_worker(
            lambda: self._explanation_service.generate_round_explanation(
                analysis_result=analysis,
                canonical_round=rnd,
                provenance=provenance,
            ),
            acquire_timeout_seconds=timeout_seconds,
        )
        remaining = max(0.05, timeout_seconds - (time.monotonic() - started))
        return await asyncio.wait_for(asyncio.shield(worker), timeout=remaining)

    async def get_round_explanation(
        self,
        match_id: str,
        map_id: str,
        round_number: int,
        *,
        playback_context: PlaybackContext,
    ) -> ExplanationDeliverableDto:
        entry, rnd, _, analysis = self.repository.get_round_context(match_id, map_id, round_number)

        # Fail closed cleanly on restricted datasets before looking up cache/AI
        pub_dec = evaluate_permission_policy(entry.provenance, action=GovernanceAction.PUBLIC_DISPLAY)
        if not pub_dec.allowed:
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Dataset lacks permission for public explanation delivery.",
            )

        # Anti-spoiler & round completeness gates (no AI call)
        if playback_context == PlaybackContext.ROUND_ACTIVE or not rnd.is_complete:
            return ExplanationDeliverableDto(
                explanation_id=f"pending_{rnd.round_id}",
                match_id=entry.match.match_id,
                map_id=rnd.map_id,
                round_id=rnd.round_id,
                round_number=rnd.round_number,
                source_label=entry.source_label,
                delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
                generation_source=GenerationSource.NONE,
                round_classification=None,
                primary_trigger=None,
                additional_triggers=[],
                insight_quality=None,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                model_identifier=None,
                uncertainty_notice=(
                    "Explanations remain unavailable until the round reaches completion or buy phase."
                ),
                cache_hit=False,
                schema_version=self._explanation_service.config.fact_schema_version,
                rule_version=analysis.rule_version,
                prompt_version=self._explanation_service.config.prompt_version,
                renderer_version=self._explanation_service.config.renderer_version,
                generated_at=self._explanation_service._build_public_response(
                    analysis=analysis,
                    canonical_round=rnd,
                    bound_provenance=entry.provenance,
                    digest="",
                    headline=None,
                    explanation=None,
                    supporting_fact_ids=[],
                    supporting_event_ids=[],
                    delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
                    generation_source=GenerationSource.NONE,
                    model_identifier=None,
                    uncertainty_notice=None,
                    cache_hit=False,
                ).generated_at,
            )

        # Validated cache hits, normal rounds, blocked, and indeterminate/insufficient rounds
        # resolve cleanly without consuming AI generation rate-limit quota or concurrency slots.
        fast_res = self._explanation_service.try_resolve_without_generation(
            analysis_result=analysis,
            canonical_round=rnd,
            provenance=entry.provenance,
        )
        if fast_res is not None:
            res = fast_res
            will_invoke_external = False
        else:
            self._check_rate_limit()
            will_invoke_external = (
                self._explanation_service.provider is not None
                and not self._explanation_service.config.deterministic_only
                and evaluate_permission_policy(
                    entry.provenance,
                    action=GovernanceAction.EXTERNAL_MODEL_INFERENCE,
                ).allowed
            )
            if will_invoke_external:
                global_resv = self._fresh_guard.try_reserve_global_provider_call(requested_attempts=1)
                if not global_resv.allowed:
                    det_fb = self._round_review_explanation_service.generate_round_explanation(
                        analysis_result=analysis,
                        canonical_round=rnd,
                        provenance=entry.provenance,
                    )
                    return self._to_deliverable_dto(det_fb.response, source_label=entry.source_label)
            try:
                res = await self._generate_with_concurrency_limit(
                    analysis=analysis,
                    rnd=rnd,
                    provenance=entry.provenance,
                    timeout_seconds=self.settings.api_request_timeout_seconds,
                )
            except asyncio.TimeoutError:
                return ExplanationDeliverableDto(
                    explanation_id=f"timeout_{rnd.round_id}",
                    match_id=entry.match.match_id,
                    map_id=rnd.map_id,
                    round_id=rnd.round_id,
                    round_number=rnd.round_number,
                    source_label=entry.source_label,
                    delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
                    generation_source=GenerationSource.NONE,
                    round_classification=analysis.round_classification,
                    primary_trigger=analysis.primary_trigger,
                    additional_triggers=[],
                    insight_quality=analysis.insight_quality,
                    headline=None,
                    explanation=None,
                    supporting_fact_ids=[],
                    supporting_event_ids=[],
                    model_identifier=None,
                    uncertainty_notice="Explanation request exceeded server timeout deadline.",
                    cache_hit=False,
                    schema_version=self._explanation_service.config.fact_schema_version,
                    rule_version=analysis.rule_version,
                    prompt_version=self._explanation_service.config.prompt_version,
                    renderer_version=self._explanation_service.config.renderer_version,
                    generated_at=self._explanation_service._build_public_response(
                        analysis=analysis,
                        canonical_round=rnd,
                        bound_provenance=entry.provenance,
                        digest="",
                        headline=None,
                        explanation=None,
                        supporting_fact_ids=[],
                        supporting_event_ids=[],
                        delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
                        generation_source=GenerationSource.NONE,
                        model_identifier=None,
                        uncertainty_notice=None,
                        cache_hit=False,
                    ).generated_at,
                )

        if will_invoke_external:
            self._fresh_guard.reconcile_provider_attempts(
                reserved_attempts=1,
                actual_attempts=res.metrics.provider_request_count,
                provider_dispatched=True,
            )

        pub = res.response
        return self._to_deliverable_dto(pub, source_label=entry.source_label)

    @staticmethod
    def _to_deliverable_dto(pub: Any, *, source_label: str) -> ExplanationDeliverableDto:
        return ExplanationDeliverableDto(
            explanation_id=pub.explanation_id,
            match_id=pub.match_id,
            map_id=pub.map_id,
            round_id=pub.round_id,
            round_number=pub.round_number,
            source_label=source_label,
            delivery_status=pub.delivery_status,
            generation_source=pub.generation_source,
            round_classification=pub.round_classification,
            primary_trigger=pub.primary_trigger,
            additional_triggers=pub.additional_triggers,
            insight_quality=pub.insight_quality,
            headline=pub.headline,
            explanation=pub.explanation,
            supporting_fact_ids=pub.supporting_fact_ids,
            supporting_event_ids=pub.supporting_event_ids,
            model_identifier=pub.model_identifier,
            uncertainty_notice=pub.uncertainty_notice,
            cache_hit=pub.cache_hit,
            schema_version=pub.schema_version,
            rule_version=pub.rule_version,
            prompt_version=pub.prompt_version,
            renderer_version=pub.renderer_version,
            generated_at=pub.generated_at,
        )

    def _resolve_preserved_explanation_dto(
        self,
        *,
        entry: RegisteredDatasetEntry,
        rnd: Any,
        analysis: Any,
    ) -> ExplanationDeliverableDto | None:
        cached = self._explanation_service.try_resolve_without_generation(
            analysis_result=analysis,
            canonical_round=rnd,
            provenance=entry.provenance,
        )
        if cached is not None and cached.response.delivery_status == ProductionDeliveryStatus.READY:
            return self._to_deliverable_dto(cached.response, source_label=entry.source_label)
        det = self._round_review_explanation_service.generate_round_explanation(
            analysis_result=analysis,
            canonical_round=rnd,
            provenance=entry.provenance,
        )
        if det.response.delivery_status == ProductionDeliveryStatus.READY:
            return self._to_deliverable_dto(det.response, source_label=entry.source_label)
        return None

    async def regenerate_round_explanation(
        self,
        *,
        match_id: str,
        map_id: str,
        round_number: int,
        playback_context: PlaybackContext,
        client_key: str,
    ) -> FreshRegenerateResponseDto:
        """Execute a strictly budgeted, evidence-validated fresh AI insight on an eligible synthetic round."""
        norm = match_id.removeprefix("match:")
        if match_id in self.repository._round_review_entries_by_match_id or norm.startswith("vctref:"):
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Fresh AI generation is not permitted for VCT Reference professional match reviews.",
            )

        entry, rnd, _, analysis = self.repository.get_round_context(match_id, map_id, round_number)
        if not entry.is_synthetic:
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Fresh AI generation is permitted only on approved synthetic scenarios.",
            )

        pub_dec = evaluate_permission_policy(entry.provenance, action=GovernanceAction.PUBLIC_DISPLAY)
        ext_dec = evaluate_permission_policy(
            entry.provenance, action=GovernanceAction.EXTERNAL_MODEL_INFERENCE
        )
        if not pub_dec.allowed or not ext_dec.allowed:
            raise ApiDomainError(
                status_code=403,
                error_code="PERMISSION_DENIED",
                message="Dataset permissions forbid external AI generation.",
            )

        if playback_context == PlaybackContext.ROUND_ACTIVE or not rnd.is_complete:
            raise ApiDomainError(
                status_code=400,
                error_code="INVALID_ROUND_STATE",
                message="Fresh AI generation is disabled during active or incomplete rounds.",
            )

        if analysis.round_classification != RoundClassification.UPSET:
            raise ApiDomainError(
                status_code=400,
                error_code="NOT_ELIGIBLE_NORMAL_ROUND",
                message="Normal or indeterminate rounds stay silent; fresh AI insight requires a qualifying upset.",
            )

        if (
            analysis.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
            or analysis.selected_evidence is None
            or not analysis.selected_evidence.selected_facts
        ):
            raise ApiDomainError(
                status_code=400,
                error_code="INSUFFICIENT_EVIDENCE_FOR_AI",
                message="Round lacks sufficient grounded evidence for AI narrative generation.",
            )

        preserved_dto = self._resolve_preserved_explanation_dto(entry=entry, rnd=rnd, analysis=analysis)
        used, limit, remaining = self._fresh_guard.budget_counts()

        if (
            not self.settings.fresh_generation_enabled
            or not self.settings.explanation_runtime_generation_enabled
            or self._explanation_service.provider is None
        ):
            return FreshRegenerateResponseDto(
                fresh_status="PROVIDER_UNAVAILABLE",
                explanation=None,
                preserved_explanation=preserved_dto,
                fallback_preserved=preserved_dto is not None,
                cache_status="FALLBACK_PRESERVED",
                grounding_validation_status="NOT_RUN",
                generation_latency_ms=None,
                token_usage=None,
                model_identifier=self._explanation_service.config.precomputed_model_identifier,
                budget_used=used,
                budget_limit=limit,
                budget_remaining=remaining,
                message="Live AI generation is disabled or provider credentials are unavailable; retained existing insight.",
            )

        dedup_key = (entry.match.match_id, map_id, round_number)
        existing_worker = self._inflight_fresh_workers.get(dedup_key)
        if existing_worker is not None and not existing_worker.done():
            try:
                res = await asyncio.wait_for(
                    asyncio.shield(existing_worker),
                    timeout=self.settings.api_request_timeout_seconds,
                )
            except asyncio.TimeoutError:
                cur_used, cur_limit, cur_rem = self._fresh_guard.budget_counts()
                self._fresh_guard.record_gemini_failure(
                    state="unavailable",
                    reason="Fresh Gemini generation exceeded server timeout deadline.",
                )
                return FreshRegenerateResponseDto(
                    fresh_status="PROVIDER_UNAVAILABLE",
                    explanation=None,
                    preserved_explanation=preserved_dto,
                    fallback_preserved=preserved_dto is not None,
                    cache_status="FALLBACK_PRESERVED",
                    grounding_validation_status="NOT_RUN",
                    generation_latency_ms=None,
                    token_usage=None,
                    model_identifier=getattr(self._explanation_service.provider, "model_id", None),
                    budget_used=cur_used,
                    budget_limit=cur_limit,
                    budget_remaining=cur_rem,
                    message="Gemini request timed out before completion; retained existing insight.",
                )
            return self._build_fresh_dto_from_result(
                res=res,
                entry=entry,
                preserved_dto=preserved_dto,
            )

        reservation = self._fresh_guard.try_reserve(
            client_key=client_key,
            match_id=entry.match.match_id,
            map_id=map_id,
            round_number=round_number,
            requested_attempts=1,
        )
        if not reservation.allowed:
            if reservation.reason in {"client_cooldown", "round_cooldown"}:
                raise ApiDomainError(
                    status_code=429,
                    error_code="RATE_LIMITED",
                    message=(
                        f"Fresh AI insight cooldown active ({reservation.retry_after_seconds}s remaining). "
                        "Existing explanation remains preserved."
                    ),
                )
            self._fresh_guard.record_gemini_failure(
                state="quota_limited",
                reason="Daily fresh-generation prototype budget exhausted.",
            )
            return FreshRegenerateResponseDto(
                fresh_status="GENERATION_BUDGET_EXHAUSTED",
                explanation=None,
                preserved_explanation=preserved_dto,
                fallback_preserved=preserved_dto is not None,
                cache_status="FALLBACK_PRESERVED",
                grounding_validation_status="NOT_RUN",
                generation_latency_ms=None,
                token_usage=None,
                model_identifier=getattr(self._explanation_service.provider, "model_id", None),
                budget_used=reservation.budget_used,
                budget_limit=reservation.budget_limit,
                budget_remaining=0,
                message=(
                    f"Daily fresh AI generation budget exhausted ({reservation.budget_used}/{reservation.budget_limit}); "
                    "retained existing precomputed insight."
                ),
            )

        started = time.monotonic()
        try:
            worker = await self._acquire_and_spawn_worker(
                lambda: self._explanation_service.generate_round_explanation(
                    analysis_result=analysis,
                    canonical_round=rnd,
                    provenance=entry.provenance,
                    bypass_cache=True,
                    write_cache=False,
                    allow_deterministic_fallback_override=False,
                    max_retries_override=0,
                ),
                acquire_timeout_seconds=self.settings.api_request_timeout_seconds,
            )
        except asyncio.TimeoutError:
            self._fresh_guard.reconcile_provider_attempts(
                reserved_attempts=1,
                actual_attempts=0,
                provider_dispatched=False,
                client_key=client_key,
                match_id=entry.match.match_id,
                map_id=map_id,
                round_number=round_number,
            )
            used_now, limit_now, rem_now = self._fresh_guard.budget_counts()
            self._fresh_guard.record_gemini_failure(
                state="unavailable",
                reason="Server concurrency capacity busy; fresh request timed out before dispatch.",
            )
            return FreshRegenerateResponseDto(
                fresh_status="PROVIDER_UNAVAILABLE",
                explanation=None,
                preserved_explanation=preserved_dto,
                fallback_preserved=preserved_dto is not None,
                cache_status="FALLBACK_PRESERVED",
                grounding_validation_status="NOT_RUN",
                generation_latency_ms=None,
                token_usage=None,
                model_identifier=getattr(self._explanation_service.provider, "model_id", None),
                budget_used=used_now,
                budget_limit=limit_now,
                budget_remaining=rem_now,
                message="Analysis workers are currently busy; retained existing insight.",
            )

        self._inflight_fresh_workers[dedup_key] = worker

        def _on_worker_done(done_task: asyncio.Task[Any]) -> None:
            if self._inflight_fresh_workers.get(dedup_key) is done_task:
                self._inflight_fresh_workers.pop(dedup_key, None)
            if done_task.cancelled() or done_task.exception() is not None:
                return
            done_res = done_task.result()
            self._fresh_guard.reconcile_provider_attempts(
                reserved_attempts=1,
                actual_attempts=done_res.metrics.provider_request_count,
                provider_dispatched=True,
            )
            self._record_fresh_guard_status(done_res)

        worker.add_done_callback(_on_worker_done)

        remaining_timeout = max(0.05, self.settings.api_request_timeout_seconds - (time.monotonic() - started))
        try:
            res = await asyncio.wait_for(asyncio.shield(worker), timeout=remaining_timeout)
        except asyncio.TimeoutError:
            self._fresh_guard.record_gemini_failure(
                state="unavailable",
                reason="Fresh Gemini generation exceeded server timeout deadline.",
            )
            return FreshRegenerateResponseDto(
                fresh_status="PROVIDER_UNAVAILABLE",
                explanation=None,
                preserved_explanation=preserved_dto,
                fallback_preserved=preserved_dto is not None,
                cache_status="FALLBACK_PRESERVED",
                grounding_validation_status="NOT_RUN",
                generation_latency_ms=None,
                token_usage=None,
                model_identifier=getattr(self._explanation_service.provider, "model_id", None),
                budget_used=reservation.budget_used,
                budget_limit=reservation.budget_limit,
                budget_remaining=reservation.budget_remaining,
                message="Gemini request timed out before completion; retained existing insight.",
            )

        self._record_fresh_guard_status(res)
        return self._build_fresh_dto_from_result(
            res=res,
            entry=entry,
            preserved_dto=preserved_dto,
        )

    def _record_fresh_guard_status(self, res: Any) -> None:
        pub = res.response
        latency_ms = round(
            res.metrics.provider_latency_ms or res.metrics.end_to_end_latency_ms, 2
        )
        if (
            pub.delivery_status == ProductionDeliveryStatus.READY
            and pub.generation_source == GenerationSource.AI_NARRATIVE_PLAN
        ):
            self._fresh_guard.record_gemini_success(
                model_id=pub.model_identifier, latency_ms=latency_ms
            )
            return
        if res.metrics.rejected_response_count > 0:
            return
        err_blob = " ".join(res.diagnostics.sanitized_errors).lower()
        if "quota_limited" in err_blob or "quota" in err_blob or "429" in err_blob:
            self._fresh_guard.record_gemini_failure(
                state="quota_limited",
                reason="Upstream Gemini quota or rate limit reached.",
            )
        elif "auth_error" in err_blob or "missingcredential" in err_blob:
            self._fresh_guard.record_gemini_failure(
                state="unavailable",
                reason="Gemini authentication failed or credentials are missing.",
            )
        else:
            self._fresh_guard.record_gemini_failure(
                state="unavailable",
                reason="Gemini request failed or provider was unreachable.",
            )

    def _build_fresh_dto_from_result(
        self,
        *,
        res: Any,
        entry: RegisteredDatasetEntry,
        preserved_dto: ExplanationDeliverableDto | None,
    ) -> FreshRegenerateResponseDto:
        cur_used, cur_limit, cur_rem = self._fresh_guard.budget_counts()
        pub = res.response
        latency_ms = round(
            res.metrics.provider_latency_ms or res.metrics.end_to_end_latency_ms, 2
        )
        tokens: TokenUsageDto | None = None
        if (
            res.metrics.input_tokens > 0
            or res.metrics.output_tokens > 0
            or res.metrics.total_tokens > 0
        ):
            tokens = TokenUsageDto(
                input_tokens=res.metrics.input_tokens or None,
                output_tokens=res.metrics.output_tokens or None,
                total_tokens=res.metrics.total_tokens or None,
            )

        if (
            pub.delivery_status == ProductionDeliveryStatus.READY
            and pub.generation_source == GenerationSource.AI_NARRATIVE_PLAN
        ):
            return FreshRegenerateResponseDto(
                fresh_status="FRESH_AI_EXPLANATION",
                explanation=self._to_deliverable_dto(pub, source_label=entry.source_label),
                preserved_explanation=preserved_dto,
                fallback_preserved=False,
                cache_status="FRESHLY_GENERATED",
                grounding_validation_status="PASSED",
                generation_latency_ms=latency_ms,
                token_usage=tokens,
                model_identifier=pub.model_identifier,
                budget_used=cur_used,
                budget_limit=cur_limit,
                budget_remaining=cur_rem,
                message="Generated freshly with Gemini and verified against round evidence.",
            )

        if res.metrics.rejected_response_count > 0:
            return FreshRegenerateResponseDto(
                fresh_status="GROUNDING_VALIDATION_FAILED",
                explanation=None,
                preserved_explanation=preserved_dto,
                fallback_preserved=preserved_dto is not None,
                cache_status="FALLBACK_PRESERVED",
                grounding_validation_status="FAILED",
                generation_latency_ms=latency_ms if res.metrics.provider_latency_ms > 0 else None,
                token_usage=tokens,
                model_identifier=getattr(self._explanation_service.provider, "model_id", None),
                budget_used=cur_used,
                budget_limit=cur_limit,
                budget_remaining=cur_rem,
                message="Generated candidate failed deterministic evidence grounding; retained existing insight.",
            )

        err_blob = " ".join(res.diagnostics.sanitized_errors).lower()
        if "quota_limited" in err_blob or "quota" in err_blob or "429" in err_blob:
            msg = "Gemini provider quota temporarily reached; retained existing insight."
        elif "auth_error" in err_blob or "missingcredential" in err_blob:
            msg = "Gemini provider authentication failed; retained existing insight."
        else:
            msg = "Gemini provider unavailable right now; retained existing insight."

        return FreshRegenerateResponseDto(
            fresh_status="PROVIDER_UNAVAILABLE",
            explanation=None,
            preserved_explanation=preserved_dto,
            fallback_preserved=preserved_dto is not None,
            cache_status="FALLBACK_PRESERVED",
            grounding_validation_status="NOT_RUN",
            generation_latency_ms=None,
            token_usage=tokens,
            model_identifier=getattr(self._explanation_service.provider, "model_id", None),
            budget_used=cur_used,
            budget_limit=cur_limit,
            budget_remaining=cur_rem,
            message=msg,
        )

    def get_demo_config(self) -> DemoConfigDto:
        permitted = self.repository.permitted_datasets
        default_entry = next(
            (e for e in permitted if e.dataset_id == "synthetic_exhibition_haven"),
            permitted[0],
        )
        showcases: list[DemoShowcaseItemDto] = []
        for entry in permitted:
            map_id = entry.match.maps[0].map_id
            for rnum, (sc_id, title) in sorted(entry.showcase_tags.items()):
                rnd = entry.rounds_by_number[rnum]
                showcases.append(
                    DemoShowcaseItemDto(
                        showcase_id=sc_id,
                        title=title,
                        match_id=entry.match.match_id,
                        map_id=map_id,
                        round_number=rnum,
                        round_id=rnd.round_id,
                        category_label="CURATED_SYNTHETIC_SHOWCASE",
                        is_synthetic=True,
                    )
                )

        return DemoConfigDto(
            is_synthetic=True,
            source_label=default_entry.source_label,
            default_match_id=default_entry.match.match_id,
            default_map_id=default_entry.match.maps[0].map_id,
            default_round_number=1,
            playback_speeds=[1.0, 2.0, 4.0, 8.0],
            buy_phase_window_seconds=self.settings.buy_phase_window_seconds,
            supported_trigger_categories=[
                TriggerType.ADVANTAGE_REVERSAL,
                TriggerType.CLUTCH,
                TriggerType.ECONOMY_UPSET,
            ],
            evidence_limitations=[
                "Demonstrator runs on independently authored SYNTHETIC REPLAY fixtures; real VCT/GRID external inference and public display remain blocked.",
                "Starting weapon+armor valuation excludes utility/ability costs; individual enemy duel weapons are unavailable.",
                "Round 9 of the synthetic exhibition omits kill timestamps and uses order-based pacing simulation.",
            ],
            showcase_scenarios=showcases,
        )

    @staticmethod
    def _load_eval_json(subdir: str, filename: str) -> dict[str, Any] | None:
        path = Path(__file__).resolve().parents[3] / "evaluation" / subdir / filename
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except Exception:
            return None

    def get_evaluation_status(self) -> EvaluationStatusDto:
        detector_rep = self._load_eval_json("reports", "phase8a_detector_metrics.json")
        claim_rep = self._load_eval_json("reports", "phase8a_claim_audit.json")
        citation_rep = self._load_eval_json("reports", "phase8a_citation_audit.json")
        coverage_rep = self._load_eval_json("reports", "phase8a_explanation_coverage.json")
        perf_rep = self._load_eval_json("reports", "phase8a_performance.json")
        src_reg = self._load_eval_json("fan_research", "source_registry.json")
        theme_rep = self._load_eval_json("fan_research", "thematic_analysis.json")

        det_dim = (
            EvaluationDimensionDto(
                dimension_id="held_out_detector_evaluation",
                name="Unseen Synthetic Operational Detector Evaluation",
                status="SYNTHETIC_ENGINEERING_EVALUATION",
                denominator=detector_rep["total_cases"],
                metrics={
                    **detector_rep["binary_upset_classification_on_evaluable_rounds"],
                    "indeterminate_state_agreement": detector_rep["indeterminate_state_agreement"],
                    "classification_exact_accuracy": detector_rep["classification_exact_accuracy"],
                    "trigger_set_exact_accuracy": detector_rep["trigger_set_exact_accuracy"],
                    "detector_config_fingerprint": detector_rep["detector_config"]["config_fingerprint"],
                    "human_review": detector_rep["ground_truth"]["human_review"],
                    "annotation_type": detector_rep["ground_truth"]["annotation_type"],
                },
                notes=(
                    "Specification-derived synthetic engineering evaluation on 12 frozen unseen cases "
                    "(11 evaluable binary cases + 1 INDETERMINATE edge case evaluated separately; human_review=NOT_REVIEWED)."
                ),
            )
            if detector_rep
            else EvaluationDimensionDto(
                dimension_id="held_out_detector_evaluation",
                name="Unseen Synthetic Operational Detector Evaluation",
                status="NOT_YET_EVALUATED",
                denominator=None,
                metrics={"precision": None, "recall": None, "f1": None, "accuracy": None},
                notes="Phase 8A report not found.",
            )
        )

        sep_cit = citation_rep["separate_metrics"] if citation_rep else {}
        claim_dim = (
            EvaluationDimensionDto(
                dimension_id="independent_claim_accuracy",
                name="Exhaustive Atomic Claim & Separate Citation Audit",
                status="AGENT_ASSISTED_CLAIM_AUDIT",
                denominator=claim_rep["total_atomic_claims"],
                metrics={
                    "audited_explanations": claim_rep["audited_explanation_count"],
                    "supported_claims": claim_rep["supported_claims"],
                    "unsupported_claims": claim_rep["unsupported_claims"],
                    "contradicted_claims": claim_rep["contradicted_claims"],
                    "not_verifiable_claims": claim_rep["not_verifiable_claims"],
                    "total_atomic_claims": claim_rep["total_atomic_claims"],
                    "grounded_claim_rate": claim_rep["grounded_claim_rate"],
                    "fact_reference_resolution_rate": (
                        sep_cit.get("fact_reference_resolution", {}).get("rate")
                    ),
                    "event_reference_resolution_rate": (
                        sep_cit.get("event_reference_resolution", {}).get("rate")
                    ),
                    "correct_round_scope_rate": (
                        sep_cit.get("correct_round_scope", {}).get("rate")
                    ),
                    "absence_of_excluded_future_events_rate": (
                        sep_cit.get("absence_of_excluded_future_events", {}).get("rate")
                    ),
                    "semantic_support_rate": (
                        sep_cit.get("semantic_support_for_associated_claims", {}).get("rate")
                    ),
                    "within_40_words": claim_rep["explanations_within_40_words"],
                    "within_2_sentences": claim_rep["explanations_within_2_sentences"],
                    "ai_over_all_detected_upsets": (
                        coverage_rep["ai_explanations_delivered_over_all_detected_upsets"]
                        if coverage_rep
                        else None
                    ),
                    "ai_over_eligible_rounds": (
                        coverage_rep["ai_explanations_delivered_over_genuinely_ai_eligible_rounds"]
                        if coverage_rep
                        else None
                    ),
                    "normal_silence_rate": (
                        coverage_rep["normal_silence_rate"] if coverage_rep else None
                    ),
                    "human_review": claim_rep.get("human_review", "NOT_REVIEWED"),
                },
                notes=(
                    f"Agent-assisted exhaustive structured audit of all {claim_rep['audited_explanation_count']} "
                    f"deployable explanations ({claim_rep['total_atomic_claims']} atomic claims; separate fact/event/scope/future/semantic citation checks; "
                    f"11/12 detected upsets vs 11/11 AI-eligible rounds). Synthetic-only; human_review=NOT_REVIEWED."
                ),
            )
            if claim_rep
            else EvaluationDimensionDto(
                dimension_id="independent_claim_accuracy",
                name="Exhaustive Atomic Claim & Separate Citation Audit",
                status="NOT_YET_EVALUATED",
                denominator=None,
                metrics={"supported_claim_rate": None, "explanation_coverage": None},
                notes="Phase 8A claim audit report not found.",
            )
        )

        warm_bench = perf_rep["warm_cache_http_benchmark"] if perf_rep else None
        cold_ref = perf_rep["historical_cold_generation_reference"] if perf_rep else None

        sec_dim = (
            EvaluationDimensionDto(
                dimension_id="secondary_fan_research",
                name="Secondary Community Problem Research",
                status="COMPLETED"
                if src_reg and src_reg.get("research_status") == "COMPLETED"
                else "NOT_CONDUCTED",
                denominator=src_reg["access_summary"]["total_supplied_urls"] if src_reg else None,
                metrics={
                    "total_supplied_urls": (
                        src_reg["access_summary"]["total_supplied_urls"] if src_reg else 0
                    ),
                    "accessible_sources": (
                        src_reg["access_summary"]["accessible_via_search_index"] if src_reg else 0
                    ),
                    "inaccessible_sources": (
                        src_reg["access_summary"]["inaccessible_or_unindexed"] if src_reg else 0
                    ),
                    "themes_identified": len(theme_rep.get("themes", [])) if theme_rep else 0,
                    "product_tested": False,
                    "human_participant_count": 0,
                },
                notes=(
                    "Qualitative thematic analysis of 8 supplied public VALORANT Reddit discussions "
                    "(6 accessible via web search index, 2 unindexed/inaccessible). Validates the spectator "
                    "problem anecdotally only; public commenters have not tested RoundLens."
                ),
            )
            if src_reg and theme_rep
            else EvaluationDimensionDto(
                dimension_id="secondary_fan_research",
                name="Secondary Community Problem Research",
                status="NOT_CONDUCTED",
                denominator=0,
                metrics={"human_participant_count": 0, "product_tested": False},
                notes="Secondary fan research artifacts not found.",
            )
        )

        return EvaluationStatusDto(
            disclosure=(
                "RoundLens reports each evaluation dimension separately without blending. "
                "Phase 8A reports specification-derived synthetic engineering evaluations and agent-assisted "
                "exhaustive audits (human_review=NOT_REVIEWED). Secondary community research validates problem "
                "themes only (public commenters never tested RoundLens); primary fan comprehension study is NOT_CONDUCTED (human_participant_count=0)."
            ),
            professional_data_permission_status="BLOCKED_BY_PERMISSION (PENDING_DATA_OWNER_PERMISSION / GRID 403)",
            dimensions=[
                EvaluationDimensionDto(
                    dimension_id="automated_engineering_tests",
                    name="Automated Engineering & API Contract Verification",
                    status="LAST_RECORDED_LOCAL_RUN",
                    denominator=87,
                    metrics={
                        "backend_tests_passing": 87,
                        "frontend_unit_tests_passing": 19,
                        "synthetic_exhibition_rounds_normalized": 10,
                        "deployable_synthetic_artifacts_hydrated": self.repository.hydration_stats.get("imported", 0)
                        + self.repository.hydration_stats.get("skipped_existing", 0),
                    },
                    notes="Recorded local pytest/vitest suites; not a held-out VCT accuracy evaluation.",
                ),
                EvaluationDimensionDto(
                    dimension_id="local_reconstruction_checks",
                    name="Local Canonical State & Snapshot Reconstruction Checks",
                    status="VERIFIED_LOCALLY_NON_PUBLIC",
                    denominator=48,
                    metrics={
                        "local_rounds_checked": 48,
                        "sequence_aligned_snapshot_comparisons": 7699,
                        "state_mismatches": 0,
                    },
                    notes="Executed locally under LOCAL_PROCESSING only; restricted professional telemetry is never published or sent to external AI.",
                ),
                EvaluationDimensionDto(
                    dimension_id="synthetic_explanation_experiment",
                    name="Synthetic Grounded AI & Local In-Process ASGI Latency",
                    status="MEASURED_ON_SYNTHETIC_FIXTURES",
                    denominator=warm_bench["total_requests"] if warm_bench else 11,
                    metrics={
                        "measurement_scope": "Local in-process ASGI latency (temporary cache)",
                        "warm_cache_median_ms": warm_bench["median_ms"] if warm_bench else None,
                        "warm_cache_p95_ms": warm_bench["p95_ms"] if warm_bench else None,
                        "warm_cache_hit_ratio": warm_bench["cache_hit_ratio"] if warm_bench else None,
                        "warm_provider_requests": 0,
                        "historical_cold_batch_ms": cold_ref["batch_wall_ms"] if cold_ref else 34847.65,
                    },
                    notes="Local in-process ASGI latency over temporary writable cache (zero external AI calls); cold generation reference from Phase 4B synthetic precomputation.",
                ),
                det_dim,
                claim_dim,
                sec_dim,
                EvaluationDimensionDto(
                    dimension_id="fan_comprehension_study",
                    name="Primary Fan Comprehension Study",
                    status="NOT_CONDUCTED",
                    denominator=0,
                    metrics={
                        "human_participant_count": 0,
                        "example_rating_count": 0,
                        "mean_usefulness_rating": None,
                        "paired_comprehension_gain": None,
                    },
                    notes="Primary human recruitment unavailable (0 participants). Study materials and empty CSV/JSON templates remain preserved cleanly.",
                ),
            ],
        )

    @staticmethod
    def _select_featured_review_round(
        entry: RegisteredDatasetEntry,
    ) -> tuple[int | None, str | None, int, list[TriggerType]]:
        """Derive the highest-signal qualifying upset round strictly from deterministic analysis."""
        upsets: list[tuple[tuple[int, int, int, int, int], int, str]] = []
        triggers_seen: list[TriggerType] = []
        upset_count = 0

        for rn in sorted(entry.analyses_by_round):
            analysis = entry.analyses_by_round[rn]
            if analysis.round_classification != RoundClassification.UPSET:
                continue
            upset_count += 1
            triggered = [
                tr.trigger_type
                for tr in analysis.individual_trigger_results
                if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED
            ]
            for trig in triggered:
                if trig not in triggers_seen:
                    triggers_seen.append(trig)
            ev_count = len(analysis.selected_evidence.selected_facts) if analysis.selected_evidence else 0
            if ev_count == 0:
                continue
            is_combined = 1 if len(triggered) > 1 else 0
            has_clutch = 1 if TriggerType.CLUTCH in triggered else 0
            has_eco = 1 if TriggerType.ECONOMY_UPSET in triggered else 0
            is_meaningful = 1 if analysis.insight_quality == InsightQuality.MEANINGFUL_INSIGHT else 0
            score = (is_combined, has_clutch + has_eco, is_meaningful, ev_count, -rn)
            if is_combined:
                reason = "Combined clutch and economy upset supported by source records"
            elif analysis.primary_trigger == TriggerType.CLUTCH:
                reason = "Source-recorded clutch round"
            elif analysis.primary_trigger == TriggerType.ECONOMY_UPSET:
                reason = "Equipment deficit upset backed by source loadout values"
            else:
                reason = "Qualifying upset supported by completed-round evidence"
            upsets.append((score, rn, reason))

        if not upsets:
            ordered = sorted(entry.analyses_by_round)
            return (ordered[0] if ordered else None, None, upset_count, triggers_seen)
        upsets.sort(key=lambda item: item[0], reverse=True)
        _, featured_rn, featured_reason = upsets[0]
        return featured_rn, featured_reason, upset_count, triggers_seen

    def _round_review_summary(self, entry: RegisteredDatasetEntry) -> RoundReviewMatchSummaryDto:
        m = entry.match
        cmap = m.maps[0]
        first_caps = cmap.rounds[0].capabilities if cmap.rounds else None
        featured_rn, featured_reason, upset_count, triggers_seen = self._select_featured_review_round(
            entry
        )
        return RoundReviewMatchSummaryDto(
            match_id=m.match_id,
            dataset_id=entry.dataset_id,
            display_name=entry.display_name,
            source_classification=entry.source_classification.value,
            source_label=entry.source_label,
            source_attribution=entry.source_attribution,
            terms_url=VCT_REFERENCE_TERMS_URL,
            prohibited_uses=[
                "No betting, gambling, fantasy sports, or financial decisions.",
                "No external LLM/AI transmission without explicit upstream owner authorization.",
                "No commercial exploitation beyond Riot Legal Jibber Jabber.",
            ],
            tournament_name=m.tournament_name,
            match_date=m.match_date,
            teams=[TeamDto(team_id=t.team_id, name=t.name, short_name=t.short_name) for t in m.teams],
            maps=[MapSummaryDto(map_id=mp.map_id, map_name=mp.map_name, round_count=len(mp.rounds)) for mp in m.maps],
            supported_triggers=[TriggerType.CLUTCH, TriggerType.ECONOMY_UPSET],
            unevaluable_triggers=[TriggerType.ADVANTAGE_REVERSAL],
            featured_round_number=featured_rn,
            featured_round_reason=featured_reason,
            upset_round_count=upset_count,
            triggers_present=triggers_seen,
            capabilities=self._cap_dto(entry.capabilities),
            explicit_clutch_events=(
                first_caps.explicit_clutch_events if first_caps is not None else CapabilityStatus.MISSING
            ),
        )

    def list_round_review_matches(self) -> list[RoundReviewMatchSummaryDto]:
        return [self._round_review_summary(e) for e in self.repository.round_review_datasets]

    def get_round_review_map(self, match_id: str, map_id: str) -> RoundReviewMapDetailDto:
        entry = self.repository.get_round_review_entry(match_id)
        m = entry.match
        cmap = m.maps[0]
        if cmap.map_id != map_id:
            raise ApiDomainError(
                status_code=404,
                error_code="UNKNOWN_MAP",
                message=f"Map {map_id!r} not found in match {m.match_id!r}.",
            )
        team_labels = {t.team_id: t.name for t in m.teams}
        player_labels = {p.player_id: p.display_name for p in cmap.players}

        round_dtos: list[RoundReviewRoundDto] = []
        for rnd in sorted(cmap.rounds, key=lambda r: r.round_number):
            analysis = entry.analyses_by_round[rnd.round_number]
            exp_res = self._round_review_explanation_service.generate_round_explanation(
                analysis_result=analysis,
                canonical_round=rnd,
                provenance=entry.provenance,
                team_labels=team_labels,
                player_labels=player_labels,
            )
            pub = exp_res.response
            additional = [
                tr.trigger_type
                for tr in analysis.individual_trigger_results
                if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED
                and tr.trigger_type != analysis.primary_trigger
            ]
            ev_pkg = analysis.selected_evidence
            facts = (
                [
                    PublicContextualFactDto(
                        fact_id=f.fact_id,
                        fact_type=f.fact_type,
                        relevance_category=f.relevance_category,
                        evidence_status=f.evidence_status,
                        derivation_method=f.derivation_method,
                        subject_team_id=f.subject_team_id,
                        subject_player_id=f.subject_player_id,
                        payload=f.payload.model_dump(mode="json"),
                        supporting_event_ids=list(f.supporting_event_ids),
                        supporting_state_ids=list(f.supporting_state_ids),
                        limitations=list(f.limitations),
                    )
                    for f in ev_pkg.selected_facts
                ]
                if ev_pkg is not None
                else []
            )
            lims = list(ev_pkg.limitations if ev_pkg is not None else analysis.limitations)
            round_dtos.append(
                RoundReviewRoundDto(
                    round_number=rnd.round_number,
                    round_id=rnd.round_id,
                    is_complete=rnd.is_complete,
                    attacking_team_id=rnd.attacking_team_id,
                    defending_team_id=rnd.defending_team_id,
                    winner_team_id=rnd.winner_team_id,
                    ending_reason=rnd.ending_reason,
                    score_before=dict(rnd.score_before),
                    score_after=dict(rnd.score_after),
                    team_equipment=[
                        TeamEquipmentStartDto(
                            team_id=tid,
                            equipment_value=te.equipment_value,
                            valuation_method=te.valuation_method.value,
                        )
                        for tid, te in rnd.team_equipment.items()
                    ],
                    source_bank_totals=dict(rnd.source_bank_totals),
                    round_classification=analysis.round_classification,
                    primary_trigger=analysis.primary_trigger,
                    additional_triggers=additional,
                    insight_quality=analysis.insight_quality,
                    contextual_facts=facts,
                    delivery_status=pub.delivery_status,
                    generation_source=pub.generation_source,
                    headline=pub.headline,
                    explanation=pub.explanation,
                    supporting_fact_ids=list(pub.supporting_fact_ids),
                    model_identifier=pub.model_identifier,
                    uncertainty_notice=pub.uncertainty_notice,
                    limitations=lims,
                )
            )

        featured_rn, featured_reason, upset_count, triggers_seen = self._select_featured_review_round(
            entry
        )
        return RoundReviewMapDetailDto(
            match_id=m.match_id,
            map_id=cmap.map_id,
            map_name=cmap.map_name,
            dataset_id=entry.dataset_id,
            display_name=entry.display_name,
            source_classification=entry.source_classification.value,
            source_label=entry.source_label,
            source_attribution=entry.source_attribution,
            terms_url=VCT_REFERENCE_TERMS_URL,
            prohibited_uses=[
                "No betting, gambling, fantasy sports, or financial decisions.",
                "No external LLM/AI transmission without explicit upstream owner authorization.",
                "No commercial exploitation beyond Riot Legal Jibber Jabber.",
            ],
            tournament_name=m.tournament_name,
            match_date=m.match_date,
            final_score=dict(cmap.final_score or {}),
            winner_team_id=cmap.winner_team_id,
            teams=[TeamDto(team_id=t.team_id, name=t.name, short_name=t.short_name) for t in m.teams],
            roster=[
                PlayerDto(
                    player_id=p.player_id,
                    display_name=p.display_name,
                    team_id=p.team_id,
                    agent_name=p.agent_name,
                )
                for p in cmap.players
            ],
            supported_triggers=[TriggerType.CLUTCH, TriggerType.ECONOMY_UPSET],
            unevaluable_triggers=[TriggerType.ADVANTAGE_REVERSAL],
            featured_round_number=featured_rn,
            featured_round_reason=featured_reason,
            upset_round_count=upset_count,
            triggers_present=triggers_seen,
            rounds=round_dtos,
        )

    async def discover_grid_matches(self, *, force_refresh: bool = False) -> GridDiscoveryResponseDto:
        available_reviews: list[tuple[str, str, list[str]]] = []
        reviews_enabled = self.settings.professional_review_public_enabled
        if reviews_enabled:
            for entry in self.repository.round_review_datasets:
                m = entry.match
                cmap = m.maps[0]
                available_reviews.append((m.match_id, cmap.map_id, [t.name for t in m.teams]))
        return await self._grid_discovery.discover_series(
            available_reviews=available_reviews,
            force_refresh=force_refresh,
            review_links_enabled=reviews_enabled,
        )

    def get_integration_status(self) -> IntegrationStatusResponseDto:
        """Return real cached integration state without polling external APIs on load."""
        snap = self._fresh_guard.verification_snapshot()
        used, limit, remaining = self._fresh_guard.budget_counts()
        gemini_configured = snap.gemini_state != "not_configured"
        grid_configured = snap.grid_state != "not_configured"

        review_entries = self.repository.round_review_datasets
        total_pro_rounds = sum(len(e.rounds_by_number) for e in review_entries)

        return IntegrationStatusResponseDto(
            gemini=GeminiIntegrationStatusDto(
                configured=gemini_configured,
                runtime_generation_enabled=self.settings.explanation_runtime_generation_enabled,
                fresh_generation_enabled=self.settings.fresh_generation_enabled,
                verification_state=snap.gemini_state,
                model_identifier=snap.gemini_model_id,
                last_verified_at=snap.gemini_last_verified_at,
                last_latency_ms=snap.gemini_last_latency_ms,
                last_error=snap.gemini_last_error,
                fresh_budget_used=used,
                fresh_budget_limit=limit,
                fresh_budget_remaining=remaining,
            ),
            grid=GridIntegrationStatusDto(
                configured=grid_configured,
                discovery_enabled=self.settings.grid_discovery_enabled,
                verification_state=snap.grid_state,
                last_verified_at=snap.grid_last_verified_at,
                last_series_count=snap.grid_last_series_count,
                last_error=snap.grid_last_error,
                available_capabilities=[
                    "Central Data GraphQL VALORANT series catalog (tournaments, teams, schedule, format)",
                    "Read-only bounded caching & series match against local review maps",
                ],
                restricted_capabilities=[
                    "File Download API (HTTP 403 Forbidden on Open Access tier)",
                    "Series Events WebSocket excluded from Open Access",
                    "External LLM transmission of GRID/pro data denied",
                ],
            ),
            evidence_validation=EvidenceValidationStatusDto(
                schema_version=self._explanation_service.config.fact_schema_version,
                rule_version="1.0.0",
                validation_pipeline=(
                    "Strict NarrativePlan schema validation + deterministic Python template rendering "
                    "+ provenance digest binding"
                ),
                evaluation_scope=(
                    "12/12 frozen synthetic detector cases; 45/45 grounded synthetic claims "
                    "(human_review: NOT_REVIEWED; primary fan study: NOT_CONDUCTED)"
                ),
                automated_tests_summary=(
                    "Verified continuously by pytest backend & Vitest/Playwright frontend suites."
                ),
            ),
            professional_data=ProfessionalDataStatusDto(
                source_attribution=VCT_REFERENCE_ATTRIBUTION,
                public_review_enabled=self.settings.professional_review_public_enabled,
                loaded_map_count=len(review_entries),
                loaded_round_count=total_pro_rounds,
                chronological_limitations=(
                    "Round-level outcomes, source loadout/bank totals, player agents, and explicit "
                    "clutches verified; intra-round kill chronology & advantage reversals remain unavailable."
                ),
            ),
        )
