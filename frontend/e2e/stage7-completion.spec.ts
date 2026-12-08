import { expect, test } from "@playwright/test";

test("workspace search advertises its shortcut and restores focus", async ({
  page,
}) => {
  await page.goto("/#/runs");
  const search = page.getByRole("button", { name: "Search workspace" });
  await expect(page.locator(".sidebar-search kbd")).toHaveText("Ctrl+K");
  await expect(page.locator(".sidebar-search kbd")).toBeVisible();
  await search.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(search).toBeFocused();
});

test("verified counts and validation context survive navigation", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const run = items.find(
    (row) =>
      row.experiment_name === "wine-classification" &&
      row.metrics.validation_accuracy < 1,
  );
  await page.goto("/#/runs/" + run.id);
  await page
    .getByRole("navigation", { name: "Selected run analysis" })
    .getByRole("link", { name: "Prediction Explorer" })
    .click();
  await expect(page.getByText(/33 of 36 correct/)).toBeVisible();
  await page.getByLabel("Prediction outcome").selectOption("incorrect");
  const inspect = page.getByRole("button", { name: /Inspect row / }).first();
  await inspect.click();
  await page
    .getByRole("link", { name: "Open this row in Model Playground" })
    .click();
  await expect(
    page.getByText("Recorded validation prediction", { exact: true }),
  ).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Prediction outcome")).toHaveValue("incorrect");
  await expect(
    page.getByRole("heading", { name: /Validation row / }),
  ).toBeVisible();
  await page.goForward();
  await expect(
    page.getByText("Recorded validation prediction", { exact: true }),
  ).toBeVisible();
});
