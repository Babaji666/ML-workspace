import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdirSync } from "node:fs";
test("Intelligence keyboard, citations and history", async ({ page }) => {
  await page.goto("/#/qa");
  await expect(
    page.getByRole("heading", { name: "Workspace Intelligence", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Which runs failed?" }).click();
  await expect(page.locator(".intel-result")).toContainText("FAILED");
  await page
    .getByRole("button", { name: /Inspect source 1$/ })
    .first()
    .click();
  await expect(page.getByText("Source fingerprint")).toBeVisible();
  await page
    .getByRole("button", { name: "Search evidence", exact: true })
    .click();
  const input = page.getByRole("searchbox");
  await input.fill("failed-fit-fixture");
  await input.press("Enter");
  await expect(page.locator(".intel-result")).toContainText(
    "failed-fit-fixture",
  );
  await page.goBack();
  await expect(
    page.getByRole("heading", { name: "Find a local record" }),
  ).toBeVisible();
  await page.goBack();
  await expect(page.locator(".intel-result")).toContainText("FAILED");
  await page.goForward();
  await expect(
    page.getByRole("heading", { name: "Find a local record" }),
  ).toBeVisible();
  await page.goForward();
  await expect(input).toHaveValue("failed-fit-fixture");
  await page
    .getByRole("combobox", { name: "Source", exact: true })
    .selectOption("run");
  await expect(page.locator(".intel-result")).toContainText(
    "failed-fit-fixture",
  );
  await expect(page.locator(".intel-live")).toContainText(
    "Ranked by keyword relevance",
  );
  await page
    .getByRole("combobox", { name: "Status", exact: true })
    .selectOption("FAILED");
  await expect(page.locator(".intel-source")).toHaveCount(1);
  await page.screenshot({
    path: "../.cache/stage10/search.png",
    fullPage: true,
  });
  await page.getByRole("searchbox").fill("no-record-with-this-label");
  await page.getByRole("searchbox").press("Enter");
  await expect(page.locator(".intel-result")).toContainText(
    "No matching records",
  );
});
for (const theme of ["dark", "light"] as const)
  for (const width of [390, 1440]) {
    test("Intelligence " + theme + " " + width, async ({ page }) => {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 940 });
      await page.emulateMedia({ colorScheme: theme });
      await page.goto("/#/qa");
      await page.getByRole("button", { name: "Which runs failed?" }).waitFor();
      await page.evaluate(() => document.fonts.ready);
      mkdirSync("../.cache/stage10", { recursive: true });
      const snap = async (name: string) =>
        page.screenshot({
          path:
            "../.cache/stage10/" + name + "-" + theme + "-" + width + ".png",
          fullPage: true,
          animations: "disabled",
        });
      await snap("home");
      await page.getByRole("button", { name: "Which runs failed?" }).click();
      await expect(page.locator(".intel-result")).toContainText("FAILED");
      await page
        .getByRole("button", { name: /Inspect source 1$/ })
        .first()
        .click();
      await expect(page.getByText("Source fingerprint")).toBeVisible();
      await snap("answer");
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      expect(
        (await new AxeBuilder({ page }).include(".intelligence").analyze())
          .violations,
      ).toEqual([]);
    });
  }
