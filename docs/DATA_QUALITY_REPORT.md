# RoundLens — Aggregate Data Quality & Normalization Diagnostics

**Last Updated:** 2026-12-04 (Phase 4A.1 Sanitized Aggregate Public View + Intermediate Snapshot Audit)  
**Canonical Schema Version:** `2.0.0` (Fact Schema: `2.1.0`)  
**Detailed Restricted Per-Round Report:** Relocated to gitignored `data/restricted/reports/PHASE_2_DATA_QUALITY_DETAILED.md` (and raw snapshots remain locally in `data/raw/`).

---

## 1. Aggregate Local Normalization & Validation Summary

Local verification processed `48` complete rounds across `2` professional maps (`24` + `24` rounds) under `LOCAL_PROCESSING` permission (`data/raw/` gitignored):

| Metric | Aggregate Result |
|---|---|
| Maps normalized | `2` |
| Total rounds processed | `48` (`48` complete, `0` rejected incomplete) |
| Competitive events normalized | `765` |
| Post-decision events excluded cleanly | `115` (`7` post-decision `KILL` events excluded across `6` rounds) |
| Resurrection (`PLAYER_REVIVED`) events handled | `3` |
| KAY/O (`PLAYER_DOWNED` / `PLAYER_RECOVERED`) events handled | `3` |
| Rounds with `RELIABLE` alive states | `48 / 48` |
| Rounds with valid starting equipment comparisons | `47 / 48` (`1` round conservatively marked `UNRELIABLE` due to carried fractional armor `< 25`) |
| Rounds with `RELIABLE` objective states | `48 / 48` |
| Score progression mismatches | `0` |
| Independent cross-check vs `vct.duckdb` | `48 / 48` round winners & ending reasons match |

---

## 2. Phase 4A.1 Strengthened Intermediate Snapshot Cross-Validation

In Phase 4A.1, [validator.py](../backend/app/normalization/validator.py) was upgraded from checking only `1` end-of-round snapshot per round (`48` checks total) to checking **every usable raw snapshot inside every round aligned by `source_sequence_number`**:

| Metric | Phase 2 Baseline | Phase 4A.1 Result (All Local Rounds) |
|---|---|---|
| Total intermediate raw snapshot comparisons (`snapshot_checks`) | `48` | **`7,699`** |
| Independent snapshot-verified rounds | `48` (end-only) | **`48 / 48`** |
| Reconstruction-only rounds | `0` | **`0`** |
| Turning-point (`>= 2` survivor differential) checks | Not tracked separately | **`749`** |
| Resurrection / downed-interval checks | Not tracked separately | **`23`** |
| Skipped snapshots (pre-IN_ROUND / post-decision) | `0` | **`325`** |
| Unavailable snapshots (unmapped / missing fields) | `0` | **`0`** |
| Genuine snapshot mismatches (`snapshot_mismatches`) | `0` | **`0`** |

Any genuine intermediate snapshot disagreement in future datasets now sets `ROUND_STATE` to `StateQuality.UNCERTAIN` and downgrades `round.capabilities.reliable_alive_states` to `CapabilityStatus.UNRELIABLE` rather than silently suppressing discrepancies.

---

## 3. Aggregate Data-Quality Issue Categories Observed Locally

1. **`POST_DECISION_EVENT` (`INFO`):** `7` post-decision kills (primarily post-detonation spike hazard deaths and post-`ROUND_DECIDED` kills) separated cleanly into `excluded_post_decision_event_ids`.
2. **`INCOMPLETE_LOADOUT` (`WARNING`):** `1` round exhibited carried fractional shield `< 25`, conservatively disqualifying that round's economy comparison while keeping alive-state & objective capabilities intact.
3. **`UNKNOWN_EVENT_TYPE` (`WARNING`):** Map-ending non-competitive event records retained transparently as `NON_COMPETITIVE_RAW_KEYS` without corrupting competitive round counts.
