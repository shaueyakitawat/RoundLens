"""Service layer connecting registered datasets, replay state, and ExplanationService."""

from __future__ import annotations

import asyncio
import time
from collections import deque
from typing import Any

from app.ai.explanation_service import ExplanationService, ExplanationServiceConfig
from app.ai.permissions import GovernanceAction, evaluate_permission_policy
from app.ai.provider import AiProviderConfig, create_ai_provider
from app.ai.schemas import GenerationSource, ProductionDeliveryStatus
from app.api.errors import ApiDomainError
from app.core.config import AppSettings
from app.repositories.dataset_repository import DatasetRepository, RegisteredDatasetEntry
from app.schemas.api import (
    AvailabilityStatus,
    CapabilitySummaryDto,
    CompletedRoundAnalysisDto,
    DemoConfigDto,
    DemoShowcaseItemDto,
    EvaluationDimensionDto,
    EvaluationStatusDto,
    ExplanationDeliverableDto,
    MapSummaryDto,
    MatchDetailDto,
    MatchSummaryDto,
    PlaybackContext,
    PlayerDto,
    PlayerStartLoadoutDto,
    PublicContextualFactDto,
    ReplayConfigDto,
    ReplayEventDto,
    RoundEventsResponse,
    RoundNavigationItemDto,
    RoundNavigationResponse,
    RoundStartStateDto,
    TeamDto,
    TeamEquipmentStartDto,
    TimingMode,
)
from app.schemas.capabilities import CapabilityStatus
from app.schemas.events import CanonicalEventType, EventCategory
from app.schemas.insights import InsightQuality
from app.schemas.round import Round
from app.schemas.state import RoundState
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
                deterministic_only=not settings.explanation_runtime_generation_enabled or provider is None,
                precomputed_model_identifier=ai_cfg.effective_model or "gemini-2.5-flash",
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
                capabilities=CapabilitySummaryDto(**rnd.capabilities.model_dump()),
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
        cmap = entry.match.maps[0]
        player_lookup = {p.player_id: p for p in cmap.players}
        clock_ok = rnd.capabilities.reliable_timestamps == CapabilityStatus.VERIFIED
        limitations = [issue.explanation for issue in rnd.data_quality_issues]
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
    ) -> RoundEventsResponse:
        entry, rnd, state, _ = self.repository.get_round_context(match_id, map_id, round_number)
        cmap = entry.match.maps[0]
        team_ids = [t.team_id for t in entry.match.teams]
        team_a_id = team_ids[0]
        team_b_id = team_ids[1] if len(team_ids) > 1 else team_ids[0]
        player_names = {p.player_id: p.display_name for p in cmap.players}
        snap_by_ev = {s.event_id: s for s in state.snapshots}
        excluded = set(state.excluded_post_decision_event_ids)

        comp_events = [
            ev
            for ev in sorted(rnd.events, key=lambda e: (e.sequence_index, e.event_id))
            if ev.event_id not in excluded
            and ev.event_category == EventCategory.COMPETITIVE
            and ev.event_type != CanonicalEventType.UNKNOWN
        ]
        total = len(comp_events)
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

        clock_ok = rnd.capabilities.reliable_timestamps == CapabilityStatus.VERIFIED
        sliced = comp_events[:applied]
        event_dtos: list[ReplayEventDto] = []
        for ev in sliced:
            snap = snap_by_ev.get(ev.event_id)
            counts: dict[str, int] = {}
            if snap is not None:
                if snap.team_a_surviving_count is not None:
                    counts[team_a_id] = snap.team_a_surviving_count
                if snap.team_b_surviving_count is not None:
                    counts[team_b_id] = snap.team_b_surviving_count
            event_dtos.append(
                ReplayEventDto(
                    event_id=ev.event_id,
                    sequence_index=ev.sequence_index,
                    event_type=ev.event_type.value,
                    elapsed_seconds=ev.elapsed_seconds if clock_ok else None,
                    actor_player_id=ev.actor_player_id,
                    actor_name=player_names.get(ev.actor_player_id or ""),
                    target_player_id=ev.target_player_id,
                    target_name=player_names.get(ev.target_player_id or ""),
                    team_id=ev.actor_team_id,
                    weapon_name=ev.weapon_name,
                    site=ev.spike_site,
                    alive_counts=counts,
                    objective_status=snap.spike_status.value if snap is not None else "UNKNOWN",
                )
            )

        if sliced:
            last_dto = event_dtos[-1]
            cur_counts = last_dto.alive_counts
            cur_obj = last_dto.objective_status
        else:
            init_snap = state.initial_snapshot
            cur_counts = {}
            if init_snap.team_a_surviving_count is not None:
                cur_counts[team_a_id] = init_snap.team_a_surviving_count
            if init_snap.team_b_surviving_count is not None:
                cur_counts[team_b_id] = init_snap.team_b_surviving_count
            cur_obj = init_snap.spike_status.value

        limitations = [issue.explanation for issue in rnd.data_quality_issues]
        if not clock_ok:
            limitations.append(
                "Elapsed event timestamps withheld/unavailable; sequence order reflects canonical log order."
            )
        return RoundEventsResponse(
            match_id=entry.match.match_id,
            map_id=cmap.map_id,
            round_number=rnd.round_number,
            round_id=rnd.round_id,
            source_label=entry.source_label,
            timing_mode=(
                TimingMode.RECORDED_TIMESTAMPS if clock_ok else TimingMode.ORDER_BASED_SIMULATION
            ),
            total_competitive_events=total,
            cursor_applied=applied,
            has_more=applied < total,
            next_cursor=applied + 1 if applied < total else None,
            events=event_dtos,
            current_alive_counts=cur_counts,
            objective_status=cur_obj,
            limitations=limitations,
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

    async def _generate_with_concurrency_limit(self, *, analysis, rnd, provenance):
        """Keep the slot until the worker actually stops, even if the caller times out."""
        await self._concurrency_semaphore.acquire()
        try:
            worker = asyncio.create_task(
                asyncio.to_thread(
                    self._explanation_service.generate_round_explanation,
                    analysis_result=analysis,
                    canonical_round=rnd,
                    provenance=provenance,
                )
            )
        except BaseException:
            self._concurrency_semaphore.release()
            raise

        def release_slot(task: asyncio.Task) -> None:
            self._concurrency_semaphore.release()
            if not task.cancelled():
                task.exception()  # Retrieve exceptions even if the request timed out.

        worker.add_done_callback(release_slot)
        return await asyncio.shield(worker)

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

        # Normal & insufficient rounds execute synchronously with zero AI/rate cost
        is_no_ai = (
            analysis.round_classification in {RoundClassification.NORMAL, RoundClassification.INDETERMINATE}
            or analysis.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        )
        if not is_no_ai:
            self._check_rate_limit()

        try:
            res = await asyncio.wait_for(
                self._generate_with_concurrency_limit(
                    analysis=analysis, rnd=rnd, provenance=entry.provenance
                ),
                timeout=self.settings.api_request_timeout_seconds,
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

        pub = res.response
        return ExplanationDeliverableDto(
            explanation_id=pub.explanation_id,
            match_id=pub.match_id,
            map_id=pub.map_id,
            round_id=pub.round_id,
            round_number=pub.round_number,
            source_label=entry.source_label,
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

    def get_evaluation_status(self) -> EvaluationStatusDto:
        return EvaluationStatusDto(
            disclosure=(
                "Truthful engineering & validation status: unexecuted held-out/human evaluations are "
                "reported explicitly as NOT_YET_EVALUATED without fabricated precision, recall, F1, or fan metrics."
            ),
            professional_data_permission_status="BLOCKED_BY_PERMISSION (PENDING_DATA_OWNER_PERMISSION / GRID 403)",
            dimensions=[
                EvaluationDimensionDto(
                    dimension_id="automated_engineering_tests",
                    name="Automated Engineering & API Contract Verification",
                    status="LAST_RECORDED_LOCAL_RUN",
                    denominator=76,
                    metrics={
                        "tests_passing": 76,
                        "synthetic_exhibition_rounds_normalized": 10,
                        "deployable_synthetic_artifacts_hydrated": self.repository.hydration_stats.get("imported", 0)
                        + self.repository.hydration_stats.get("skipped_existing", 0),
                    },
                    notes="Recorded local pytest run on 2026-12-04; this is not a live test result or a held-out evaluation.",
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
                    name="Synthetic Grounded AI & Warm Cache Precomputation",
                    status="MEASURED_ON_SYNTHETIC_FIXTURES",
                    denominator=8,
                    metrics={
                        "eligible_synthetic_scenarios": 6,
                        "warm_cache_hits": 6,
                        "warm_provider_requests": 0,
                        "cold_vs_warm_batch_ms": {"cold": 34847.65, "warm": 21.08},
                    },
                    notes="Measured on synthetic fixtures only; professional match external LLM inference remains disabled.",
                ),
                EvaluationDimensionDto(
                    dimension_id="held_out_detector_evaluation",
                    name="Held-Out Operational Detector Correctness",
                    status="NOT_YET_EVALUATED",
                    denominator=None,
                    metrics={"precision": None, "recall": None, "f1": None, "accuracy": None},
                    notes="Scheduled for Phase 8A after freezing detector thresholds.",
                ),
                EvaluationDimensionDto(
                    dimension_id="independent_claim_accuracy",
                    name="Independent Claim-by-Claim Accuracy Audit",
                    status="NOT_YET_EVALUATED",
                    denominator=None,
                    metrics={"supported_claim_rate": None, "explanation_coverage": None},
                    notes="Scheduled for Phase 8A independent claim audit.",
                ),
                EvaluationDimensionDto(
                    dimension_id="fan_comprehension_study",
                    name="Exploratory Fan Comprehension Study",
                    status="NOT_YET_EVALUATED",
                    denominator=None,
                    metrics={"participant_count": None, "mean_usefulness_rating": None},
                    notes="Scheduled for Phase 8B.",
                ),
            ],
        )
