# RoundLens — Submission Brief & Evaluator Walkthrough

- **Public Application URL:** `[PENDING USER RENDER + VERCEL DEPLOYMENT — NOT YET LIVE]` (see [`docs/DEPLOYMENT.md`](./DEPLOYMENT.md))
- **Source Repository:** [https://github.com/shaueyakitawat/RoundLens](https://github.com/shaueyakitawat/RoundLens)

---

## 1. Submission Note (172 words, `<= 200` word limit)

Fast-paced VALORANT rounds often leave spectators knowing who won without understanding why an unexpected round flipped across simultaneous multi-site fights, uneven equipment buys, or high-pressure clutches. Resolving that confusion typically forces viewers to pause, rewind VODs, or wait for external breakdowns.

RoundLens is a chronological synthetic match-replay companion that pairs deterministic round-state reconstruction with grounded buy-phase insight. During active gameplay, the interface stays minimal so nothing competes with the round. At round end, deterministic rules evaluate whether an unexpected swing occurred (`ADVANTAGE_REVERSAL`, `CLUTCH`, or `ECONOMY_UPSET`), stay silent on ordinary rounds, and abstain when evidence is insufficient. On eligible upset rounds, a single concise explanation (`<= 40` words, backed by an expandable Evidence Drawer) appears cleanly during the 30-second buy phase before gameplay resumes.

AI played two grounded roles: offline structured `NarrativePlan` selection using Google Gemini (`gemini-2.5-flash`) rendered through strict deterministic validation (and precomputed for zero runtime API exposure on the public synthetic demo), alongside Antigravity-assisted software engineering and automated verification. Public demonstration replays use synthetic telemetry while professional data-owner permissions remain pending.

---

## 2. Recommended Evaluator Walkthrough

Once deployed to Render + Vercel (or run locally per `README.md`):

1. **Open the application (`Watch`):** Confirm public access without login and observe the prominent **`SYNTHETIC REPLAY — DEMONSTRATION DATA`** badge beside **`Select replay`** (`Vanguard vs Citadel — Haven (Synthetic Exhibition)`). If the free-tier backend is waking from sleep, allow the cold-start indicator (`~30–60s`) to finish cleanly.
2. **Start Ordinary Replay (Normal-Round Silence):** Click **Start replay** (or **Play** on `Round 1`). Observe live scoreboard and side-by-side team updates stay calm during active play, then confirm the post-round area stays minimal (*Round 1 concluded normally — RoundLens stays quiet during routine rounds.*).
3. **Explore Key Rounds (`Explore`):** Open **Explore** in the top navigation bar to browse curated fan-friendly examples separated between exhibition rounds and additional synthetic fixtures. Click **Watch round** on **The 5v3 comeback** (`Haven · Round 3`) to return directly to **Watch** with the dark turning-point card and verified **`3v5 → 3v3 → 3v2`** breakdown.
4. **Open Supporting Evidence:** Click **View evidence** to open **`What supports this explanation?`** and inspect how each claim links deterministically to `Observed` and `Derived` facts and highlighted timeline events.
5. **Inspect Diverse Triggers & Abstention:** Return to **Explore** to inspect **Winning against the odds** (`Haven · Round 2`), **The last-player clutch** (`Haven · Round 5`), **A second chance** (`Haven · Round 7`), **When the evidence is limited** (`Haven · Round 9`), and **When evidence is insufficient** (`Pearl · Round 6`) showing calm **`ABSTAINED`** handling when explanatory evidence is missing.
6. **Review Methodology & Validation (`How it works`):** Open **How it works** in the top navigation bar to inspect the three-step narrative, formatted technical validation metrics (`12 of 12 cases`, `45 of 45 claims`), community research disclosure (*Not yet tested with fans*, `0` human participants), and `BLOCKED_BY_PERMISSION` professional data disclosures.

---

## 3. AI Tools Used & Known Limitations

- **Product AI:** Google Gemini `gemini-2.5-flash` via `google-genai` SDK (precomputed offline structured `NarrativePlan` JSON selection; deterministic Python validation & template rendering; runtime external generation disabled in public deployment).
- **Development Assistance:** Google Antigravity coding agent for architecture, engineering implementation, testing, and documentation review.
- **Known Limitations:** Public deployment replays **synthetic demonstration data only** (professional match publication/LLM permissions unresolved); detector (`12` cases) and claim (`45` claims) audits are agent-assisted synthetic evaluations with `human_review: NOT_REVIEWED`; secondary fan research (`6` accessible / `8` supplied Reddit threads) validates problem themes anecdotally only; primary human fan comprehension study is **`NOT_CONDUCTED` (`0` participants)**.
