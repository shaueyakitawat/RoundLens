# RoundLens — Production Grounded AI Engine

**Last Updated:** 2026-12-04 (Phase 4B)  
**Runtime Strategy:** Zero-prose `NarrativePlan` selection + deterministic Python template rendering + strict post-render verification

---

## 1. Production Architecture (`backend/app/ai/`)

Phase 4B promotes the validated `NarrativePlan` pipeline into `ExplanationService` (`explanation_service.py`) while isolating Phase 4A free-form synthesis inside `experimental_validator.py`.

| Component | Module | Responsibility | Version |
|---|---|---|---|
| **Orchestrator** | `explanation_service.py` | 13-step permission, integrity, cache, budget, retry & fallback pipeline | — |
| **Permissions & Binding** | `permissions.py` | Checksum-pinned fixtures, match/round/digest binding, fail-closed policy | `4b.2.0` |
| **Plan Validator** | `narrative_validation.py` | Structural, causal-chain, permutation, trigger, template & post-render checks | `4b.1.0` |
| **Template Renderer** | `narrative_renderer.py` | Subject-explicit 1–2 sentence prose, uncertainty notices, deterministic fallback | `4b.2.0` |
| **Versioned Cache** | `cache.py`, `cache_models.py` | 11-dimension hashed disk cache, atomic writes, isolated storage | — |
| **Structured Provider** | `gemini_provider.py`, `provider.py` | `google-genai` JSON schema mode (`HttpRetryOptions(attempts=1)`, `temperature=0.0`) | — |
| **Prompts & Contract** | `prompts.py` | Bound `LLMInputContract` builder and error sanitizer | `4b.1.0` |

---

## 2. Deterministic Request Pipeline (`ExplanationService.generate_round_explanation`)

1. **Digest Computation:** Compute canonical `evidence_content_digest` from deterministic analysis facts, classification, triggers, quality, and data-quality issues.
2. **Provenance Binding & Verification:** Bind caller provenance onto `(match_id, round_id, evidence_content_digest)`; fail closed as `BLOCKED_BY_PERMISSION` (0 AI calls) on missing, revoked, spoofed, cross-round, cross-match, or mutated evidence bindings.
3. **Display & Inference Gates:** Enforce optional `PUBLIC_DISPLAY` check and upfront `EXTERNAL_MODEL_INFERENCE` / `LOCAL_MODEL_INFERENCE` authorization. Unverified loopback endpoints on `VCT_HACKATHON_RESTRICTED` fail closed (`local_runtime_verified_no_egress=False`).
4. **Round Completeness Gate:** Reject rounds missing `winner_team_id` or `ending_reason` cleanly as `UNAVAILABLE`.
5. **Short-Circuit Gates (Zero Provider Calls):**
   - `NORMAL` rounds return `SILENT_NORMAL_ROUND` / `GenerationSource.NONE`.
   - `INDETERMINATE`, `OUTCOME_ONLY`, and `INSUFFICIENT_DATA` rounds return `ABSTAINED` / `GenerationSource.NONE`.
6. **Integrity Verification:** Require `selected_evidence` with `rejected_fact_count == 0`, `verified_single_round_scope`, `verified_no_post_decision_events`, and `verified_no_future_round_references`.
7. **Cache Lookup:** Hash all 11 `CacheKeyComponents` and enforce `CACHE_PERSISTENCE` bound provenance on cache read.
8. **Bounded `NarrativePlan` Execution:** Under overall `total_budget_seconds` deadline:
   - Gemini SDK hidden 5x retries are disabled via `HttpRetryOptions(attempts=1)`, distinct from `enforced_server_deadline_seconds >= 10.0`.
   - Permanent errors (`MissingCredentialError`, `is_retryable=False`) perform **zero retries**.
   - Transient errors or recoverable `NarrativePlan` validation failures retry **at most once** if `remaining_budget > 0.1s`.
9. **Render & Post-Render Gate:** Validate permutation `narrative_order`, causal relationship chains, mandatory disambiguators (`RESURRECTION_IMPACT`, `TEMPORARY_DOWNED_STATE`, clutch `OBJECTIVE_RESOLUTION`), explicit completion vs stopped defuse semantics, `<= 40` words, `<= 2` sentences, and uncertainty wording on `LIMITED_EVIDENCE`.
10. **Truthful Deterministic Fallback:** On AI timeout, permanent failure, or retry exhaustion, fall back to `render_production_fallback` returning `GenerationSource.DETERMINISTIC_SUMMARY` and `model_identifier=None` (never `AI_NARRATIVE_PLAN`). Transient fallbacks are not written under AI model cache keys.
11. **Public vs Diagnostic Isolation:** `ProductionExplanationResponse` exposes public-safe metadata, explanation text, and `supporting_fact_ids` (`supporting_event_ids` stripped unless `DERIVED_DATA_PUBLICATION` is allowed); rejected drafts and sanitized errors remain exclusively inside `ServiceExecutionResult.diagnostics`.

---

## 3. Public Response Contract (`ProductionExplanationResponse`)

`delivery_status` values:
- `READY`
- `SILENT_NORMAL_ROUND`
- `ABSTAINED`
- `BLOCKED_BY_PERMISSION`
- `UNAVAILABLE`

`generation_source` values:
- `AI_NARRATIVE_PLAN`
- `DETERMINISTIC_SUMMARY`
- `NONE`
