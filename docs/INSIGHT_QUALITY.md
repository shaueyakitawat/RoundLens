# RoundLens — Insight Quality Gate (Phase 3)

**Implementation:** [`backend/app/engine/insight_quality.py`](../backend/app/engine/insight_quality.py)  
**Schema:** `InsightQuality` in [`backend/app/schemas/insights.py`](../backend/app/schemas/insights.py)

---

## 1. Classifications & Eligibility Rules

Detection (`UPSET`) and explanation eligibility are evaluated separately:

| Classification | Eligibility Rule | `eligible_for_ai_explanation` |
|---|---|---|
| `MEANINGFUL_INSIGHT` | Valid `UPSET` with at least one explanatory mechanism beyond scoreboard restatement (e.g., unanswered run + timing/objective, under-equipped kill weapons + sequence/objective, clutch actions + objective pressure, or post-revive player contribution) and full supporting capabilities (`timestamps`, `kill_weapons`, `equipment`). | `True` |
| `LIMITED_EVIDENCE` | Valid `UPSET` with a verified explanatory mechanism, but at least one supporting dimension is partial/missing (e.g., missing timestamps, unresolved kill weapon, or partial damaged-armor valuation). Explicit `limitations` are attached. | `True` (qualified) |
| `OUTCOME_ONLY` | Either `NORMAL` round (remain silent) OR an `UPSET` whose facts only restate the trigger/outcome without a contextual mechanism (suppress unsolicited card). | `False` |
| `INSUFFICIENT_DATA` | `INDETERMINATE` round or missing/unreliable trigger evidence (abstain). | `False` |

---

## 2. Anti-Inflation Guardrails

- **Not a raw fact count:** Ten redundant scoreboard/opening facts without a turning-point or mechanism still classify as `OUTCOME_ONLY` (`eligible_for_ai_explanation = False`).
- **No confidence percentages:** Qualitative mechanism checks and explicit `limitations` replace invented numeric confidence scores.
- **Proxy vs. Fan Value:** Passing `MEANINGFUL_INSIGHT` indicates deterministic contextual richness beyond the scoreboard; actual spectator comprehension and usefulness remain unmeasured until Phase 4A and Phase 8B.
