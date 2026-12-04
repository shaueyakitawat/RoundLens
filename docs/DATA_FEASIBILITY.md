# RoundLens — Data Feasibility Report (Phase 1)

**Date:** 2026-12-04  
**Phase:** Phase 1 — Permitted Data Acquisition & Feasibility  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (Sections 6, 7, 18, 22)

---

## 1. Executive Summary

We investigated four source pathways in priority order: (A) Riot Games Open Access powered by GRID, (B) publicly reusable structured datasets (`vct-reference.com` and the official Riot/AWS VCT Hackathon 2024 public S3 archive `vcthackathon-data`), (C) VLR.gg (`vlrdevapi`), and (D) independent manual annotation.

- **Technical Result:** We successfully retrieved, cached locally (private `data/raw/`), and inspected **48 verified rounds** across two complete maps (`24` rounds each) via the **Riot/AWS VCT Hackathon 2024 Public S3 Archive (`vcthackathon-data`)**. This dataset supports **all three upset triggers** (`ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`), true chronological ordered-event replay with server timestamps, kill weapons, spike plant/defuse/detonation events, player inventories/armor, and special life-state events (`playerRevived`, `playerDowned`, `playerRecovered`).
- **Governance / Decision:** **CONDITIONAL GO — HUMAN APPROVAL REQUIRED.** Technically the dataset is rich (`RICH` explanation depth on audited candidates), **but** the `vcthackathon-data` S3 bucket lacks a standalone open-data license for post-hackathon external LLM transmission and public web hosting beyond Riot's **Legal Jibber Jabber** fan-content policy. Meanwhile, Source A (**Riot Open Access / GRID**) requires human registration at `https://riot.grid.gg/register` for an API key. Phase 2 must wait for human approval of the permission posture (or provision of a `GRID_API_KEY`).

---

## 2. Sources Investigated & Comparison Matrix

| Source | Access Method | Auth Required | Actual Access Status | Available Fields | Historical Availability | Applicable Terms / License | Public Display Status | Derived Data Pub | External LLM Status | Effort | Known Blockers | Suitability |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **A. Riot Games Open Access (GRID)** (`grid.gg/riot-open-access/`, `riot.grid.gg/register`) | GraphQL / Loopfeed APIs | Yes (`x-api-key` via portal signup + purpose declaration) | `AWAITING_USER_ACTION` (unauth query returned `UNAUTHENTICATED`) | Docs list Central Data Feed, Series State, delayed Loopfeed | Stated in docs; exact VALORANT historical event scope unverified without key | Open Access free (<\$100k rev / <\$1M funding, no betting); `grid.gg/legal/terms-of-service/` currently shows placeholder text | Permitted under declared Open Access purpose + Riot/GRID notice (needs key verification) | Purpose-bound; no raw stream reselling | Allowed per declared non-betting tool scope, subject to API terms | Medium | Requires human sign-up & API key; historical JSONL entitlement unverified on free tier | High if user provides key and historical events are entitled |
| **B1. VCT Reference (`vct.duckdb`)** (`vct-reference.com/dataset`) | Direct HTTPS DuckDB download (`13.9 MB`) | None | `PARTIALLY_USABLE` (downloaded & queried locally) | Match/map metadata, round winner/side/outcome, starting team loadout/bank, explicit `notables` clutches/multikills, `kill_matrix` | Tier-1 VCT 2021–2026 (`2,930` matches, `156,769` rounds) | Free to use (incl. commercial, no warranty), no gambling/betting/fantasy, Riot Legal Jibber Jabber (`vct-reference.com/terms`) | Permitted (non-gambling, attribution appreciated) | Permitted | Unconstrained by site terms; Riot IP rules still apply | Low | **Lacks ordered round kill feed & timestamps** (`ordered_kills: false`); cannot support `ADVANTAGE_REVERSAL` or ordered replay | **Insufficient alone**; excellent cross-check for economy & match metadata |
| **B2. Riot/AWS VCT Hackathon 2024 S3 (`vcthackathon-data`)** (`vcthackathon-data.s3.us-west-2.amazonaws.com`) | Direct HTTPS S3 XML + `.json.gz` downloads | None (public S3 bucket) | `PARTIALLY_USABLE` / Selected candidate (48 rounds retrieved & audited; pending permission sign-off) | Full server event stream: `roundStarted/Ended/Decided`, `playerDied`, `playerDowned/Recovered/Revived`, `snapshot` (money, weapons, armor, pos), `spikePlant/Defuse` | VCT International, Challengers, Game Changers 2022–2024 (`1,742` mapped international games) | Published for 2024 Devpost Hackathon (ended Oct 2024); ongoing non-commercial fan apps rely on Riot **Legal Jibber Jabber** (`riotgames.com/en/legal`) | Conditional under Legal Jibber Jabber (free, non-commercial, attribution notice, no pro player photos/Riot logos) | Conditional: derived facts OK; do not redistribute raw archives | **Pending human confirmation**: 2024 FAQ allowed 3rd-party LLMs for hackathon; post-hackathon non-AWS LLM transmission of derived facts requires approval | Low–Medium | No standalone post-hackathon open-data license; split/remade lobby files (e.g. 1-round Split file) must be filtered | **Best technical fit** (supports all 3 triggers, exact clocks, rich context) |
| **C. VLR.gg / `vlrdevapi`** (`vlr.gg/terms`, candidate `754737/283286`) | Web HTML / unofficial scraper | None | `ACCESS_BLOCKED` (terms checked; no scraping run) | Web match logs (not extracted) | N/A (blocked) | `vlr.gg/terms` Sec 5 (Sep 16, 2025) explicitly bans bots, scripts, and automated data extraction | Blocked without written permission | Blocked | Blocked | Blocked | Prohibited by Terms of Service | **Rejected** |
| **D. Manual Annotation** | Human review of public VODs/broadcasts | None | `PARTIALLY_USABLE` (fallback only) | Only manually observed events | Single-map feasible | Must not redistribute copyrighted footage | Derived factual logs only (unclear public scope) | Limited | Unclear | Very High | High labor; limited timestamps/loadouts | Fallback only if B2 & A are rejected |

---

## 3. Actual Acquisition Attempts, Commands & Outputs

### 3.1 Source A Check (GRID Open Access)
- **Command:** `HTTP GET https://api-op.grid.gg/live-data-feed/series-state/graphql`
- **Actual Result:** `HTTP 200` with GraphQL error:
  `{"errors":[{"message":"Requester unauthorized to make query","path":["queryValue"],"extensions":{"errorType":"UNAUTHENTICATED"}}],"data":null}`
- **Portal Findings:** `https://grid.gg/riot-open-access/` links registration to `https://riot.grid.gg/register` and docs to `https://docs.grid.gg/public/documentation`. `https://grid.gg/legal/terms-of-service/` returned placeholder copy (`[PLACEHOLDER page - Phase 5 · spec §11]`).

### 3.2 Source B1 Acquisition & Inspection (`vct.duckdb`)
- **Command:** Downloaded `https://vct-reference.com/dataset/vct.duckdb` (`13,905,920` bytes, `SHA-256: fa192307683d87af32d690b5a3e31724eb392dcd68393e9dd2f49de53273f442`) to `data/raw/vct.duckdb` and ran DuckDB schema/table queries.
- **Actual Result:** Verified 10 tables (`matches` 2,930; `maps` 7,398; `rounds` 156,769; `notables` 260,614; `player_map` 73,976; `kill_matrix` 164,840; `players` 1,227; `teams` 225; `stat_source` 10,040; `feed_fill_meta` 23). Confirmed `rounds` has `loadout_t0`/`loadout_t1` and `notables` has `clutch_1v1..1v5`, **but no chronological kill feed table exists** in `vct.duckdb`.

### 3.3 Source B2 Acquisition (`vcthackathon-data` via `backend/scripts/fetch_match.py`)
- **Initial Test Command (exposed incomplete Split file):**
  ```bash
  /Users/shauryakitavat/Desktop/RoundLens/.venv/bin/python /Users/shauryakitavat/Desktop/RoundLens/backend/scripts/fetch_match.py \
    --match-id 112138727088677911 \
    --game-id val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa \
    --game-id val:87c4f1e7-634e-4a21-aedd-f7c85649c2e0
  ```
  **Actual Output:** `val:87c4f1e7-634e-4a21-aedd-f7c85649c2e0` (`Bonsai`/Split) contained only `rounds=1 | events=324` (remade/truncated game file) -> excluded.
- **Verified Acquisition Command (Icebox + Breeze):**
  ```bash
  /Users/shauryakitavat/Desktop/RoundLens/.venv/bin/python /Users/shauryakitavat/Desktop/RoundLens/backend/scripts/fetch_match.py \
    --match-id 112138727088677911 \
    --game-id val:59c3d764-d19a-40c9-b370-80671139b498 \
    --game-id val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa
  ```
  **Actual Output:**
  ```text
  Verified rounds: 48
  Downloaded: 0, Reused local cache: 6
  Manifests: .../data/metadata/provenance.json, .../data/metadata/capabilities.json, .../data/metadata/coverage_summary.json
    - map_1 | rounds=24 | events=10272
    - map_2 | rounds=24 | events=8638
  ```
- **Failure Path Command:**
  ```bash
  /Users/shauryakitavat/Desktop/RoundLens/.venv/bin/python /Users/shauryakitavat/Desktop/RoundLens/backend/scripts/fetch_match.py --match-id INVALID_MATCH_TEST
  ```
  **Actual Output:** `Acquisition failed: No mapping records matched match_id='INVALID_MATCH_TEST', platform_game_ids=None` (Exit code `1`).

---

## 4. Selected Match & Verified Capability Coverage

- **Series:** `vct_emea_stage_1_2024` (detailed series/map/round records stored privately in gitignored `data/restricted/`).
- **Maps:**
  - `Port` (Icebox): `val:59c3d764-d19a-40c9-b370-80671139b498` (`24` verified rounds, `10,272` events).
  - `Foxtrot` (Breeze): `val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa` (`24` verified rounds, `8,638` events).
- **Capabilities (`data/metadata/capabilities.json`):**
  - `ordered_kills`: `true`
  - `reliable_alive_states`: `true` (when `playerRevived` / `playerDowned` / `playerRecovered` are handled)
  - `timestamps`: `true` (`eventTime.omittingPauses` + `includedPauses` + `wallTime`)
  - `team_equipment_values`: `DERIVED_WEAPON_PLUS_ARMOR` (derived from `snapshot.players[].inventory` + `aliveState.armor`; excludes utility/abilities)
  - `kill_weapons`: `true` (via weapon GUID lookup against snapshots; blank GUID observed on spike detonation self-kills and one wall/ability kill)
  - `objective_events`: `true` (`spikePlantStarted/Completed`, `spikeDefuseStarted/Stopped/CheckpointReached`, `spikeStatus: EXPLODED`)
  - `resurrection_events`: `true` (`playerRevived` observed in Icebox R07, R12, R20; `playerDowned`/`playerRecovered` observed in Breeze R07 & Icebox R12)
  - `explicit_clutch_events`: `false` (`roundCeremony` emits `ClutchCeremony_C` type `CLUTCH` at round end, but without opponent count; clutches are derived deterministically from ordered kill/life states)

---

## 5. Aggregate Explanation-Depth Feasibility Assessment

*(Detailed per-round inspection table relocated to gitignored `data/restricted/reports/PHASE_1_DATA_FEASIBILITY_DETAILED.md` under Phase 4A.1 data-governance remediation.)*

Local deterministic inspection across the acquired 48 rounds established that the source telemetry supports all three upset mechanisms (`ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`), ordered kill timestamps, weapon GUID resolution, spike plant/defuse/detonation resolution, and resurrection/temporary downed events (`playerRevived`, `playerDowned`, `playerRecovered`), alongside clean suppression of ordinary normal rounds.

---

## 6. Known Data Limitations & Remaining Blockers

1. **Permission Blocker:** `vcthackathon-data` has no standalone open-data license file post-2024 hackathon; external LLM processing lacks explicit data-owner authorization (`PENDING_DATA_OWNER_PERMISSION`), and Source A (`GRID Open Access`) returned `HTTP 403 Forbidden` on `file-download`.
2. **Round Index Discrepancy:** `metadata.currentGamePhase.roundNumber` is 0-indexed (`0..23`), whereas `roundStarted.roundNumber` / `roundDecided.result.roundNumber` are 1-indexed (`1..24`). Normalization groups strictly by `roundStarted`..`roundEnded` boundaries.
3. **Equipment Valuation Scope:** Snapshot inventories expose starting primary/secondary weapons and shield values (including carried-over fractional float armor), **not** ability-charge credit costs. Valuations use `DERIVED_WEAPON_PLUS_ARMOR`, never guessed full buy values.
4. **Special Life-State & Post-Decision Events:** `playerRevived` (Sage), `playerDowned`/`playerRecovered` (KAY/O), and post-`DETONATE` `SPIKE` hazard deaths occur in real logs and are modelled explicitly.
5. **Truncated Game Files in S3:** Partial/truncated single-round game files exist upstream, so acquisition verifies round counts per map.

---

## 7. Explicit Go / No-Go Decision

**Decision: `CONDITIONAL GO — LOCAL PROCESSING & SYNTHETIC EXPERIMENT ONLY`**

- **Why not `NO-GO`:** Local VCT telemetry supports deterministic normalization and all three contextual upset categories (`48` verified rounds).
- **Why not unconditional `GO`:** External LLM processing and direct derived professional evidence publication remain gated (`docs/DATA_PERMISSIONS.md`), and Source A (**GRID Open Access**) is blocked (`HTTP 403` on historical download).
