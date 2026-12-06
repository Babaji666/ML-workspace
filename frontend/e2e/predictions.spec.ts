import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test.use({ bypassCSP: true });
for (const theme of ["light", "dark"]) {
  test("prediction evidence " + theme, async ({ page, request }, info) => {
    const { items } = await (
      await request.get("/api/v1/runs?limit=100")
    ).json();
    const wine = items.find(
      (r) =>
        r.experiment_name === "wine-classification" &&
        r.metrics.validation_accuracy < 1,
    );
    const legacy = items.find(
      (r) => r.experiment_name === "changed-split-fixture",
    );
    await page.setViewportSize({
      width: theme === "dark" ? 360 : 1366,
      height: 900,
    });
    await page.addInitScript(
      (value) => localStorage.setItem("mlw.theme", value),
      theme,
    );
    await page.goto("/#/runs/" + legacy.id + "?tab=predictions");
    await expect(
      page.getByText("Validation predictions were not recorded for this run."),
    ).toBeVisible();
    const path = "/api/v1/runs/" + wine.id + "/predictions";
    await page.route("**" + path + "?*", (route) =>
      route.fulfill({ status: 503, json: { detail: "Temporary read error" } }),
    );
    await page.goto("/#/runs/" + wine.id + "?tab=predictions");
    await expect(page.getByText("Temporary read error")).toBeVisible();
    await page.unroute("**" + path + "?*");
    const waiting = page.waitForRequest((req) =>
      req.url().includes(path + "?"),
    );
    let resume!: () => void;
    const paused = new Promise<void>((resolve) => {
      resume = resolve;
    });
    await page.route(
      "**" + path + "?*",
      async (route) => {
        await paused;
        await route.continue();
      },
      { times: 1 },
    );
    await page.getByRole("button", { name: "Try again" }).click();
    await waiting;
    await expect(
      page.getByText("Loading validation predictions…"),
    ).toBeVisible();
    resume();
    await page.getByRole("button", { name: "Next page", exact: true }).click();
    await expect(
      page.getByRole("button", { name: "Previous page" }),
    ).toBeEnabled();
    await page.getByLabel("Prediction outcome").selectOption("incorrect");
    const cell = page
      .getByRole("button", { name: /Actual .*predicted .*: [1-9]/i })
      .first();
    await cell.focus();
    await page.keyboard.press("Enter");
    await expect(cell).toHaveAttribute("aria-pressed", "true");
    await expect(cell).toBeFocused();
    await page.getByRole("button", { name: "Clear cell filter" }).click();
    const inspect = page.getByRole("button", { name: /Inspect row / }).first();
    await inspect.focus();
    await page.keyboard.press("Enter");
    await expect(
      page.getByRole("table", { name: "Recorded model probabilities" }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Snapshot features" }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    const axe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(axe.violations).toEqual([]);
    await page.screenshot({
      path: info.outputPath("prediction-" + theme + ".png"),
      fullPage: true,
    });
    await page.reload();
    await expect(
      page.getByRole("table", { name: "Validation predictions" }),
    ).toBeVisible();
  });
}
