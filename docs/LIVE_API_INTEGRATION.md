# RoundLens — Live API Integration & Data Governance Architecture

**Branch:** `enhancement/evaluator-experience`  
**Rollback Baseline (`main`):** `4b75475f12466be7862270fcd38be7e0991a41cf`  
**Last Verified:** 2026-12-05

---

## 1. Overview

RoundLens integrates three clearly separated data and inference capabilities without violating dataset governance or telemetry honesty:

1. **Controlled Fresh Gemini Inference (`POST /api/v1/explanations/regenerate`):** Allows evaluators to trigger genuine `gemini-2.5-flash` structured narrative planning on eligible synthetic upset rounds while preserving precomputed fallbacks and enforcing strict budget, cooldown, and validation bounds.
2. **GRID Open Access Match Discovery (`GET /api/v1/round-review/grid-matches`):** Retrieves read-only professional VALORANT series metadata (`Central Data GraphQL`) inside **Explore** **only when explicitly authorized via `GRID_DISCOVERY_ENABLED=true`** (defaults to **`false`** pending confirmed GRID Open Access public-redistribution clearance). Series link to local reviews only through explicitly verified cross-provider series IDs with tournament/date cross-checks (`review_available: false` and `"Round-level evidence unavailable"` otherwise).
3. **Expanded VCT Reference Champions 2026 Playoff Coverage (`GET /api/v1/round-review/matches`):** Serves **4 checksum-pinned maps (`102` completed rounds)** from VALORANT Champions 2026 Playoffs under strict deterministic `DETERMINISTIC_SUMMARY` mode (`external_llm_permitted: false`).

---

## 2. Controlled Live Gemini Inference (`gemini-2.5-flash`)

### Backend Architecture
- **Endpoint:** `POST /api/v1/explanations/regenerate` (`backend/app/api/routes/explanations.py`)
- **Schema (`FreshRegenerateRequestDto`):** Accepts only `{ match_id, map_id, round_number, playback_context }` (`extra="forbid"`). Zero prompt strings, model overrides, or telemetry facts are accepted from clients.
- **Permission & Eligibility Gate (`ReplayService.regenerate_round_explanation`):**
  - Strictly rejects non-synthetic datasets (`pro` / VCT Reference / restricted `112138727088677911`).
  - Strictly rejects active gameplay (`ROUND_ACTIVE`), `NORMAL` rounds, and `OUTCOME_ONLY` / `INSUFFICIENT_DATA` rounds without consuming budget.
  - Dedupes concurrent single-flight requests per round tuple across timeouts and client cancellations (`_inflight_fresh_workers` keeps the slot occupied until the underlying worker thread actually exits, preventing overlapping retries or unbounded background threads).
- **Safeguards (`backend/app/services/fresh_generation_guard.py`):**
  - `FRESH_GENERATION_DAILY_BUDGET=30` tracked in a **process-local, ephemeral file (`fresh_budget_state.json` under `EXPLANATION_CACHE_DIR`)** (resets on UTC rollover or Render Free `/tmp` container restarts; **not a durable multi-worker or production-wide billing quota**, paired with provider-side Gemini key/project limits without introducing paid Redis/DB infrastructure).
  - Per-client cooldown (`60s` default) and per-round cooldown (`30s` default). By default `TRUST_PROXY_HEADERS=false` ignores client-supplied `X-Forwarded-For` headers so callers cannot spoof IPs to bypass cooldowns.
  - Explicit fresh regeneration disables retries (`max_retries_override=0`) so 1 slot equals at most 1 provider attempt, and ordinary runtime cache-miss dispatches also consume and reconcile against the same global daily provider cap (`try_reserve_global_provider_call`).
  - Once a provider worker starts/dispatches, slots are **never refunded** on timeout or failure; refunds occur only when capacity wait rejects before spawning a worker thread.
  - Bounded `max_output_tokens=512`, `AI_TIMEOUT_SECONDS=8`, `AI_MAX_RETRIES=1` (overridden to `0` on explicit regeneration), and single-attempt HTTP client configuration.
- **Validation & Non-Destructive Preservation (`ExplanationService.get_or_generate_explanation`):**
  - Runs fresh inference via `GeminiNarrativePlanner` with `bypass_cache=True, write_cache=False, allow_deterministic_fallback_override=False`.
  - Runs full `NarrativePlan` schema + citation/number grounding validation (`narrative_validation.py`) and deterministic Python prose rendering (`narrative_renderer.py`).
  - On provider timeout, `429`/`503`, grounding failure, or exhausted budget, preserves the existing precomputed explanation cleanly (`fallback_preserved=true`, `cache_status="FALLBACK_PRESERVED"`).

### Observed Authenticated Smoke Test (Local `.env` Staging Verification)
Executed against isolated temporary `EXPLANATION_CACHE_DIR` with real configured `GEMINI_API_KEY`:
- **Target Round:** `SYNTH_ADV_REV` (`Vanguard vs Citadel`, Map `map_ascent_synth_01`, Round `3`, `BUY_PHASE`)
- **HTTP Status:** `200`
- **Response Statuses:** `fresh_status="FRESH_AI_EXPLANATION"`, `cache_status="FRESHLY_GENERATED"`, `grounding_validation_status="PASSED"`
- **Measured Latency:** `2370.47 ms`
- **Measured Token Usage:** `input_tokens: 3562`, `output_tokens: 303`, `total_tokens: 3865`
- **Model Identifier:** `gemini-2.5-flash`
- **Rendered Output:** `27` words (`2` sentences, `<= 40`-word ceiling), citing `3` supporting facts and `4` event IDs.
- **Integration Health Transition:** Server `GET /api/v1/integrations/status` updated Gemini `verification_state` from `configured_untested` to `verified` with recorded timestamp and latency.

---

## 3. GRID Open Access Central Data Integration

### Backend Architecture
- **Client:** `GridMatchDiscoveryClient` (`backend/app/integrations/grid_discovery.py`)
- **Upstream Endpoint:** `https://api-op.grid.gg/central-data/graphql` (`VALORANT_DISCOVERY_QUERY` filtering `titleId: 6, types: ESPORTS`)
- **Permission & Caching Bounds:**
  - **Public Default Disabled (`GRID_DISCOVERY_ENABLED=false`):** Authenticated `HTTP 200` on a personal Open Access key does not automatically authorize unauthenticated public metadata redistribution; endpoint returns `status="not_configured"` safely until explicitly enabled under confirmed GRID portal terms.
  - Read-only `x-api-key` authentication read server-side from `GRID_API_KEY`; never exposed to clients.
  - Bounded `first <= 10` per request; `300s` in-memory cache (`GRID_DISCOVERY_CACHE_TTL_SECONDS`), `30s` minimum upstream refresh floor blocking `?refresh=true` bypasses, single-flight deduplication, `Retry-After` + bounded error backoffs, and sanitized upstream error strings (`sanitize_error_text`).
  - Review links require explicit verified cross-provider `VerifiedGridReviewMapping` series identity plus team, tournament, and date verification (zero matching by team names alone) and respect `PROFESSIONAL_REVIEW_PUBLIC_ENABLED`.
  - Zero GRID data is transmitted to Gemini or any external LLM.

### Observed Authenticated Smoke Test (Local `.env` Staging Verification)
Executed against live GRID Central Data GraphQL (`GET /api/v1/round-review/grid-matches`):
- **HTTP Status:** `200`
- **Response Status:** `status="verified"`
- **Total VALORANT ESPORTS Series Reported:** `7,187`
- **Series Returned:** `10` bounded series entries (e.g., `3024689` *Not Outdone Anywhere vs VARREL*, `3028012` *MURASH GAMING vs REJECT*, `3024656` *Barça Esports vs F9 EICAR*)
- **Review Honesty Check:** All `10` returned entries accurately reported `review_available=false` and `review_status_label="Round-level evidence unavailable"`.

---

## 4. Expanded VCT Reference Tournament Coverage

Four checksum-pinned VALORANT Champions 2026 Playoff maps (`data/real_review/vct_reference_*.json`, `102` completed rounds total) are registered under `VCT_REFERENCE_ROUND_LEVEL` (`external_llm_permitted: false`, Legal Jibber Jabber non-commercial informational attribution):

| Dataset / Map ID | Teams | Map | Final Score | Rounds | Upsets |
|---|---|---|---|---|---|
| `vct_reference_754730_283266` | **100 Thieves vs G2 Esports** *(default)* | Ascent | `11–13` | `24` | `4` (`R6 Eco`, `R12 Clutch`, `R14 Clutch+Eco`, `R15 Eco`) |
| `vct_reference_754734_283277` | **G2 Esports vs Team Vitality** | Abyss | `11–13` | `24` | `4` (`R3`, `R13`, `R16`, `R18`) |
| `vct_reference_754731_283270` | **Team Vitality vs Nongshim RedForce** | Haven | `14–12` | `26` | `4` (`R6`, `R9`, `R11`, `R17`) |
| `vct_reference_754733_283275` | **Paper Rex vs LOUD** | Sunset | `13–15` | `28` | `2` (`R18`, `R22`) |

*(Totals: `4` maps, `102` completed rounds, `14` qualifying clutch/economy upsets, `88` `INDETERMINATE` rounds.)*

---

## 5. Honest Integration Status (`GET /api/v1/integrations/status`)

Powers the **Connected services** section inside **How it works** strictly from server-side cached verification state—**never polling external providers on initial page load**:
- `Google Gemini` (`not_configured`, `configured_untested`, `verified`, `quota_limited`, `rate_limited`, `unavailable`) + live budget counters.
- `GRID Open Access` (`not_configured`, `configured_untested`, `verified`, `rate_limited`, `unavailable`) + explicitly documented available vs restricted capabilities (`File Download 403`, `Series Events WebSocket excluded`).
- `Evidence validation` (`Schema v2.2.0`, `Rule v1.0.0`, synthetic evaluation scope disclosure).
- `Professional data` (`VCT Reference`, `4` loaded maps, `102` completed rounds, chronological limitations).
