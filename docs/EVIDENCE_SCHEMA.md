# RoundLens — Evidence Schema & LLM Input Contract (Phase 3)

**Schemas:** [`backend/app/schemas/facts.py`](../backend/app/schemas/facts.py), [`insights.py`](../backend/app/schemas/insights.py)  
**Selector:** [`backend/app/engine/evidence.py`](../backend/app/engine/evidence.py)

---

## 1. Typed Fact Provenance (`ContextualFact`)

Every derived or observed fact carries:
- `fact_id`: deterministic ID (`fact:<round_id>:<fact_type>:<nn>`).
- `supporting_event_ids`: exact canonical `Event.event_id` references (post-decision events excluded).
- `supporting_state_ids`: `StateSnapshot.event_id` anchors where applicable.
- `supporting_data_paths`: explicit paths for non-event data (e.g., `round:<id>.team_equipment.<team_id>`).
- `required_capabilities`: exact capability gates that permitted extraction.
- `evidence_status`: `OBSERVED`, `DERIVED`, or `UNAVAILABLE`.
- `limitations`: explicit caveats (e.g., `"Utility/ability costs excluded"`, `"Weapon pickup location and prior owner are not recorded"`).

---

## 2. Evidence Selection & Priority (`select_evidence_package`)

- Produces a compact `EvidencePackage` (`max_evidence_facts = 6`) **only** for `UPSET` rounds.
- Uses trigger-specific priority maps (`ADVANTAGE_REVERSAL`, `CLUTCH`, `ECONOMY_UPSET`) while boosting complementary facts from secondary triggers (e.g., `EQUIPMENT_DISPARITY` and `UNDER_EQUIPPED_KILL_WEAPONS` on a dual `CLUTCH + ECONOMY_UPSET` round) and demoting losing-team streak noise below winning-team mechanisms.
- Deduplicates facts sharing the same `(relevance_category, sorted(supporting_event_ids))`.
- Enforces `future_round_excluded: Literal[True] = True` by construction: only completed-round records enter the selector.

---

## 3. Future LLM Input Contract (Phases 4A / 4B)

When authorized in Phase 4A/4B, the AI layer will receive **only** `EvidencePackage` (plus `RoundAnalysisResult.primary_trigger` and `insight_quality`)—never full raw telemetry logs, arbitrary client prompts, or future-round state.
