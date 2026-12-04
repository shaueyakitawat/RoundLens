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

1. **Open the application:** Confirm public access without login and observe the prominent **`SYNTHETIC REPLAY — DEMONSTRATION DATA`** badge (`Vanguard vs Citadel — Haven`). If the free-tier backend is waking from sleep, allow the cold-start indicator (`~30–60s`) to finish cleanly.
2. **Start Ordinary Replay (Normal Round Silence):** Click **Start Replay** (`Round 1`). Observe lightweight live scoreboard updates and confirm the post-round screen displays **Normal Round — Silent** without cluttering routine rounds.
3. **Jump to an Advantage Reversal Showcase:** Select **`Advantage Reversal: 5v3 Overturned in 3.8s`** (`Round 3`). Inspect the buy-phase card and `5v3 -> 3v3 -> 3v2` visual breakdown.
4. **Open Supporting Evidence:** Click **View Evidence** to verify how each claim in the explanation maps deterministically to underlying `OBSERVED` and `DERIVED` facts and exact chronological events.
5. **Explore Diverse Triggers & Abstention:** Step through **`Economy Upset: Citadel Sheriff Stop`** (`Round 2`), **`Objective Clutch: Riven 1v2 Post-Plant Defuse`** (`Round 5`), **`Revival Reversal`** (`Round 7`), and **`Negative Control: Outcome-Only Upset`** (`match:SYNTH_4A_NC_OUTCOME_ONLY`) to observe truthful **`ABSTAINED`** behavior when explanatory evidence is insufficient.
6. **Review Governance & Evaluation:** Click **Evaluation & Governance** in the header to inspect separated Phase 8A engineering evaluation metrics, secondary community research status (`COMPLETED`, commenters did not test RoundLens), `fan_comprehension_study: NOT_CONDUCTED` (`0` human participants), and `BLOCKED_BY_PERMISSION` professional data disclosures.

---

## 3. AI Tools Used & Known Limitations

- **Product AI:** Google Gemini `gemini-2.5-flash` via `google-genai` SDK (precomputed offline structured `NarrativePlan` JSON selection; deterministic Python validation & template rendering; runtime external generation disabled in public deployment).
- **Development Assistance:** Google Antigravity coding agent for architecture, engineering implementation, testing, and documentation review.
- **Known Limitations:** Public deployment replays **synthetic demonstration data only** (professional match publication/LLM permissions unresolved); detector (`12` cases) and claim (`45` claims) audits are agent-assisted synthetic evaluations with `human_review: NOT_REVIEWED`; secondary fan research (`6` accessible / `8` supplied Reddit threads) validates problem themes anecdotally only; primary human fan comprehension study is **`NOT_CONDUCTED` (`0` participants)**.
