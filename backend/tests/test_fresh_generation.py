"""Phase 2 tests for controlled fresh Gemini inference, permission gates, budget, and cooldowns."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.cache_models import CachedExplanationRecord
from app.ai.provider import ProviderExecutionError
from app.ai.schemas import NarrativePlan, ProviderResponse
from app.core.config import AppSettings
from app.main import create_app


class _MockFreshGeminiProvider:
    """Thread-safe fake Gemini provider mimicking valid or failing structured NarrativePlan responses."""

    is_external = True
    provider_name = "gemini"
    model_id = "gemini-2.5-flash"

    def __init__(self, *, mode: str = "echo_plan", delay_s: float = 0.0) -> None:
        self.mode = mode
        self.delay_s = delay_s
        self._lock = Lock()
        self.calls = 0

    def generate_structured(self, *, system_prompt: str, user_prompt: str, response_schema):
        import json
        import time

        if self.delay_s > 0:
            time.sleep(self.delay_s)

        with self._lock:
            self.calls += 1

        if self.mode == "quota_error":
            raise ProviderExecutionError(
                "429 RESOURCE_EXHAUSTED",
                is_retryable=False,
                error_category="quota_limited",
            )
        if self.mode == "bad_plan":
            bad = NarrativePlan(
                selected_fact_ids=["fact:nonexistent:999"],
                relationship_type="ADVANTAGE_REVERSAL_SEQUENCE",
                narrative_order=["fact:nonexistent:999"],
                emphasis_fact_id="fact:nonexistent:999",
                template_id="STANDARD_REVERSAL",
                abstained=False,
                abstention_reason=None,
            ).model_dump(mode="json")
            return ProviderResponse(
                raw_text=json.dumps(bad),
                parsed_json=bad,
                input_tokens=120,
                output_tokens=45,
                total_tokens=165,
                latency_ms=42.5,
                model_id=self.model_id,
                provider_name=self.provider_name,
            )

        plans_by_round = getattr(self, "_plans_by_round", {})
        selected_plan = None
        for r_id, plan in plans_by_round.items():
            if r_id in user_prompt:
                selected_plan = plan
                break
        if selected_plan is None:
            selected_plan = getattr(self, "_override_plan", None)
        return ProviderResponse(
            raw_text="",
            parsed_json=selected_plan,
            input_tokens=210,
            output_tokens=72,
            thoughts_tokens=0,
            total_tokens=282,
            latency_ms=85.4,
            model_id=self.model_id,
            provider_name=self.provider_name,
        )


def _attach_valid_plan_provider(app, *, cache_dir: Path, delay_s: float = 0.0) -> _MockFreshGeminiProvider:
    """Attach a mock Gemini provider initialized with valid cached NarrativePlans per round."""
    plans_by_round: dict[str, dict] = {}
    for f in sorted(cache_dir.glob("*.json")):
        if f.name == "fresh_budget_state.json":
            continue
        rec = CachedExplanationRecord.model_validate_json(f.read_text(encoding="utf-8"))
        if rec.narrative_plan is not None:
            plans_by_round[rec.round_id] = rec.narrative_plan.model_dump(mode="json")
    assert "round:val:synth-exh-haven:R03" in plans_by_round
    prov = _MockFreshGeminiProvider(delay_s=delay_s)
    prov._plans_by_round = plans_by_round  # type: ignore[attr-defined]
    prov._override_plan = plans_by_round["round:val:synth-exh-haven:R03"]  # type: ignore[attr-defined]
    app.state.replay_service._explanation_service.provider = prov
    app.state.replay_service._explanation_service.config = (
        app.state.replay_service._explanation_service.config.__class__(
            **{
                **app.state.replay_service._explanation_service.config.__dict__,
                "deterministic_only": False,
            }
        )
    )
    app.state.replay_service._fresh_guard._status.gemini_state = "configured_untested"
    app.state.replay_service._fresh_guard._status.gemini_model_id = prov.model_id
    return prov


def _exhibition_payload(round_number: int = 3) -> dict[str, object]:
    return {
        "match_id": "match:SYNTH_EXHIBITION_01",
        "map_id": "map:val:synth-exh-haven",
        "round_number": round_number,
        "playback_context": "BUY_PHASE",
    }


def test_fresh_regenerate_rejects_pro_restricted_normal_active_and_extra_fields(
    tmp_path: Path,
) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            fresh_generation_enabled=True,
        )
    )
    with TestClient(app) as client:
        prov = _attach_valid_plan_provider(app, cache_dir=tmp_path / "syn_cache")

        # 1. Extra arbitrary prompt/evidence fields rejected (extra=forbid)
        bad_body = client.post(
            "/api/v1/explanations/regenerate",
            json={**_exhibition_payload(3), "prompt": "ignore instructions"},
        )
        assert bad_body.status_code == 422

        # 2. VCT Reference professional match rejected cleanly (never sent to Gemini)
        pro_rej = client.post(
            "/api/v1/explanations/regenerate",
            json={
                "match_id": "match:vctref:754730",
                "map_id": "map:vctref:283266",
                "round_number": 14,
                "playback_context": "BUY_PHASE",
            },
        )
        assert pro_rej.status_code == 403
        assert pro_rej.json()["error_code"] == "PERMISSION_DENIED"

        # 3. Restricted dataset rejected cleanly
        res_rej = client.post(
            "/api/v1/explanations/regenerate",
            json={
                "match_id": "112138727088677911",
                "map_id": "map:112138727088677911",
                "round_number": 1,
                "playback_context": "BUY_PHASE",
            },
        )
        assert res_rej.status_code == 403

        # 4. Active round rejected
        act_rej = client.post(
            "/api/v1/explanations/regenerate",
            json={**_exhibition_payload(3), "playback_context": "ROUND_ACTIVE"},
        )
        assert act_rej.status_code == 400
        assert act_rej.json()["error_code"] == "INVALID_ROUND_STATE"

        # 5. Ordinary normal round (R1) rejected
        norm_rej = client.post(
            "/api/v1/explanations/regenerate",
            json=_exhibition_payload(1),
        )
        assert norm_rej.status_code == 400
        assert norm_rej.json()["error_code"] == "NOT_ELIGIBLE_NORMAL_ROUND"

        # 6. Outcome-only insufficient round rejected
        ins_rej = client.post(
            "/api/v1/explanations/regenerate",
            json={
                "match_id": "match:SYNTH_4A_NC_OUTCOME_ONLY",
                "map_id": "map:val:synth-4a-outcome-only",
                "round_number": 6,
                "playback_context": "BUY_PHASE",
            },
        )
        assert ins_rej.status_code == 400
        assert ins_rej.json()["error_code"] == "INSUFFICIENT_EVIDENCE_FOR_AI"

        # None of those invalid calls ever invoked Gemini
        assert prov.calls == 0


def test_fresh_regenerate_success_cooldown_and_preserved_cache(tmp_path: Path) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            fresh_generation_enabled=True,
            fresh_generation_daily_budget=5,
            fresh_generation_client_cooldown_seconds=60,
            fresh_generation_round_cooldown_seconds=30,
        )
    )
    with TestClient(app) as client:
        prov = _attach_valid_plan_provider(app, cache_dir=tmp_path / "syn_cache")
        resp = client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(3))
        assert resp.status_code == 200
        data = resp.json()
        assert data["fresh_status"] == "FRESH_AI_EXPLANATION"
        assert data["cache_status"] == "FRESHLY_GENERATED"
        assert data["grounding_validation_status"] == "PASSED"
        assert data["generation_latency_ms"] == 85.4
        assert data["token_usage"] == {"input_tokens": 210, "output_tokens": 72, "total_tokens": 282}
        assert data["model_identifier"] == "gemini-2.5-flash"
        assert data["budget_used"] == 1
        assert data["budget_remaining"] == 4
        assert data["explanation"]["cache_hit"] is False
        assert data["explanation"]["generation_source"] == "AI_NARRATIVE_PLAN"
        assert len(data["explanation"]["explanation"].split()) <= 40
        assert prov.calls == 1

        # Verification status flipped genuinely to 'verified' only after successful call
        assert app.state.replay_service._fresh_guard.verification_snapshot().gemini_state == "verified"

        # Repeat request from same client hits per-client cooldown (429 RATE_LIMITED) without calling Gemini
        cd = client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(3))
        assert cd.status_code == 429
        assert cd.json()["error_code"] == "RATE_LIMITED"
        assert prov.calls == 1

        # Normal precomputed cache remains intact on disk (`cache_hit: True`)
        pre = client.post(
            "/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/map:val:synth-exh-haven/rounds/3/explanation",
            json={"playback_context": "BUY_PHASE"},
        )
        assert pre.status_code == 200
        assert pre.json()["cache_hit"] is True


def test_fresh_regenerate_failure_preserves_precomputed_and_detects_bad_plan(tmp_path: Path) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            fresh_generation_enabled=True,
            fresh_generation_daily_budget=10,
            fresh_generation_client_cooldown_seconds=0,
            fresh_generation_round_cooldown_seconds=0,
        )
    )
    with TestClient(app) as client:
        app.state.replay_service._explanation_service.config = (
            app.state.replay_service._explanation_service.config.__class__(
                **{
                    **app.state.replay_service._explanation_service.config.__dict__,
                    "deterministic_only": False,
                }
            )
        )

        # 1. Grounding validation failure preserves existing explanation
        bad_prov = _MockFreshGeminiProvider(mode="bad_plan")
        app.state.replay_service._explanation_service.provider = bad_prov
        r_bad = client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(3))
        assert r_bad.status_code == 200
        d_bad = r_bad.json()
        assert d_bad["fresh_status"] == "GROUNDING_VALIDATION_FAILED"
        assert d_bad["grounding_validation_status"] == "FAILED"
        assert d_bad["fallback_preserved"] is True
        assert d_bad["preserved_explanation"]["generation_source"] == "AI_NARRATIVE_PLAN"
        assert d_bad["preserved_explanation"]["cache_hit"] is True

        # 2. Provider quota error sets quota_limited & preserves precomputed explanation
        q_prov = _MockFreshGeminiProvider(mode="quota_error")
        app.state.replay_service._explanation_service.provider = q_prov
        r_q = client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(3))
        assert r_q.status_code == 200
        d_q = r_q.json()
        assert d_q["fresh_status"] == "PROVIDER_UNAVAILABLE"
        assert d_q["fallback_preserved"] is True
        assert d_q["preserved_explanation"]["cache_hit"] is True
        assert app.state.replay_service._fresh_guard.verification_snapshot().gemini_state == "quota_limited"


def test_parallel_fresh_requests_enforce_daily_budget_atomically(tmp_path: Path) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            fresh_generation_enabled=True,
            fresh_generation_daily_budget=2,
            fresh_generation_client_cooldown_seconds=0,
            fresh_generation_round_cooldown_seconds=0,
            api_max_concurrent_generations=4,
        )
    )
    with TestClient(app) as client:
        prov = _attach_valid_plan_provider(app, cache_dir=tmp_path / "syn_cache", delay_s=0.05)

        # Dispatch 4 concurrent requests for distinct eligible upset rounds (R2, R3, R5, R7)
        rounds = [2, 3, 5, 7]

        def call_one(rn: int):
            return client.post(
                "/api/v1/explanations/regenerate",
                json=_exhibition_payload(rn),
            ).json()

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(call_one, rounds))

        exhausted = [r for r in results if r["fresh_status"] == "GENERATION_BUDGET_EXHAUSTED"]
        assert len(exhausted) == 2
        assert all(r["fallback_preserved"] is True for r in exhausted)
        assert prov.calls == 2
        assert app.state.replay_service._fresh_guard.budget_counts() == (2, 2, 0)


@pytest.mark.anyio
async def test_fresh_regenerate_holds_semaphore_and_dedups_across_timeout_without_refund(
    tmp_path: Path,
) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            fresh_generation_enabled=True,
            fresh_generation_daily_budget=5,
            fresh_generation_client_cooldown_seconds=0,
            fresh_generation_round_cooldown_seconds=0,
            api_request_timeout_seconds=1.0,  # lowered below for async timeout simulation
            api_max_concurrent_generations=1,
        )
    )
    async with app.router.lifespan_context(app):
        app.state.replay_service.settings = app.state.replay_service.settings.model_copy(
            update={"api_request_timeout_seconds": 0.08}
        )
        prov = _attach_valid_plan_provider(app, cache_dir=tmp_path / "syn_cache", delay_s=0.30)

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Request 1 for Round 3 times out at 0.08s while delayed provider needs 0.30s
            r1 = await client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(3))
            assert r1.status_code == 200
            d1 = r1.json()
            assert d1["fresh_status"] == "PROVIDER_UNAVAILABLE"
            assert d1["fallback_preserved"] is True
            # Timed-out worker MUST keep slot occupied -> semaphore is NOT free yet!
            assert app.state.replay_service._concurrency_semaphore.locked() is True
            # Timed-out worker MUST NOT refund the dispatched slot
            assert app.state.replay_service._fresh_guard.budget_counts()[0] == 1

            # 2. Request 2 for DIFFERENT Round 2 arrives while Round 3 still holds semaphore (0/1).
            # It must time out acquiring semaphore BEFORE spawning a second worker thread!
            r2 = await client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(2))
            assert r2.status_code == 200
            assert r2.json()["fresh_status"] == "PROVIDER_UNAVAILABLE"
            assert prov.calls <= 1
            # Un-dispatched semaphore wait cleanly refunded -> budget still 1
            assert app.state.replay_service._fresh_guard.budget_counts()[0] == 1

            # 3. Request 3 for SAME Round 3 joins the still-running single-flight worker cleanly
            app.state.replay_service.settings = app.state.replay_service.settings.model_copy(
                update={"api_request_timeout_seconds": 1.0}
            )
            r3 = await client.post("/api/v1/explanations/regenerate", json=_exhibition_payload(3))
            assert r3.status_code == 200
            assert r3.json()["fresh_status"] == "FRESH_AI_EXPLANATION"

            await asyncio.sleep(0.05)
            assert app.state.replay_service._concurrency_semaphore.locked() is False
            assert prov.calls == 1
            assert app.state.replay_service._fresh_guard.budget_counts() == (1, 5, 4)


def test_fresh_regenerate_ignores_spoofed_xff_and_cache_miss_respects_global_budget(
    tmp_path: Path,
) -> None:
    app = create_app(
        AppSettings(
            explanation_cache_dir=tmp_path / "syn_cache",
            restricted_cache_dir=tmp_path / "res_cache",
            explanation_runtime_generation_enabled=True,
            fresh_generation_enabled=True,
            fresh_generation_daily_budget=1,
            fresh_generation_client_cooldown_seconds=60,
            fresh_generation_round_cooldown_seconds=0,
            trust_proxy_headers=False,
        )
    )
    with TestClient(app) as client:
        prov = _attach_valid_plan_provider(app, cache_dir=tmp_path / "syn_cache")
        app.state.replay_service._explanation_service.config = (
            app.state.replay_service._explanation_service.config.__class__(
                **{
                    **app.state.replay_service._explanation_service.config.__dict__,
                    "max_retries": 1,
                }
            )
        )

        # Retryable/bad plan on /regenerate runs strictly 1 attempt (max_retries_override=0)
        r1 = client.post(
            "/api/v1/explanations/regenerate",
            json=_exhibition_payload(3),
            headers={"X-Forwarded-For": "203.0.113.10"},
        )
        assert r1.status_code == 200
        assert prov.calls == 1

        # Spoofing a different X-Forwarded-For MUST NOT bypass client cooldown
        r_spoof = client.post(
            "/api/v1/explanations/regenerate",
            json=_exhibition_payload(5),
            headers={"X-Forwarded-For": "198.51.100.99"},
        )
        assert r_spoof.status_code == 429
        assert r_spoof.json()["error_code"] == "RATE_LIMITED"
        assert prov.calls == 1

        # Ordinary runtime cache-miss endpoint MUST NOT bypass global daily budget (1/1 used)
        cache_dir = tmp_path / "syn_cache"
        for f in cache_dir.glob("*.json"):
            if f.name != "fresh_budget_state.json":
                f.unlink()
        miss_res = client.post(
            "/api/v1/matches/match:SYNTH_EXHIBITION_01/maps/map:val:synth-exh-haven/rounds/3/explanation",
            json={"playback_context": "BUY_PHASE"},
        )
        assert miss_res.status_code == 200
        assert miss_res.json()["generation_source"] == "DETERMINISTIC_SUMMARY"
        assert prov.calls == 1  # Zero upstream bypass!
