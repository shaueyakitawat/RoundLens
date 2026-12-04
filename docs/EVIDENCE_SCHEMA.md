# RoundLens — Evidence Schema & LLM Input Contract (Schema v2.1.0)

**Schemas:** [`facts.py`](../backend/app/schemas/facts.py), [`insights.py`](../backend/app/schemas/insights.py), [`ai/schemas.py`](../backend/app/ai/schemas.py)  
**Integrity & Selection:** [`evidence_integrity.py`](../backend/app/engine/evidence_integrity.py), [`evidence.py`](../backend/app/engine/evidence.py)

---

## 1. Typed Fact Provenance & Discriminated Payloads (`FACT_SCHEMA_VERSION = "2.1.0"`)

Every extracted `ContextualFact` uses the closed `FactType` enum paired with a strict Pydantic v2 discriminated-union payload (`ContextualFactPayload`) validated at construction:
- **`fact_id`:** deterministic (`fact:<round_id>:<fact_type>:<nn>`).
- **`payload`:** strongly typed model matching `fact_type` (e.g., `AdvantagePeakPayload`, `UnansweredEliminationSequencePayload`, `ClutchPerformancePayload`, `EquipmentDisparityPayload`, `UnderEquippedKillWeaponsPayload`, `ResurrectionImpactPayload`, etc.), enforcing non-negative durations, `0..5` player counts, positive denominators, consistent winning/losing team orientation, and `None` when optional data is unavailable (never coerced defaults).
- **Evidence Refs:** at least one resolvable `supporting_event_ids`, `supporting_state_ids`, or `supporting_data_paths`.
- **Mandatory vs Optional Capabilities:** `MANDATORY_CAPABILITIES_BY_FACT_TYPE` tracks mandatory capabilities using exact `DataCapability` identifiers (`reliable_timestamps`, never `"timestamps"`), distinct from `optional_capabilities_used`.

### Migration Notes (`2.0.0 -> 2.1.0`)
- Replaced unrestricted `fact_type: str` and `typed_values: dict[str, Any]` with `fact_type: FactType` + discriminated `payload: ContextualFactPayload`.
- Replaced unchecked `EvidencePackage.future_round_excluded: Literal[True]` with verified `integrity_summary: EvidenceIntegritySummary`.
- Downstream consumers (Phase 4A.1 `LLMFactInput`, renderers, and Phase 5 DTOs) read `fact.payload.<field>` directly rather than unvalidated dict keys.

---

## 2. Centralized Evidence-Integrity Validation (`validate_facts_integrity`)

Executed in [round_analysis.py](../backend/app/engine/round_analysis.py) **before** selection and quality gating:
- Verifies single-round scope (`fact.round_id == canonical_round.round_id`, `supporting_data_paths` scoped to round).
- Rejects any fact citing post-decision excluded events, unresolvable events/states, or future-round references.
- Validates `EvidenceStatus` (`OBSERVED` / `DERIVED` only) and team scope.
- Validates both mandatory capabilities (`VERIFIED` or permitted `PARTIAL` for equipment) and optional capability alignment whenever optional fields (`duration_seconds`, `weapon_name`, etc.) are populated.
- Invalid facts are omitted into `RoundAnalysisResult.rejected_facts` and audited in `EvidenceIntegritySummary`.

---

## 3. Two-Stage Mandatory Disambiguating Evidence Selection (`select_evidence_package`)

Within unchanged `max_evidence_facts = 6` (`UPSET` rounds only):
1. **Stage 1 (Mandatory Disambiguating Context):** Locks in primary trigger core facts, `RESURRECTION_IMPACT`, `TEMPORARY_DOWNED_STATE`, `OBJECTIVE_RESOLUTION` / `OBJECTIVE_WIN_AGAINST_NUMBERS`, secondary trigger anchors (`EQUIPMENT_DISPARITY` / `UNDER_EQUIPPED_KILL_WEAPONS`), and the largest winning-team reversal sequence/parity anchor.
2. **Stage 2 (Relevance & Non-Redundancy Fill):** Fills remaining budget slots up to 6 using trigger-specific priority ranking and event-set deduplication (`(relevance_category, sorted(supporting_event_ids))`).
