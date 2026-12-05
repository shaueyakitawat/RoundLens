import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(
  __dirname,
  "../../docs/validation_screenshots/professional-review"
);

test.describe("RoundLens real browser spectator integration", () => {
  test("Professional match review landing, navigation across R1/R6/R12/R14/R15, Evidence drawer, Explore moments, How it works, and responsive layout", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const failedResponses: Array<{ url: string; status: number }> = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => {
      consoleErrors.push(err.message);
    });
    page.on("response", (res) => {
      if (res.status() >= 400 && !res.url().includes("favicon")) {
        failedResponses.push({ url: res.url(), status: res.status() });
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");

    // Phase 1: Lands directly on featured qualifying Round 14 (not an empty R1) with compact 3-step onboarding
    const scoreboard = page.getByLabel("Professional match scoreboard and round result");
    await expect(scoreboard.getByText("100 Thieves", { exact: true })).toBeVisible();
    await expect(scoreboard.getByText("G2 Esports", { exact: true })).toBeVisible();
    await expect(scoreboard.getByText("Ascent", { exact: true })).toBeVisible();
    await expect(scoreboard.getByText(/11–13/).first()).toBeVisible();
    await expect(page.getByText(/Round 14 of 24/)).toBeVisible();
    await expect(page.getByText("Watch the round")).toBeVisible();
    await expect(page.getByText("Understand the unexpected outcome")).toBeVisible();
    await expect(page.getByText("Inspect the evidence")).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Experience the AI-powered replay" })
    ).toBeVisible();
    await expect(
      page.getByText("Valorant Champions 2026", { exact: true }).first()
    ).toBeVisible();
    await expect(page.getByText("HISTORICAL PRO MATCH REVIEW").first()).toBeVisible();

    // Must not expose secrets, restricted match ID, fake playback controls, or AI labels in Pro Review
    const html = await page.content();
    expect(html).not.toContain("GEMINI_API_KEY");
    expect(html).not.toContain("GRID_API_KEY");
    expect(html).not.toContain("112138727088677911");
    await expect(page.getByRole("button", { name: "Start replay", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Play", exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "Pause", exact: true })).toHaveCount(0);
    await expect(page.locator("#event-cursor-seek")).toHaveCount(0);

    // Dismiss onboarding banner and check R1 INDETERMINATE honest wording (never "normal round")
    await page.getByRole("button", { name: "Dismiss introduction" }).click();
    await page.getByRole("button", { name: /^R1$/ }).click();
    await expect(page.getByText("Deterministic analysis").first()).toBeVisible();
    await expect(
      page.getByText("No qualifying clutch or economy upset was identified in the available records.")
    ).toBeVisible();
    await expect(
      page.getByText("Intra-round advantage reversals cannot be assessed with this dataset.")
    ).toBeVisible();
    const r1Body = await page.locator("body").innerText();
    expect(r1Body.toLowerCase()).not.toContain("normal round");
    expect(r1Body).not.toContain("AI-planned");

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "01-pro-watch-desktop-r1-indeterminate.png"),
      fullPage: true,
      animations: "disabled",
    });

    // Toggle Key rounds (4) vs All rounds (24) filter and inspect R6, R12, R14, R15
    await page.getByRole("button", { name: /Key rounds \(4\)/i }).click();
    await expect(page.getByRole("button", { name: /^R6\b/ })).toBeVisible();
    await expect(page.getByRole("button", { name: /^R12\b/ })).toBeVisible();
    await expect(page.getByRole("button", { name: /^R14\b/ })).toBeVisible();
    await expect(page.getByRole("button", { name: /^R15\b/ })).toBeVisible();
    await expect(page.getByRole("button", { name: /^R1\b/ })).toHaveCount(0);

    await page.getByRole("button", { name: /^R6\b/ }).click();
    await expect(page.getByText("Economy upset").first()).toBeVisible();

    await page.getByRole("button", { name: /^R12\b/ }).click();
    await expect(page.getByText("Clutch").first()).toBeVisible();

    await page.getByRole("button", { name: /^R15\b/ }).click();
    await expect(page.getByText("Economy upset").first()).toBeVisible();

    // Inspect R14 combined Clutch + Economy Upset
    await page.getByRole("button", { name: /^R14\b/ }).click();
    await expect(page.getByText("Deterministic analysis").first()).toBeVisible();
    await expect(page.getByText(/1,550 cr/).first()).toBeVisible();
    await expect(page.getByText(/15,450 cr/).first()).toBeVisible();
    await expect(page.getByText(/Asuna/).first()).toBeVisible();
    const r14Text = await page.locator("body").innerText();
    expect(r14Text).not.toContain("Clutch kills: 0");
    expect(r14Text).not.toContain("AI-planned");
    expect(r14Text).not.toMatch(/\bKDA\b|\bACS\b/);

    // Capabilities & Legal Jibber Jabber attribution present
    await expect(page.getByText(/Legal Jibber Jabber/i).first()).toBeVisible();
    await expect(page.getByText(/vct-reference\.com/i).first()).toBeVisible();

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "02-pro-watch-desktop-r14-combined.png"),
      fullPage: true,
      animations: "disabled",
    });

    // Evidence drawer opens with verified source aggregates and closes cleanly via Escape
    await page.getByRole("button", { name: /View evidence/i }).click();
    const dialog = page.getByRole("dialog", { name: /Verified round evidence record/i });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText(/SOURCE_LOADOUT_VALUE/).first()).toBeVisible();
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "03-pro-evidence-drawer.png"),
      animations: "disabled",
    });
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);

    // Verify expanded VCT Reference catalog (4 Champions 2026 maps) via Select pro match
    const proSelect = page.getByLabel("Select pro match");
    await expect(proSelect.locator("option")).toHaveCount(4);
    await proSelect.selectOption("match:vctref:754734");
    await expect(scoreboard.getByText("Team Vitality", { exact: true })).toBeVisible();
    await expect(scoreboard.getByText("Abyss", { exact: true })).toBeVisible();
    await proSelect.selectOption("match:vctref:754730");
    await expect(scoreboard.getByText("100 Thieves", { exact: true })).toBeVisible();
    await expect(page.getByText(/Round 14 of 24/)).toBeVisible();

    await page.getByRole("button", { name: /All rounds \(24\)/i }).click();

    // Explore tab separates Professional match moments from Synthetic AI showcases
    const nav = page.getByLabel("Primary navigation");
    await nav.getByRole("button", { name: "Explore" }).click();
    await expect(page.getByRole("heading", { name: "Professional match moments" })).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Synthetic AI showcase demonstrations" })
    ).toBeVisible();
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "04-explore-dual-mode.png"),
      fullPage: true,
      animations: "disabled",
    });

    // Clicking Review round on a pro moment jumps straight into Professional reviews for that round
    await page.getByRole("button", { name: "Review round" }).first().click();
    await expect(page.getByText(/Round 14 of 24/)).toBeVisible();

    // How it works explains both Professional reviews, Connected services, & Synthetic validation honestly
    await nav.getByRole("button", { name: "How it works" }).click();
    await expect(page.getByRole("heading", { name: "Two data modes" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Connected services" })).toBeVisible();
    await expect(page.getByText("Google Gemini", { exact: true })).toBeVisible();
    await expect(page.getByText("GRID Open Access", { exact: true })).toBeVisible();
    await expect(page.getByText("4 maps · 102 rounds")).toBeVisible();
    await expect(
      page.getByRole("heading", { name: /Synthetic technical validation/i })
    ).toBeVisible();
    const howText = await page.locator("body").innerText();
    expect(howText).not.toContain("[object Object]");
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "05-how-it-works-dual-mode.png"),
      fullPage: true,
      animations: "disabled",
    });

    // Verify 0px overflow across mobile/tablet/desktop viewports on Professional Review
    await nav.getByRole("button", { name: "Watch" }).click();
    for (const vp of [
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1280, height: 900 },
      { width: 1440, height: 900 },
    ]) {
      await page.setViewportSize(vp);
      const overflowReport = await page.evaluate(() => {
        const vw = window.innerWidth;
        const sw = document.documentElement.scrollWidth;
        if (sw <= vw) return { overflow: false, details: [] as string[] };
        const details: string[] = [`sw=${sw} vw=${vw}`];
        for (const el of Array.from(document.querySelectorAll("*"))) {
          const rect = el.getBoundingClientRect();
          if (rect.right > vw + 0.5 || el.scrollWidth > vw) {
            details.push(
              `${el.tagName}.${String(el.className).slice(0, 40)} right=${rect.right.toFixed(1)} sw=${el.scrollWidth}`
            );
          }
        }
        return { overflow: true, details: details.slice(0, 12) };
      });
      expect(
        overflowReport.overflow,
        `Pro review overflow at ${vp.width}px: ${overflowReport.details.join(" | ")}`
      ).toBe(false);
    }

    await page.setViewportSize({ width: 390, height: 844 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(200);
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "06-pro-watch-mobile-r14.png"),
      fullPage: true,
      animations: "disabled",
    });

    expect(consoleErrors).toEqual([]);
    expect(failedResponses).toEqual([]);
  });

  test("Watch interactive synthetic replay layout, normal R1 silence, R3 upset insight, Explore, How it works, and EvidenceDrawer", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const failedResponses: Array<{ url: string; status: number }> = [];

    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => {
      consoleErrors.push(err.message);
    });
    page.on("response", (res) => {
      if (res.status() >= 400 && !res.url().includes("favicon")) {
        failedResponses.push({ url: res.url(), status: res.status() });
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");
    await page
      .getByRole("group", { name: "Spectator watch mode" })
      .getByRole("button", { name: "Interactive replay" })
      .click();

    await expect(page.getByText("SYNTHETIC REPLAY — DEMONSTRATION DATA").first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "See the play behind the play." })).toBeVisible();

    // Verify no API keys leaked into client HTML/JS
    const html = await page.content();
    expect(html).not.toContain("GEMINI_API_KEY");
    expect(html).not.toContain("GRID_API_KEY");

    // Verify header, scoreboard, and transport are visible above the fold at 1440x900
    // and transport sits strictly above the team roster
    const transportBox = await page
      .getByLabel("Replay controls and round navigation")
      .boundingBox();
    const rosterBox = await page
      .getByLabel("Team states and starting loadouts")
      .boundingBox();
    expect(transportBox).not.toBeNull();
    expect(rosterBox).not.toBeNull();
    expect(transportBox!.y + transportBox!.height).toBeLessThanOrEqual(900);
    expect(transportBox!.y).toBeLessThan(rosterBox!.y);

    // Only one event feed instance mounted
    await expect(page.getByLabel("Objective status and round events")).toHaveCount(1);

    // Switch to 8x speed and start Round 1 (normal round)
    await page.getByRole("button", { name: "8x" }).click();
    await page.getByRole("button", { name: "Start replay" }).click();

    await expect(page.getByText(/Round in progress/)).toBeVisible();

    // Navigating away to Explore during active play pauses playback cleanly
    const nav = page.getByLabel("Primary navigation");
    await nav.getByRole("button", { name: "Explore" }).click();
    await expect(page.getByRole("heading", { name: "Explore key rounds" })).toBeVisible();
    await nav.getByRole("button", { name: "Watch" }).click();
    await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();
    await page.getByRole("button", { name: "Resume" }).click();

    // Wait for Round 1 to complete cleanly -> normal round must stay silent
    await expect(
      page.getByText(/Round 1 concluded normally — RoundLens stays quiet during routine rounds\./)
    ).toBeVisible({ timeout: 25_000 });
    await expect(page.getByRole("button", { name: /View evidence/i })).toHaveCount(0);

    // Navigate to Round 3 via round selector (already at 8x speed)
    await page.getByRole("button", { name: "R3", exact: true }).click();
    await expect(page.getByText(/Round 3 of 10/)).toBeVisible();
    await expect(page.getByRole("button", { name: /View evidence/i })).toHaveCount(0);

    // Wait for R3 playback to finish -> dark insight card appears
    await expect(page.getByRole("button", { name: /View evidence/i })).toBeVisible({
      timeout: 25_000,
    });
    await expect(page.getByText("AI-planned · grounded evidence")).toBeVisible();
    await expect(page.getByText(/Precomputed/)).toBeVisible();
    await expect(page.getByText("Citadel 5v3 lead")).toBeVisible();

    // Open Evidence Drawer, click supporting event, and close via Escape
    await page.getByRole("button", { name: /View evidence/i }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText("What supports this explanation?")).toBeVisible();

    const firstEventRef = dialog
      .locator("button")
      .filter({ hasNotText: "Close evidence drawer" })
      .first();
    await firstEventRef.click();

    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);

    // Switch to R4 -> previous R3 insight clears immediately
    await page.getByRole("button", { name: "R4", exact: true }).click();
    await expect(page.getByText(/Round 4 of 10/)).toBeVisible();
    await expect(page.getByRole("button", { name: /View evidence/i })).toHaveCount(0);

    // Check How it works destination has zero [object Object]
    await page.getByLabel("Primary navigation").getByRole("button", { name: "How it works" }).click();
    await expect(page.getByRole("heading", { name: "How RoundLens works" })).toBeVisible();
    const bodyText = await page.locator("body").innerText();
    expect(bodyText).not.toContain("[object Object]");

    expect(consoleErrors).toEqual([]);
    expect(failedResponses).toEqual([]);
  });

  test("Explore gallery showcase jumps, standalone round 8 navigation, seek, and abstention", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto("/");

    // Navigate to Explore and verify fan-friendly cards jump straight back into Watch
    const nav = page.getByLabel("Primary navigation");
    await nav.getByRole("button", { name: "Explore" }).click();
    await expect(page.getByRole("heading", { name: "Winning against the odds" })).toBeVisible();

    const ecoCard = page.locator("article", { hasText: "Winning against the odds" });
    await ecoCard.getByRole("button", { name: /Watch round/i }).click();
    await expect(page.getByText(/Starting Equipment Comparison/)).toBeVisible();
    await expect(page.getByText(/cr/).first()).toBeVisible();

    // Explore -> Clutch
    await nav.getByRole("button", { name: "Explore" }).click();
    const clutchCard = page.locator("article", { hasText: "The last-player clutch" });
    await clutchCard.getByRole("button", { name: /Watch round/i }).click();
    await expect(
      page.getByLabel("Between-round contextual insight").getByText(/1v2/).first()
    ).toBeVisible();

    // Explore -> Resurrection
    await nav.getByRole("button", { name: "Explore" }).click();
    const reviveCard = page.locator("article", { hasText: "A second chance" });
    await reviveCard.getByRole("button", { name: /Watch round/i }).click();
    await expect(page.getByText(/Resurrection-assisted recovery/)).toBeVisible();

    // Explore -> Limited Evidence -> Simulated order
    await nav.getByRole("button", { name: "Explore" }).click();
    const limitedCard = page.locator("article", { hasText: "When the evidence is limited" });
    await limitedCard.getByRole("button", { name: /Watch round/i }).click();
    await expect(page.getByText(/Simulated order/)).toBeVisible();

    // Explore -> Outcome-Only Abstention & verify live API map derivation on standalone examples
    await nav.getByRole("button", { name: "Explore" }).click();
    await expect(
      page.locator("article", { hasText: "Under-equipped detonation" }).getByText("Haven · Round 5")
    ).toBeVisible();
    await expect(
      page.locator("article", { hasText: "An ordinary round" }).getByText("Ascent · Round 4")
    ).toBeVisible();
    const abstainCard = page.locator("article", { hasText: "When evidence is insufficient" });
    await expect(abstainCard.getByText("Pearl · Round 6")).toBeVisible();
    await abstainCard.getByRole("button", { name: /Watch round/i }).click();
    await expect(page.getByText(/Insufficient Grounded Evidence — Abstained/)).toBeVisible();

    // Standalone dataset starting at nonconsecutive Round 8 via Select replay
    const select = page.getByLabel("Select replay");
    await select.selectOption("match:SYNTH_4A_NC_LIMITED");
    await expect(page.getByText(/Round 8 of 1/)).toBeVisible();

    // Seek forward to end, then backwards to cursor 0 -> verify insight clears cleanly
    const slider = page.locator("#event-cursor-seek");
    await expect(slider).not.toHaveAttribute("max", "0");
    const maxVal = await slider.getAttribute("max");
    expect(Number(maxVal)).toBeGreaterThan(0);
    await slider.fill(maxVal as string);
    await slider.dispatchEvent("change");
    await expect(page.getByRole("button", { name: /View evidence/i })).toBeVisible();

    await slider.fill("0");
    await slider.dispatchEvent("change");
    await expect(page.getByRole("button", { name: /View evidence/i })).toHaveCount(0);
  });

  test("targeted explanation 429 retry without restart and optional evaluation failure resilience", async ({
    page,
  }) => {
    let expCalls = 0;
    await page.route("**/api/v1/evaluation", async (route) => {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          error_code: "EVAL_UNAVAILABLE",
          message: "Evaluation temporarily unavailable",
          request_id: "req_eval_test",
        }),
      });
    });

    await page.route("**/rounds/3/explanation", async (route) => {
      expCalls += 1;
      if (expCalls === 1) {
        await route.fulfill({
          status: 429,
          contentType: "application/json",
          body: JSON.stringify({
            error_code: "RATE_LIMITED",
            message: "Simulated 429 rate limit",
            request_id: "req_429_test",
          }),
        });
        return;
      }
      await route.continue();
    });

    await page.goto("/");
    await page
      .getByRole("group", { name: "Spectator watch mode" })
      .getByRole("button", { name: "Interactive replay" })
      .click();
    await expect(page.getByText(/Round 1 of 10/)).toBeVisible();
    await expect(page.getByText(/EVAL_UNAVAILABLE/)).toBeVisible();

    // Navigate via Explore to Round 3 comeback -> hits simulated 429 -> Retry recovers cleanly
    await page.getByLabel("Primary navigation").getByRole("button", { name: "Explore" }).click();
    const revCard = page.locator("article", { hasText: "The 5v3 comeback" });
    await revCard.getByRole("button", { name: /Watch round/i }).click();
    await expect(page.getByText(/Rate limit reached/)).toBeVisible();
    await page
      .getByRole("alert")
      .filter({ hasText: /Rate limit reached/ })
      .getByRole("button", { name: "Retry" })
      .click();
    await expect(page.getByRole("button", { name: /View evidence/i })).toBeVisible();
  });

  test("responsive layouts have zero horizontal overflow across 390px, 768px, 1280px, and 1440px", async ({
    page,
  }) => {
    await page.goto("/");
    await page.getByLabel("Primary navigation").getByRole("button", { name: "Explore" }).click();
    await page.locator("article", { hasText: "The 5v3 comeback" }).getByRole("button", { name: /Watch round/i }).click();
    await expect(page.getByRole("button", { name: /View evidence/i })).toBeVisible();

    for (const vp of [
      { width: 390, height: 844 },
      { width: 768, height: 1024 },
      { width: 1280, height: 900 },
      { width: 1440, height: 900 },
    ]) {
      await page.setViewportSize(vp);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflow, `Horizontal overflow at ${vp.width}px`).toBe(false);
    }

    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByLabel("Primary navigation")).toBeVisible();
    expect(SCREENSHOT_DIR.length).toBeGreaterThan(0);
  });

  test("Onboarding 'Experience the AI-powered replay', mocked fresh Gemini generation, and GRID match discovery in Explore", async ({
    page,
  }) => {
    await page.route("**/api/v1/round-review/grid-matches*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "verified",
          total_series_reported: 7187,
          cached: false,
          fetched_at: "2026-12-05T08:30:00Z",
          attribution: "Metadata retrieved via GRID Open Access Central Data GraphQL.",
          message: "Retrieved 1 sample series.",
          series: [
            {
              series_id: "3024689",
              tournament_name: "Korea Qualifier Playoffs",
              teams: [
                { team_id: "60004", name: "Not Outdone Anywhere", short_name: "NOA" },
                { team_id: "53283", name: "VARREL", short_name: "VL" },
              ],
              scheduled_start: "2026-12-05T08:00:00Z",
              match_status: "Scheduled start passed (metadata only)",
              series_format: "Bo5",
              review_available: false,
              review_match_id: null,
              review_map_id: null,
              review_status_label: "Round-level evidence unavailable",
            },
          ],
        }),
      });
    });

    await page.route("**/api/v1/explanations/regenerate", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          fresh_status: "FRESH_AI_EXPLANATION",
          fallback_preserved: false,
          cache_status: "FRESHLY_GENERATED",
          grounding_validation_status: "PASSED",
          generation_latency_ms: 912.4,
          token_usage: { input_tokens: 3400, output_tokens: 280, total_tokens: 3680 },
          model_identifier: "gemini-2.5-flash",
          budget_used: 1,
          budget_limit: 30,
          budget_remaining: 29,
          message: "Generated freshly with Gemini and verified against round evidence.",
          explanation: {
            explanation_id: "exp_fresh_e2e",
            match_id: "match:SYNTH_EXHIBITION_01",
            map_id: "map:val:synth-exh-haven",
            round_id: "round:val:synth-exh-haven:R03",
            round_number: 3,
            source_label: "SYNTHETIC REPLAY — DEMONSTRATION DATA",
            delivery_status: "READY",
            generation_source: "AI_NARRATIVE_PLAN",
            round_classification: "UPSET",
            primary_trigger: "ADVANTAGE_REVERSAL",
            additional_triggers: [],
            insight_quality: "MEANINGFUL_INSIGHT",
            headline: "Vanguard erased Citadel's 5v3 Round 3 lead",
            explanation: "Three unanswered eliminations in 3.8s flipped Round 3 from 3v5 to 3v2.",
            supporting_fact_ids: ["fact:round:val:synth-exh-haven:R03:ADVANTAGE_PEAK:01"],
            supporting_event_ids: ["ev:val:synth-exh-haven:R03:29"],
            model_identifier: "gemini-2.5-flash",
            uncertainty_notice: null,
            cache_hit: false,
            schema_version: "2.2.0",
            rule_version: "1.0.0",
            prompt_version: "4b.1.0",
            renderer_version: "4b.2.0",
            generated_at: "2026-12-05T08:30:00Z",
          },
        }),
      });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");

    // Click onboarding CTA -> jumps into synthetic numerical reversal showcase
    await page.getByRole("button", { name: "Experience the AI-powered replay" }).click();
    await expect(page.getByText("SYNTHETIC REPLAY — DEMONSTRATION DATA").first()).toBeVisible();
    await expect(page.getByRole("button", { name: /Generate fresh AI insight/i })).toBeVisible();

    // Generate fresh AI insight via mocked Gemini route -> updates provenance chips cleanly
    await page.getByRole("button", { name: /Generate fresh AI insight/i }).click();
    await expect(page.getByText("Generated with Gemini · Freshly generated")).toBeVisible();
    await expect(page.getByText("912 ms")).toBeVisible();
    await expect(page.getByText("Evidence verified")).toBeVisible();

    // Navigate to Explore -> verify GRID match discovery displays safely without fake timeline buttons
    await page.getByLabel("Primary navigation").getByRole("button", { name: "Explore" }).click();
    await expect(page.getByRole("heading", { name: "Discover professional matches" })).toBeVisible();
    await expect(page.getByText("Not Outdone Anywhere vs VARREL")).toBeVisible();
    await expect(page.getByText("Round-level evidence unavailable").first()).toBeVisible();
  });
});
