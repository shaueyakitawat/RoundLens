import { expect, test } from "@playwright/test";
import path from "node:path";

const SCREENSHOT_DIR = path.resolve(
  __dirname,
  "../../docs/validation_screenshots/phase7"
);

test.describe("RoundLens real browser spectator integration", () => {
  test("initial load, ordinary R1 normal silence, R3 upset insight, evidence drawer, and R4 clear", async ({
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

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto("/");

    await expect(page.getByText("SYNTHETIC REPLAY — DEMONSTRATION DATA").first()).toBeVisible();
    await expect(page.getByText("Understand the round you just watched.")).toBeVisible();

    // Verify no API keys leaked into client HTML/JS
    const html = await page.content();
    expect(html).not.toContain("GEMINI_API_KEY");
    expect(html).not.toContain("GRID_API_KEY");

    // Capture initial desktop screenshot
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "01-desktop-initial.png"),
      fullPage: false,
    });

    // Switch to 8x speed and start Round 1 (normal round)
    await page.getByRole("button", { name: "8x" }).click();
    await page.getByRole("button", { name: "Start Replay" }).click();

    await expect(page.getByText(/Active Playback/)).toBeVisible();
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "02-desktop-active-gameplay.png"),
      fullPage: false,
    });

    // Wait for Round 1 to complete cleanly -> normal round must stay silent
    await expect(
      page.getByText(/Round 1 concluded normally — RoundLens stays quiet during routine rounds\./)
    ).toBeVisible({ timeout: 25_000 });
    await expect(page.getByRole("button", { name: "View Evidence" })).toHaveCount(0);

    // Navigate to Round 3 via ordinary round selector (already at 8x speed)
    await page.getByRole("button", { name: "R3", exact: true }).click();
    await expect(page.getByText(/Round 3 \(3\/10\)/)).toBeVisible();

    // During active R3 playback, completed insight card must NOT be present yet
    await expect(page.getByRole("button", { name: "View Evidence" })).toHaveCount(0);

    // Wait for R3 ordinary playback to finish and render BUY_PHASE insight card
    await expect(page.getByRole("button", { name: "View Evidence" })).toBeVisible({
      timeout: 25_000,
    });
    await expect(page.getByText("AI-planned · grounded evidence")).toBeVisible();
    await expect(page.getByText(/Precomputed/)).toBeVisible();
    await expect(page.getByText("Citadel 5v3 lead")).toBeVisible();

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "03-desktop-advantage-reversal-insight.png"),
      fullPage: false,
    });

    // Open Evidence Drawer, click supporting event, and close via Escape
    await page.getByRole("button", { name: "View Evidence" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText("Why should I trust this explanation?")).toBeVisible();

    const firstEventRef = dialog
      .locator("button")
      .filter({ hasNotText: "Close evidence drawer" })
      .first();
    await firstEventRef.click();

    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "04-desktop-evidence-drawer.png"),
      fullPage: false,
    });

    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);

    // Switch to R4 -> previous R3 insight must vanish immediately
    await page.getByRole("button", { name: "R4", exact: true }).click();
    await expect(page.getByText(/Round 4 \(4\/10\)/)).toBeVisible();
    await expect(page.getByRole("button", { name: "View Evidence" })).toHaveCount(0);

    expect(consoleErrors).toEqual([]);
    expect(failedResponses).toEqual([]);
  });

  test("curated showcases, standalone nonconsecutive round 3/8/11 navigation, seek, and abstention", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto("/");

    // Economy Upset showcase (EXH_R02_ECO) -> verify credits visual
    await page.getByRole("button", { name: /Economy Upset: Citadel Sheriff Stop/ }).first().click();
    await expect(page.getByText(/Starting Equipment Comparison/)).toBeVisible();
    await expect(page.getByText(/cr/).first()).toBeVisible();
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "05-desktop-economy-insight.png"),
      fullPage: false,
    });

    // Clutch showcase (EXH_R05_CLUTCH)
    await page.getByRole("button", { name: /Objective Clutch: Riven 1v2/ }).first().click();
    await expect(
      page.getByLabel("Between-round contextual insight").getByText(/1v2/).first()
    ).toBeVisible();

    // Resurrection showcase (EXH_R07_REVIVE)
    await page.getByRole("button", { name: /Revival Reversal: 5v2/ }).click();
    await expect(page.getByText(/Resurrection-assisted recovery/)).toBeVisible();

    // Limited Evidence showcase (EXH_R09_LIMITED) -> simulated order
    await page.getByRole("button", { name: /Limited Evidence:/ }).click();
    await expect(page.getByText(/Simulated Order/)).toBeVisible();

    // Negative Control Outcome-Only -> Abstained
    await page.getByRole("button", { name: /Negative Control: Outcome-Only Upset/ }).click();
    await expect(page.getByText(/Insufficient Grounded Evidence — Abstained/)).toBeVisible();

    // Standalone dataset starting at nonconsecutive Round 8 via dataset selector (never requests R1)
    const select = page.getByLabel("Select synthetic dataset");
    await select.selectOption("match:SYNTH_4A_NC_LIMITED");
    await expect(page.getByText(/Round 8 \(1\/1\)/)).toBeVisible();

    // Seek forward to end, then backwards to cursor 0 -> verify insight clears cleanly
    const slider = page.locator("#event-cursor-seek");
    const maxVal = await slider.getAttribute("max");
    if (maxVal && Number(maxVal) > 0) {
      await slider.fill(maxVal);
      await slider.dispatchEvent("change");
      await expect(page.getByRole("button", { name: "View Evidence" })).toBeVisible();

      await slider.fill("0");
      await slider.dispatchEvent("change");
      await expect(page.getByRole("button", { name: "View Evidence" })).toHaveCount(0);
    }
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
    // Main replay still loaded despite evaluation 503
    await expect(page.getByText(/Round 1 \(1\/10\)/)).toBeVisible();
    await expect(page.getByText(/EVAL_UNAVAILABLE/)).toBeVisible();

    // Jump to R3 -> hits simulated 429 on explanation -> Retry recovers explanation cleanly
    await page.getByRole("button", { name: /Advantage Reversal: 5v3 Overturned/ }).first().click();
    await expect(page.getByText(/Rate limit reached/)).toBeVisible();
    await page.getByRole("button", { name: "Retry" }).first().click();
    await expect(page.getByRole("button", { name: "View Evidence" })).toBeVisible();
  });

  test("responsive layouts have zero horizontal overflow across 390px, 768px, 1280px, and 1440px", async ({
    page,
  }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /Advantage Reversal: 5v3 Overturned/ }).first().click();
    await expect(page.getByRole("button", { name: "View Evidence" })).toBeVisible();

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
    await page.screenshot({
      path: path.join(SCREENSHOT_DIR, "06-mobile-390-insight-controls.png"),
      fullPage: false,
    });
  });
});
