# RoundLens — Submission Brief & Evaluator Walkthrough

- **Public Application URL (`main` baseline):** [https://round-lens-rouge.vercel.app](https://round-lens-rouge.vercel.app) (Backend API: [https://roundlens.onrender.com](https://roundlens.onrender.com); rollback checkpoint `4b75475f12466be7862270fcd38be7e0991a41cf`)
- **Enhancement Candidate Branch:** `enhancement/evaluator-experience` (verified locally with live Gemini & GRID APIs; awaiting owner approval before merge to `main`)
- **Source Repository:** [https://github.com/shaueyakitawat/RoundLens](https://github.com/shaueyakitawat/RoundLens)

---

## 1. Submission Note (148 words, `<= 200` word limit)

Fast-paced VALORANT rounds often leave fans knowing who ended a round without seeing what reversed it across uneven buys or late clutches. Checking external VODs or stat tables breaks the flow of watching.

RoundLens solves this across two honest spectator modes without overclaiming available data. **Professional reviews** loads real tournament records from VCT Reference (`100 Thieves vs G2 Esports`, Champions 2026 Ascent, 24 completed rounds), surfacing deterministic clutch and `SOURCE_LOADOUT_VALUE` upsets alongside honest `INDETERMINATE` scopes, verified player agents, and zero fabricated timelines or external LLM calls. **Interactive replay** uses chronological synthetic telemetry to demonstrate full intra-round replay: quiet during live action, suppressed on normal rounds, abstaining when evidence lacks depth, and rendering concise (`<= 40`-word) buy-phase insights with inspectable event/fact grounding.

AI served two strict roles: offline `gemini-2.5-flash` structured `NarrativePlan` selection (deterministically validated and precomputed for the synthetic showcase; disabled on professional data) alongside Antigravity-assisted engineering and verification.

---

## 2. Recommended Evaluator Walkthrough (60–90 Seconds)

- **On currently live `main` (`https://round-lens-rouge.vercel.app`):**
  1. **Open `Watch` -> `Professional reviews`:** Starts in real completed-round VCT Reference review for **100 Thieves vs G2 Esports** (`Valorant Champions 2026`, `Ascent`, `11–13`, `24` rounds) with explicit **`HISTORICAL PRO MATCH REVIEW — VCT REFERENCE (NO INTRA-ROUND REPLAY)`** disclosure and zero fabricated playback controls.
  2. **Inspect Honest Scope & Upsets:** Compare **Round 1** (*"Intra-round advantage reversals cannot be assessed with this dataset"*) against **Key rounds (4)** / **R14 Clutch+** (`1,550 cr` vs `15,450 cr` loadout + `Asuna` `1v2` clutch) and open **View evidence** to inspect verified aggregate economy records and Riot Legal Jibber Jabber notices.
  3. **Switch to `Interactive replay`:** View `Vanguard vs Citadel` (`SYNTHETIC REPLAY — DEMONSTRATION DATA`), confirm Round 1 normal-round silence at `8x`, then jump to **Round 3** (`3v5 → 3v3 → 3v2` Advantage Reversal) with dark **`AI-planned · grounded evidence`** insight and event-linked Evidence Drawer.
  4. **Check `Explore` & `How it works`:** See separated pro moments vs synthetic showcases (including `ABSTAINED` handling on outcome-only rounds), plus strict synthetic-only validation scopes (`12 of 12 cases`, `45 of 45 claims`) and `0` human fan study disclosure.
- **Additional capabilities staged on `enhancement/evaluator-experience` (once merged to `main`):**
  - Default Pro Review landing directly on featured **Round 14** plus a dismissible 3-step guide and **`"Experience the AI-powered replay"`** shortcut.
  - **`4` Champions 2026 Playoff maps (`102` completed rounds)** with `All / Key / Combined / Clutches / Economy upsets` trigger filters.
  - Controlled **`"Generate fresh AI insight"`** live `gemini-2.5-flash` action on eligible synthetic upset rounds with measured latency/token badges and preserved precomputed fallback.
  - **`Discover professional matches`** UI in **Explore** (defaults disabled via `GRID_DISCOVERY_ENABLED=false` pending confirmed GRID Open Access public redistribution permission; verified when enabled) and cached **`Connected services`** status telemetry in **How it works**.

---

## 3. AI Tools Used & Known Limitations

- **Product AI:** Google Gemini `gemini-2.5-flash` via `google-genai` SDK for structured synthetic `NarrativePlan` selection (precomputed offline in `main`; extended with guarded live on-demand synthetic regeneration via `POST /api/v1/explanations/regenerate` on `enhancement/evaluator-experience`), deterministically validated and rendered in Python. External AI inference on VCT Reference and GRID data remains strictly disabled (`external_llm_permitted: false`, `DETERMINISTIC_SUMMARY` only).
- **Development Assistance:** Google Antigravity coding agent for architecture, engineering implementation, testing, and documentation review.
- **Known Limitations:** Live/chronological VCT pro telemetry (`file-download`) returned GRID `HTTP 403`, public GRID Central Data discovery stays disabled (`GRID_DISCOVERY_ENABLED=false`) pending verified redistribution clearance, and VCT Hackathon data (`112138727088677911`) remains restricted; VCT Reference supports completed-round aggregate review (`CLUTCH` and `ECONOMY_UPSET` only, `ADVANTAGE_REVERSAL` `INDETERMINATE`); the process-local `/tmp/roundlens-cache` fresh quota counter is ephemeral on Render Free restarts (not a durable production-wide billing quota); synthetic validation audits are agent-assisted (`human_review: NOT_REVIEWED`); primary fan comprehension testing remains **`NOT_CONDUCTED` (`0` participants)**.
