# RoundLens — Alternative Real Match Data Sources Assessment & Minimal Integration

**Date:** 2026-12-05  
**Baseline Commit:** `7bd1f2cfa213aff86afb5edabbebf39d193ac24a`  
**Outcome Summary:**
- **Valoscribe (`SphinxNumberNine/valoscribe`):** Evaluated across all `71` processed Champions 2025 maps (`62` passing internal validation). **Not integrated** — lacks economy/weapon telemetry (`0/3` economy, `2/3` life-state triggers with post-`round_end` death lag), lacks dataset/upstream Riot & VLR rights beyond the software MIT license (`ACCESS_BLOCKED` on VLR automated scraping + unverified Riot broadcast redistribution), and fails external AI permission checks.
- **VCT Reference (`vct-reference.com/dataset`, `vct.duckdb`):** Verified as a **round-level aggregate Completed-Round Review source** (`2/3` triggers supported: `CLUTCH` via explicit `notables` + `ECONOMY_UPSET` via coverage-gated `loadout_t0`/`loadout_t1`, with `ADVANTAGE_REVERSAL` kept `UNEVALUABLE` and zero fabricated timelines). Implemented a minimal, fail-closed **Completed-Round Review API** (`/api/v1/round-review/...`) serving strictly **`DETERMINISTIC_SUMMARY`** explanations (`EXTERNAL_MODEL_INFERENCE = DENIED`) while keeping the `9` synthetic replay fixtures, AI cache, and frontend untouched.

---

## 1. Route 1 — Valoscribe (`SphinxNumberNine/valoscribe`) Inspection

### Actual Files & Code Audited
- Repository metadata, [`LICENSE`](https://github.com/SphinxNumberNine/valoscribe/blob/main/LICENSE), and [`README.md`](https://github.com/SphinxNumberNine/valoscribe/blob/main/README.md).
- Pipeline validators & scripts: `scripts/validate_event_logs.sh`, `scripts/validate_pipeline_outputs.py`, `src/valoscribe/validation/outputs.py`, `src/valoscribe/validation/events.py`.
- State/OCR orchestration modules: `src/valoscribe/orchestration/game_state_manager.py`, `round_manager.py`, `player_state_tracker.py`, `src/valoscribe/detectors/killfeed_detector.py`.
- All `71` processed map bundles under `champs2025_processed_vods/` (`26` series; `event_log.jsonl`, `frame_states.csv`, `metadata.json`, `series_metadata.json`). No VLR scraping or video-download workflows were executed.

### Candidate Map Detailed Capability Audit (`542274_team_heretics_vs_giantx/map1_ascent`)
- **Validation pass rate across dataset:** `62 / 71` Champions 2025 maps pass `validate_outputs(out_dir, full_map=True)`; `9 / 71` fail with `Unbalanced round lifecycle` (`542209/map1_sunset`, `542210/map1_corrode`, `542269/map1_abyss`, `542270/map1_ascent`, `542272/map3_abyss`, `542272/map5_sunset`, `542273/map2_abyss`, `542279/map1_sunset`, `542279/map2_corrode`). Opening `8` Champions series were also excluded by Valoscribe due to a different HUD layout.
- **Identity & round outcomes on `542274/map1_ascent`:** `17` rounds (*Team Heretics* `13` – *GIANTX* `4`), `119` kills == `119` deaths; **all `17/17` round winners match `vct.duckdb` (`game_id=233486`)**.
- **Supported triggers on clean Valoscribe maps:** `ADVANTAGE_REVERSAL` and `CLUTCH` (e.g., Round 15 *RieNs* `1v2` clutch against *ara* and *grubinho*, verified against `vct.duckdb` `clutch_1v2`).
- **Critical discrepancies between `README.md` and actual files + OCR limitations:**
  1. **Zero economy, credits, shields, or kill weapons (`ECONOMY_UPSET` UNSUPPORTED across `0 / 71` maps):** Although `README.md` documents `player_{i}_credits`, `player_{i}_shield`, and `"weapon": "Vandal"`, actual `frame_states.csv` files (`119` columns) contain **zero `credits` or `shield` columns**, and **`weapon` is `None` in all `8,921` kills across the `62` passing maps** (`10,230` total kills across `71` maps). Active frames contain numeric `armor` (e.g., `25`, `50`, plus blank/damaged OCR values), whereas `PREROUND` and frame 0 of `ACTIVE_ROUND` show `''` before stabilizing on frame 2 (`['25','25','25','25','25','25','50','50','25','50']` in R15).
  2. **Post-`round_end` finishing kills (`16 / 17` rounds on `542274/map1_ascent`, `1,117 / 10,230 = 10.9%` across `71` maps):** Because `PlayerStateTracker.DEATH_THRESHOLD = 2` frames delays death confirmation (`~0.234s–0.467s` at `~4.28 FPS`) while scoreboard OCR advances immediately, the round-ending kill (including *RieNs* killing *grubinho* to win the R15 `1v2` clutch!) is logged `0.23s–2.10s` *after* `round_end`.
  3. **Missing objective resolutions & noisy revivals:** `spike_defuse` and `round_end.ending_reason` are absent (only unattributed `spike_plant` exists). All `29` `revival` events across the `71` maps occur at `game_timer = 98.0s–99.0s` (UI fade-in false deaths on 4 Paper Rex Ascent maps, never genuine mid-round Sage/Clove revives); `2,410 / 10,230` kills carry OCR confidence `< 0.85`; timer OCR occasionally jumps (`10.19s -> 6.00s` in R15 `t=1831.16s`).

### Valoscribe Usage Rights & Unresolved Blockers
- **Software license vs. data rights:** `LICENSE` is **MIT License (`Copyright (c) 2026 Ashwath Krishnan`)**, covering software only. Processed artifacts under `champs2025_processed_vods/` combine **VLR.gg HTML scraping** (`match_url` in every `metadata.json`; automated scraping is explicitly prohibited by `vlr.gg/terms`, marked `ACCESS_BLOCKED` in `docs/DATA_PERMISSIONS.md`) with **YouTube broadcast VOD extraction** (`vod_url` of Riot Games VCT streams).
- **Decision by action (fail-closed):** Local evaluation only (`NO` upstream permission for processed dataset redistribution, public replay display, persistent external cache, or external Gemini inference).
- **Concise Author Permission Inquiry (if ever pursued later):**
  > *"Hi Ashwath — I'm building RoundLens, a free non-commercial esports round-analysis portfolio app displaying deterministic post-round insights under Riot Games' Legal Jibber Jabber. May I have written permission to display derived structural round summaries from select maps in `champs2025_processed_vods/` with attribution to Valoscribe, and can you confirm whether Riot/VLR broadcast source constraints restrict redistribution or AI API processing of the extracted logs?"*

---

## 2. Route 2 — VCT Reference (`vct.duckdb`) Inspection

### Dataset & Terms Verified (`https://vct-reference.com/dataset`, `/terms`, `/methodology`, `/faq`, `/privacy`)
- **Database inspected (`data/raw/vct.duckdb`, `13.9 MB`):** `2,930` series (`2021-03-08` through `2026-10-18`), `7,398` maps (`6,092` with both `performance_available = TRUE` and `economy_available = TRUE`), `156,769` rounds, `260,614` `notables` (`two_k: 172,514`, `three_k: 53,289`, `clutch_1v1: 13,377`, `four_k: 11,032`, `clutch_1v2: 6,913`, `clutch_1v3: 1,794`, `five_k: 1,339`, `clutch_1v4: 318`, `clutch_1v5: 38`), `164,840` `kill_matrix`, `73,976` `player_map`, `1,227` `players`, `225` `teams`, `10,040` `stat_source` rows (`5,020` `detail/feed`, `5,020` `kill_matrix/feed`), and `23` `feed_fill_meta` rows (benchmarking feed-backfilled stats at `>= 98%` exact agreement).
- **Missing vs. zero separation verified:** Across `1,306` maps with `economy_available = FALSE` (`27,600` rounds), `loadout_t0` is strictly `NULL` (`0` fake zeros). Across `6,092` maps with `economy_available = TRUE` (`129,169` rounds), `340` rounds have `NULL` economy while `3` rounds carry genuine `0` values (`128,823` have both positive `> 0`). Note also `rounds.side` records **the winning team's side**, not always `team0`.
- **Terms & restrictions:**
  - `vct-reference.com/dataset` publishes `vct.duckdb` *"Free to use, including commercially, with no warranty ... A link back to vct-reference.com is appreciated."*
  - `vct-reference.com/terms` specifies **"informational and entertainment purposes only"** (strictly prohibiting betting, gambling, fantasy sports, or financial decisions) and notes creation under **Riot Games' "Legal Jibber Jabber"** policy (`matches.url` cites `vlr.gg`).
  - **Unresolved external AI restriction:** Because underlying telemetry derives from public match pages (`vlr.gg`) and Riot IP under Legal Jibber Jabber (which forbids commercial products and does not grant external LLM API rights), **`EXTERNAL_MODEL_INFERENCE` stays DENIED / fail-closed** in `backend/app/ai/permissions.py`. **Completed-Round Review using deterministic summaries** under non-commercial Legal Jibber Jabber + `vct-reference.com` attribution IS cleanly supportable.

---

## 3. Side-by-Side Comparison Matrix

| Criterion | Valoscribe (`champs2025_processed_vods/`) | VCT Reference (`vct.duckdb`) |
|---|---|---|
| **Official Pro Match Coverage** | `71` Champions 2025 maps (`62` pass structure; `8` opening series missing) | `2,930` series / `7,398` maps (`6,092` perf + econ complete, 2021–2026) |
| **Ordered Intra-Round Kills** | **Available** (`10.9%` ending kills delayed after `round_end`; `<0.85` conf on `23.6%`) | **Missing** (round-level aggregates & unordered `notables` only) |
| **Starting Equipment Values** | **Missing** (`0/71` credits/shield/weapons; README docs inaccurate) | **Available** (`economy_available`-gated `loadout_t0`/`loadout_t1`, `SOURCE_LOADOUT_VALUE`) |
| **Objective Evidence** | Unattributed `spike_plant` only (zero defuses / ending reasons) | Verified round-level `outcome` (`elimination`, `defuse`, `bomb_detonated`, `time_expired`) |
| **Player Identity Reliability** | VLR-scraped roster mapped via agent slots (`4` PRX maps had fade-in false deaths/revives) | Canonical `player_id`, `player_map` agents, per-map K/D/A & `notables.opponents` |
| **Supported RoundLens Triggers** | `ADVANTAGE_REVERSAL`, `CLUTCH` (needs post-`round_end` fix); `0/3` `ECONOMY_UPSET` | `CLUTCH` (explicit `1v2+` `notables`), `ECONOMY_UPSET`; `ADVANTAGE_REVERSAL` `UNEVALUABLE` |
| **Publication Permissions** | **Denied / Blocked** (MIT code only; VLR scraping ToS + Riot YouTube VODs unapproved) | **Conditional Non-Commercial Permitted** (`vct-reference.com` + Riot Legal Jibber Jabber, no betting/finance) |
| **External AI / LLM Permissions** | **Denied** (unverified upstream rights) | **Denied (Fail-Closed)** (unresolved upstream VLR/Riot external LLM clearance) |
| **Integration Scope** | Blocked without upstream & author clearance | **Low-complexity minimal Completed-Round Review adapter implemented cleanly** |

---

## 4. Minimal Authorized Implementation Performed (VCT Reference Completed-Round Review)

Zero changes were made to detector thresholds (`min_advantage_margin=2`, `min_clutch_opponents=2`, `max_winner_equipment_ratio=0.60`), the `9` synthetic replay fixtures, the `frontend/` UI, or the fail-closed Gemini AI guardrails:

1. **Snapshot & Canonical Normalizer:**
   - [`backend/app/normalization/vct_reference.py`](../backend/app/normalization/vct_reference.py) (`VctReferenceNormalizer` + `extract_vct_reference_map_payload`) and [`backend/scripts/import_vct_reference.py`](../backend/scripts/import_vct_reference.py).
   - Exported & checksum-verified flagship candidate match [`data/real_review/vct_reference_754730_283266.json`](../data/real_review/vct_reference_754730_283266.json) (SHA-256: `17f7c35b21404c72d919f8b58d4e089eef08861305021b1842972809ac233f28`): **Valorant Champions 2026 Upper Quarterfinals — *100 Thieves* vs *G2 Esports* on Ascent (`11–13`, `24` rounds)** (`performance_available=True`, `economy_available=True`, `stat_source=[]`, omitting `vlr.gg` URLs).
   - Every canonical `Round` keeps `events=[]` and `round_review_only=True` (zero synthetic timeline fabrication) and sets `ordered_kills=MISSING`, `reliable_alive_states=MISSING`, `reliable_timestamps=MISSING`, `individual_loadouts=MISSING`, `kill_weapons=MISSING`, `objective_events=PARTIAL`, `starting_team_equipment_values=VERIFIED` (`SOURCE_LOADOUT_VALUE`), `explicit_clutch_events=VERIFIED`, and `verified_round_outcomes=VERIFIED`.
2. **Engine & Provenance Extensions:**
   - Added `SourceProvenanceClass.VCT_REFERENCE_ROUND_LEVEL` and `verify_vct_reference_snapshot()` in [`backend/app/ai/permissions.py`](../backend/app/ai/permissions.py) (`LOCAL_PROCESSING`, `PUBLIC_DISPLAY`, `DERIVED_DATA_PUBLICATION`, `CACHE_PERSISTENCE` permitted; **`EXTERNAL_MODEL_INFERENCE` and `LOCAL_MODEL_INFERENCE` explicitly DENIED**). Isolated cache paths outside `evaluation/cache/synthetic/` in [`backend/app/ai/cache.py`](../backend/app/ai/cache.py).
   - Extended [`backend/app/schemas/capabilities.py`](../backend/app/schemas/capabilities.py), [`backend/app/schemas/round.py`](../backend/app/schemas/round.py) (`ExplicitClutchRecord`, `ExplicitMultiKillRecord`), [`backend/app/schemas/facts.py`](../backend/app/schemas/facts.py) (`ValuationMethod.SOURCE_LOADOUT_VALUE`), [`backend/app/engine/upset_detector.py`](../backend/app/engine/upset_detector.py), [`contextual_facts.py`](../backend/app/engine/contextual_facts.py), [`evidence_integrity.py`](../backend/app/engine/evidence_integrity.py), [`insight_quality.py`](../backend/app/engine/insight_quality.py), and deterministic rendering in [`narrative_renderer.py`](../backend/app/ai/narrative_renderer.py) / [`narrative_validation.py`](../backend/app/ai/narrative_validation.py).
3. **Separate Completed-Round Review Endpoints:**
   - Added [`backend/app/api/routes/round_review.py`](../backend/app/api/routes/round_review.py) (`/api/v1/round-review/matches` and `/api/v1/round-review/matches/{match_id}/maps/{map_id}`) in [`backend/app/api/router.py`](../backend/app/api/router.py), [`backend/app/repositories/dataset_repository.py`](../backend/app/repositories/dataset_repository.py), and [`backend/app/services/replay_service.py`](../backend/app/services/replay_service.py).
   - Responses explicitly declare `review_mode="COMPLETED_ROUND_REVIEW"`, `chronological_replay_available=False`, `external_llm_permitted=False`, required attribution + prohibited-use notices, and `GenerationSource.DETERMINISTIC_SUMMARY` (`model_identifier=None`). `/api/v1/matches` continues to serve strictly the `9` synthetic replay datasets.

### Audited Results on Imported Pro Match `754730 / 283266` (*100 Thieves vs G2 Esports*, Ascent)
- **`R06` (`ECONOMY_UPSET` | `LIMITED_EVIDENCE` | `DETERMINISTIC_SUMMARY`):** *G2 Esports* (`10,550`) defeated *100 Thieves* (`24,350`, `0.4333x`) via `time_expired` with *valyn* `2K` (*trent* `1v1` properly stayed `NOT_TRIGGERED` under `1v2` clutch rule).
- **`R12` (`CLUTCH` | `LIMITED_EVIDENCE` | `DETERMINISTIC_SUMMARY`):** *BABYBAY* converted a `1v2` clutch for *G2 Esports* with `DEFUSE` completion (`24,250` vs `18,500`, no economy trigger).
- **`R14` (`CLUTCH` + `ECONOMY_UPSET` | `LIMITED_EVIDENCE` | `DETERMINISTIC_SUMMARY`):** *Asuna* converted a `1v2` clutch for *100 Thieves* while out-equipped `1,550 vs 15,450` (`0.1003x`).
- **`R15` (`ECONOMY_UPSET` | `LIMITED_EVIDENCE` | `DETERMINISTIC_SUMMARY`):** *G2 Esports* (`11,950`) defeated *100 Thieves* (`21,000`, `0.569x`) with *valyn* `3K` (*leaf* `1v1` stayed `NOT_TRIGGERED`).
- **Remaining `20 / 24` rounds:** Classified strictly as **`INDETERMINATE`** because `ADVANTAGE_REVERSAL` is `UNEVALUABLE` (`ordered_kills=MISSING`).

---

## 5. Verification & Remaining Blockers

- **Tests Added & Executed:** [`backend/tests/test_vct_reference_review.py`](../backend/tests/test_vct_reference_review.py) (checksum parity against `data/raw/vct.duckdb`, `NULL`-vs-`0` gating, `ADVANTAGE_REVERSAL = UNEVALUABLE`, `EXTERNAL_MODEL_INFERENCE` fail-closed denial, synthetic cache isolation, and `/api/v1/round-review` contract separation). Full backend `.venv/bin/pytest -q` passed (**`95 passed in 19.10s`**) and frontend `npm run typecheck` (`0` errors) + `vitest run` passed (**`25 / 25`**) after the final code edit.
- **Exact Remaining Blockers:**
  1. **Real Intra-Round Chronological Replay:** Blocked until either GRID commercial File Download / Series Events access (`HTTP 403` on Open Access), written Riot post-hackathon authorization for `vcthackathon-data` (`112138727088677911`), or explicit upstream Riot + VLR clearance for VOD-derived pipelines like Valoscribe (plus fixing economy/post-round death timing).
  2. **External LLM Inference on Pro Telemetry:** Blocked unless upstream Riot/VLR/GRID terms explicitly authorize third-party commercial LLM API transmission.
