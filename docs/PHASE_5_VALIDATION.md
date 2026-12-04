# Phase 5 — Synthetic backend validation

**Status: synthetic backend acceptance passed; overall professional product gate remains blocked**, 2026-12-04. Phase 5's inherited implementation is reused. The public registry contains only checksum-verified, explicitly labelled synthetic fixtures. This does not establish the master specification's real professional replay or professional explanation-value gate. See [DATA_PERMISSIONS.md](./DATA_PERMISSIONS.md).

## Scope and fixes

The backend provides the typed routes in [API_CONTRACT.md](./API_CONTRACT.md), a single-map-per-match synthetic repository, chronological replay state and precomputed explanations. During this validation, safe defaults were added for event cursor and playback context; request bodies are read incrementally with a size bound; and concurrency slots remain occupied until timed-out workers actually finish. Cache and artifact validation now verifies the evidence, key, versions, structured plan, and reproduced narrative text. Invalid entries fall back without presenting fallback text as model-generated. The evaluation endpoint records the actual last local test run, not invented held-out metrics.

Runtime generation is disabled by default. Provider calls are not needed to import existing artifacts; no Gemini key was present in the fresh-cache server environment. Existing synthesis reports describe earlier runs and should not be confused with this validation.

## Executed validation

- `.venv/bin/pytest -q`: **76 passed in 10.96s** on Python 3.14.4. The API tests include normal silence, outcome-only abstention, active-round suppression, permission isolation, CORS, oversized bodies, rate/concurrency limits, invalid map requests, single-map enforcement, and artifact/cache tampering.
- `.venv/bin/python -m pip check`: **No broken requirements found** (earlier validation of the same environment).
- `.venv/bin/python backend/scripts/validate_phase5_http.py`: launched and stopped an actual local Uvicorn server with a temporary empty cache, runtime generation disabled and `GEMINI_API_KEY` removed. Both fixture registries loaded: nine synthetic entries, including the ten-round exhibition and eight separate scenarios. **11 artifacts imported, 0 rejected**; a normal round was silent, outcome-only abstained, and an upset returned a cached `AI_NARRATIVE_PLAN`. All required routes, navigation, incremental events and active/completed flows responded successfully; an oversized chunked request returned 413 and a restricted match lookup returned 403. The single measured cached explanation request took **4.38 ms** locally; this is not a deployment latency benchmark.
- Provider requests during the fresh-cache verification: **0**. The integration test checks that the disabled service has no provider. Historical precompute reports contain earlier synthetic-provider requests.
- Corruption tests: altered artifact prose (including a recomputed manifest checksum), a missing AI plan, and an invalid cache key were rejected; a modified cached explanation and a corrupt cache file returned labelled deterministic fallbacks. A manifest checksum alone is not proof of authenticity; this validation checks consistency with the server-owned dataset and deterministic rendering.

## Acceptance and limitations

| Criterion | Status | Evidence or limitation |
|---|---|---|
| Existing and new tests | PASSED | 76 tests in the local run. |
| Real Uvicorn HTTP and all required endpoints | PASSED | Synthetic, local HTTP verification script. |
| Fresh cache, no Gemini key, generation disabled | PASSED | 11 imported artifacts; nine synthetic datasets; zero provider calls. |
| Normal silence, outcome-only abstention, active-round suppression | PASSED | HTTP and integration tests. Playback context is client-supplied; the frontend must enforce timing and cancel stale responses. |
| Restricted data and secrets | PARTIALLY COMPLETED | Only verified synthetic fixtures registered; restricted ID and arbitrary payload checks pass. This is not an independent security audit. |
| Public-safe documentation and evaluation | PASSED for synthetic backend | API contract, dataset and status docs; held-out and fan metrics remain unmeasured. |
| Professional replay and professional AI value | BLOCKED / NOT TESTED | Public/derived rights remain unresolved; external inference is denied pending data-owner permission, and a verified non-forwarding local runtime is not established. |
| Frontend, spectator end-to-end, deployment | NOT TESTED | Later phases; no frontend work was started here. |

For local operation use `.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`. The complete typed schema is at `/openapi.json`; [API_CONTRACT.md](./API_CONTRACT.md) documents client behavior. Source labels, artifacts and demo limitations are described in [DEMO_DATASET.md](./DEMO_DATASET.md).

The synthetic API contract can inform Phase 6 planning, but readiness for the master product gate requires a permitted professional source, permitted evidence display/inference, and a grounded professional-round value assessment. Do not transmit restricted evidence externally or represent synthetic evaluation as professional validation.
