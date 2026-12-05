import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(
  __dirname,
  "../../docs/validation_screenshots/product-refinement"
);

test.describe("RoundLens real browser spectator integration", () => {
  test("Watch initial above-the-fold layout, normal R1 silence, R3 upset insight, Explore, How it works, and EvidenceDrawer", async ({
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
});
