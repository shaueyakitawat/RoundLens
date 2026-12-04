# RoundLens — Versioned Explanation Cache

**Last Updated:** 2026-12-04 (Phase 5.1)  
**Implementation:** `backend/app/ai/cache_models.py`, `backend/app/ai/cache.py`, `backend/scripts/precompute_explanations.py`

---

## 1. Purpose & Storage Isolation

`FileExplanationCache` stores deterministic, versioned completed-round `ProductionExplanationResponse` records without requiring external cache infrastructure (no Redis/PostgreSQL).

| Provenance Class | Storage Directory | Git Status | Allowed Contents |
|---|---|---|---|
| `TRUSTED_SYNTHETIC_FIXTURE` | `evaluation/cache/synthetic/` | Permitted | Synthetic validation explanations & `NarrativePlan` artifacts |
| `VCT_HACKATHON_RESTRICTED` | `data/restricted/cache/` | **Gitignored** | Local research deterministic summaries only (never external AI or tracked public exports) |
| `GRID_OPEN_ACCESS_RESTRICTED` / `UNKNOWN` | None | Denied | Never cached or read |

`FileExplanationCache` rejects identical `synthetic_dir` and `restricted_dir` paths at initialization.

---

## 2. 11-Dimension Versioned Cache Key (`CacheKeyComponents`)

Cache keys are deterministic SHA-256 hex digests of canonical JSON containing:

1. `dataset_or_source_digest` (pinned fixture SHA-256 or dataset identity)
2. `match_id`
3. `round_id`
4. `evidence_content_digest` (SHA-256 of canonical selected facts, triggers, classification, quality & data issues)
5. `fact_schema_version` (`"2.2.0"`)
6. `trigger_rule_version` (`"1.0.0"` on default `TriggerConfig`, or `"{rule_version}#{config_fingerprint}"` when non-default thresholds/windows are configured)
7. `prompt_version` (`"4b.1.0"` or `"deterministic"`)
8. `narrative_renderer_version` (`"4b.2.0+4b.1.0"`)
9. `model_identifier` (`"gemini-2.5-flash"`, `"deterministic-summary"`, etc.)
10. `generation_config_digest` (SHA-256 of provider name, model, temperature, mode, and deterministic flag)
11. `permission_policy_version` (`"5.0.0"`)

Modifying **any** dimension produces a new cache key and invalidates stale cached artifacts automatically.

---

## 3. Atomicity, Permission Enforcement & Recovery

- **Read enforcement:** Every cache read runs `verify_bound_provenance(..., action=GovernanceAction.CACHE_PERSISTENCE)` first; unknown, revoked, unpinned, or mismatched provenance returns `PERMISSION_DENIED`. Record metadata (`cache_key`, `match_id`, `round_id`, `evidence_content_digest`, `provenance_class`, `key_components`) is re-checked before returning `cache_hit=True`.
- **Corruption recovery:** Unparseable or schema-mismatched cache files return `CORRUPT_OR_INVALIDATED` instead of raising exceptions, allowing bounded regeneration.
- **Atomic writes:** Records serialize to temporary same-directory files (`flush()` + `os.fsync()` + `os.replace()`) so interrupted writes never leave truncated JSON entries behind.

---

## 4. Precomputation CLI (`backend/scripts/precompute_explanations.py`)

```bash
# Trusted synthetic scenarios (live bounded Gemini + versioned cache)
.venv/bin/python backend/scripts/precompute_explanations.py \
  --source synthetic \
  --model gemini-2.5-flash

# Strictly offline deterministic local mode for restricted data (gitignored data/restricted/ only)
.venv/bin/python backend/scripts/precompute_explanations.py \
  --source restricted_local \
  --match-id 112138727088677911 \
  --deterministic-only
```
