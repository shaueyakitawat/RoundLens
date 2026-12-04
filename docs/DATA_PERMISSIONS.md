# RoundLens — Data Permissions & Governance Audit (Phase 1)

**Date:** 2026-12-04  
**Terms Inspected On:** 2026-12-04  
**Authoritative Policy Constraint:** Never assume access equals permission for public display, caching, redistribution, or external LLM processing.

---

## 1. Source A — Riot Games Open Access powered by GRID

- **URLs Inspected:**
  - `https://grid.gg/riot-open-access/`
  - `https://riot.grid.gg/register`
  - `https://docs.grid.gg/public/documentation`
  - `https://grid.gg/legal/terms-of-service/` (currently returned `[PLACEHOLDER page - Phase 5 · spec §11]`)
- **Key Provisions Observed:**
  - Free self-serve tier for students, academics, hobbyists, and early-stage projects (< USD 100,000 total revenue and < USD 1,000,000 raised funding).
  - Strictly excludes betting and gambling use cases; live data carries an enforced delay.
  - Requires account sign-up, project/purpose declaration, and API key (`x-api-key`). Use is tied to the declared purpose.
- **Permission Status:** `AWAITING_USER_ACTION` (cannot verify historical VALORANT JSONL entitlements or Open Access API terms without a registered key).
- **Required User Action (if Source A is desired):** Sign in/register at `https://riot.grid.gg/register`, declare RoundLens's non-commercial spectator companion purpose, generate an API key, and set `GRID_API_KEY` in local `.env`.

---

## 2. Source B2 — Riot Games / AWS VCT Hackathon 2024 Public S3 Archive (Primary Technical Candidate)

- **Source URL:** `https://vcthackathon-data.s3.us-west-2.amazonaws.com/`
- **Related Policy / Terms URLs Inspected (2026-12-04):**
  - `https://vcthackathon.devpost.com/`
  - `https://vcthackathon.devpost.com/rules` (submission window Sep 4 – Oct 24, 2024)
  - `https://vcthackathon.devpost.com/details/faqs`
  - `https://www.riotgames.com/en/legal` (Riot Games **Legal Jibber Jabber**, updated Aug 2018)
- **Relevant Provisions Observed:**
  1. **S3 Bucket Root:** Publicly readable without authentication; **no standalone `LICENSE` or `README` file** exists at the S3 bucket root.
  2. **2024 VCT Hackathon Official Rules & FAQ (`vcthackathon.devpost.com`):**
     - Provided the dataset to hackathon participants building LLM-powered VCT analytics tools (3,272 participants).
     - FAQ explicitly allowed third-party LLMs during the hackathon (*"You are free to use third party models for the purposes of this hackathon..."*), strictly prohibited using **pro player images** in submissions (*"No, please do not use pro player images in your submission in any way"*), prohibited training models on image/video assets, and prohibited commercial use.
     - Official Rules Section on IP noted: *"Unauthorized copying or use of any copyrighted material or intellectual property without the express written consent of its owners is strictly prohibited."*
  3. **Riot Games Legal Jibber Jabber (`riotgames.com/en/legal`):**
     - Grants a personal, non-exclusive, non-sublicenseable, non-transferable, revocable, limited license for **free, non-commercial community fan projects** using Riot IP, provided the project creates original/transformative value, does not imply Riot endorsement or use Riot trademarks/logos, and displays the required notice.
- **Assessment by Use Case:**
  - **Local Development & Analysis:** `PERMITTED_FOR_DEVELOPMENT` (publicly hosted read-only S3 dataset; raw snapshots remain private in `data/raw/`, excluded from Git).
  - **Local Caching:** `PERMITTED_FOR_DEVELOPMENT` (do not commit raw files to Git).
  - **Public Display (Demo Web App):** `CONDITIONAL` — viable as a free, non-commercial educational/portfolio prototype under Riot Legal Jibber Jabber **only if**: (a) no raw telemetry dumps are redistributed, (b) no pro player `photo_url` images or Riot logos are displayed, (c) the required Riot notice is shown clearly, and (d) it is understood Riot may revoke permission at its discretion.
  - **Derived Data Publication:** `CONDITIONAL` — serve only normalized, minimal round/event replay views and derived facts needed for the demo; keep `data/raw/` private.
  - **External LLM Processing (Gemini):** `PENDING_HUMAN_CONFIRMATION` — The 2024 hackathon FAQ explicitly permitted third-party models *for the 2024 hackathon*, which ended Oct 24, 2024. Post-hackathon transmission of minimal derived facts (e.g., player handles, round counts, equipment totals, kill timestamps) to Google Gemini relies on Riot Legal Jibber Jabber / public factual match metadata norms rather than an explicit post-hackathon AI grant. Human sign-off is required before Phase 4A LLM calls.
- **Required Attribution Notice:**
  > *"RoundLens was created under Riot Games' 'Legal Jibber Jabber' policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project."*

---

## 3. Source B1 — VCT Reference (`vct.duckdb`)

- **URLs Inspected (2026-12-04):** `https://vct-reference.com/dataset`, `https://vct-reference.com/terms` (Last updated May 29, 2026), `https://vct-reference.com/methodology`.
- **Relevant Provisions:**
  - *"Free to use, including commercially, with no warranty; because the data is derived from publicly available professional match pages, the Terms of Service are the statement of what you're agreeing to rather than an off-the-shelf licence identifier. A link back to vct-reference.com is appreciated."*
  - Created under Riot Games' Legal Jibber Jabber policy; strictly informational/entertainment only; **prohibited for gambling, betting, fantasy sports, or financial decisions**.
- **Usage in RoundLens:** Cross-verification reference only (lacks ordered kill events). If any cross-checked figures are surfaced, attribute `vct-reference.com` + Riot Legal Jibber Jabber.

---

## 4. Source C — VLR.gg (`vlr.gg` / `vlrdevapi`)

- **URL Inspected (2026-12-04):** `https://www.vlr.gg/terms` (Last updated Sep 16, 2025).
- **Relevant Provisions (Section 5 — Prohibited Activities):**
  - Explicitly prohibits users from: *"Systematically retrieve data or other content from the Services to create or compile, directly or indirectly, a collection, compilation, database, or directory without written permission from us"* and *"Engage in any automated use of the system... using any data mining, robots, or similar data gathering and extraction tools"* or *"spider, robot, cheat utility, scraper, or offline reader"*.
- **Status:** `ACCESS_BLOCKED` for automated ingestion. No VLR scraping was or will be performed.

---

## 5. Summary of Decisions & User Actions Required

1. **Before Phase 2 / Phase 4A:** Human developer must confirm either:
   - **Approve `vcthackathon-data`** under Riot Legal Jibber Jabber constraints (free non-commercial demo, required notice, no player photos, no raw redistribution, minimal derived facts to Gemini), **OR**
   - **Supply a `GRID_API_KEY`** (from `https://riot.grid.gg/register`) to test Source A as an officially licensed Open Access feed.
