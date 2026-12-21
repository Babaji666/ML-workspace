import { expect, test } from "@playwright/test";

test.skip(!process.env.MLW_STUDIO_HANDOFF_FIXTURE, "Requires Studio fixture");
const id = "a".repeat(32);

test("returning to a failed job has one status", async ({ page }) => {
  await page.goto("/#/studio?job=" + "c".repeat(32));
  await expect(page.getByText("Failed", { exact: true })).toBeVisible();
  await page.evaluate(() => {
    location.hash = "#/studio";
  });
  await expect(page.getByText("Ready for a training job.")).toHaveCount(0);
  await expect(page.getByText("Failed", { exact: true })).toBeVisible();
});

test("text features excluded, text targets allowed", async ({
  page,
  request,
}) => {
  const run = await (await request.get("/api/v1/runs/" + id)).json();
  await page.goto("/#/studio?dataset_version_id=" + run.dataset_version_id);
  const target = page.getByLabel("Target column");
  await target.selectOption("x");
  await expect(page.getByText("Contains non-numeric values")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Select all eligible" }),
  ).toBeDisabled();
  await target.selectOption("y");
  await page.getByRole("checkbox", { name: "x", exact: true }).check();
  await expect(page.getByText("Input order · x")).toBeVisible();
});

test("Studio rows open in place with original labels", async ({ page }) => {
  await page.goto("/#/runs/" + id + "?tab=predictions");
  await expect(page.getByText(/Row 6 · Observed 01/)).toBeVisible();
  await page.getByRole("button", { name: "Next row" }).press("Enter");
  await expect(page.getByText(/Row 12 · Observed 01/)).toBeVisible();
  await page.getByRole("button", { name: "Playground", exact: true }).click();
  await page.getByRole("link", { name: "View recorded predictions" }).click();
  await expect(page).toHaveURL(new RegExp(id + "\\?tab=predictions$"));
});

test("Explorer discloses exact unknown-unit scores", async ({ page }) => {
  await page.goto("/#/runs");
  const score = page
    .locator("td.metric summary")
    .filter({ hasText: "0.6667" })
    .first();
  await expect(score).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  for (const number of await page.locator(".metric-number").all()) {
    await expect(number).toHaveCSS("white-space", "nowrap");
  }
  await score.press("Enter");
  await expect(
    page
      .locator("td.metric details[open]")
      .getByText("0.6666666666666666", { exact: true }),
  ).toBeVisible();
});
