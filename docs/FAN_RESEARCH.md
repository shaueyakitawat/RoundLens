# RoundLens — Phase 8B Secondary Fan Research

**Status:** `COMPLETED` (`secondary_fan_research`) · **Primary Fan Study (`fan_comprehension_study`):** `NOT_CONDUCTED` (`0` human participants)  
**Last Updated:** 2026-12-05 · **Baseline Commit:** `8d4de05f943c5c44446d9ed420d89990ba49d825`

> **Critical Epistemic Distinction:** Primary participant recruitment is currently unavailable, so no human spectators have tested RoundLens, rated its explanations, or demonstrated measured comprehension gain (`human_participant_count = 0`). This document reports **qualitative secondary problem research** from public VALORANT community discussions to examine whether RoundLens's locked problem statement reflects publicly voiced spectator difficulties—and where RoundLens may be redundant or unnecessary.

---

## 1. Source Inspection Summary (8 Supplied Reddit Threads)

All 8 supplied Reddit URLs were inspected via public web search (`search_web`) without scraping or bypassing access controls. Structured records live in [`source_registry.json`](../evaluation/fan_research/source_registry.json) and [`thematic_analysis.json`](../evaluation/fan_research/thematic_analysis.json).

| ID | URL / Thread | Date | Access Status | Core Pain Point / Workaround / Counterpoint |
|---|---|---|---|---|
| `SRC_01` | [r/VALORANT `1bi4b0y`](https://www.reddit.com/r/VALORANT/comments/1bi4b0y) — *"How can I understand esports better?"* | `2024-03-18` | Accessible (Search Index) | Newer VCT Masters Madrid viewer struggled to digest pro broadcasts. Workarounds: analytical co-streamers (**Sliggy**, **Thinking Man's Valorant**, **Sean Gares**), reading minimap/economy/utility UI, watching YouTube VODs to pause/rewind, and post-match team comms. Some noted confusion naturally fades with playtime. |
| `SRC_02` | [r/VALORANT `wwy0fw`](https://www.reddit.com/r/VALORANT/comments/wwy0fw) — *"How to watch pro matches?"* | `2022-08` (day unindexed) | Accessible (Search Index) | Pro broadcasts described as chaos with hard-to-track teams and observer cuts mid-fight. Workarounds: focus on minimap/radar, pick one team to follow, use coach/analyst co-streams, wait for replays. |
| `SRC_03` | [r/ValorantCompetitive `13hpnq4`](https://www.reddit.com/r/ValorantCompetitive/comments/13hpnq4) — *"The observer in VCT Americas has been absolutely atrocious. Riot please."* | `2023-05-14` | Accessible (Search Index) | Missed opening kills, mid-duel camera switches, and missing replays of TenZ/Bind plays. Counterpoint: commenters noted VCT EMEA production + replays handled this far better, indicating live replay production solves much of this directly. |
| `SRC_04` | [r/ValorantCompetitive `w1g34j`](https://www.reddit.com/r/ValorantCompetitive/comments/w1g34j) | Unavailable | `NOT_ACCESSIBLE` | Thread unindexed/unavailable in web search results; no dates, titles, or comments inferred. |
| `SRC_05` | [r/ValorantCompetitive `1886owz`](https://www.reddit.com/r/ValorantCompetitive/comments/1886owz) — *"GC Champs Production"* | `2023-12-01` | Accessible (Search Index) | Cutting to player cameras before confirming critical defuse completion and missing opening multi-kills (e.g., Shopify Rebellion vs. BBL Queens). Commenters also noted production improved toward finals. |
| `SRC_06` | [r/ValorantCompetitive `mxbf3a`](https://www.reddit.com/r/ValorantCompetitive/comments/mxbf3a) — DJ *"prius"* Kuntz quote | `2021-04-24` | Accessible (Search Index) | Quoted observer DJ `"prius"` Kuntz noted live single-camera observing inevitably misses split multi-kills unless instant replays recover them (contrasting CS replays with 2021 VALORANT tooling). |
| `SRC_07` | [r/ValorantCompetitive `126oiq2`](https://www.reddit.com/r/ValorantCompetitive/comments/126oiq2) | Unavailable | `NOT_ACCESSIBLE` | Thread unindexed/unavailable in web search results; no claims or dates inferred. |
| `SRC_08` | [r/VALORANT `hceu7d`](https://www.reddit.com/r/VALORANT/comments/hceu7d) — *"Valorant pro matches are difficult to follow; the game lacks the right spectating tools"* | `2020-06-20` | Accessible (Search Index) | Early post-launch complaints about missing persistent loadouts, X-ray, confusing death Xs, and side color coding. Counterpoint: Riot later integrated many of these exact HUD upgrades into tournament observer tools. |

---

## 2. Qualitative Thematic Analysis & Mapping to RoundLens

Only themes directly grounded in the 6 accessible discussions are reported (with zero invented sentiment or usefulness scores):

1. **Fragmented Spectator Perspectives & Simultaneous Engagements (`SRC_02`, `SRC_03`, `SRC_05`, `SRC_06`):** Single-camera first-person observing misses opening kills, multi-kills across split map areas, and even late defuse confirmations when reaction cameras cut early.  
   - *RoundLens Mapping:* Chronological observed event timeline (`TeamPanel` + kill feed), `UNANSWERED_ELIMINATION_SEQUENCE`, and explicit `OBJECTIVE_RESOLUTION` / `STOPPED_DEFUSE_ATTEMPT` extraction regardless of broadcast POV.
2. **Cognitive Overload & Alive/Side/Economy Tracking (`SRC_01`, `SRC_02`, `SRC_08`):** Unfamiliar viewers struggle to synthesize alive counts, attack/defense sides, economy, and utility under live round pacing.  
   - *RoundLens Mapping:* Quiet active-round HUD (`ScoreboardBar` + `TeamPanel` ATK/DEF badges & surviving counts) plus grounded buy-phase summary cards (`EQUIPMENT_DISPARITY`, `ADVANTAGE_REVERSAL`, `CLUTCH`).
3. **Missed Turning Points & Tactical Comprehension (`SRC_01`, `SRC_02`, `SRC_03`, `SRC_05`):** Knowing a round ended does not explain why it flipped when off-screen eliminations or late defuse interruptions decided it.  
   - *RoundLens Mapping:* Concise `<= 40`-word `NarrativePlan` explanations surfaced only on eligible `UPSET` rounds during the subsequent buy phase, plus optional `EvidenceDrawer`.
4. **Workaround Dependence (`SRC_01`, `SRC_02`, `SRC_06`):** Fans leave Twitch for YouTube VODs to pause/rewind manually, seek analytical co-streams, or rely on instant replays/team comms videos.  
   - *RoundLens Mapping:* Non-interruptive between-round synthesis without pausing or leaving the replay.
5. **Experience-Level Divergence (`SRC_01`, `SRC_02`):** Confusion is sharpest for newer viewers; experienced players rely on minimap discipline and game sense.  
   - *RoundLens Mapping:* Complete silence on `NORMAL` rounds (`SILENT_NORMAL_ROUND`) so expert viewers see zero unnecessary overlays.

---

## 3. Contradictory Opinions & Where RoundLens May Be Unnecessary

- **Production & Video Replays Solve Visual Gaps (`SRC_03`, `SRC_05`, `SRC_06`, `SRC_08`):** Improved official HUDs (persistent loadouts, X-ray, clear death indicators implemented after `SRC_08`), stronger regional observer crews (VCT EMEA vs Americas in `SRC_03`), and fast instant video replays (`SRC_06`) directly show missed action visually—making text explanation less essential when broadcasts execute replays well.
- **Analytical Co-Streams Already Narrate "Why" (`SRC_01`, `SRC_02`):** Viewers already watching analytical co-streamers (e.g., Sliggy, Sean Gares) receive live tactical breakdown via commentary and may not want a second-screen text card.
- **Experienced Players Outgrow Basic Confusion (`SRC_01`, `SRC_02`):** Commenters note that familiarity, personal playtime, and watching the minimap eliminate much of the perceived chaos over time.

---

## 4. Explicit Limitations (Problem Validation != Product Validation)

1. **Problem Validation Only:** Public commenters have **not tested RoundLens**; secondary threads do **not** measure product comprehension, usefulness, or engagement.
2. **Convenience Sampling & Self-Selection Bias:** 8 supplied URLs (`6` accessible, `2` unindexed/unavailable) represent self-selected Reddit posts from frustrated viewers or beginners asking for help—not a representative sample of VALORANT viewers.
3. **Search-Index Retrieval Constraint:** Accessible threads were analyzed through `search_web` index summaries rather than full unredacted comment-tree scrapes (`w1g34j` and `126oiq2` could not be accessed at all).
4. **Historical Drift (2020–2024):** Official VCT observer HUDs, replay tooling, and co-streaming formats evolved across 2020–2026; older complaints may not match current broadcast quality.
5. **Synthetic Replay Scope:** RoundLens currently operates on deterministic synthetic demonstration matches (`SYNTHETIC REPLAY — DEMONSTRATION DATA`), while professional VCT data remain blocked by `BLOCKED_BY_PERMISSION`.
