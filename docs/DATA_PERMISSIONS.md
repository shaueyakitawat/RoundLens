# RoundLens — Data Permissions & Governance Audit

**Last Updated:** 2026-12-04 (Phase 4B Provenance Binding & Cache Isolation)  
**Authoritative Policy Constraint:** Never assume technical accessibility or developer confirmation constitutes legal data-owner permission for public display, caching, derived-evidence publication, or external LLM processing.

---

## 1. Source A — Riot Games Open Access powered by GRID

- **URLs Inspected:** `https://grid.gg/riot-open-access/`, `https://riot.grid.gg/register`, `https://docs.grid.gg/public/documentation`
- **Status:** **`BLOCKED_ON_OPEN_ACCESS_TIER`**
- **Observed Verification Result:**
  - When verified against a configured Open Access `GRID_API_KEY`, historical telemetry archive retrieval (`file-download` JSONL endpoint) returned **`HTTP 403 Forbidden`** on the Open Access tier.
  - `backend/app/normalization/grid_open_access.py` remains isolated as a placeholder adapter and is **not** a usable historical VALORANT data source under current credentials/tier.

---

## 2. Source B2 — Riot Games / AWS VCT Hackathon 2024 Public Archive (`vcthackathon-data`)

- **Source URL:** `https://vcthackathon-data.s3.us-west-2.amazonaws.com/`
- **Relevant Terms Observed:**
  1. **Public Readability != Open License:** Public S3 readability grants no standalone open-data license (`LICENSE` absent at bucket root).
  2. **2024 Hackathon Official Rules & FAQ:** Explicit third-party LLM and analytics usage permissions were tied to the 2024 competition window (ended Oct 24, 2024) and prohibited pro player images and commercial exploitation.
  3. **Riot Games Legal Jibber Jabber (`riotgames.com/en/legal`):** Applies only to free, non-commercial community fan projects displaying the required notice, without raw telemetry dumps, trademarks/logos, or prohibited assets, and remains revocable at Riot Games' discretion.
- **Permission Matrix by Action (`backend/app/ai/permissions.py`):**
  - `LOCAL_PROCESSING`: **Permitted locally** inside gitignored `data/raw/` and `data/restricted/` for non-commercial engineering verification only.
  - `LOCAL_MODEL_INFERENCE`: **Blocked unless verified** — Loopback URL inspection alone does **not** authorize `VCT_HACKATHON_RESTRICTED` inference; requires `local_runtime_verified_no_egress=True` plus loopback (`localhost` / `127.0.0.1` / `::1`) and currently `NO_OLLAMA` on host.
  - `EXTERNAL_MODEL_INFERENCE`: **`DENIED` / `PENDING_DATA_OWNER_PERMISSION`** — Developer approval cannot substitute for explicit post-hackathon data-owner authorization; zero professional match evidence may be transmitted to Gemini or any external LLM API.
  - `PUBLIC_DISPLAY` & `DERIVED_DATA_PUBLICATION`: **`RESTRICTED / REMEDIATED`** — Detailed round-by-round derived tables were removed from tracked public docs in Phase 4A.1 and relocated to gitignored `data/restricted/`. Public `ProductionExplanationResponse` DTOs strip `supporting_event_ids` unless `DERIVED_DATA_PUBLICATION` is permitted.
  - `CACHE_PERSISTENCE`: Restricted cache records are strictly isolated inside gitignored `data/restricted/cache/` and blocked from `evaluation/cache/synthetic/`.
  - **Bound Evidence Provenance (`PERMISSION_POLICY_VERSION = "5.0.0"`):** Every inference, cache read, and cache write requires bound `(match_identity, round_identity, evidence_content_digest)` verification plus pinned SHA-256 fixture checksums for synthetic runs (`phase4a_synthetic_scenarios` / `phase2_synthetic_bundle`); caller-supplied `approved_actions` overrides fail closed.
- **Important Git History Notice (Section 17 Disclosure):**
  - Detailed per-round derived professional match tables and coverage JSON were previously committed to the public repository prior to Phase 4A.1 (`fdfb0790606d07ecbd0d6f5e9ab1bb351860c3af`, `8074cbdf78c3247456a0f891f43ebe2671a182c9`). Moving/removing those details in Phase 4A.1 sanitizes HEAD (`main`), while **historical Git commits remain visible in repository history** unless repository history is separately purged/rewritten with explicit user authorization.

---

## 3. Source B1 — VCT Reference (`vct.duckdb`)

- **URLs Inspected:** `https://vct-reference.com/dataset`, `https://vct-reference.com/terms`
- **Usage in RoundLens:** Cross-verification reference only (winner & ending reason parity check against `48` local rounds); prohibited for betting/gambling/fantasy/financial uses.

---

## 4. Source C — VLR.gg

- **URL Inspected:** `https://www.vlr.gg/terms`
- **Status:** **`ACCESS_BLOCKED`** — Automated scraping is explicitly prohibited by Terms of Service. No scraping was or will be performed.

---

## 5. Trusted Synthetic Experiment Boundary

- External LLM inference (`gemini-2.5-flash`) is **strictly restricted** to synthetic fixtures verified against `TRUSTED_SYNTHETIC_FIXTURES` in [permissions.py](../backend/app/ai/permissions.py) (`SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH` / `SYNTHETIC_TEST_FIXTURE_NOT_REAL_MATCH`). Unknown provenance fails closed (`SourceProvenanceClass.UNKNOWN`).

## 6. Phase 5 public API boundary

The public API loads only the two checksum-pinned synthetic fixture registries (one exhibition and eight independent scenarios). The 11 tracked deployable artifacts are synthetic; startup binds them to the registered evidence and validates their plans and rendered text. Runtime inference is disabled by default. These checks do not grant rights to publish or transmit professional data, and the historical Git notice above still applies. See [DEMO_DATASET.md](./DEMO_DATASET.md).
