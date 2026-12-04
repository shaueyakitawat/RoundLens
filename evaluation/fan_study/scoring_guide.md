# RoundLens — Phase 8B Fan Study Reviewer Scoring Guide

**Reviewer Key:** [`reviewer_scoring_key.json`](./reviewer_scoring_key.json) (keep hidden from participants)

## 1. Blinded Pre / Post Comprehension Scoring (`0`, `0.5`, `1.0`)

Score each free-text `pre_response` and `post_response` using the exact criteria in `reviewer_scoring_key.json`:

- **`1.0` (Full Understanding):** Captures all `full_credit_elements` for the example (turning-point mechanism, team/player attribution, and relevant objective/limitation detail). Exact multi-decimal ratios (`0.1641x`) or minor arbitrary millisecond counts are **NOT** required when the decisive mechanism and limitation are accurately described.
- **`0.5` (Partial Understanding):** Captures the main outcome or half of the turning-point / eco / limitation explanation while omitting a key qualifying link.
- **`0.0` (Incorrect / Missing):** Misidentifies winner/actor/objective, guesses unsupported cause, or leaves blank / answers unsure.

## 2. Subjective Rating Scales

- **`novelty`:** `Yes` | `Somewhat` | `No` (Did RoundLens highlight something helpful/clearer beyond reading the raw event feed?)
- **`perceived_correctness`:** Integer `1–5` (`1 = Clearly inaccurate`, `5 = Completely faithful to the round events`)
- **`readability`:** Integer `1–5` (`1 = Difficult to follow`, `5 = Very clear and scannable`)
- **`usefulness`:** Integer `1–5` (`1 = Not useful`, `5 = Very useful for a spectator`)
- **`fits_between_round_window`:** `Yes` | `Unsure` | `No` (Could a spectator read and digest this comfortably during a ~30s buy phase?)

## 3. Integrity & Reporting Rules

- Always report **unique `participant_count`** separately from **`example_rating_count`** (max `5 x 5 = 25`) and explicit missing cells.
- Compute **paired comprehension gain (`post_score - pre_score`)** strictly over complete `(pre_score, post_score)` pairs, plus per-participant mean gains.
- Never extrapolate `n = 5` synthetic exploratory results to broadcast deployment claims or real VCT matches, and never blend fan scores with Phase 8A detector/claim metrics.
