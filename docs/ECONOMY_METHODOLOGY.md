# RoundLens — Economy & Equipment Valuation Methodology (Phase 2)

**Implementation:** [`backend/app/engine/economy.py`](../backend/app/engine/economy.py)  
**Valuation Label:** `DERIVED_WEAPON_PLUS_ARMOR`

---

## 1. Scope & Explicit Limitations

- Upstream VCT Hackathon telemetry does **not** emit a pre-computed Riot round-start team equipment total.
- Therefore, RoundLens computes starting equipment deterministically from each player's starting inventory and shield points, explicitly labelled **`DERIVED_WEAPON_PLUS_ARMOR`**.
- **Utility Exclusion:** Agent ability charges (`abilityUsed` / `abilities[]`) are **excluded** (`utility_value = null`) because snapshot ability charges do not reliably separate signature free abilities from purchased charges across carryovers. Never present `DERIVED_WEAPON_PLUS_ARMOR` as total buy value.

---

## 2. Starting Snapshot Selection

- For each round, `VctHackathonNormalizer._select_starting_snapshot()` selects the **earliest `snapshot` after `IN_ROUND` begins and strictly before any `playerDied` or `damageEvent`** (`snapshot_selection_method = "earliest_in_round_snapshot_before_combat"`).
- This prevents buy-phase buy/sell churn from skewing inventories while capturing final pre-combat equipment before combat damage or pickups occur.
- If no pre-combat `IN_ROUND` snapshot exists, it falls back to the last `ROUND_STARTING` snapshot (`"fallback_last_round_starting_snapshot"`).

---

## 3. Patch-Specific Price Registry (`Patch 8.07`)

- Verified `gameVersion` in inspected match `112138727088677911` (`Icebox` and `Breeze`): **`08.07.00.2460481`** (VALORANT Patch 8.07, Episode 8).
- Verified Patch `8.07` credit prices in `PATCH_8_07_WEAPON_PRICES`:
  - Sidearms: `Classic` `0`, `Shorty` `300`, `Frenzy` `450`, `Ghost` `500`, `Sheriff` `800`
  - SMGs / Shotguns: `Stinger` `1100`, `Spectre` `1600`, `Bucky` `850`, `Judge` `1850`
  - Rifles: `Bulldog` `2050`, `Guardian` `2250`, `Phantom` `2900`, `Vandal` `2900`
  - Snipers / Heavy: `Marshal` `950`, `Outlaw` `2400`, `Operator` `4700`, `Ares` `1600`, `Odin` `3200`
  - `Melee`: `0`; `SPIKE`: non-weapon objective item (`0`, skipped)
- Duplicate `(slot, guid_or_name)` entries in a single player's snapshot are deduplicated cleanly without double-counting.
- Unsupported patches (`resolve_patch_key() == None`) or unpriced weapons degrade `LoadoutQualityStatus` to `MISSING`/`UNCERTAIN` with `total_value = null` rather than substituting modern prices.

---

## 4. Conservative Damaged Armor Handling

Inspection of `ATA KAPTAN` (Breeze R23, `armor=32.665802`) and `cNed` (Breeze R17, `armor=23.67`) proved that surviving players carry over fractional damaged shields into the next round:

| Starting Armor Points | `ArmorCategory` | Credit Valuation | Quality Status | Rationale |
|---|---|---|---|---|
| `0` | `NONE` | `0` | `VERIFIED` | No shield equipped |
| `25` | `LIGHT` | `400` | `VERIFIED` | Exact Light Shield |
| `50` | `HEAVY` | `1000` | `VERIFIED` | Exact Heavy Shield |
| `25 < x < 50` | `DAMAGED_HEAVY` | `1000` (nominal) | `PARTIAL` | Light Shield caps at 25; any shield `> 25` is unambiguously Heavy Armor (`1000` nominal cost) |
| `0 < x < 25` | `DAMAGED_LIGHT_OR_UNKNOWN` | `null` | `UNCERTAIN` | Without buy-history trace, `< 25` could be either Light Armor or heavily damaged Heavy Armor; **not guessed**, degrading team comparison eligibility |
| `null` / out of `[0, 50]` | `UNKNOWN` | `null` | `MISSING` / `UNCERTAIN` | Missing or invalid shield reading |

---

## 5. Team Comparison & Guardrails

- `TeamEquipment.comparison_eligible` is `True` **only** when all `5` expected roster players have non-null `total_value` under the same `valuation_method`.
- `team_equipment_ratio(numerator, denominator)` returns `None` when either side is ineligible, valuation methods differ, or `denominator.equipment_value <= 0` (preventing division by zero).
- Across the 48 real rounds of match `112138727088677911`, **`47/48` rounds** achieved valid team equipment comparisons; **Breeze R17** was conservatively marked `comparison_eligible = False` (`UNRELIABLE` capability) due to `cNed`'s ambiguous `23.67` carried armor.
