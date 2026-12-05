# RoundLens — Submission Brief & Evaluator Walkthrough

- **Public Application URL:** `[PENDING USER RENDER + VERCEL DEPLOYMENT — NOT YET LIVE]` (see [`docs/DEPLOYMENT.md`](./DEPLOYMENT.md))
- **Source Repository:** [https://github.com/shaueyakitawat/RoundLens](https://github.com/shaueyakitawat/RoundLens)

---

## 1. Submission Note (148 words, `<= 200` word limit)

Fast-paced VALORANT rounds often leave fans knowing who ended a round without seeing what reversed it across uneven buys or late clutches. Checking external VODs or stat tables breaks the flow of watching.

RoundLens solves this across two honest spectator modes without overclaiming available data. **Professional reviews** loads real tournament records from VCT Reference (`100 Thieves vs G2 Esports`, Champions 2026 Ascent, 24 completed rounds), surfacing deterministic clutch and `SOURCE_LOADOUT_VALUE` upsets alongside honest `INDETERMINATE` scopes, verified player agents, and zero fabricated timelines or external LLM calls. **Interactive replay** uses chronological synthetic telemetry to demonstrate full intra-round replay: quiet during live action, suppressed on normal rounds, abstaining when evidence lacks depth, and rendering concise (`<= 40`-word) buy-phase insights with inspectable event/fact grounding.

AI served two strict roles: offline `gemini-2.5-flash` structured `NarrativePlan` selection (deterministically validated and precomputed for the synthetic showcase; disabled on professional data) alongside Antigravity-assisted engineering and verification.

---

## 2. Recommended Evaluator Walkthrough

Once deployed to Render + Vercel (or run locally per `README.md`):

1. **Open the application (`Watch` -> `Professional reviews`):** RoundLens opens directly on real completed-round VCT Reference review for **100 Thieves vs G2 Esports** (`Valorant Champions 2026`, `Ascent`, `11–13`, `24` rounds) with clear **`HISTORICAL PRO MATCH REVIEW — VCT REFERENCE (NO INTRA-ROUND REPLAY)`** disclosure and zero fake playback controls.
2. **Inspect Honest Non-Upset & Key Pro Rounds:** Note **Round 1** honestly states *"No qualifying clutch or economy upset was identified in the available records."* and *"Intra-round advantage reversals cannot be assessed with this dataset."* Switch to **Key rounds (4)** or click **R14 Clutch+** to review **Round 14** (`1,550 cr` vs `15,450 cr` loadout deficit + `Asuna` clutch), labelled **`Deterministic analysis`**, and open **View evidence** to inspect verified aggregate loadout/bank records, agent roster, Riot Legal Jibber Jabber attribution, and prohibited-use notices.
3. **Switch to `Interactive replay` (Synthetic Chronological AI Mode):** Click **Interactive replay** at the top of **Watch** to inspect the **`SYNTHETIC REPLAY — DEMONSTRATION DATA`** chronological timeline (`Vanguard vs Citadel`, 10-round exhibition). Run **Round 1** at `8x` to verify normal-round silence, then inspect **Round 3** (`3v5 → 3v3 → 3v2` Advantage Reversal) with dark **`AI-planned · grounded evidence`** insight and event-linked Evidence Drawer.
4. **Explore Both Modes (`Explore`):** Open **Explore** to see clearly separated **Professional match moments** (**Review round**) and **Synthetic AI showcase demonstrations** (**Watch round**), including `ABSTAINED` outcome-only handling on **When evidence is insufficient**.
5. **Inspect Methodology & Limits (`How it works`):** Open **How it works** to review **Two data modes**, strictly scoped **Synthetic technical validation** (`12 of 12 cases`, `45 of 45 claims`), community research status (*Not yet tested with fans*, `0` human participants), and dataset permission boundaries.

---

## 3. AI Tools Used & Known Limitations

- **Product AI:** Google Gemini `gemini-2.5-flash` via `google-genai` SDK for **precomputed offline synthetic `NarrativePlan` selection only**, deterministically validated and rendered in Python. External AI inference on VCT Reference professional match data is strictly disabled (`external_llm_permitted: false`, `DETERMINISTIC_SUMMARY` only).
- **Development Assistance:** Google Antigravity coding agent for architecture, engineering implementation, testing, and documentation review.
- **Known Limitations:** Live/chronological VCT pro telemetry (`file-download`) returned GRID `HTTP 403` and VCT Hackathon data (`112138727088677911`) remains restricted; VCT Reference supports completed-round aggregate review (`CLUTCH` and `ECONOMY_UPSET` only, `ADVANTAGE_REVERSAL` `INDETERMINATE`); synthetic validation audits are agent-assisted (`human_review: NOT_REVIEWED`); primary fan comprehension testing remains **`NOT_CONDUCTED` (`0` participants)**.
