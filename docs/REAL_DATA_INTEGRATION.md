# RoundLens — Real Professional Match Data Feasibility & Permission Investigation

**Date:** 2026-12-05  
**Outcome Status:** **`BLOCKED — STOPPED CLEANLY AT SPECIFIC ENTITLEMENT & AUTHORIZATION GATES`** (Per Task Execution Rules §12–§13; zero synthetic substitution claimed, zero raw restricted data or API keys committed)  
**Baseline Commit:** `7400acf2a50c95306ae7dceeb934d276c13afcc7`

---

## 1. Executive Summary

An end-to-end authenticated investigation of **Riot Games Open Access powered by GRID** (`GRID_API_KEY` loaded strictly in-memory from local `.env`, never logged or committed) alongside a legal/capability reassessment of the previously acquired **VCT Hackathon 2024 AWS S3 archive** (`vcthackathon-data`, 48 local rounds) confirms that **no single route currently satisfies both data-owner public/replay authorization AND minimum analytical trigger viability** (`>= 1` supported trigger category without fabricating intra-round events):

- **GRID Open Access (`Central Data` + `Series State`)** returns **`HTTP 200`** telemetry across `1,948` VALORANT tournaments and `7,215` series for non-commercial developer use, **but completed professional `ESPORTS` matches expose only aggregate end-of-round summaries** (`kills`, `deaths`, `won`, round-end `alive`, cumulative `weaponKills`, `objectives`) with **zero intra-round chronological kill feed**, **zero intermediate alive-state transitions**, and **zero per-round starting equipment** (`money` / `loadoutValue` exist only at map-end level).
- **GRID `File Download` API (`Events` / `State` JSONL)** returns **`HTTP 403 Forbidden` (`request is forbidden`)** on tested completed and Loopfeed series, and **Series Events** WebSockets are excluded from the Open Access tier.
- **GRID Delayed Live Polling** is blocked by both `0` active `ESPORTS` VALORANT matches at `2026-12-05T04:45Z` (next scheduled series `3028012` begins `07:00Z`) and the observed **`x-ratelimit-limit: 6` requests/minute (`10s` minimum poll interval)** plus mandatory **5-minute delay**, which cannot reliably separate multi-kill bursts inside a round.
- **GRID `Loopfeed` (`id = "6"`, `GRID-TEST`, `VAL-1` vs `VAL-2`)** streams cyclical test fixtures (`Icebox`/`Lotus`), not genuine tournament production data.
- **Local VCT Hackathon Archive (`data/raw/vcthackathon/`, `match_id = 112138727088677911`)** reconstructs `48` real rounds and all `3 / 3` triggers locally inside gitignored `data/restricted/`, **but remains restricted (`PUBLIC_DISPLAY`, `DERIVED_DATA_PUBLICATION`, and `EXTERNAL_MODEL_INFERENCE` = `DENIED / PENDING_DATA_OWNER_PERMISSION`)** pending post-hackathon Riot/AWS data-owner authorization.

Per Sections 12–13 of the task mandate, implementation stopped cleanly at these exact entitlement and authorization blockers rather than weakening fail-closed provenance checks, fabricating event timelines from aggregate counts, or substituting Loopfeed/synthetic matches.

---

## 2. Official Endpoints Inspected & Actual Authenticated Results

| Endpoint / Resource | Auth Method | Observed Status | Observed Rate Limit & Schema Behavior |
|---|---|---|---|
| `https://api-op.grid.gg/central-data/graphql` | `x-api-key` | **`HTTP 200`** | `x-ratelimit-limit: 20` req/min. `titles` confirms VALORANT `id: "6"` (`val`). Returns **`1,948` tournaments**, **`7,215` VALORANT series** (`ESPORTS` historical/upcoming + `1` `LOOPFEED` series `id: "6"`). |
| `https://api-op.grid.gg/live-data-feed/series-state/graphql` | `x-api-key` | **`HTTP 200`** | `x-ratelimit-limit: 6` req/min per series (`180/min` overall). Full nested GraphQL `__type` introspection rejects via `BadFaithIntrospection`; targeted shallow `__type` introspection succeeds cleanly. |
| `https://api.grid.gg/file-download/list/3024687` | `x-api-key` | **`HTTP 403`** | Body: `request is forbidden`. Historical JSONL event/state archive blocked on Open Access key. |
| `https://api.grid.gg/file-download/list/6` | `x-api-key` | **`HTTP 403`** | Body: `request is forbidden`. Loopfeed file download also blocked on Open Access key. |
| `https://api-op.grid.gg/file-download/list/3024687` & `/file-download/events/grid/series/3024687` | `x-api-key` | **`HTTP 404`** | File Download host is `api.grid.gg` (`403`), not `api-op.grid.gg`. |
| Series Events WebSocket | Documented Enterprise | **Excluded** | Official GRID Open Access docs (`docs.grid.gg`) confirm WebSocket Series Events API is excluded from Open Access. |

### Observed Live Series Samples (`2026-12-05T04:40Z–04:45Z`)

- **Completed Pro Matches Tested:**
  - `seriesState(id: "3024687")` — *Nongshim RedForce vs VARREL* (`Korea Qualifier Playoffs`, `2026-12-04T08:00Z`, `finished: true`, `3` games, map 1 `haven`, `14` round segments).
  - `seriesState(id: "3028010")` — *DetonatioN FocusMe vs AMHR* (`Japan Qualifier Playoffs`, `2026-12-04T07:00Z`, `finished: true`).
  - `seriesState(id: "3028012")` / `"3024689"` / `"3028013"` (scheduled `2026-12-05T07:00Z–10:00Z`) — `seriesState` returned `null` (not started).
  - Active `ESPORTS` window check (`2026-12-04T16:00Z..2026-12-05T06:00Z`): **`0` series**.
- **Loopfeed (`GRID-TEST`) Tested Twice (`5s` interval):**
  - `seriesState(id: "6")` — *VAL-1 vs VAL-2* (`GRID-TEST`, `startedAt: 2026-12-05T02:47:53Z`, `games: 2` [`icebox`, `lotus`], `segments: 24`, clock ticked `52s -> 46s` with player `piety` transitioning `alive: true -> false` and `loadoutValue: 2650 -> 350`). Confirmed test stream (`types: LOOPFEED`), not a live tournament fixture.

---

## 3. Real-Data Capability Matrix & Trigger Feasibility

| Capability / Feature | GRID Central Data | GRID Completed Series State (`3024687`) | GRID Delayed Live Polling (`6 req/min`) | GRID Loopfeed (`id="6"`) | VCT Hackathon 2024 Local (`112138727088677911`) |
|---|---|---|---|---|---|
| **Official Tournament / Series Metadata** | **Available** (`1,948` / `7,215`) | **Available** | **Unavailable at query time (`0` live)** | **Simulated Test (`GRID-TEST`)** | **Available** (`Futbolist vs FNATIC`, 2 maps) |
| **Game & Round Boundaries** | Unavailable | **Available** (`segments` `1..N`, `startedAt`, `duration`) | Partially available (poll-bound) | Available (test stream) | **Available** (`48` verified rounds) |
| **Team & Player Identities** | **Available** | **Available** (`SegmentTeamState`, `SegmentPlayerStateValorant`) | Partially available | Generic test teams (`VAL-1`, `VAL-2`) | **Available** (`10` players + agents) |
| **Round Winners & Defuse/Plant Totals** | Unavailable | **Available** (`won`, `objectives`: `plantBomb`, `defuseBomb`, etc.) | Partially available | Available | **Available** (`ENDING_REASON` + site + checkpoints) |
| **Ordered Eliminations (`ordered_kills`)** | Unavailable | **Unavailable** (aggregate segment `kills`/`deaths` only) | **Unavailable / Partial** (`10s` min poll gap misses simultaneous/burst kills) | Partial (`~6s–10s` polling misses bursts) | **Available** (`18,910` ordered events) |
| **Intra-Round Alive Progression** | Unavailable | **Unavailable** (round-end `alive` only) | **Partial / Poll-missed** | Partial | **Available** (`7,699` snapshot checks pass) |
| **Per-Round Starting Equipment** | Unavailable | **Unavailable** (`SegmentTeamState` & `SegmentPlayerState` omit `money`/`loadoutValue`; `GameState` holds final round only) | **Partial** (must catch buy-phase snapshot before damage/drop) | Available in poll | **Available** (`DERIVED_WEAPON_PLUS_ARMOR`) |
| **Resurrection / Downed Transitions** | Unavailable | **Unavailable** | **Unavailable / Partial** | Partial | **Available** (`playerDowned`/`playerRecovered`/revive) |
| **`ADVANTAGE_REVERSAL` Trigger** | Blocked | **Unavailable** (no intra-round alive timeline) | Unreliable under `10s` poll ceiling | Test-only (not real pro) | **Supported locally** (`2` detected in 48 rounds) |
| **`CLUTCH` Trigger** | Blocked | **Unavailable** (no `1vN` live-transition state) | Unreliable under `10s` poll ceiling | Test-only (not real pro) | **Supported locally** (`5` detected in 48 rounds) |
| **`ECONOMY_UPSET` Trigger** | Blocked | **Unavailable** (zero historical per-round `loadoutValue`) | Partial if polled live in buy phase | Test-only (not real pro) | **Supported locally** (`2` detected in 48 rounds) |

---

## 4. Permission Findings & Source Documentation

| Source | Documentation URLs Inspected | Observed Usage Terms & Restrictions |
|---|---|---|
| **GRID Open Access (Nov 2026 Program)** | `https://grid.gg/riot-open-access/`, `https://riot.grid.gg/`, `https://docs.grid.gg/public/documentation`, `https://www.grid.gg/open-platform` | Permits free, purpose-bound **non-commercial / early developer** usage (`<$100k` revenue, `<$1M` funding, strictly non-betting) across Central Data Feed, Series State API (5-minute live delay), and Loopfeed. Requires source attribution. Excludes File Download (`403`) and Series Events WebSocket. Raw data redistribution is prohibited; feeding publisher-owned data into external public AI models requires commercial/specialized licensing, whereas local developer-registered analytics remain bound to approved non-commercial purpose. |
| **Riot Games Legal Jibber Jabber / API Policies** | `https://www.riotgames.com/en/legal` | Permits free non-commercial community tools displaying required legal attribution without paywalls, trademarks/player portraits, or bulk raw telemetry redistribution. External AI product commercialization requires approved API terms. |
| **Riot / AWS VCT Hackathon 2024 Archive (`vcthackathon-data`)** | `https://vcthackathon-data.s3.us-west-2.amazonaws.com/` (`data/metadata/provenance.json`) | Public S3 readability carries **no open-data license** (`LICENSE` absent). 2024 Hackathon LLM/analytics rules expired Oct 24, 2024. Currently permits **`LOCAL_PROCESSING`** only inside gitignored `data/raw/` and `data/restricted/`; **`PUBLIC_DISPLAY`**, **`DERIVED_DATA_PUBLICATION`**, and **`EXTERNAL_MODEL_INFERENCE`** remain **`DENIED / PENDING_DATA_OWNER_PERMISSION`** in `backend/app/ai/permissions.py` (`5.0.0`). |

---

## 5. Route Evaluation & Why Implementation Stopped Cleanly

1. **Path A — GRID Completed Pro Match (`3024687` / `3028010`):** Rejected as an insight-capable match replay because `Series State` lacks chronological kills and historical round starting equipment (`0 / 3` trigger categories viable) and `File Download` returned `HTTP 403`. Existing aggregate skeleton [`backend/app/normalization/grid_open_access.py`](../backend/app/normalization/grid_open_access.py) already captures these missing capabilities (`AGGREGATE_ONLY_SOURCE`).
2. **Path B — GRID Delayed Live Match Polling:** Not executable now (`0` live `ESPORTS` series in current window) and structurally incapable of reliable kill-order reconstruction under `x-ratelimit-limit: 6` (`10s` per poll + 5-minute delay).
3. **Path C — Local VCT Hackathon Telemetry (`112138727088677911`, 48 rounds):** Complete `3/3` trigger telemetry already verified locally in gitignored `data/restricted/` (`7,699` snapshot comparisons, `7` upsets across Port/Foxtrot), **blocked from public API/frontend replay or Gemini transmission** without weakening fail-closed provenance (`permissions.py`).
4. **Path D — GRID Loopfeed (`id = "6"`, `GRID-TEST`):** Explicitly non-production cyclic test feed; excluded from real tournament claims.

---

## 6. Verification & Remaining Blockers

- **Backend & Governance Suite Check:** `.venv/bin/pytest -q` passed cleanly (`91 passed in 17.85s`); existing backend verification and governance enforcement remain intact without weakening `permissions.py` (`GRID_OPEN_ACCESS_RESTRICTED` returns `[]` approved public/AI actions; `VCT_HACKATHON_RESTRICTED` restricts to `LOCAL_PROCESSING` and isolated cache).
- **Exact Unblockers Required from Human / Data Owners:**
  1. **Commercial / Full File-Download + Series Events GRID Entitlement:** Provision access to `https://api.grid.gg/file-download/events/riot/series/{series_id}` (or Series Events WebSocket) + explicit public display / external LLM clearance on the GRID portal, **OR**
  2. **Written Post-Hackathon VCT Authorization:** Obtain explicit Riot Games data-owner approval authorizing public replay and deterministic/LLM summarization of the 48 processed VCT rounds (`112138727088677911`).
