# RoundLens — Phase 4A & 4A.1 Grounded AI Explanation Experiment

> **Experiment Decision:** **`CONDITIONAL GO — SYNTHETIC EXPERIMENT`**  
> **Assessment Scope:** Executed exclusively on verified synthetic scenarios ([synthetic_phase4a_scenarios.json](../backend/tests/fixtures/synthetic_phase4a_scenarios.json), SHA-256 verified against `TRUSTED_SYNTHETIC_FIXTURES`). Real professional match evidence remains local/gitignored (`EXTERNAL_MODEL_INFERENCE = DENIED` pending data-owner authorization). Quality remarks represent **preliminary internal assessment**, not independent human evaluation.

---

## 1. Permission Enforcement & Active Execution Path

- **Restricted Real VCT Provenance (`VCT_HACKATHON_RESTRICTED`):** Blocked externally via centralized [permissions.py](../backend/app/ai/permissions.py) (`restricted_provenance_blocked: true`, 0 API calls).
- **Unknown Provenance (`UNKNOWN`):** Fails closed before any provider call (`unknown_provenance_blocked: true`, 0 API calls).
- **Local Runtime (`LocalAiProvider`):** Enforces strict loopback validation (`localhost` / `127.0.0.1` / `::1`); `NO_OLLAMA` on this 8 GB RAM host.
- **Active Path:** Verified synthetic fixtures -> ordinary pipeline (`reconstruct_round_state` -> `analyze_match` -> `validate_facts_integrity` -> `select_evidence_package` **without `override_facts`** -> `evaluate_insight_quality`) -> live Google Gemini (`gemini-2.5-flash`).

---

## 2. Side-by-Side Comparison (`experiment_explanations.py` Output)

We compared four outputs built on the **same ordinary selected `EvidencePackage`**:
- **A (`render_basic_recap`):** Credible scoreboard + chronological competitive `KILL` feed baseline.
- **B (`render_contextual_deterministic_summary`):** Hardened deterministic contextual summary.
- **C (`FREEFORM_SYNTHESIS` — Experimental):** Free-form Gemini `AiExplanationOutput` (`<= 40w`, `<= 2s`, entity-bound validation, `<= 1` retry, fallback to B).
- **D (`DETERMINISTIC_NARRATIVE_PLAN` — Production Candidate):** Gemini `NarrativePlan` (fact IDs + relationship + order + template ID; **zero free-form model prose or headlines**) rendered deterministically by `render_narrative_plan`.

| Scenario (`Trigger`, `Quality`) | Output A (Basic Kill-Feed Recap) | Output B (Deterministic Contextual) | Output C (Experimental Free-Form AI) | Output D (`NarrativePlan` Production Candidate) |
|---|---|---|---|---|
| **`SYNTH_ADV_REV`** (`ADVANTAGE_REVERSAL`, `MEANINGFUL_INSIGHT`) | `Round 3 (Citadel def. Vanguard via ELIMINATION): Vex (Vandal) -> Mako, Kiro (Vandal) -> Dusk, Riven (Vandal) -> Vex, Riven (Vandal) -> Kiro, Sable (Phantom) -> Nori, Talon (Vandal) -> Sable, Orin (Vandal) -> Talon, Riven (Vandal) -> Bram.` | `Citadel won Round 3: Vanguard built a 5v3 player lead over Citadel; Citadel answered with 3 eliminations in 3.8s; restoring parity at 3v3.` | **`GROUNDED_AI`** (`23w / 1s`, `1` req, `1912.87ms`, `3381in/361out`): `Citadel secured the round victory by executing an unanswered elimination sequence that successfully reversed Vanguard's earlier advantage and eliminated all remaining opposing players.` | **`DETERMINISTIC_NARRATIVE_PLAN`** (`23w / 2s`, `1` req, `1623.59ms`, `3348in/308out`): `Citadel overturned Round 3 deficit. Vanguard built a 5v3 player lead over Citadel, restoring parity at 3v3; Sable flipped the lead to 3v2.` |
| **`SYNTH_CLUTCH_OBJ`** (`CLUTCH`, `MEANINGFUL_INSIGHT`) | `Round 7 (Vanguard def. Citadel via DEFUSE): Kiro (Vandal) -> Mako, Riven (Vandal) -> Nori, Talon (Vandal) -> Dusk, Sable (Vandal) -> Talon, Vex (Phantom) -> Orin, Riven (Vandal) -> Bram, Sable (Vandal) -> Kiro (9 total kills).` | `Vanguard won Round 7: Vex converted a 1v2 with 2 clutch eliminations; Vanguard answered with 2 eliminations in 2.5s; resolved the objective (defusing).` | **`GROUNDED_AI`** (`25w / 1s`, `1` req, `1431.53ms`, `3254in/344out`): `Vanguard won the round because Vex secured a clutch by eliminating the remaining two opposing players with a Phantom and successfully completed the spike defuse.` | **`DETERMINISTIC_NARRATIVE_PLAN`** (`17w / 2s`, `1` req, `1588.71ms`, `3221in/238out`): `Vanguard closed Round 7 clutch. Vex converted a 1v2 with 2 clutch eliminations, resolved the objective (defusing).` |
| **`SYNTH_ECO_UPSET`** (`ECONOMY_UPSET`, `MEANINGFUL_INSIGHT`) | `Round 5 (Citadel def. Vanguard via DETONATION): Mako (Sheriff) -> Vex, Mako (Sheriff) -> Kiro, Talon (Vandal) -> Riven, Dusk (Sheriff) -> Nori, Bram (Vandal) -> Sable.` | `Citadel won Round 5: overcame a 3,200-vs-19,500 credit loadout gap (0.1641x); Citadel answered with 2 eliminations in 2.5s; scored 3 eliminations with Sheriff.` | **`DETERMINISTIC_SUMMARY` fallback** (`23w / 1s`, `2` reqs both HTTP `503 UNAVAILABLE`, `e2e=9736.86ms`): served Output B cleanly without crashing or hallucinating. | **`DETERMINISTIC_NARRATIVE_PLAN`** (`17w / 2s`, `1` req, `5246.08ms`, `3448in/239out`): `Citadel won Round 5 on lower buy. Overcame a 3,200-vs-19,500 credit loadout gap (0.1641x), detonated the spike.` |
| **`SYNTH_NC_RESURRECTION`** *(Ordinary Selection)* | `Round 11 (Citadel def. Vanguard via ELIMINATION): Vex (Vandal) -> Riven, Kiro (Vandal) -> Mako, ...` | `Citadel won Round 11: Vanguard built a 5v2 player lead over Citadel; a revival restored Riven before the comeback; Citadel answered with 5 eliminations in 16.0s.` | **`GROUNDED_AI`** (`20w / 1s`, `1` req, `6115.91ms`, `3319in/257out`): `Citadel secured an unanswered five-elimination sequence and revived Riven, allowing them to reverse the numbers and eliminate all Vanguard players.` | **`DETERMINISTIC_NARRATIVE_PLAN`** (`24w / 2s`, `1` req, `5755.87ms`, `3286in/303out`): `Citadel reversed Round 11 post-revive. Vanguard built a 5v2 player lead over Citadel, a revival restored Riven before the comeback; restoring parity at 3v3.` |

### Negative Controls Observed Live
- **`SYNTH_NC_NORMAL`:** `SILENT_NORMAL_ROUND`, `0` provider calls, `0.02 ms`.
- **`SYNTH_NC_OUTCOME_ONLY`:** Ordinary execution pre-abstained with `0` provider calls (`ordinary_outcome_only_zero_calls: true`); separate negative-control model probe (`allow_negative_control_probe=True`) also confirmed Gemini abstained (`ABSTAINED`, `1` req, `5501.88 ms`, `1459in/54out`).
- **`SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON` (`LIMITED_EVIDENCE`):** Attempt 1 hit live `503`, Attempt 2 free-form Gemini leaked raw ID `"P_C4"` instead of `"Mako"`. Our entity-bound validator rejected Attempt 2 (`Unsupported player/entity name: 'P_C4'`, `'Player'`) and fell back cleanly to verified `DETERMINISTIC_SUMMARY` preserving `(weapon data unavailable)` (`e2e=3221.84 ms`, `3506in/258out`).
- **`SYNTH_NC_DEFUSE_ATTEMPT`:** `GROUNDED_AI` (`1` req, `1212.22 ms`, `3360in/177out`): `"Citadel won the round because the spike successfully detonated after Vanguard's defuse attempt was interrupted."`

---

## 3. Experimental Findings: Free-Form vs `NarrativePlan` & Latency Honesty

1. **Numerical Preservation:** Free-form C sometimes smooths away quantitative evidence (e.g., dropping `5v3` and `3.8s` in `SYNTH_ADV_REV`), whereas `NarrativePlan` (Output D) + deterministic rendering preserves exact numbers (`5v3 -> 3v3 -> 3v2`, `3,200-vs-19,500`, `0.1641x`, `1v2`) cleanly with **zero risk of raw ID leaks (`P_C4`) or phrasing hallucination**. Phase 4B should use **`NarrativePlan` + deterministic rendering** as the primary production pipeline!
2. **Honest Grounding Boundary:** Automated unit tests verified all 10 adversarial distortion checks (`test_explanation_validation.py`). However, regex/heuristic speculation detectors are NOT a complete hallucination-prevention proof for free-form prose; novel unsupported causal paraphrases remain flagged under `needs_human_review_checks`.
3. **Separated Latency & Token Accounting:** Full timing splits (`provider_latency_ms`, `failed_attempts_latency_ms`, `validation_latency_ms`, `rendering_latency_ms`, `end_to_end_latency_ms`) and `thoughts_tokens` are recorded in [phase4a_synthetic_experiment.json](../evaluation/reports/phase4a_synthetic_experiment.json). Note that configured `AI_TIMEOUT_SECONDS=8` does **not** enforce an 8s server ceiling on Gemini because Gemini REST requires `>= 10s` server deadline (`enforced_server_deadline_seconds=10.0`); including retries/fallbacks, live end-to-end latency reached up to `9.74s` (`SYNTH_ECO_UPSET` dual `503`), reinforcing the Phase 4B requirement for precomputed/cached replay outputs!
