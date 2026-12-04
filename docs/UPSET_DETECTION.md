# RoundLens — Deterministic Upset Detection Specification (Phase 3)

**Implementation:** [`backend/app/engine/upset_detector.py`](../backend/app/engine/upset_detector.py), [`trigger_config.py`](../backend/app/engine/trigger_config.py)  
**Schemas:** [`backend/app/schemas/triggers.py`](../backend/app/schemas/triggers.py)  
**Rule Version:** `1.0.0`

---

## 1. Heuristic Rules & Configuration

These rules are **initial deterministic engineering heuristics**, not calibrated win probabilities or proof of human spectator surprise. Zero LLM calls are used to qualify rounds.

| Parameter | Default (`v1.0.0`) | Purpose |
|---|---|---|
| `min_advantage_margin` | `2` | Minimum surviving-player lead held by eventual loser (`ADVANTAGE_REVERSAL`) |
| `min_clutch_opponents` | `2` | Minimum opposing surviving count against 1 eventual winner (`CLUTCH`) |
| `max_winner_equipment_ratio` | `0.60` | Maximum `winner / loser` starting `DERIVED_WEAPON_PLUS_ARMOR` ratio (`ECONOMY_UPSET`) |
| `answering_kill_window_seconds` | `5.0` | Window for checking opposing-team response kills |
| `trigger_priority` | `CLUTCH > ADVANTAGE_REVERSAL > ECONOMY_UPSET` | Primary trigger selection when multiple categories fire |

---

## 2. Independent Trigger Rules & Capability Gating

Each trigger evaluates independently to `TRIGGERED`, `NOT_TRIGGERED`, or `UNEVALUABLE`:

1. **`ADVANTAGE_REVERSAL`:**
   - **Required Capabilities:** `verified_round_outcomes == VERIFIED`, `ordered_kills == VERIFIED`, `reliable_alive_states == VERIFIED`, `RoundState.overall_state_quality == RELIABLE`.
   - **Condition:** Before `ROUND_DECIDED`, while both teams had `>= 1` surviving player and no ambiguous `DOWNED` state determined the margin, eventual losing team held `loser_surviving - winner_surviving >= 2`.
   - **Objective-Based Exceptions:** Parity restoration is **not** required; if the winning team wins via spike detonation, defuse, or time expiration while the losing team retains players, `objective_win_with_loser_surviving = True` is recorded cleanly.
   - **Downed States:** If the qualifying lead exists *only* while a player is `DOWNED`, the rule evaluates to `UNEVALUABLE` (`qualifying_advantage_depends_on_downed_state`).

2. **`CLUTCH`:**
   - **Required Capabilities:** Same verified life-state & round-outcome gates.
   - **Condition:** Before `ROUND_DECIDED`, eventual winning team had exactly `1` surviving player vs `>= 2` opposing players without `DOWNED` ambiguity.
   - **Categories:** Distinguishes `CONVENTIONAL_ELIMINATION`, `OBJECTIVE_BASED` (`DETONATE`, `SPIKE_DEFUSE`, `TIME_EXPIRED`), and `RECOVERY_ASSISTED`.
   - **Resurrection / Recovery Guardrail:** If a `PLAYER_REVIVED` or `PLAYER_RECOVERED` restored a winning-team teammate *after* the `1vX` state began and that teammate materially participated (kill, plant, or defuse), solo `CLUTCH` is suppressed (`NOT_TRIGGERED` with `suppressed_solo_clutch = True`). If `1vX` occurred *only* while a teammate was `DOWNED`, `CLUTCH` is marked `UNEVALUABLE`.

3. **`ECONOMY_UPSET`:**
   - **Required Capabilities:** `verified_round_outcomes == VERIFIED`, `starting_team_equipment_values in (VERIFIED, PARTIAL)`, `is_comparison_valid(winner_eq, loser_eq)`, `loser_equipment_value > 0`.
   - **Condition:** `winner_equipment_value / loser_equipment_value <= 0.60` using `DERIVED_WEAPON_PLUS_ARMOR` (utility excluded; never total team economy or credits spent).
   - **Independence:** Missing/ambiguous equipment (e.g., Breeze `R17` `23.67` carried armor) marks `ECONOMY_UPSET` `UNEVALUABLE` while leaving `ADVANTAGE_REVERSAL` and `CLUTCH` independently evaluable.

---

## 3. Aggregate Classification (`UPSET` / `NORMAL` / `INDETERMINATE`)

- **`UPSET`:** At least one trigger is `TRIGGERED`. All triggered results are preserved; `primary_trigger` follows `trigger_priority`. `incomplete_trigger_coverage = True` if another trigger was `UNEVALUABLE`.
- **`NORMAL`:** All three triggers reliably evaluated as `NOT_TRIGGERED`.
- **`INDETERMINATE`:** Zero triggers fired, and at least one trigger was `UNEVALUABLE`. Never collapsed into `NORMAL`.
