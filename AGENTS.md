# RoundLens — Persistent Agent Instructions

## Workspace Instruction Discovery

In this Antigravity environment, root `AGENTS.md` is natively supported as a directory-based, always-active workspace rule (discovered from the working directory up to the repository root, alongside `GEMINI.md` and `.agents/rules/*.md`, subject to Antigravity's per-file 24 KB limit and aggregate rules budget). It instructs all agents working in this workspace without duplicating the master specification.

## Mandatory Pre-Task Reading

Before starting **any** phase or code change, read in full or inspect relevant updates in:

1. [`ROUNDLENS_CONTEXT.md`](./ROUNDLENS_CONTEXT.md) — Single authoritative master specification (v2.0). Never silently modify its locked problem statement, scope boundaries, or constraints.
2. [`docs/IMPLEMENTATION_PLAN.md`](./docs/IMPLEMENTATION_PLAN.md) — Phased roadmap, exit gates, and three-day schedule.
3. [`docs/PROJECT_STATUS.md`](./docs/PROJECT_STATUS.md) — Current phase status, verified facts, active blockers, and unmeasured metrics.
4. [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) — Component boundaries, capability/permission isolation, and pipeline contracts.

Also inspect existing repository files before writing new code to avoid unnecessary rewrites or empty scaffolding.

## Non-Negotiable Engineering & Integrity Rules

- **Phase discipline:** Implement **only** the explicitly requested phase. Run applicable tests/checks, inspect actual command outputs, update `docs/PROJECT_STATUS.md`, provide the required phase completion report, and **stop**.
- **Factual & data integrity:**
  - Never fabricate professional match data, API access, schemas, credentials, model outputs, permissions, user feedback, evaluation metrics, test passes, or deployment success.
  - Never imply a generated file or test skeleton proves working functionality.
  - Never bypass authentication, `robots.txt`, access controls, anti-bot mechanisms, or rate limits, and never scrape during user requests.
  - Keep restricted raw data out of Git, public endpoints, and external LLM calls unless explicitly permitted.
- **No silent scope or claim inflation:**
  - Preserve the locked problem statement (`ROUNDLENS_CONTEXT.md` Section 3).
  - Clearly label replay as **MATCH REPLAY** or **HISTORICAL MATCH** (never claim a true-live feed).
  - Separate deterministic facts (`OBSERVED` / `DERIVED`) from model reasoning (`INTERPRETATION`) and missing context (`UNAVAILABLE`).
  - Never invent timestamps, positions, abilities, tactical motivations, or causal claims unsupported by verified data.
  - If required data, permissions, or explanation value are missing, report the blocker and stop rather than building hollow UI.
- **Security & spend control:** Never commit secrets, spend money/provision paid services, or push to remotes without explicit human authorization unless covered by the Permanent Git Workflow below.
- **Priorities (in order):** (1) Factual integrity and permitted data use, (2) Fan value, (3) Reliable end-to-end functionality, (4) Usability, (5) Visual polish, (6) Optional features. Prefer a straightforward, testable modular monolith over infrastructure complexity.

## Permanent Git Workflow

At the end of every completed implementation phase:

1. Run all relevant tests.
2. Update `docs/PROJECT_STATUS.md`.
3. Audit staged files for secrets and restricted data.
4. Create a descriptive conventional commit.
5. Push permitted changes to `origin main` (never force push).
6. Include the commit hash and push status in the phase completion report.

Routine commits and pushes of permitted project source code are authorized. Do not push incomplete or failing implementations as completed phases.
