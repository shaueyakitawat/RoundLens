# RoundLens — Data Quality & Real-Match Normalization Report (Phase 2)

**Date:** 2026-12-04  
**Canonical Schema Version:** `2.0.0`  
**Match Normalized Locally:** `match:112138727088677911` (`vct_emea_stage_1_2024`, Futbolist [FUT Esports] vs FNATIC)  
**Storage Location:** Gitignored `data/restricted/processed/` (not committed or transmitted externally)

---

## 1. Normalization & Cross-Validation Summary

| Metric | Measured Result |
|---|---|
| Maps normalized | `2` (`Icebox` `13-11` Futbolist; `Breeze` `11-13` FNATIC) |
| Total rounds processed | `48` (`24` Icebox + `24` Breeze) |
| Accepted complete rounds | `48` |
| Rejected incomplete rounds | `0` |
| Competitive events normalized | `765` |
| Post-decision events excluded | `115` (includes `7` post-decision `KILL` events) |
| Resurrection (`PLAYER_REVIVED`) events handled | `3` (Icebox `R07`, `R12`, `R20`) |
| KAY/O (`PLAYER_DOWNED` / `PLAYER_RECOVERED`) events | `3` (Icebox `R12` downed; Breeze `R07` downed + recovered) |
| Rounds with `RELIABLE` alive states | `48 / 48` |
| Rounds with valid equipment comparisons | `47 / 48` (`Breeze R17` excluded conservatively due to `23.67` armor) |
| Rounds with `RELIABLE` objective states | `48 / 48` |
| Source snapshot alive-state cross-checks | `48 / 48` (`0` mismatches) |
| Score progression mismatches | `0` |
| Invalid state transitions | `0` |
| Independent cross-check vs `vct.duckdb` (`341823`) | `48 / 48` round winners match; `48 / 48` ending reasons match |

---

## 2. Observed Data-Quality Issues (48 Real Rounds)

1. **`POST_DECISION_EVENT` (`INFO`, 7 kill records across 6 rounds):**
   - Icebox `R07`, `R09`, `R11`, `R14` and Breeze `R20`: defending survivor killed by `Spike Explosion` (`hazard:SPIKE`) immediately after `ROUND_DECIDED (DETONATE)`.
   - Breeze `R10`: `2` post-decision player kills (`Classic`, `Vandal`) after `ROUND_DECIDED`.
   - **Handling:** Excluded cleanly into `excluded_post_decision_event_ids`; zero effect on competitive surviving counts or outcomes.
2. **`INCOMPLETE_LOADOUT` (`WARNING`, 1 round — Breeze `R17`):**
   - `cNed` entered Breeze `R17` with `starting_armor_points = 23.67` (`ambiguous_damaged_armor_below_25:23.67`).
   - **Handling:** Conservatively marked `cNed`'s loadout `UNCERTAIN` and Breeze `R17` equipment comparison ineligible (`47/48`), without degrading Breeze `R17` alive-state (`RELIABLE`) or objective capabilities.
3. **`UNKNOWN_EVENT_TYPE` (`WARNING`, 2 rounds — Icebox `R24`, Breeze `R24`):**
   - Map-ending `gameDecided` appeared inside Round 24 where `roundEnded` was omitted.
   - **Handling:** Retained as `UNKNOWN` with warning without altering competitive round state.

---

## 3. Mandatory 10-Round State Reconstruction Audit

*(State reconstruction & factual audit only — no Phase 3 upset classifications assigned; restricted raw payloads omitted.)*

| Round | Winner (`Reason`) | Score `Before -> After` | Starting `DERIVED_WEAPON_PLUS_ARMOR` (Futbolist vs FNATIC) | Key Chronological Competitive Events & Transitions | Resurrection / Temp States | Objective State | Post-Decision Excluded | Warnings & Reconstruction Reliability |
|---|---|---|---|---|---|---|---|---|
| **Icebox `R05`** | Futbolist (`DETONATE`) | `2-2 -> 3-2` | `4,900` vs `19,800` (`eligible=True`) | `cNed` Ability(ULT) -> `Chronicle` (`5v4`), `Derke` Phantom -> `cNed` (`4v4`), `qRaxs` Sheriff -> `Leo` (`4v3`), `yetujey` Sheriff -> `Derke` (`4v2`), `ATA KAPTAN` plants (`80.309s`), `Alfajer` defuse start/stop (`93.684s–93.809s`), `yetujey` Sheriff -> `Boaster` (`4v1`), spike detonates (`125.318s`). | None | `DETONATED` (`derived=False`) | `2` (`ROUND_ENDING`, `ROUND_END`) | None; **`RELIABLE`** |
| **Icebox `R07`** | Futbolist (`DETONATE`) | `4-2 -> 5-2` | `19,500` vs `17,100` (`eligible=True`) | `Derke`->`cNed` (`4v5`), `qRaxs`->`Boaster` (`4v4`), `MrFaliN` plants (`104.73s`), `Chronicle` revives `Boaster` (`4v5`), `MrFaliN`->`Boaster` (`4v4`), `Alfajer`->`yetujey` (`3v4`), `qRaxs`->`Derke` (`3v3`), `Alfajer`->`qRaxs` (`2v3`), `MrFaliN`->`Leo` (`2v2`), `Alfajer`->`MrFaliN` (`1v2`), defuse checkpoint (`144.425s`), `ATA KAPTAN`->`Alfajer` (`1v1`), `Chronicle`->`ATA KAPTAN` (`0v1`), defuse retap (`147.198s`) before detonation (`149.737s`). | `PLAYER_REVIVED` (`Chronicle -> Boaster`, `113.146s`) | `DETONATED` (`derived=False`) | `3` (incl. `Chronicle` post-decision `Spike Explosion` death) | `POST_DECISION_EVENT` (`INFO`); **`RELIABLE`** |
| **Icebox `R12`** | FNATIC (`SPIKE_DEFUSE`) | `9-2 -> 9-3` | `19,800` vs `14,550` (`eligible=True`) | `Leo`->`cNed` (`4v5`), `Leo` downs `qRaxs` (`active=(3,5)`, `alive=(4,5)`), `yetujey` plants (`58.701s`), `Leo`->`yetujey` (`3v5`), `Leo`->`ATA KAPTAN` (`2v5`), `MrFaliN`->`Leo` (`2v4`), `Derke`->`MrFaliN` (`1v4`), `Leo`->`qRaxs` (`0v4`), `Chronicle` revives `Leo` (`0v5`), defuse completed at `ROUND_DECIDED` (`83.023s`). | `PLAYER_DOWNED` (`Leo -> qRaxs`, `58.455s`); `PLAYER_REVIVED` (`Chronicle -> Leo`, `74.724s`) | `DEFUSED` (`derived=True` via `SPIKE_DEFUSE`) | `4` (incl. `SPIKE_DEFUSE_STOPPED`, `SWITCHING_TEAMS`) | None; **`RELIABLE`** |
| **Icebox `R20`** | FNATIC (`DETONATE`) | `10-9 -> 10-10` | `20,700` vs `23,000` (`eligible=True`) | `Derke`->`MrFaliN` (`4v5`), `qRaxs`->`Derke` (`4v4`), `Chronicle` revives `Derke` (`4v5`), `cNed`->`Chronicle` (`4v4`), `Alfajer`->`cNed` (`3v4`), `Derke` plants (`176.154s`), `yetujey`->`Derke` (`3v3`), `qRaxs`->`Alfajer` (`3v2`), `qRaxs`->`Leo` (`3v1`), `Boaster`->`qRaxs` (`2v1`), `Boaster`->`ATA KAPTAN` (`1v1`), `yetujey` fakes twice, kills `Boaster` (`1v0`, `214.925s`), taps defuse (`215.136s–216.081s`), spike detonates (`221.167s`). | `PLAYER_REVIVED` (`Chronicle -> Derke`, `150.27s`) | `DETONATED` (`derived=False`) | `2` (`ROUND_ENDING`, `ROUND_END`) | None; **`RELIABLE`** |
| **Breeze `R03`** | FNATIC (`SPIKE_DEFUSE`) | `2-0 -> 2-1` | `15,200` vs `17,700` (`eligible=True`) | `yetujey`->`Boaster` (`5v4`), `Alfajer`->`yetujey` (`4v4`), `Chronicle`->`ATA KAPTAN` (`3v4`), `qRaxs`->`Alfajer` (`3v3`), `Leo`->`qRaxs` (`2v3`), `cNed`->`Leo` (`2v2`), `cNed`->`Chronicle` (`2v1`), `MrFaliN` plants (`76.552s`), `Derke`->`MrFaliN` (`1v1`), `Derke`->`cNed` (`0v1`), `Derke` starts defuse (`96.2s`), hits checkpoint (`99.669s`), `ROUND_DECIDED` (`103.208s`). | None | `DEFUSED` (`derived=True` via `SPIKE_DEFUSE`) | `3` (incl. `SPIKE_DEFUSE_STOPPED`) | None; **`RELIABLE`** |
| **Breeze `R07`** | Futbolist (`DETONATE`) | `4-2 -> 5-2` | `18,300` vs `20,100` (`eligible=True`) | `Derke`->`cNed` (`4v5`), `qRaxs`->`Derke` (`4v4`), `Chronicle` downs `qRaxs` (`43.198s`? `active=(3,4)` -> `ATA KAPTAN`->`Chronicle` `active=(3,3)`), `ATA KAPTAN` recovers `qRaxs` (`48.137s`, `active=(4,3)`), `Leo`->`yetujey` (`3v3`), `qRaxs`->`Leo` (`3v2`), `MrFaliN`->`Boaster` (`3v1`), `ATA KAPTAN` plants (`67.549s`), spike detonates (`112.563s`). | `PLAYER_DOWNED` (`qRaxs`), `PLAYER_RECOVERED` (`ATA KAPTAN -> qRaxs`, `48.137s`) | `DETONATED` (`derived=False`) | `2` | None; **`RELIABLE`** |
| **Breeze `R22`** | FNATIC (`DETONATE`) | `11-10 -> 11-11` | `20,000` vs `4,250` (`eligible=True`) | `Leo`->`qRaxs` (`4v5`), `Alfajer`->`MrFaliN` (`3v5`), `cNed`->`Alfajer` (`3v4`), `Derke` plants (`126.822s`), `yetujey` double (`3v3`, `3v2`), `Derke` Classic -> `cNed` (`2v2`), `ATA KAPTAN`->`Derke` (`2v1`), `Boaster` Ability(GRENADE) -> `yetujey` (`1v1`, interrupting defuse), `ATA KAPTAN` Classic -> `Boaster` (`1v0`, `169.35s`), spike detonates (`171.827s`). | None | `DETONATED` (`derived=False`) | `2` | None; **`RELIABLE`** |
| **Breeze `R23`** | FNATIC (`ELIMINATION`) | `11-11 -> 11-12` | `19,500` vs `18,900` (`eligible=True`, `ATA KAPTAN` `32.67` `DAMAGED_HEAVY` nominal `1000`) | `MrFaliN`->`Alfajer` (`5v4`), `qRaxs`->`Chronicle` (`5v3`), `Derke`->`MrFaliN` (`4v3`, `110.165s`), `Boaster`->`qRaxs` (`3v3`, `111.246s`), `Leo`->`cNed` (`2v3`, `112.56s`), `Derke` plants (`116.304s`), `ATA KAPTAN`->`Derke` (`2v2`), `Boaster`->`ATA KAPTAN` (`1v2`), `Leo`->`yetujey` (`0v2`, `139.822s`). | None | `PLANTED` (`derived=False`) | `2` | `ATA KAPTAN` `32.67` `DAMAGED_HEAVY` note; **`RELIABLE`** |
| **Icebox `R04`** *(Ordinary Control)* | FNATIC (`ELIMINATION`) | `2-1 -> 2-2` | `17,550` vs `18,300` (`eligible=True`) | `Alfajer`->`MrFaliN` (`4v5`), `Derke`->`yetujey` (`3v5`), `cNed`->`Boaster` (`3v4`), `Derke`->`qRaxs` (`2v4`), `Leo` Ability(`ABILITY_1`)->`ATA KAPTAN` (`1v4`), `cNed`->`Derke` (`1v3`), `cNed`->`Alfajer` (`1v2`), `Chronicle`->`cNed` (`0v2`). | None | `NOT_PLANTED` (`derived=False`) | `2` | None; **`RELIABLE`** |
| **Breeze `R04`** *(Ordinary Control)* | FNATIC (`TIME_EXPIRED`) | `2-1 -> 2-2` | `19,000` vs `15,600` (`eligible=True`) | `Derke`->`ATA KAPTAN` (`4v5`), `MrFaliN`->`Derke` (`4v4`), `Chronicle`->`yetujey` (`3v4`), `cNed`->`Leo` (`3v3`), `Alfajer`->`cNed` (`2v3`), `Chronicle`->`MrFaliN` (`1v3`), `ROUND_DECIDED` (`TIME_EXPIRED`). | None | `NOT_PLANTED` (`derived=False`) | `2` | None; **`RELIABLE`** |
