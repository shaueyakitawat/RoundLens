"""Production grounded explanation orchestration service for Phase 4B."""

from __future__ import annotations

import hashlib
import json
import time
from contextlib import nullcontext
from dataclasses import dataclass

from pydantic import ValidationError

from app.engine.trigger_config import DEFAULT_TRIGGER_CONFIG_FINGERPRINT
from app.schemas.facts import FACT_SCHEMA_VERSION
from app.schemas.insights import InsightQuality, RoundAnalysisResult
from app.schemas.round import Round
from app.schemas.triggers import RoundClassification, TriggerEvaluationStatus

from .cache import FileExplanationCache
from .cache_validation import validate_cached_deliverable
from .cache_models import (
    CachedExplanationRecord,
    CacheKeyComponents,
    compute_cache_key,
    compute_generation_config_digest,
)
from .narrative_renderer import (
    NARRATIVE_RENDERER_VERSION,
    render_production_fallback,
    render_production_narrative_plan,
)
from .narrative_validation import (
    PRODUCTION_VALIDATOR_VERSION,
    validate_production_narrative_plan,
    validate_rendered_production_explanation,
)
from .permissions import (
    PERMISSION_POLICY_VERSION,
    GovernanceAction,
    VerifiedDatasetProvenance,
    bind_provenance_to_evidence,
    compute_analysis_evidence_digest,
    verify_bound_provenance,
)
from .prompts import (
    NARRATIVE_PLAN_SYSTEM_PROMPT,
    PROMPT_VERSION,
    build_llm_input_contract,
    build_narrative_plan_user_prompt,
    sanitize_error_text,
)
from .provider import (
    BaseAiProvider,
    MissingCredentialError,
    PermissionDeniedError,
    ProviderExecutionError,
)
from .schemas import (
    DiagnosticAudit,
    GenerationSource,
    NarrativePlan,
    ProductionDeliveryStatus,
    ProductionExplanationResponse,
    ServiceExecutionMetrics,
    ServiceExecutionResult,
)


@dataclass(frozen=True)
class ExplanationServiceConfig:
    """Explicit runtime configuration for ExplanationService."""

    total_budget_seconds: float = 12.0
    max_retries: int = 1
    deterministic_only: bool = False
    precomputed_model_identifier: str | None = None
    allow_deterministic_fallback: bool = True
    require_public_display_permission: bool = False
    local_runtime_verified_no_egress: bool = False
    temperature: float = 0.0
    fact_schema_version: str = FACT_SCHEMA_VERSION
    prompt_version: str = PROMPT_VERSION
    renderer_version: str = f"{NARRATIVE_RENDERER_VERSION}+{PRODUCTION_VALIDATOR_VERSION}"
    permission_policy_version: str = PERMISSION_POLICY_VERSION


def _explanation_id(round_id: str, suffix: str) -> str:
    digest = hashlib.sha256(f"{round_id}:{suffix}".encode("utf-8")).hexdigest()[:16]
    return f"exp_{digest}"


def _build_narrative_retry_prompt(base_prompt: str, errors: list[str]) -> str:
    bullet_errors = "\n".join(f"- {sanitize_error_text(e)}" for e in errors)
    return (
        "Your previous NarrativePlan failed production validation:\n"
        f"{bullet_errors}\n\n"
        "Regenerate a valid NarrativePlan JSON selecting 2-3 verified non-duplicate fact_ids, "
        "a duplicate-free narrative_order permutation matching selected_fact_ids, compatible "
        "relationship_type and template_id, and all mandatory disambiguating facts.\n\n"
        + base_prompt
    )


class ExplanationService:
    """Production orchestrator enforcing provenance binding, permissions, caching, and bounded AI."""

    def __init__(
        self,
        *,
        provider: BaseAiProvider | None = None,
        cache: FileExplanationCache | None = None,
        config: ExplanationServiceConfig | None = None,
    ) -> None:
        self.provider = provider
        self.cache = cache
        self.config = config or ExplanationServiceConfig()

    def _build_public_response(
        self,
        *,
        analysis: RoundAnalysisResult,
        canonical_round: Round | None,
        bound_provenance: VerifiedDatasetProvenance,
        digest: str,
        headline: str | None,
        explanation: str | None,
        supporting_fact_ids: list[str],
        supporting_event_ids: list[str],
        delivery_status: ProductionDeliveryStatus,
        generation_source: GenerationSource,
        model_identifier: str | None,
        uncertainty_notice: str | None,
        cache_hit: bool,
        cache_key: str | None = None,
    ) -> ProductionExplanationResponse:
        additional_triggers = [
            tr.trigger_type
            for tr in analysis.individual_trigger_results
            if tr.evaluation_status == TriggerEvaluationStatus.TRIGGERED and tr.trigger_type != analysis.primary_trigger
        ]
        # Never expose raw/restricted event references unless publication/event exposure is approved.
        event_pub_decision = verify_bound_provenance(
            bound_provenance,
            match_id=analysis.match_id,
            round_id=analysis.round_id,
            evidence_content_digest=digest,
            action=GovernanceAction.DERIVED_DATA_PUBLICATION,
        )
        safe_event_ids = list(supporting_event_ids) if event_pub_decision.allowed else []
        return ProductionExplanationResponse(
            explanation_id=_explanation_id(analysis.round_id, cache_key or delivery_status.value),
            match_id=analysis.match_id,
            map_id=canonical_round.map_id if canonical_round is not None else analysis.map_id,
            round_id=analysis.round_id,
            round_number=analysis.round_number,
            round_classification=analysis.round_classification,
            primary_trigger=analysis.primary_trigger,
            additional_triggers=additional_triggers,
            insight_quality=analysis.insight_quality,
            headline=headline,
            explanation=explanation,
            supporting_fact_ids=list(supporting_fact_ids),
            supporting_event_ids=safe_event_ids,
            delivery_status=delivery_status,
            generation_source=generation_source,
            model_identifier=model_identifier,
            uncertainty_notice=uncertainty_notice,
            cache_hit=cache_hit,
            schema_version=self.config.fact_schema_version,
            rule_version=analysis.rule_version,
            prompt_version=self.config.prompt_version,
            renderer_version=self.config.renderer_version,
        )

    def _finish(
        self,
        *,
        started_perf: float,
        response: ProductionExplanationResponse,
        metrics: ServiceExecutionMetrics,
        diagnostics: DiagnosticAudit,
        cache_key: str | None = None,
        narrative_plan: NarrativePlan | None = None,
    ) -> ServiceExecutionResult:
        metrics.end_to_end_latency_ms = round((time.perf_counter() - started_perf) * 1000.0, 2)
        return ServiceExecutionResult(
            response=response,
            metrics=metrics,
            diagnostics=diagnostics,
            cache_key=cache_key,
            narrative_plan=narrative_plan,
        )

    def _resolve_terminal_prechecks(
        self,
        *,
        started: float,
        metrics: ServiceExecutionMetrics,
        diagnostics: DiagnosticAudit,
        analysis_result: RoundAnalysisResult,
        canonical_round: Round | None,
        bound_prov: VerifiedDatasetProvenance,
        digest: str,
    ) -> ServiceExecutionResult | None:
        """Return immediate result for blocked, incomplete, normal, indeterminate, or bad-evidence rounds."""
        local_dec = verify_bound_provenance(
            bound_prov,
            match_id=analysis_result.match_id,
            round_id=analysis_result.round_id,
            evidence_content_digest=digest,
            action=GovernanceAction.LOCAL_PROCESSING,
        )
        if not local_dec.allowed:
            diagnostics.sanitized_errors.append(sanitize_error_text(local_dec.reason))
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.BLOCKED_BY_PERMISSION,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=None,
                cache_hit=False,
            )
            return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)

        if self.config.require_public_display_permission:
            pub_dec = verify_bound_provenance(
                bound_prov,
                match_id=analysis_result.match_id,
                round_id=analysis_result.round_id,
                evidence_content_digest=digest,
                action=GovernanceAction.PUBLIC_DISPLAY,
            )
            if not pub_dec.allowed:
                diagnostics.sanitized_errors.append(sanitize_error_text(pub_dec.reason))
                resp = self._build_public_response(
                    analysis=analysis_result,
                    canonical_round=canonical_round,
                    bound_provenance=bound_prov,
                    digest=digest,
                    headline=None,
                    explanation=None,
                    supporting_fact_ids=[],
                    supporting_event_ids=[],
                    delivery_status=ProductionDeliveryStatus.BLOCKED_BY_PERMISSION,
                    generation_source=GenerationSource.NONE,
                    model_identifier=None,
                    uncertainty_notice=None,
                    cache_hit=False,
                )
                return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)

        if (
            canonical_round is None
            or not canonical_round.is_complete
            or not canonical_round.ending_reason
            or not canonical_round.winner_team_id
            or canonical_round.round_id != analysis_result.round_id
            or canonical_round.map_id != analysis_result.map_id
        ):
            diagnostics.sanitized_errors.append(
                "Incomplete round or identity mismatch: requires complete round matching analysis match/map/round ID."
            )
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=None,
                cache_hit=False,
            )
            return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)

        if analysis_result.round_classification == RoundClassification.NORMAL:
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.SILENT_NORMAL_ROUND,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=None,
                cache_hit=False,
            )
            return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)

        if (
            analysis_result.round_classification == RoundClassification.INDETERMINATE
            or analysis_result.insight_quality in {InsightQuality.OUTCOME_ONLY, InsightQuality.INSUFFICIENT_DATA}
        ):
            metrics.abstained = True
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.ABSTAINED,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=None,
                cache_hit=False,
            )
            return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)

        ev_pkg = analysis_result.selected_evidence
        integ = ev_pkg.integrity_summary if ev_pkg is not None else None
        if (
            ev_pkg is None
            or not ev_pkg.selected_facts
            or ev_pkg.round_id != canonical_round.round_id
            or any(f.round_id != canonical_round.round_id for f in ev_pkg.selected_facts)
            or integ is None
            or integ.rejected_fact_count > 0
            or not integ.verified_single_round_scope
            or not integ.verified_no_post_decision_events
            or not integ.verified_no_future_round_references
        ):
            diagnostics.sanitized_errors.append("Selected evidence package failed integrity verification.")
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=None,
                cache_hit=False,
            )
            return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)
        return None

    def _build_cache_key_context(
        self,
        *,
        analysis_result: RoundAnalysisResult,
        canonical_round: Round,
        bound_prov: VerifiedDatasetProvenance,
        digest: str,
        team_labels: dict[str, str] | None,
        player_labels: dict[str, str] | None,
    ) -> tuple[Any, bool, str, CacheKeyComponents, str]:
        contract = build_llm_input_contract(
            analysis_result,
            provenance=bound_prov,
            canonical_round=canonical_round,
            team_labels=team_labels,
            player_labels=player_labels,
        )
        use_deterministic = self.config.deterministic_only or self.provider is None
        preferred_ai_model = (
            str(getattr(self.provider, "model_id", ""))
            if self.provider is not None
            else (self.config.precomputed_model_identifier or "")
        )
        lookup_ai_cache = bool(preferred_ai_model) and (
            not use_deterministic or self.config.precomputed_model_identifier is not None
        )
        cache_model_id = preferred_ai_model if lookup_ai_cache else "deterministic-summary"
        provider_name = (
            str(getattr(self.provider, "provider_name", "gemini"))
            if lookup_ai_cache
            else "deterministic"
        )
        gen_cfg_digest = compute_generation_config_digest(
            provider_name=provider_name,
            model_identifier=cache_model_id,
            temperature=self.config.temperature,
            mode="NARRATIVE_PLAN" if lookup_ai_cache else "DETERMINISTIC_SUMMARY",
            deterministic_only=not lookup_ai_cache,
        )
        fp = getattr(analysis_result, "detector_config_fingerprint", "")
        effective_rule_version = (
            analysis_result.rule_version
            if not fp or fp == DEFAULT_TRIGGER_CONFIG_FINGERPRINT
            else f"{analysis_result.rule_version}#{fp}"
        )
        key_components = CacheKeyComponents(
            dataset_or_source_digest=bound_prov.fixture_sha256 or bound_prov.dataset_identity or digest,
            match_id=analysis_result.match_id,
            round_id=analysis_result.round_id,
            evidence_content_digest=digest,
            fact_schema_version=self.config.fact_schema_version,
            trigger_rule_version=effective_rule_version,
            prompt_version=self.config.prompt_version if lookup_ai_cache else "deterministic",
            narrative_renderer_version=self.config.renderer_version,
            model_identifier=cache_model_id,
            generation_config_digest=gen_cfg_digest,
            permission_policy_version=self.config.permission_policy_version,
        )
        return contract, use_deterministic, cache_model_id, key_components, compute_cache_key(key_components)

    def _read_validated_cache_hit(
        self,
        *,
        started: float,
        metrics: ServiceExecutionMetrics,
        diagnostics: DiagnosticAudit,
        analysis_result: RoundAnalysisResult,
        canonical_round: Round,
        bound_prov: VerifiedDatasetProvenance,
        digest: str,
        contract: Any,
        key_components: CacheKeyComponents,
        cache_key: str,
    ) -> ServiceExecutionResult | None:
        if self.cache is None:
            return None
        metrics.cache_lookup_attempted = True
        lookup = self.cache.read(provenance=bound_prov, key_components=key_components)
        if lookup.status == "PERMISSION_DENIED":
            metrics.cache_read_rejected = True
            diagnostics.sanitized_errors.append(sanitize_error_text(lookup.reason))
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.BLOCKED_BY_PERMISSION,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=None,
                cache_hit=False,
                cache_key=cache_key,
            )
            return self._finish(
                started_perf=started,
                response=resp,
                metrics=metrics,
                diagnostics=diagnostics,
                cache_key=cache_key,
            )
        if lookup.status == "HIT" and lookup.record is not None:
            reval_errs = self._validate_cached_record(
                lookup.record,
                analysis_result=analysis_result,
                contract=contract,
            )
            if reval_errs:
                diagnostics.sanitized_errors.append(
                    f"Cached entry failed runtime revalidation; regenerated ({'; '.join(reval_errs[:2])})."
                )
            else:
                metrics.cache_hit = True
                cached_r = lookup.record.response
                pub_ev_dec = verify_bound_provenance(
                    bound_prov,
                    match_id=analysis_result.match_id,
                    round_id=analysis_result.round_id,
                    evidence_content_digest=digest,
                    action=GovernanceAction.DERIVED_DATA_PUBLICATION,
                )
                safe_ev_ids = list(cached_r.supporting_event_ids) if pub_ev_dec.allowed else []
                clean_cached = cached_r.model_copy(
                    update={"cache_hit": True, "supporting_event_ids": safe_ev_ids}
                )
                return self._finish(
                    started_perf=started,
                    response=clean_cached,
                    metrics=metrics,
                    diagnostics=diagnostics,
                    cache_key=cache_key,
                    narrative_plan=lookup.record.narrative_plan,
                )
        if lookup.status == "CORRUPT_OR_INVALIDATED":
            diagnostics.sanitized_errors.append(sanitize_error_text(lookup.reason))
        return None

    def try_resolve_without_generation(
        self,
        *,
        analysis_result: RoundAnalysisResult,
        canonical_round: Round | None,
        provenance: VerifiedDatasetProvenance,
        team_labels: dict[str, str] | None = None,
        player_labels: dict[str, str] | None = None,
    ) -> ServiceExecutionResult | None:
        """Resolve blocked, incomplete, normal, abstained, or validated cache hits without AI/rate cost."""
        started = time.perf_counter()
        metrics = ServiceExecutionMetrics()
        diagnostics = DiagnosticAudit()
        digest = compute_analysis_evidence_digest(
            analysis_result,
            canonical_round,
            team_labels=team_labels,
            player_labels=player_labels,
        )
        bound_prov = bind_provenance_to_evidence(
            provenance,
            match_id=analysis_result.match_id,
            round_id=analysis_result.round_id,
            evidence_content_digest=digest,
        )
        early = self._resolve_terminal_prechecks(
            started=started,
            metrics=metrics,
            diagnostics=diagnostics,
            analysis_result=analysis_result,
            canonical_round=canonical_round,
            bound_prov=bound_prov,
            digest=digest,
        )
        if early is not None:
            return early
        assert canonical_round is not None
        contract, _, _, key_components, cache_key = self._build_cache_key_context(
            analysis_result=analysis_result,
            canonical_round=canonical_round,
            bound_prov=bound_prov,
            digest=digest,
            team_labels=team_labels,
            player_labels=player_labels,
        )
        return self._read_validated_cache_hit(
            started=started,
            metrics=metrics,
            diagnostics=diagnostics,
            analysis_result=analysis_result,
            canonical_round=canonical_round,
            bound_prov=bound_prov,
            digest=digest,
            contract=contract,
            key_components=key_components,
            cache_key=cache_key,
        )

    def generate_round_explanation(
        self,
        *,
        analysis_result: RoundAnalysisResult,
        canonical_round: Round | None,
        provenance: VerifiedDatasetProvenance,
        team_labels: dict[str, str] | None = None,
        player_labels: dict[str, str] | None = None,
        bypass_cache: bool = False,
        write_cache: bool = True,
        allow_deterministic_fallback_override: bool | None = None,
        max_retries_override: int | None = None,
    ) -> ServiceExecutionResult:
        """Produce a clean, permission-verified production explanation envelope for one round."""
        started = time.perf_counter()
        deadline = time.monotonic() + max(0.05, self.config.total_budget_seconds)
        metrics = ServiceExecutionMetrics()
        diagnostics = DiagnosticAudit()

        # 1. Deterministic evidence digest (covers facts, triggers, labels, completion & outcome)
        digest = compute_analysis_evidence_digest(
            analysis_result,
            canonical_round,
            team_labels=team_labels,
            player_labels=player_labels,
        )
        bound_prov = bind_provenance_to_evidence(
            provenance,
            match_id=analysis_result.match_id,
            round_id=analysis_result.round_id,
            evidence_content_digest=digest,
        )

        early = self._resolve_terminal_prechecks(
            started=started,
            metrics=metrics,
            diagnostics=diagnostics,
            analysis_result=analysis_result,
            canonical_round=canonical_round,
            bound_prov=bound_prov,
            digest=digest,
        )
        if early is not None:
            return early
        assert canonical_round is not None

        # 3. Enforce inference permission upfront whenever AI provider execution is requested
        if not self.config.deterministic_only and self.provider is not None:
            is_ext = getattr(self.provider, "is_external", True)
            inf_action = (
                GovernanceAction.EXTERNAL_MODEL_INFERENCE
                if is_ext
                else GovernanceAction.LOCAL_MODEL_INFERENCE
            )
            endpoint = None if is_ext else getattr(self.provider, "base_url", None)
            inf_dec = verify_bound_provenance(
                bound_prov,
                match_id=analysis_result.match_id,
                round_id=analysis_result.round_id,
                evidence_content_digest=digest,
                action=inf_action,
                local_endpoint_url=endpoint,
                local_runtime_verified_no_egress=self.config.local_runtime_verified_no_egress,
            )
            if not inf_dec.allowed:
                diagnostics.sanitized_errors.append(sanitize_error_text(inf_dec.reason))
                resp = self._build_public_response(
                    analysis=analysis_result,
                    canonical_round=canonical_round,
                    bound_provenance=bound_prov,
                    digest=digest,
                    headline=None,
                    explanation=None,
                    supporting_fact_ids=[],
                    supporting_event_ids=[],
                    delivery_status=ProductionDeliveryStatus.BLOCKED_BY_PERMISSION,
                    generation_source=GenerationSource.NONE,
                    model_identifier=None,
                    uncertainty_notice=None,
                    cache_hit=False,
                )
                return self._finish(started_perf=started, response=resp, metrics=metrics, diagnostics=diagnostics)

        # 8. Build grounded input contract and 11-dimension cache key
        contract, use_deterministic, cache_model_id, key_components, cache_key = self._build_cache_key_context(
            analysis_result=analysis_result,
            canonical_round=canonical_round,
            bound_prov=bound_prov,
            digest=digest,
            team_labels=team_labels,
            player_labels=player_labels,
        )

        # 9. Versioned cache lookup & per-key synchronized generation (Section 4D)
        lock_ctx = (
            self.cache.key_lock(cache_key)
            if (self.cache is not None and not bypass_cache)
            else nullcontext()
        )
        with lock_ctx:
            return self._execute_cached_or_generate(
                started=started,
                deadline=deadline,
                metrics=metrics,
                diagnostics=diagnostics,
                analysis_result=analysis_result,
                canonical_round=canonical_round,
                bound_prov=bound_prov,
                digest=digest,
                contract=contract,
                use_deterministic=use_deterministic,
                cache_model_id=cache_model_id,
                key_components=key_components,
                cache_key=cache_key,
                bypass_cache=bypass_cache,
                write_cache=write_cache,
                allow_deterministic_fallback_override=allow_deterministic_fallback_override,
                max_retries_override=max_retries_override,
            )

    def _validate_cached_record(
        self,
        record: CachedExplanationRecord,
        *,
        analysis_result: RoundAnalysisResult,
        contract: Any,
    ) -> list[str]:
        """Revalidate cached NarrativePlan and deliverable prose against current round contract."""
        return validate_cached_deliverable(record, analysis_result, contract)

    def _execute_cached_or_generate(
        self,
        *,
        started: float,
        deadline: float,
        metrics: ServiceExecutionMetrics,
        diagnostics: DiagnosticAudit,
        analysis_result: RoundAnalysisResult,
        canonical_round: Round,
        bound_prov: VerifiedDatasetProvenance,
        digest: str,
        contract: Any,
        use_deterministic: bool,
        cache_model_id: str,
        key_components: CacheKeyComponents,
        cache_key: str,
        bypass_cache: bool = False,
        write_cache: bool = True,
        allow_deterministic_fallback_override: bool | None = None,
        max_retries_override: int | None = None,
    ) -> ServiceExecutionResult:
        if not bypass_cache:
            hit_res = self._read_validated_cache_hit(
                started=started,
                metrics=metrics,
                diagnostics=diagnostics,
                analysis_result=analysis_result,
                canonical_round=canonical_round,
                bound_prov=bound_prov,
                digest=digest,
                contract=contract,
                key_components=key_components,
                cache_key=cache_key,
            )
            if hit_res is not None:
                return hit_res

        # 10. Pure deterministic path (when deterministic_only or provider unset)
        if use_deterministic:
            r_start = time.perf_counter()
            fb = render_production_fallback(contract)
            metrics.rendering_latency_ms = round((time.perf_counter() - r_start) * 1000.0, 2)
            if fb.headline and fb.explanation and not fb.validation_errors:
                resp = self._build_public_response(
                    analysis=analysis_result,
                    canonical_round=canonical_round,
                    bound_provenance=bound_prov,
                    digest=digest,
                    headline=fb.headline,
                    explanation=fb.explanation,
                    supporting_fact_ids=fb.supporting_fact_ids,
                    supporting_event_ids=fb.supporting_event_ids,
                    delivery_status=ProductionDeliveryStatus.READY,
                    generation_source=GenerationSource.DETERMINISTIC_SUMMARY,
                    model_identifier=None,
                    uncertainty_notice=fb.uncertainty_notice,
                    cache_hit=False,
                    cache_key=cache_key,
                )
                if self.cache is not None and key_components.model_identifier == "deterministic-summary":
                    ok_w, _, _ = self.cache.write(
                        provenance=bound_prov,
                        key_components=key_components,
                        response=resp,
                    )
                    metrics.cache_written = ok_w
                return self._finish(
                    started_perf=started,
                    response=resp,
                    metrics=metrics,
                    diagnostics=diagnostics,
                    cache_key=cache_key,
                )
            metrics.abstained = True
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.ABSTAINED,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=fb.uncertainty_notice,
                cache_hit=False,
                cache_key=cache_key,
            )
            return self._finish(
                started_perf=started,
                response=resp,
                metrics=metrics,
                diagnostics=diagnostics,
                cache_key=cache_key,
            )

        # 11. Bounded NarrativePlan generation (at most 1 retry, transient/validation only, under deadline)
        assert self.provider is not None
        effective_retries = (
            self.config.max_retries
            if max_retries_override is None
            else max(0, max_retries_override)
        )
        max_attempts = 1 + min(1, max(0, effective_retries))
        base_user_prompt = build_narrative_plan_user_prompt(contract)
        prompt = base_user_prompt

        for attempt in range(1, max_attempts + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                diagnostics.sanitized_errors.append(
                    f"Overall request budget ({self.config.total_budget_seconds:.2f}s) exhausted."
                )
                break

            metrics.attempts = attempt
            metrics.retried = attempt > 1
            metrics.provider_request_count += 1
            try:
                p_res = self.provider.generate_structured(
                    system_prompt=NARRATIVE_PLAN_SYSTEM_PROMPT,
                    user_prompt=prompt,
                    response_schema=NarrativePlan,
                )
            except PermissionDeniedError as exc:
                diagnostics.sanitized_errors.append(sanitize_error_text(str(exc)))
                resp = self._build_public_response(
                    analysis=analysis_result,
                    canonical_round=canonical_round,
                    bound_provenance=bound_prov,
                    digest=digest,
                    headline=None,
                    explanation=None,
                    supporting_fact_ids=[],
                    supporting_event_ids=[],
                    delivery_status=ProductionDeliveryStatus.BLOCKED_BY_PERMISSION,
                    generation_source=GenerationSource.NONE,
                    model_identifier=None,
                    uncertainty_notice=None,
                    cache_hit=False,
                    cache_key=cache_key,
                )
                return self._finish(
                    started_perf=started,
                    response=resp,
                    metrics=metrics,
                    diagnostics=diagnostics,
                    cache_key=cache_key,
                )
            except MissingCredentialError as exc:
                diagnostics.sanitized_errors.append(sanitize_error_text(str(exc)))
                break
            except ProviderExecutionError as exc:
                cat = getattr(exc, "error_category", "unavailable")
                diagnostics.sanitized_errors.append(f"[{cat}] {sanitize_error_text(str(exc))}")
                if not exc.is_retryable:
                    break
                if attempt < max_attempts and time.monotonic() < deadline - 0.1:
                    continue
                break

            metrics.provider_latency_ms = round(metrics.provider_latency_ms + p_res.latency_ms, 2)
            metrics.input_tokens += p_res.input_tokens or 0
            metrics.output_tokens += p_res.output_tokens or 0
            metrics.thoughts_tokens += p_res.thoughts_tokens or 0
            metrics.total_tokens += p_res.total_tokens or (
                (p_res.input_tokens or 0) + (p_res.output_tokens or 0) + (p_res.thoughts_tokens or 0)
            )

            # Parse structured NarrativePlan
            v_start = time.perf_counter()
            raw_obj = p_res.parsed_json
            if raw_obj is None and p_res.raw_text:
                try:
                    loaded = json.loads(p_res.raw_text)
                    if isinstance(loaded, dict):
                        raw_obj = loaded
                except json.JSONDecodeError:
                    raw_obj = None

            if raw_obj is None:
                metrics.rejected_response_count += 1
                err_msg = ["Provider response did not parse into valid JSON object."]
                diagnostics.sanitized_errors.extend(err_msg)
                diagnostics.rejected_outputs.append({"attempt": attempt, "errors": err_msg})
                metrics.validation_latency_ms = round(
                    metrics.validation_latency_ms + (time.perf_counter() - v_start) * 1000.0, 2
                )
                if attempt < max_attempts and time.monotonic() < deadline - 0.1:
                    prompt = _build_narrative_retry_prompt(base_user_prompt, err_msg)
                    continue
                break

            try:
                plan = NarrativePlan.model_validate(raw_obj)
            except ValidationError as exc:
                metrics.rejected_response_count += 1
                err_msg = [f"NarrativePlan schema validation failed: {sanitize_error_text(str(exc))}"]
                diagnostics.sanitized_errors.extend(err_msg)
                diagnostics.rejected_outputs.append({"attempt": attempt, "errors": err_msg})
                metrics.validation_latency_ms = round(
                    metrics.validation_latency_ms + (time.perf_counter() - v_start) * 1000.0, 2
                )
                if attempt < max_attempts and time.monotonic() < deadline - 0.1:
                    prompt = _build_narrative_retry_prompt(base_user_prompt, err_msg)
                    continue
                break

            # Strict production plan validation + rendering + post-render checks
            r_start = time.perf_counter()
            rendered = render_production_narrative_plan(plan, contract)
            metrics.rendering_latency_ms = round(
                metrics.rendering_latency_ms + (time.perf_counter() - r_start) * 1000.0, 2
            )
            metrics.validation_latency_ms = round(
                metrics.validation_latency_ms + (time.perf_counter() - v_start) * 1000.0, 2
            )

            if rendered.validation_errors:
                metrics.rejected_response_count += 1
                diagnostics.sanitized_errors.extend(rendered.validation_errors)
                diagnostics.rejected_outputs.append(
                    {"attempt": attempt, "errors": list(rendered.validation_errors)}
                )
                if attempt < max_attempts and time.monotonic() < deadline - 0.1:
                    prompt = _build_narrative_retry_prompt(base_user_prompt, rendered.validation_errors)
                    continue
                break

            if plan.abstained or rendered.abstained:
                metrics.abstained = True
                resp = self._build_public_response(
                    analysis=analysis_result,
                    canonical_round=canonical_round,
                    bound_provenance=bound_prov,
                    digest=digest,
                    headline=None,
                    explanation=None,
                    supporting_fact_ids=[],
                    supporting_event_ids=[],
                    delivery_status=ProductionDeliveryStatus.ABSTAINED,
                    generation_source=GenerationSource.NONE,
                    model_identifier=None,
                    uncertainty_notice=rendered.uncertainty_notice,
                    cache_hit=False,
                    cache_key=cache_key,
                )
                return self._finish(
                    started_perf=started,
                    response=resp,
                    metrics=metrics,
                    diagnostics=diagnostics,
                    cache_key=cache_key,
                    narrative_plan=plan,
                )

            # Valid AI NarrativePlan rendered & post-validated cleanly
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=rendered.headline,
                explanation=rendered.explanation,
                supporting_fact_ids=rendered.supporting_fact_ids,
                supporting_event_ids=rendered.supporting_event_ids,
                delivery_status=ProductionDeliveryStatus.READY,
                generation_source=GenerationSource.AI_NARRATIVE_PLAN,
                model_identifier=str(getattr(self.provider, "model_id", cache_model_id)),
                uncertainty_notice=rendered.uncertainty_notice,
                cache_hit=False,
                cache_key=cache_key,
            )
            if self.cache is not None and write_cache:
                ok_w, _, _ = self.cache.write(
                    provenance=bound_prov,
                    key_components=key_components,
                    response=resp,
                    narrative_plan=plan,
                )
                metrics.cache_written = ok_w
            return self._finish(
                started_perf=started,
                response=resp,
                metrics=metrics,
                diagnostics=diagnostics,
                cache_key=cache_key,
                narrative_plan=plan,
            )

        # 12. Deterministic fallback when AI failed/timed out/rejected after bounded attempts
        allow_fb = (
            self.config.allow_deterministic_fallback
            if allow_deterministic_fallback_override is None
            else allow_deterministic_fallback_override
        )
        if allow_fb:
            r_start = time.perf_counter()
            fb = render_production_fallback(contract)
            metrics.rendering_latency_ms = round(
                metrics.rendering_latency_ms + (time.perf_counter() - r_start) * 1000.0, 2
            )
            metrics.fallback_used = True
            if fb.headline and fb.explanation and not fb.validation_errors:
                resp = self._build_public_response(
                    analysis=analysis_result,
                    canonical_round=canonical_round,
                    bound_provenance=bound_prov,
                    digest=digest,
                    headline=fb.headline,
                    explanation=fb.explanation,
                    supporting_fact_ids=fb.supporting_fact_ids,
                    supporting_event_ids=fb.supporting_event_ids,
                    delivery_status=ProductionDeliveryStatus.READY,
                    generation_source=GenerationSource.DETERMINISTIC_SUMMARY,
                    model_identifier=None,
                    uncertainty_notice=fb.uncertainty_notice,
                    cache_hit=False,
                    cache_key=cache_key,
                )
                return self._finish(
                    started_perf=started,
                    response=resp,
                    metrics=metrics,
                    diagnostics=diagnostics,
                    cache_key=cache_key,
                )
            metrics.abstained = True
            resp = self._build_public_response(
                analysis=analysis_result,
                canonical_round=canonical_round,
                bound_provenance=bound_prov,
                digest=digest,
                headline=None,
                explanation=None,
                supporting_fact_ids=[],
                supporting_event_ids=[],
                delivery_status=ProductionDeliveryStatus.ABSTAINED,
                generation_source=GenerationSource.NONE,
                model_identifier=None,
                uncertainty_notice=fb.uncertainty_notice,
                cache_hit=False,
                cache_key=cache_key,
            )
            return self._finish(
                started_perf=started,
                response=resp,
                metrics=metrics,
                diagnostics=diagnostics,
                cache_key=cache_key,
            )

        resp = self._build_public_response(
            analysis=analysis_result,
            canonical_round=canonical_round,
            bound_provenance=bound_prov,
            digest=digest,
            headline=None,
            explanation=None,
            supporting_fact_ids=[],
            supporting_event_ids=[],
            delivery_status=ProductionDeliveryStatus.UNAVAILABLE,
            generation_source=GenerationSource.NONE,
            model_identifier=None,
            uncertainty_notice=None,
            cache_hit=False,
            cache_key=cache_key,
        )
        return self._finish(
            started_perf=started,
            response=resp,
            metrics=metrics,
            diagnostics=diagnostics,
            cache_key=cache_key,
        )
