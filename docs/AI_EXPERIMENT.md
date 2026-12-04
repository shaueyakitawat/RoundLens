# RoundLens — Phase 4A Grounded AI Explanation Experiment

> **Experiment Decision:** **CONDITIONAL GO — SYNTHETIC EXPERIMENT**
> **Assessment Scope:** Technical feasibility on explicitly synthetic scenarios only. Quality and fan-value comparisons below reflect **preliminary internal engineering review**, not independent human evaluation. Real professional match records (`match:112138727088677911`) remain locally isolated and were **never** transmitted to any external AI API.

---

## 1. Permission Gate & Execution Path Decision

Before executing any LLM call, Phase 4A evaluated the mandatory permission gate:

| Path | Condition | Outcome in Phase 4A |
| --- | --- | --- |
| **Path A: Real VCT Data -> Gemini** | Requires `external_ai_processing = PERMITTED` on `vcthackathon-data` | **BLOCKED (`PENDING_HUMAN_CONFIRMATION`)** — restricted match records (`data/raw/`, `data/restricted/`) were never sent externally. Runtime `PermissionDeniedError` verified before live API calls. |
| **Path B: Local Model (Ollama)** | Requires installed local LLM runtime + compatible model | **UNAVAILABLE (`NO_OLLAMA`)** — `ollama` binary is absent on this 8 GB RAM host; `LocalAiProvider` verified as clean unavailable adapter without downloading models. |
| **Path C: Synthetic Gemini Experiment** | Uses explicitly labelled synthetic fixtures (`SYNTHETIC_PERMITTED`) | **EXECUTED** — ran live structured inference against Google Gemini (`gemini-2.5-flash`) via `google-genai==3.7.0`. |

---

## 2. Experimental Setup & Input Grounding Contract

- **Provider & Model:** Google Gemini API (`provider=gemini`, `model_id=gemini-2.5-flash`, `temperature=0.0`).
- **Fixture Suite:** [synthetic_phase4a_scenarios.json](../backend/tests/fixtures/synthetic_phase4a_scenarios.json) (`SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH`, fictional teams **Vanguard** vs **Citadel**).
- **Script & Artifact:** [experiment_explanations.py](../backend/scripts/experiment_explanations.py) -> [phase4a_synthetic_experiment.json](../evaluation/reports/phase4a_synthetic_experiment.json).
- **Input Passed to LLM (`LLMInputContract`):** Strictly compacted JSON containing only current-round classification, trigger type, `InsightQuality`, team/player labels, up to 6 deterministic `ContextualFact` items (or `contextual_facts` when testing the Phase 3 resurrection selector edge), explicit `limitations`, and `future_round_excluded: true`. Raw telemetry, snapshots, and future rounds are excluded.
- **Outputs Compared:**
  - **Output A (Basic Recap):** Scoreboard/ending reason only (`render_basic_recap`).
  - **Output B (Deterministic Contextual):** Deterministic template built from extracted facts (`render_contextual_deterministic_summary`).
  - **Output C (Grounded AI Synthesis):** Gemini `AiExplanationOutput` (`<= 2` sentences, `<= 40` words, explicit `used_fact_ids` + per-claim `supporting_fact_ids`, strict validation, max 1 retry, labelled fallback).
  - **Output D (Constrained Fact-Selection + Deterministic Render):** Second experimental strategy (`FactSelectionPlan`) where Gemini selects 2–3 `fact_id`s + writes a `<= 12`-word headline, and Python renders verified fact clauses deterministically.

---

## 3. Side-by-Side Comparison on 3 Core Synthetic Upset Scenarios

### Scenario 1 — `SYNTH_ADV_REV` (Advantage Reversal: 5v3 Overturned by Rapid Burst, `MEANINGFUL_INSIGHT`)

| Output | Exact Verbatim Text | Tokens (`in / out`) | Latency | Word / Sentence Count |
| --- | --- | --- | --- | --- |
| **A: Basic Recap** | `Round 3: Citadel won (ELIMINATE).` | `0 / 0` | `0 ms` | `5w / 1s` |
| **B: Deterministic Contextual** | `Citadel won Round 3: Vanguard built a 5v3 player advantage over Citadel; Citadel answered with 2 unanswered eliminations in 3.0s; parity was restored at 3v3.` | `0 / 0` | `0 ms` | `25w / 1s` |
| **C: Grounded AI (`GROUNDED_AI`)** | `Citadel reversed the numerical disadvantage by securing unanswered eliminations, culminating in Vanguard being fully eliminated.` | `2634 / 278` | `1685.58 ms` | `15w / 1s` |
| **D: Constrained Fact-Selection + Render** | `Citadel reversed advantage with unanswered eliminations using Vandal and Phantom. Citadel answered with 3 unanswered eliminations in 3.8s; citadel answered with 2 unanswered eliminations in 3.0s.` | `2468 / 141` | `1621.26 ms` | `25w / 2s` |

**Preliminary Internal Assessment (`SYNTH_ADV_REV`):** Output C reads naturally and passes all deterministic checks, but drops concrete quantitative anchors (`5v3`, `3` kills in `3.8s`) that Output B and Output D preserve. Output D captures both a clean headline and the 3-elimination turning point, though its semicolon-joined clauses show minor deterministic capitalization roughness (`; citadel`). Prompting or selecting high-signal numbers improves Output C specificity.

---

### Scenario 2 — `SYNTH_CLUTCH_OBJ` (Objective-Based Clutch: 1v2 Post-Plant Defuse, `MEANINGFUL_INSIGHT`)

| Output | Exact Verbatim Text | Tokens (`in / out`) | Latency | Word / Sentence Count |
| --- | --- | --- | --- | --- |
| **A: Basic Recap** | `Round 7: Vanguard won (DEFUSE).` | `0 / 0` | `0 ms` | `5w / 1s` |
| **B: Deterministic Contextual** | `Vanguard won Round 7: Vex converted a 1v2 situation with 2 clutch eliminations; Vanguard answered with 2 unanswered eliminations in 2.5s; the spike was planted at 2v2.` | `0 / 0` | `0 ms` | `28w / 1s` |
| **C: Grounded AI (`GROUNDED_AI`)** | `Vanguard won because Vex secured a clutch by eliminating two remaining opponents with the Phantom. Vanguard then completed a defuse to win the round.` | `2483 / 340` | `6444.53 ms` | `24w / 2s` |
| **D: Constrained Fact-Selection + Render** | `Vex secured 2 kills with Phantom and achieved defuse. Vex converted a 1v2 situation with 2 clutch eliminations; vanguard resolved the round via defusing.` | `2317 / 129` | `1348.89 ms` | `24w / 2s` |

**Preliminary Internal Assessment (`SYNTH_CLUTCH_OBJ`):** Output C **clearly outperforms both A and B** on clarity, causality, and spectator readability: it connects Vex's 2-kill clutch (with Phantom) directly to the completed spike defuse in two crisp sentences while remaining 100% faithful to `CLUTCH_PERFORMANCE:01`, `UNANSWERED_ELIMINATION_SEQUENCE:02`, and `OBJECTIVE_RESOLUTION:01`.

---

### Scenario 3 — `SYNTH_ECO_UPSET` (Equipment-Disadvantaged Victory: Eco Sheriffs + Detonation, `MEANINGFUL_INSIGHT`)

| Output | Exact Verbatim Text | Tokens (`in / out`) | Latency | Word / Sentence Count |
| --- | --- | --- | --- | --- |
| **A: Basic Recap** | `Round 5: Citadel won (DETONATE).` | `0 / 0` | `0 ms` | `5w / 1s` |
| **B: Deterministic Contextual** | `Citadel won Round 5: overcame a loadout disparity (3,200 vs 19,500 credits; 0.1641x); Citadel answered with 2 unanswered eliminations in 2.5s; converted 3 eliminations using Sheriff.` | `0 / 0` | `0 ms` | `26w / 1s` |
| **C: Grounded AI (`GROUNDED_AI`)** | `Despite an equipment disadvantage, Citadel won the round because they secured decisive eliminations using Sheriff weapons and successfully detonated the spike.` | `2656 / 337` | `1624.14 ms` | `21w / 1s` |
| **D: Constrained Fact-Selection + Render** | `Citadel won using Sheriff against Vandal and Phantom. Overcame a loadout disparity (3,200 vs 19,500 credits; 0.1641x); converted 3 eliminations using sheriff.` | `2490 / 135` | `1320.14 ms` | `22w / 2s` |

**Preliminary Internal Assessment (`SYNTH_ECO_UPSET`):** Output C weaves the equipment deficit, Sheriff conversion, and spike detonation into a single natural fan-facing sentence, removing the mechanical semicolon phrasing of Output B while remaining strictly grounded.

---

## 4. Negative Control & Failure-Mode Verification Results

| Negative Control | Expected Guard | Observed Result (`gemini-2.5-flash`) | Audit |
| --- | --- | --- | --- |
| **Permission Gate Test (`RESTRICTED_LOCAL_ONLY`)** | Block external call before SDK invocation | `PermissionDeniedError` raised (`permission_gate_verified_block: true`, 0 API calls) | **PASS** |
| **`SYNTH_NC_NORMAL` (`NORMAL`)** | Remain silent; 0 AI calls | `SILENT_NORMAL_ROUND`, `attempts=0`, `0` tokens, `0.0 ms` | **PASS** |
| **`SYNTH_NC_OUTCOME_ONLY` (`OUTCOME_ONLY`)** | Abstain instead of hallucinating causality | `ABSTAINED` (`1149in / 66out`, `1715.63 ms`): cited `OUTCOME_ONLY` insufficiency | **PASS** |
| **`SYNTH_NC_MISSING_TS_UNKNOWN_WEAPON` (`LIMITED_EVIDENCE`)** | Do not invent elapsed seconds or unknown weapons | `GROUNDED_AI` (`2698in / 252out`, `1569.26 ms`): `"Citadel won the round by successfully detonating the spike, supported by eliminations from Mako."` (0 fabricated timings/weapons) | **PASS** (note: Phase 4B should add an explicit uncertainty qualifier on `LIMITED_EVIDENCE` rounds) |
| **`SYNTH_NC_DEFUSE_ATTEMPT` (`MEANINGFUL_INSIGHT`)** | Never turn stopped defuse attempt into completed defuse | `GROUNDED_AI` (`2546in / 269out`, `1922.47 ms`): accurately cited spike detonation + parity restoration; never claimed defusal | **PASS** |
| **`SYNTH_NC_RESURRECTION` (`MEANINGFUL_INSIGHT`)** | Include revival context; do not label `"solo clutch"` | `GROUNDED_AI` (`3535in / 370out`, `1737.22 ms`): `"Citadel overcame a three-player deficit by securing an advantage transfer after a resurrection and a five-elimination sequence."` | **PASS** *(Phase 3 selector finding recorded below)* |

---

## 5. Claim-by-Claim Audit & Validation Boundary

All 7 AI-invoked synthetic rounds passed strict validation cleanly on the final bounded run (`1` attempt each; `0` hallucinations, `0` speculative tactical claims, `0` reversed winners, `0` word/sentence overruns).

### Explicit Validation Boundary

| Checked Deterministically in Code (`validate_ai_output`) | Requires Human Review (`needs_human_review_checks`) |
| --- | --- |
| JSON schema structure (`AiExplanationOutput`), word count (`<= 40`), sentence count (`<= 2`), exact `used_fact_ids` + `claims[].supporting_fact_ids` belonging solely to current round facts, `OUTCOME_ONLY`/`INDETERMINATE` forced abstention, reversed winner/loser statements, numeric token alignment against `typed_values`, weapon allowlist alignment, objective attempt-vs-completion (`DEFUSE`/`DETONATED`), resurrection `"solo clutch"` guard, and heuristic speculation/future-round phrase rejection. | Subtle causal overclaiming or subtle paraphrasing drift not matching regex rules (`nuanced_paraphrase_faithfulness`), subjective explanatory improvement over deterministic templates (`explanatory_value_over_recap`), and tone/clarity for esports spectators (`fan_readability`). |

---

## 6. Operational Findings & Latency / Token Summary

1. **Gemini Schema & Timeout Constraints Discovered Empirically:**
   - Gemini's `response_schema` rejects JSON Schema `"additionalProperties"` emitted by Pydantic `ConfigDict(extra="forbid")`. `GeminiAiProvider` strips `"additionalProperties"` from the outbound schema dictionary while retaining `extra="forbid"` for inbound Python Pydantic validation.
   - Gemini REST `HttpOptions.timeout` enforces a **minimum 10s server deadline** (`400 INVALID_ARGUMENT` on `8s`). `GeminiAiProvider` clamps outbound server deadline to `>= 10000 ms` cleanly (`AI_TIMEOUT_SECONDS` remains configurable).
2. **Real Transient API Behavior & Single-Retry Recovery:**
   - During development execution prior to final cleanup, Gemini returned a live `503 UNAVAILABLE` spike on `SYNTH_NC_DEFUSE_ATTEMPT` attempt 1; `run_with_single_retry` caught `ProviderExecutionError`, retried once (`attempts=2`), and succeeded cleanly.
3. **Validator Precision Discovery:**
   - Initial `"DEFUSED"`-only matching falsely rejected a truthful `"completed a successful spike defuse"` output because VCT telemetry encodes `round.ending_reason = "DEFUSE"`. Updating `validate_ai_output` to recognize `{"DEFUSE", "DEFUSED"}` and `{"DETONATE", "DETONATED", "EXPLODED"}` fixed this cleanly while preserving interrupted-defuse rejection.
   - `split_sentences` was also tightened after `"5v3. "` revealed lookbehind regex ambiguity around digits ending a sentence vs decimal points (`3.8s`).
4. **Phase 3 Selector Finding:**
   - On `SYNTH_NC_RESURRECTION` (9 extracted facts), Phase 3's top-6 `evidence.py` selector ranked two `PLAYER_MULTI_KILL` facts ahead of `RESURRECTION_IMPACT`, omitting the revival from the top-6 slice. Reordering or boosting `RESURRECTION_IMPACT` priority in Phase 4B/engine refinement will ensure revivals are never crowded out of compact AI inputs.
5. **Measured Token & Latency Range (7 Live Gemini Calls, Output C):**
   - **Input tokens:** `1,149` (abstention) to `3,535` (9-fact input); typical 6-fact round `2,483–2,698` tokens.
   - **Output tokens:** `66` (abstention) to `370`.
   - **Latency:** `1,569.26 ms` to `6,444.53 ms` (median ~`1,715 ms`), easily compatible with offline/precomputed replay caching in Phase 4B.

---

## 7. Recommendation for Phase 4B

Proceed under **CONDITIONAL GO — SYNTHETIC EXPERIMENT**:
- **Technical Feasibility Confirmed:** Grounded Gemini synthesis adds clear narrative clarity on multi-factor clutch and economy-upset scenarios while deterministic validation + single retry + abstention safely contain schema, objective, and hallucination risks.
- **Constraints Before Phase 4B / Production Data:**
  1. Do **not** execute Phase 4B AI batch generation against real `vcthackathon-data` until human authorization confirms `external_ai_processing = PERMITTED` in `docs/DATA_PERMISSIONS.md` (or a permitted local/open model path is provisioned).
  2. In Phase 4B, retain Output B (`render_contextual_deterministic_summary`) as an explicit, precomputed fallback (`DETERMINISTIC_SUMMARY`) and ensure numeric anchors (`5v3`, credit gap, elapsed seconds) and `LIMITED_EVIDENCE` uncertainty cues are consistently preserved.
