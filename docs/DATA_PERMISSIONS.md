# RoundLens — Data Permissions & Governance Audit

**Last Updated:** 2026-12-04 (Phase 4B Provenance Binding & Cache Isolation)  
**Authoritative Policy Constraint:** Never assume technical accessibility or developer confirmation constitutes legal data-owner permission for public display, caching, derived-evidence publication, or external LLM processing.

---

## 1. Source A — Riot Games Open Access powered by GRID

- **URLs Inspected:** `https://grid.gg/riot-open-access/`, `https://riot.grid.gg/`, `https://docs.grid.gg/public/documentation`, `https://www.grid.gg/open-platform`
- **Status:** **`BLOCKED_ON_OPEN_ACCESS_TIER` / `PUBLIC_REDISTRIBUTION_UNVERIFIED`** (`HTTP 200` on `Central Data` & `Series State`; **`HTTP 403 Forbidden`** on `File Download`; `Series Events` excluded; `GRID_DISCOVERY_ENABLED` defaults to `false`)
- **Public Metadata Redistribution Check (Pre-Merge Audit):** Authenticated access on a developer Open Access key (`central-data/graphql` `HTTP 200`) is bound to the registered portal purpose and prohibits raw feed redistribution without explicit public application/commercial clearance. Keeping `GRID_DISCOVERY_ENABLED=false` preserves honest fail-closed behavior unless public redistribution rights are explicitly verified.
- **Observed Verification Result (Re-verified 2026-12-05):**
  - Authenticated `central-data/graphql` (`HTTP 200`, `20 req/min` limit) reports **`1,948` VALORANT tournaments** and **`7,215` series**.
  - Authenticated `series-state/graphql` (`HTTP 200`, **`6 req/min` per series** + mandatory 5-minute live delay) exposes end-of-round summaries on completed `ESPORTS` series (`3024687`, `3028010`), omitting intra-round kill order, intermediate alive-count progression, and historical per-round `loadoutValue`/`money` (`0 / 3` analytical triggers viable without event fabrication). `Loopfeed` (`id = "6"`, `GRID-TEST`) streams simulated test fixtures only.
  - Historical archive retrieval (`https://api.grid.gg/file-download/list/{id}`) returned **`HTTP 403 Forbidden`** (`request is forbidden`) on both `3024687` and `6`.
  - See full matrix and blocker specification in [`docs/REAL_DATA_INTEGRATION.md`](./REAL_DATA_INTEGRATION.md).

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

## 3. Source B1 — VCT Reference (`vct.duckdb`, Completed-Round Review Only)

- **URLs Inspected:** `https://vct-reference.com/dataset`, `https://vct-reference.com/terms`, `https://vct-reference.com/methodology`, `https://vct-reference.com/faq`, `https://vct-reference.com/privacy`
- **Observed Terms & Governance (`VCT_REFERENCE_ROUND_LEVEL` in `backend/app/ai/permissions.py`):**
  - Dataset page grants free reuse with warranty disclaimer and attribution to `vct-reference.com`; Terms of Service state creation under Riot Games' **"Legal Jibber Jabber"** policy for **informational and entertainment purposes only** and strictly prohibit **gambling, betting, fantasy sports, or financial decisions**.
  - **Permitted (Conditional):** `LOCAL_PROCESSING`, `PUBLIC_DISPLAY`, `DERIVED_DATA_PUBLICATION`, and isolated non-synthetic `CACHE_PERSISTENCE` (`restricted_dir / vct_reference`) for non-commercial deterministic completed-round review (`/api/v1/round-review/...`) with attribution (`vct-reference.com` + Riot Legal Jibber Jabber), without chronological event fabrication or `vlr.gg` URL redistribution.
  - **Denied (`Fail-Closed`):** `EXTERNAL_MODEL_INFERENCE` and `LOCAL_MODEL_INFERENCE` are **DENIED** due to unresolved upstream VLR/Riot external LLM clearance; only `GenerationSource.DETERMINISTIC_SUMMARY` (`model_identifier=None`) is emitted. See [`docs/ALTERNATIVE_REAL_DATA_SOURCES.md`](./ALTERNATIVE_REAL_DATA_SOURCES.md).
  - **Expansion Verified (`enhancement/evaluator-experience`):** Extended to `4` checksum-pinned Champions 2026 Playoff maps (`102` completed rounds total) under identical `VCT_REFERENCE_ROUND_LEVEL` attribution, Legal Jibber Jabber non-commercial notice, and `EXTERNAL_MODEL_INFERENCE = DENIED` controls.

---

## 4. Source C — VLR.gg & Valoscribe (`SphinxNumberNine/valoscribe`)

- **URLs Inspected:** `https://www.vlr.gg/terms`, `https://github.com/SphinxNumberNine/valoscribe`
- **VLR.gg Status:** **`ACCESS_BLOCKED`** — Automated scraping is explicitly prohibited by Terms of Service. No scraping was or will be performed.
- **Valoscribe (`champs2025_processed_vods/`) Status:** **`LOCAL_AUDIT_ONLY / BLOCKED FOR PUBLIC & AI USE`** — Repository carries MIT License for *software only* (`Copyright (c) 2026 Ashwath Krishnan`), whereas its `champs2025_processed_vods/` artifacts originate from automated VLR.gg scraping and YouTube Riot VCT Champions 2025 broadcast OCR (`0/71` maps carry economy/weapon values). Neither dataset redistribution, public display, nor external AI inference is authorized. See [`docs/ALTERNATIVE_REAL_DATA_SOURCES.md`](./ALTERNATIVE_REAL_DATA_SOURCES.md).

---

## 5. Trusted Synthetic Experiment Boundary

- External LLM inference (`gemini-2.5-flash`) is **strictly restricted** to synthetic fixtures verified against `TRUSTED_SYNTHETIC_FIXTURES` in [permissions.py](../backend/app/ai/permissions.py) (`SYNTHETIC_EXPERIMENT_NOT_REAL_MATCH` / `SYNTHETIC_TEST_FIXTURE_NOT_REAL_MATCH`). Unknown provenance fails closed (`SourceProvenanceClass.UNKNOWN`).

## 6. Phase 5 public API boundary

The public API loads only the two checksum-pinned synthetic fixture registries (one exhibition and eight independent scenarios). The 11 tracked deployable artifacts are synthetic; startup binds them to the registered evidence and validates their plans and rendered text. Runtime inference is disabled by default. These checks do not grant rights to publish or transmit professional data, and the historical Git notice above still applies. See [DEMO_DATASET.md](./DEMO_DATASET.md).
