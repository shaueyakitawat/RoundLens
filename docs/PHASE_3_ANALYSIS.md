# RoundLens — Phase 3 Analysis & Regression Audit Report

**Date:** 2026-12-04  
**Rule Version:** `1.0.0` (`TriggerConfig` defaults)  
**Match Analyzed Locally:** `match:112138727088677911` (`vct_emea_stage_1_2024`, Futbolist [FUT Esports] vs FNATIC — Icebox & Breeze)  
**Storage:** Detailed restricted analysis JSONs stored strictly under gitignored `data/restricted/analysis/`

---

## 1. Aggregate Analysis Results (48 Real Professional Rounds)

| Metric | Measured Count | Notes |
|---|---|---|
| Total rounds analyzed | `48` | `24` Icebox + `24` Breeze |
| `UPSET` rounds | `7` | `4` Icebox (`R05, R07, R09, R20`) + `3` Breeze (`R03, R22, R23`) |
| `NORMAL` rounds | `40` | Silent (`OUTCOME_ONLY`, `eligible_for_ai_explanation=False`) |
| `INDETERMINATE` rounds | `1` | Breeze `R17` (`ECONOMY_UPSET` unevaluable due to `23.67` carried armor) |
| `ADVANTAGE_REVERSAL` triggers | `2` | Icebox `R20`, Breeze `R23` |
| `CLUTCH` triggers | `5` | Icebox `R07`, `R09`, `R20`; Breeze `R03`, `R22` |
| `ECONOMY_UPSET` triggers | `2` | Icebox `R05` (`0.2475`), Breeze `R22` (`0.2125`) |
| Multiple-trigger rounds | `2` | Icebox `R20` (`CLUTCH` + `ADVANTAGE_REVERSAL`), Breeze `R22` (`CLUTCH` + `ECONOMY_UPSET`) |
| Unevaluable triggers | `1` | `ADVANTAGE_REVERSAL: 0`, `CLUTCH: 0`, `ECONOMY_UPSET: 1` |
| `MEANINGFUL_INSIGHT` rounds | `7` | All 7 upsets carry verified contextual mechanisms |
| `LIMITED_EVIDENCE` rounds | `0` | — |
| `OUTCOME_ONLY` rounds | `40` | Normal rounds suppressed cleanly |
| `INSUFFICIENT_DATA` rounds | `1` | Breeze `R17` abstained |
| AI-explanation-eligible rounds | `7` | `7 / 48` total (`7 / 7` upsets) |
| Total contextual facts derived | `68` | Across `13` observed `fact_type` variants |

### Targeted Phase 2 Fix Documented (Section 5 Transparency)
- During initial Phase 3 inspection, Icebox `R24` and Breeze `R24` initially registered as `INDETERMINATE` (`ordered_kills_partial`) because the map-end `gameDecided` event (occurring *after* `roundDecided`) fell into `UNKNOWN` and set `has_unknown_event = True`. We applied a targeted fix in [`event_mapper.py`](../backend/app/normalization/event_mapper.py) (treating `gameDecided` as `NON_COMPETITIVE_RAW_KEYS`) and [`vct_hackathon.py`](../backend/app/normalization/vct_hackathon.py) (only setting `has_unknown_event` for `COMPETITIVE` events), resolving both `R24` rounds cleanly to `NORMAL` (`40` normal rounds).

---

## 2. Mandatory Regression Audit Summary (10 Target Rounds + 2 Normal Controls)

| Round | Classification (`Primary`) | Quality Gate | Audit Verification |
|---|---|---|---|
| **Icebox `R05`** | `UPSET` (`ECONOMY_UPSET`) | `MEANINGFUL_INSIGHT` | Futbolist `4,900` vs FNATIC `19,800` (`0.2475`); `EQUIPMENT_DISPARITY`, `UNDER_EQUIPPED_KILL_WEAPONS` (`Ability(ULTIMATE)` + `3` Sheriffs), `3`-kill unanswered run (`29.634s`), spike plant (`4v2`) & `DETONATE`. |
| **Icebox `R07`** | `UPSET` (`CLUTCH`) | `MEANINGFUL_INSIGHT` | `Chronicle` revived `Boaster` at `4v4` *before* `ATA KAPTAN` entered `1v2` (`DEFUSING`). `ATA KAPTAN` killed `Alfajer`, delaying `Chronicle`'s final defuse attempt to `~2.532s` remaining before `DETONATE` (`OBJECTIVE_BASED` clutch). Post-decision `Spike Explosion` kill excluded. |
| **Icebox `R09`** | `UPSET` (`CLUTCH`) | `MEANINGFUL_INSIGHT` | `cNed` `1v2` (`OBJECTIVE_BASED`, `DETONATE`); `6` defuse attempts / `5` interruptions leaving `~0.985s` at final defuse tap before detonation; post-decision `Spike Explosion` kill excluded. |
| **Icebox `R12`** | `NORMAL` | `OUTCOME_ONLY` | `Leo` downed `qRaxs` (KAY/O), `Chronicle` revived `Leo` at `0v4 -> 0v5`, FNATIC defused cleanly. No false numerical or clutch trigger fired. |
| **Icebox `R20`** | `UPSET` (`CLUTCH` + `ADVANTAGE_REVERSAL`) | `MEANINGFUL_INSIGHT` | `Chronicle` revived `Derke` at `4v4` (`150.27s`); `Derke` planted (`176.154s`). Futbolist scored `3` unanswered kills in `3.873s` (`3v1` reversal). `Boaster` won `1v3` via `2` Vandal kills + `3` defuse interruptions forcing `DETONATE` (`OBJECTIVE_BASED` clutch). |
| **Breeze `R03`** | `UPSET` (`CLUTCH`) | `MEANINGFUL_INSIGHT` | `Derke` entered `1v2` (`PLANTING`), eliminated `MrFaliN` and `cNed` with Vandal (`9.558s`), and defused (`SPIKE_DEFUSE`, `26.656s` post-plant). |
| **Breeze `R07`** | `NORMAL` | `OUTCOME_ONLY` | `qRaxs` downed and recovered (`PLAYER_DOWNED` / `PLAYER_RECOVERED`); Futbolist won `3v1` without ever entering `1v2` or trailing by `2+`. No false conventional clutch. |
| **Breeze `R17`** | `INDETERMINATE` | `INSUFFICIENT_DATA` | `ECONOMY_UPSET` = `UNEVALUABLE` (`ambiguous_damaged_armor_below_25:23.67`); `ADVANTAGE_REVERSAL` and `CLUTCH` independently `NOT_TRIGGERED`. Abstained cleanly instead of marking `NORMAL`. |
| **Breeze `R22`** | `UPSET` (`CLUTCH` + `ECONOMY_UPSET`) | `MEANINGFUL_INSIGHT` | FNATIC `4,250` vs Futbolist `20,000` (`0.2125`), `Boaster` `1v2` post-plant interrupting `yetujey`'s defuse with `Ability (GRENADE_ABILITY)` (`~5.695s` left at final tap -> `DETONATE` despite `0` attackers alive). Both triggers represented in `selected_evidence`. |
| **Breeze `R23`** | `UPSET` (`ADVANTAGE_REVERSAL`) | `MEANINGFUL_INSIGHT` | Futbolist led `5v3` (`102.248s`); FNATIC answered with `3` Vandal kills in `2.395s` (`5v3 -> 2v3`, `PARITY_RESTORED`, `ADVANTAGE_TRANSFERRED`), planted (`116.304s`), and closed `ELIMINATION`. |
| **Icebox `R04`, Breeze `R04`** | `NORMAL` | `OUTCOME_ONLY` | Balanced buys, no `2+` losing lead, no `1v2+`. Both remained silent. |

---

## 3. Three Development Evidence Packages Selected for Phase 4A

1. **Advantage Reversal — Breeze `R23`:** Captures `5v3` deficit erased by `3` unanswered Vandal kills (`Derke`, `Boaster`, `Leo`) in `2.395s` (no opposing response within `5.0s`), parity restoration, lead transfer, and subsequent spike plant (`3v2`).
2. **Clutch — Breeze `R03`:** Captures `Derke`'s `1v2` post-plant clutch (`Outlaw`/`Phantom` opponents), `2` Vandal eliminations in `9.558s`, and `SPIKE_DEFUSE` completion (`26.656s` after plant).
3. **Economy Upset — Icebox `R05`:** Captures `4,900` vs `19,800` (`0.2475`) equipment disparity, `Ability (ULTIMATE)` + `3` Sheriff eliminations (including `yetujey` double-kill) during a `3`-kill unanswered sequence, spike plant, and `DETONATE` victory.

---

## 4. Phase 4A Readiness & Limitations

- **Technically Ready:** All deterministic triggers, `68` typed contextual facts, compact `EvidencePackage` contracts, and held-out split templates ([`split_strategy.json`](../evaluation/ground_truth/split_strategy.json), [`held_out_template.json`](../evaluation/ground_truth/held_out_template.json)) are verified (`35/35` tests passing).
- **Remaining Blocker Before External LLM Calls (Phase 4A):** External Gemini transmission permission for `vcthackathon-data` and `GEMINI_API_KEY` configuration remain pending human confirmation.
