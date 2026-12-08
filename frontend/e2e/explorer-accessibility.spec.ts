import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("Explorer table headers, visible labels, and landmarks pass axe", async ({
  page,
}) => {
  await page.goto("/#/runs");
  await expect(page.locator("table").first()).toBeVisible();
  const result = await new AxeBuilder({ page })
    .withRules([
      "empty-table-header",
      "label-content-name-mismatch",
      "landmark-unique",
    ])
    .analyze();
  expect(result.violations).toEqual([]);
});
