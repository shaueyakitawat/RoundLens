# RoundLens — Insight Quality Gate (Phase 4A.1 Relationship Gate)

**Implementation:** [`backend/app/engine/insight_quality.py`](../backend/app/engine/insight_quality.py)  
**Schema:** `InsightQuality` in [`backend/app/schemas/insights.py`](../backend/app/schemas/insights.py)

---

## 1. Classifications & Validated-Relationship Rules

Detection (`UPSET`) and explanation eligibility remain strictly separated. Unlike Phase 3, the Phase 4A.1 quality gate evaluates **only** integrity-verified `evidence.selected_facts` (never hidden unselected facts) and validates attribution, chronology, and causal relevance:

| Classification | Validated Relationship Rule | `eligible_for_ai_explanation` |
|---|---|---|
| `MEANINGFUL_INSIGHT` | Valid `UPSET` whose `selected_facts` prove a causal turning-point relationship (`ADVANTAGE_REVERSAL`: winning-team unanswered run/parity/transfer **chronologically after** qualifying `ADVANTAGE_PEAK`, post-revive contribution, or objective win with survivors; `CLUTCH`: `CLUTCH_PERFORMANCE` with interval kills/multikill or winning `OBJECTIVE_RESOLUTION`; `ECONOMY_UPSET`: verified `EQUIPMENT_DISPARITY` paired with lower-priced `UNDER_EQUIPPED_KILL_WEAPONS` or winning objective conversion) with full capabilities (`reliable_timestamps`, `kill_weapons`, `starting_team_equipment_values`). | `True` |
| `LIMITED_EVIDENCE` | Valid verified relationship above, where at least one supporting capability (`reliable_timestamps`, `kill_weapons`, or `PARTIAL` damaged heavy armor) is degraded. Downstream outputs must preserve uncertainty qualification. | `True` (qualified) |
| `OUTCOME_ONLY` | Either `NORMAL` round (silent) OR an `UPSET` whose selected evidence lacks a verified winning-team causal relationship (suppress unsolicited insight). | `False` |
| `INSUFFICIENT_DATA` | `INDETERMINATE` round, integrity failure (`verified_single_round_scope` / post-decision / future check failed), or empty verified evidence package (abstain). | `False` |

---

## 2. Adversarial False-Positive Guards

Verified in [test_insight_quality.py](../backend/tests/test_insight_quality.py):
- **Unrelated losing-team streaks / multi-kills:** Never satisfy reversal or economy conversion checks.
- **Pre-deficit winner runs:** A winner elimination streak occurring *before* the losing team's qualifying `ADVANTAGE_PEAK` is rejected chronologically as a reversal mechanism.
- **Routine spike plant / zero-contribution clutch:** An enemy or routine spike plant without winning objective conversion, or a clutch fact with `0` post-clutch kills and `0` objective interactions, downgrades to `OUTCOME_ONLY`.
- **Proxy vs. Fan Value:** Passing deterministic relationship checks remains an analytical precondition; spectator usefulness still requires Phase 8B human evaluation.
