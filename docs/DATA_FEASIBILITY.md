# RoundLens — Data Feasibility Report (Phase 1)

**Date:** 2026-12-04  
**Phase:** Phase 1 — Permitted Data Acquisition & Feasibility  
**Authoritative Spec:** [`ROUNDLENS_CONTEXT.md`](../ROUNDLENS_CONTEXT.md) (Sections 6, 7, 18, 22)

---

## 1. Executive Summary

We investigated four source pathways in priority order: (A) Riot Games Open Access powered by GRID, (B) publicly reusable structured datasets (`vct-reference.com` and the official Riot/AWS VCT Hackathon 2024 public S3 archive `vcthackathon-data`), (C) VLR.gg (`vlrdevapi`), and (D) independent manual annotation.

- **Technical Result:** We successfully retrieved, cached locally (private `data/raw/`), and inspected **48 verified rounds** across two complete maps (**Icebox / `Port`** and **Breeze / `Foxtrot`**, 24 rounds each) from an authentic VCT 2024 professional series (**FNATIC vs Futbolist / FUT Esports**, VCT EMEA Stage 1 2024, `matchId: 112138727088677911`) via the **Riot/AWS VCT Hackathon 2024 Public S3 Archive (`vcthackathon-data`)**. This dataset supports **all three upset triggers** (`ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`), true chronological ordered-event replay with server timestamps, kill weapons, spike plant/defuse/detonation events, player inventories/armor, and special life-state events (`playerRevived`, `playerDowned`, `playerRecovered`).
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
    - val:59c3d764-d19a-40c9-b370-80671139b498 | map=Port | Futbolist vs FNATIC | rounds=24 | events=10272
    - val:00676ae0-0a4d-4577-be1e-ab4d3a9889aa | map=Foxtrot | Futbolist vs FNATIC | rounds=24 | events=8638
  ```
- **Failure Path Command:**
  ```bash
  /Users/shauryakitavat/Desktop/RoundLens/.venv/bin/python /Users/shauryakitavat/Desktop/RoundLens/backend/scripts/fetch_match.py --match-id INVALID_MATCH_TEST
  ```
  **Actual Output:** `Acquisition failed: No mapping records matched match_id='INVALID_MATCH_TEST', platform_game_ids=None` (Exit code `1`).

---

## 4. Selected Match & Verified Capability Coverage

- **Series:** `matchId: 112138727088677911` (`vct_emea_stage_1_2024`, May 11, 2024; `Futbolist` [FUT Esports] vs `FNATIC`).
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

## 5. Critical Round-Level Feasibility Audit & Explanation-Depth Assessment

*(Preliminary manual inspection without LLM calls; 6 candidate upset rounds + 2 normal control rounds audited from `data/metadata/coverage_summary.json` and raw event logs.)*

| Map / Round | Candidate Category | Winner (Cause) | Verified Source Evidence Summary | Missing / Uncertain Fields | Depth Rating & Rationale |
|---|---|---|---|---|---|
| **Breeze `R23`** | `ADVANTAGE_REVERSAL` | **FNATIC** (`ELIMINATION`) | Starting weapon+armor FNATIC `18,900` vs Futbolist `18,500` (`ATA KAPTAN` damaged float armor `32.67` in `IN_ROUND` snapshot). Futbolist kills `Alfajer` (`3405.566s`) and `Chronicle` (`3408.440s`) to take a **5v3** lead. FNATIC responds with **3 unanswered Vandal kills in 2.40s** (`Derke` `3416.357s`, `Boaster` `3417.438s`, `Leo` `3418.752s`) to flip `3v5 -> 3v2`, plants spike (`3422.496s`), and closes out `ELIMINATION`. | Utility costs excluded; `32.67` partial armor carried from R22; positioning/callouts unused. | **RICH:** Exact 5v3->3v2 reversal, 2.40s 3-kill unanswered burst, named players/weapons, and subsequent spike plant constraint. |
| **Icebox `R20`** | `ADVANTAGE_REVERSAL` + `CLUTCH` (`1v3`) | **FNATIC** (`DETONATE`) | Starting weapon+armor FNATIC `23,000` vs Futbolist `20,700`. After early 2-for-2 trades (`3750.295s`–`3785.606s`), `Chronicle` Sage-revives `Derke` (`playerRevived` `3776.184s`), `Derke` plants (`3802.068s`, 4v3). Futbolist eliminates 3 attackers in **3.87s** (`3806.302s`–`3810.175s`) to take a **3v1** lead. `Boaster` eliminates `qRaxs` (`3814.295s`) and `ATA KAPTAN` (`3825.055s`) with Vandal; `yetujey` fakes/taps defuse (`3838.797s`, `3840.055s`), kills `Boaster` (`3840.839s`), taps again (`3841.050s`), and runs out of time before detonation (`3847.081s`). | Utility costs; exact defuse timer not explicitly emitted as countdown field (derivable from plant +45s rule). | **RICH:** Multiple interlocking mechanisms — Sage revive enables plant, 3.87s 3-kill swing creates 1v3, 2 clutch kills + post-plant clock pressure force detonation even after Boaster dies. |
| **Breeze `R03`** | `CLUTCH` (`1v2`) | **FNATIC** (`SPIKE_DEFUSE`) | Starting weapon+armor FNATIC `17,700` vs Futbolist `15,200` (`3` Bulldogs, `1` Marshal, `1` Outlaw). `cNed` eliminates `Leo` (`386.307s`, Outlaw) and `Chronicle` (`390.848s`, Phantom) leaving `Derke` in a **1v2** as `MrFaliN` plants (`391.257s`). `Derke` eliminates `MrFaliN` (`397.824s`) and `cNed` (`407.382s`) with Vandal and completes defuse. | Utility costs; exact spike site label not parsed from coordinates yet. | **RICH:** Verified 1v2 post-plant clutch, weapon comparison (Vandal vs Outlaw/Phantom), timed post-plant eliminations, and defuse resolution. |
| **Breeze `R22`** | `ECONOMY_UPSET` (`0.2125`) + `CLUTCH` (`1v2` before final death) | **FNATIC** (`DETONATE`) | FNATIC starts with **`4,250`** weapon+armor (`3` Classics, `2` Sheriffs, `1` Guardian on `Leo`, only `Leo` with Light Shield) vs Futbolist **`20,000`** (`5` full rifles + Heavy Shields; ratio `0.2125`). `Leo` (Guardian) and `Alfajer` (Sheriff) score opening kills; `Derke` plants (`3253.751s`). `yetujey` double-kills `Leo` & `Chronicle`; `Derke` kills `cNed` with Classic (`3287.281s`). `Boaster` survives 1v2 briefly, kills `yetujey` mid-defuse (`3294.614s`), and dies to `ATA KAPTAN`'s Classic (`3296.279s`), **still winning via spike detonation** (`DETONATE`). | `Boaster`'s kill on `yetujey` has empty weapon GUID in `playerDied` (check `damageEvent` or label weapon unknown); utility excluded. | **RICH:** Massive 0.2125 weapon+armor disparity, Sheriff/Classic kills vs full rifles, defuse interruption (`3294.621s`), and spike detonation victory despite 0 attackers alive. |
| **Icebox `R05`** | `ECONOMY_UPSET` (`0.2475`) | **Futbolist** (`DETONATE`) | Futbolist starts with **`4,900`** weapon+armor (`3` Sheriffs, `1` Stinger, `1` Classic, single Light Shield + single Heavy Shield) vs FNATIC **`19,800`** (5 rifles + Heavy Shields; ratio `0.2475`). `cNed` opens on `Chronicle` (`1689.146s`, weapon GUID empty); `qRaxs` & `yetujey` eliminate `Leo` (`1692.293s`) and `Derke` (`1702.938s`) with Sheriffs; `ATA KAPTAN` plants (`1705.236s`); `yetujey` denies `Boaster` (`1721.927s`, Sheriff) after `Alfajer` earlier tapped defuse (`1718.611s`). | `cNed`'s opening kill on `Chronicle` has empty weapon GUID; utility excluded. | **RICH:** Extreme 0.2475 equipment disparity, verified Sheriff kills against Vandals/Phantoms, and post-plant spike detonation. |
| **Icebox `R07`** | `CLUTCH` (`1v2`) | **Futbolist** (`DETONATE`) | Starting weapon+armor Futbolist `19,500` vs FNATIC `17,100` (Light Shields). Note `Boaster` died twice (`3768` & `3812`) via Sage revive. After `Alfajer` kills `qRaxs` (`2024.637s`), `MrFaliN` kills `Leo` (`2025.561s`) leaving `ATA KAPTAN` in `1v2` vs `Alfajer` & `Chronicle` (`2027.440s`); `ATA KAPTAN` kills `Alfajer` (`2029.875s`) as `Chronicle` sticks/stops defuse (`2030.383s`), then `Chronicle` kills `ATA KAPTAN` (`2030.807s`) and re-taps (`2031.526s`) but spike explodes (`2034.065s`, `Chronicle` dies to `SPIKE` hazard at `2034.107s`). | Utility excluded; requires handling `playerRevived` & post-round `SPIKE` hazard self-kill cleanly. | **RICH:** Post-plant 1v2 defense where killing `ATA KAPTAN` at `2030.807s` left insufficient time (`~2.5s` remaining before `2034.065s` detonation) to defuse. |
| **Icebox `R04`** | `NORMAL` (Control) | **FNATIC** (`ELIMINATION`) | Balanced buys (`18,300` vs `17,550`, ratio `1.0427`), no plant, steady FNATIC lead (`max_loser_lead = 0`), no 1v2+ clutch. | N/A | **N/A (Normal Silence):** Expected `NORMAL` round; RoundLens should remain silent. |
| **Breeze `R04`** | `NORMAL` (Control) | **FNATIC** (`TIME_EXPIRED`) | Balanced buys (`15,600` vs `19,000`, ratio `0.8211`), no plant, no 2+ player deficit reversal, `TIME_EXPIRED` win. | N/A | **N/A (Normal Silence):** Expected `NORMAL` round; RoundLens should remain silent. |

---

## 6. Known Data Limitations & Remaining Blockers

1. **Permission Blocker (Primary Reason for Conditional Go):** `vcthackathon-data` has no standalone open-data license file post-2024 hackathon; public demo display and external non-AWS LLM transmission rely on Riot's Legal Jibber Jabber fan-content policy and require explicit human approval (or user-provided GRID Open Access credentials).
2. **Round Index Discrepancy:** `metadata.currentGamePhase.roundNumber` is 0-indexed (`0..23`), whereas `roundStarted.roundNumber` / `roundDecided.result.roundNumber` are 1-indexed (`1..24`). Normalization must group strictly by `roundStarted`..`roundEnded` boundaries.
3. **Equipment Valuation Scope:** Snapshot inventories expose starting primary/secondary weapons and shield values (including carried-over fractional float armor such as `32.665802` in Breeze R23), **not** verified ability-charge credit prices. Equipment values must be labelled `weapon_plus_armor_starting_value`, never full buy value.
4. **Special Life-State & Post-Decision Events:** `playerRevived` (Sage), `playerDowned`/`playerRecovered` (KAY/O), and post-`DETONATE` `SPIKE` hazard deaths occur in real logs and must be modelled explicitly in Phase 2.
5. **Truncated Game Files in S3:** At least one game file in the series (`val:87c4f1e7-634e-4a21-aedd-f7c85649c2e0`) contained only 1 round (`324` events), so acquisition must verify round counts per map.

---

## 7. Explicit Go / No-Go Decision

**Decision: `CONDITIONAL GO — HUMAN APPROVAL REQUIRED`**

- **Why not `NO-GO`:** We have real, reproducible, multi-map VCT professional server telemetry (`48` verified rounds from `FNATIC vs Futbolist`) supporting **all three upset categories**, exact timestamps, weapons, objective events, and `RICH` contextual explanation potential.
- **Why not unconditional `GO`:** External LLM processing (Gemini) and public web display permissions for `vcthackathon-data` post-2024-hackathon are **governed by Riot Legal Jibber Jabber / pending explicit human confirmation**, and Source A (**GRID Open Access**) remains **`AWAITING_USER_ACTION`** (`https://riot.grid.gg/register`).
- **Required Human Decision Before Phase 2:**
  1. **Option 1 (Approve `vcthackathon-data` path):** Confirm proceeding with `vcthackathon-data` under Riot's Legal Jibber Jabber non-commercial fan-project terms (with required Riot attribution notice, no raw telemetry redistribution, no pro player photos, and only minimal derived facts sent to Gemini), **OR**
  2. **Option 2 (Activate Source A — GRID Open Access):** Register at `https://riot.grid.gg/register`, generate an API key, add `GRID_API_KEY=<your-key>` to local `.env`, and instruct me to verify GRID's VALORANT historical coverage before Phase 2.
