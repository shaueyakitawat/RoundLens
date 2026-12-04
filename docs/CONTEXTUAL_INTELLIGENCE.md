# RoundLens — Contextual Intelligence Engine (Phase 3)

**Implementation:** [`backend/app/engine/contextual_facts.py`](../backend/app/engine/contextual_facts.py)  
**Epistemic Principle:** Deterministic facts (`OBSERVED` / `DERIVED`) only. No speculative `INTERPRETATION` or tactical-cause guessing.

---

## 1. Contextual Fact Categories & Required Capabilities

| Fact Type | Category | Required Capabilities | Derivation Summary & Restraints |
|---|---|---|---|
| `OPENING_KILL` | `OPENING` | `ordered_kills`, `reliable_player_identities` | First competitive non-self, non-team, non-hazard kill; tracks `opening_lead_lost`. Never claims opening kill caused the win. |
| `ADVANTAGE_PEAK`, `PARITY_RESTORED`, `ADVANTAGE_TRANSFERRED` | `NUMERICAL_SWING` | `ordered_kills`, `reliable_alive_states` | Peak losing lead, parity-restoring event/player, and transfer event. |
| `OBJECTIVE_WIN_AGAINST_NUMBERS` | `OBJECTIVE` | `reliable_alive_states`, `objective_events`, `verified_round_outcomes` | Emitted when objective resolves while loser still holds surviving players without parity restoration. |
| `UNANSWERED_ELIMINATION_SEQUENCE` | `UNANSWERED_RUN` | `ordered_kills`, `reliable_alive_states` (+ `timestamps` for duration) | Contiguous `>= 2` non-self opposing kills by one team. Reports `answering_kill_status` (`NO_OPPOSING_KILL_WITHIN_WINDOW` / `OPPOSING_KILL_WITHIN_WINDOW` over `5.0s`), never claiming `"tactical trade failure"`. |
| `PLAYER_MULTI_KILL`, `CLUTCH_PERFORMANCE` | `INDIVIDUAL_CONTRIBUTION` | `ordered_kills`, `reliable_player_identities` | `>= 2` round kills per player and clutch player metrics. |
| `EQUIPMENT_DISPARITY`, `UNDER_EQUIPPED_KILL_WEAPONS` | `EQUIPMENT_WEAPON` | `starting_team_equipment_values`, `individual_loadouts`, `kill_weapons` | Weapon+armor diff/ratio (`utility_excluded=True`) and verified kill weapons used by the lower-equipped winner. Never infers victim's held weapon from starting inventory. |
| `OBSERVED_WEAPON_CHANGE` | `EQUIPMENT_WEAPON` | `individual_loadouts`, `kill_weapons` | Records when a firearm kill weapon differs from starting inventory, explicitly setting `acquisition_provenance = "UNOBSERVED"` (never invents pickup origin). |
| `SPIKE_PLANT_CONTEXT`, `OBJECTIVE_RESOLUTION` | `OBJECTIVE` | `objective_events`, `verified_round_outcomes` | Planter, plant timing, alive counts at plant, defuse starts/stops/checkpoints, and estimated seconds remaining (`45.0s` timer) only when timestamps are verified. |
| `RESURRECTION_IMPACT`, `TEMPORARY_DOWNED_STATE` | `RESURRECTION_TEMP_STATE` | `resurrection_handling` / `temporary_life_state_handling` | Tracks reviver/revived counts and actual subsequent kills/plants/defuses by the revived player. |

---

## 2. Synthetic Illustrative Example (Not Real Match Data)

```json
{
  "fact_id": "fact:r:synth:1:UNANSWERED_ELIMINATION_SEQUENCE:01",
  "round_id": "r:synth:1",
  "fact_type": "UNANSWERED_ELIMINATION_SEQUENCE",
  "subject_team_id": "team_a",
  "typed_values": {
    "team_id": "team_a",
    "elimination_count": 3,
    "duration_seconds": 3.0,
    "answering_kill_window_seconds": 5.0,
    "answering_kill_status": "NO_OPPOSING_KILL_IN_ROUND"
  },
  "supporting_event_ids": ["ev:ctx:2", "ev:ctx:3", "ev:ctx:4"],
  "required_capabilities": ["ordered_kills", "reliable_alive_states", "timestamps"],
  "evidence_status": "DERIVED",
  "derivation_method": "competitive_state_sequence",
  "limitations": [],
  "relevance_category": "UNANSWERED_RUN"
}
```
