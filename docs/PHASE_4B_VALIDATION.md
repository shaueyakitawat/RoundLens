# RoundLens — Phase 4B Production AI & Cache Validation

**Last Updated:** 2026-12-04  
**Scope:** Live trusted synthetic execution (`gemini-2.5-flash`), warm cache verification, and automated Phase 4B unit checks.  
**Governance Note:** **External LLM inference on real professional match telemetry (`vcthackathon-data`) remains `BLOCKED_BY_PERMISSION` (`PENDING_DATA_OWNER_PERMISSION`).** Only verified checksum-pinned synthetic scenarios ran against Gemini 2.5 Flash.

---

## 1. Live Synthetic Precomputation & Cache Reuse Measurements

Executed `backend/scripts/precompute_explanations.py --source synthetic --model gemini-2.5-flash` across all `8` scenarios in `backend/tests/fixtures/synthetic_phase4a_scenarios.json`:

| Run | Cache State | Eligible Hit Rate | `READY` (`AI_NARRATIVE_PLAN` / `DETERMINISTIC`) | `SILENT_NORMAL_ROUND` / `ABSTAINED` | Provider Calls | Total Tokens | Wall Latency | Report |
|---|---|---|---|---|---|---|---|---|
| **Run 1 (Cold)** | Empty (`evaluation/cache/synthetic/`) | `0 / 6` (`0%`) | `6` (`5` AI / `1` Fallback) | `1` / `1` | `10` | `24,004` | `34,847.65 ms` | [`phase4b_synthetic_precompute_cold.json`](../evaluation/reports/phase4b_synthetic_precompute_cold.json) |
| **Run 2 (Retry/Finish)** | `5 / 6` warmed | `5 / 6` (`83.3%`) | `6` (`6` AI / `0` Fallback) | `1` / `1` | `1` (`SYNTH_CLUTCH_OBJ`) | `3,835` | `1,707.66 ms` | Intermediate pass |
| **Run 3 (Warm)** | All `6 / 6` warmed | **`6 / 6` (`100%`)** | **`6` (`6` AI / `0` Fallback)** | `1` / `1` | **`0`** | **`0`** | **`21.08 ms`** | [`phase4b_synthetic_precompute.json`](../evaluation/reports/phase4b_synthetic_precompute.json) |

### Observed Live Resilience & Validation Behavior

- **Transient `503` Recovery & Cache Non-Poisoning (Run 1):**
  - `SYNTH_ECO_UPSET` and `SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON` hit transient Gemini `503 UNAVAILABLE` on attempt 1, succeeded via single bounded retry on attempt 2 (`retried: true`), rendered `AI_NARRATIVE_PLAN`, and persisted cleanly to cache.
  - `SYNTH_CLUTCH_OBJ` hit `503 UNAVAILABLE` on both allowed attempts (`attempts: 2`); `ExplanationService` fell back truthfully to `DETERMINISTIC_SUMMARY` (`model_identifier: null`, `fallback_used: true`) and declined to poison the `gemini-2.5-flash` cache key (`cache_written: false`), allowing Run 2 to generate cleanly.
- **Strict Production Plan Rejection & Recovery (`SYNTH_NC_DEFUSE_ATTEMPT`):**
  - Gemini initially proposed `OBJECTIVE_CLUTCH_SEQUENCE` / `CLUTCH_OBJECTIVE_CONVERSION` on a non-clutch round. `validate_production_narrative_plan` rejected both errors, executed 1 targeted retry, and accepted `ADVANTAGE_REVERSAL_SEQUENCE` (`"Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 10. Citadel detonated the spike after 1 stopped defuse attempt."`).
- **Normal & Insufficient Zero-Call Short-Circuits:**
  - `SYNTH_NC_NORMAL` -> `SILENT_NORMAL_ROUND`, `0` provider calls.
  - `SYNTH_NC_OUTCOME_ONLY` -> `ABSTAINED`, `0` provider calls.

---

## 2. Phase 4A.1 Defect Resolution Verification

| Phase 4A.1 Issue | Phase 4B Live Rendered Output (Synthetic Scenarios) | Status |
|---|---|---|
| `SYNTH_NC_DEFUSE` rendered `"resolved the objective (defusing)"` due to `DEFUSE` missing in `ObjectiveStateTracker` | `SYNTH_CLUTCH_OBJ`: *"Facing a 1v2 deficit in Round 7, Vex converted the clutch with 2 eliminations for Vanguard. Vanguard completed the spike defuse to seal the round."* | **Resolved** |
| Stopped defuse framing ambiguity | `SYNTH_NC_DEFUSE_ATTEMPT`: *"Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 10. Citadel detonated the spike after 1 stopped defuse attempt."* | **Resolved** |
| Awkward comma-spliced `ADVANTAGE_REVERSAL` phrasing | `SYNTH_ADV_REV`: *"Despite Vanguard building a 5v3 lead, Citadel recovered to win Round 3. Citadel restored numerical parity to close the round."* | **Resolved** |
| Weapon-vs-mean-team-equipment comparisons (`lower_priced_kill_count`) | Removed in `FACT_SCHEMA_VERSION = "2.2.0"`; `SYNTH_ECO_UPSET` states team buy deficit + observed `Sheriff` kills + explicit `uncertainty_notice` that duel opponent weapons are unavailable. | **Resolved** |
| Missing uncertainty preservation on `LIMITED_EVIDENCE` | `SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON`: *"Citadel overcame a 0-vs-19,500 equipment deficit (0.0x) to win Round 8 (limited telemetry). Citadel detonated the spike."* + structured `uncertainty_notice`. | **Resolved** |

---

## 3. Public-Safe Synthetic Response Example (`SYNTH_ECO_UPSET`, Warm Cache)

> `[SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH]` — Synthetic fixture output only (`match:SYNTH_4A_ECO_UPSET`). Not real VCT/professional match data.

```json
{
  "explanation_id": "exp_a68d95c6ede8e45f",
  "match_id": "match:SYNTH_4A_ECO_UPSET",
  "map_id": "map:val:synth-4a-eco",
  "round_id": "round:val:synth-4a-eco:R05",
  "round_number": 5,
  "round_classification": "UPSET",
  "primary_trigger": "ECONOMY_UPSET",
  "additional_triggers": [],
  "insight_quality": "MEANINGFUL_INSIGHT",
  "headline": "Citadel won Round 5 despite lower equipment buy",
  "explanation": "Citadel overcame a 3,200-vs-19,500 equipment deficit (0.1641x) to win Round 5. Citadel recorded 3 Sheriff eliminations and detonated the spike; enemy duel weapons unavailable.",
  "supporting_fact_ids": [
    "fact:round:val:synth-4a-eco:R05:EQUIPMENT_DISPARITY:01",
    "fact:round:val:synth-4a-eco:R05:UNDER_EQUIPPED_KILL_WEAPONS:01",
    "fact:round:val:synth-4a-eco:R05:OBJECTIVE_RESOLUTION:01"
  ],
  "supporting_event_ids": [
    "ev:val:synth-4a-eco:R05:15",
    "ev:val:synth-4a-eco:R05:16",
    "ev:val:synth-4a-eco:R05:19",
    "ev:val:synth-4a-eco:R05:17",
    "ev:val:synth-4a-eco:R05:21"
  ],
  "delivery_status": "READY",
  "generation_source": "AI_NARRATIVE_PLAN",
  "model_identifier": "gemini-2.5-flash",
  "uncertainty_notice": "Individual opponent held weapons at the time of each duel are unavailable.",
  "cache_hit": true,
  "schema_version": "2.2.0",
  "rule_version": "1.0.0",
  "prompt_version": "4b.1.0",
  "renderer_version": "4b.2.0+4b.1.0",
  "generated_at": "2026-12-04T10:42:50.896194Z"
}
```
