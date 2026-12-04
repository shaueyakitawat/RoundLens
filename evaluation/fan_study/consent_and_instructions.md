# RoundLens — Phase 8B Fan Study: Consent, Protocol & Facilitator Guide

**Study Status:** `NOT_YET_EVALUATED` (Materials prepared; **0 human responses collected**)  
**Target Sample:** `5` real VALORANT fans / spectators reviewing `5` verified synthetic examples (`5 x 5 = 25` example evaluations).

## 1. Informed Consent & Disclosures

1. **Purpose:** Evaluates whether RoundLens's concise contextual explanations help VALORANT fans understand *why* unexpected rounds turned relative to a fair chronological spectator log (starting equipment, live alive-count progression, weapon kill-feed, objective events, and round outcome).
2. **Synthetic Data Notice:** Every example (`EX01`–`EX05`) is a **synthetic demonstration round** (`SYNTHETIC REPLAY — DEMONSTRATION DATA`) with fictional teams (**Vanguard** and **Citadel**). No real VCT match records are displayed.
3. **Voluntary & Anonymous:** Participation is voluntary; withdraw at any time. Never store names, emails, or Riot IDs — record only anonymous IDs (`P01`–`P05`) and explicit `consent_given = true`.
4. **Methodological Limitations (Pre-Registered & Disclosed):**
   - Repeated within-subject exposure (participants answer Part A Baseline before seeing Part B RoundLens Explanation on the same 5 rounds).
   - Small exploratory sample (`n = 5`), convenience/selection bias, and absence of a randomized independent control arm.
   - Because baseline comprehension uses fair chronological event feeds + verified starting equipment, any gain measures *additive synthesis & clarity*, not performance against an artificially stripped outcome label.

## 2. Facilitator / Participant Administration Workflow

Participants **never** need to edit JSON directly:

1. Give the participant **[`participant_questionnaire.md`](./participant_questionnaire.md)** (Markdown/Doc/Form version with zero answer keys or trigger labels).
2. Confirm explicit consent (`Yes`) and collect **Pre-Study Spectator Familiarity** before any example.
3. Have the participant complete **Part A (Baseline Spectator Logs Only)** for `EX01`–`EX05` **before** opening/reading Part B.
4. Have the participant read **Part B (RoundLens Explanations)** and record post-explanation answers, **Novelty**, **Perceived Correctness (1–5)**, **Readability (1–5)**, **Usefulness (1–5)**, **Between-Round Window Fit**, and optional qualitative notes.
5. Score `pre_score` and `post_score` (`0`, `0.5`, or `1.0`) separately against **[`reviewer_scoring_key.json`](./reviewer_scoring_key.json)** and **[`scoring_guide.md`](./scoring_guide.md)**.
6. Enter real collected rows into [`responses_import_template.csv`](./responses_import_template.csv) (or JSON [`responses_template.json`](./responses_template.json)) and analyze via `python evaluation/fan_study/analyze_fan_study.py <file>`.
