import { expect, test } from "@playwright/test";
import { mkdirSync } from "node:fs";

test("workspace search advertises its shortcut and restores focus", async ({
  page,
}) => {
  await page.goto("/#/runs");
  const search = page.getByRole("button", { name: "Search workspace" });
  mkdirSync("../.cache/toolbar", { recursive: true });
  await page.screenshot({
    path:
      "../.cache/toolbar/" +
      (process.env.MLW_TOOLBAR_CAPTURE ?? "after") +
      "-desktop.png",
  });
  const toolbar = page.locator(".header-actions");
  await expect(
    toolbar.getByRole("button", { name: "Search workspace" }),
  ).toBeVisible();
  await expect(
    page
      .locator("#dashboard-nav")
      .getByRole("button", { name: "Search workspace" }),
  ).toHaveCount(0);
  const hint = toolbar.getByText("Ctrl+K", { exact: true });
  await expect(hint).toBeHidden();
  const positions = () =>
    toolbar
      .locator("button")
      .evaluateAll((buttons) =>
        buttons.map((b) => b.getBoundingClientRect().toJSON()),
      );
  const before = await positions();
  await search.hover();
  await expect(hint).toBeVisible();
  expect(await positions()).toEqual(before);
  await page.mouse.move(0, 0);
  await search.focus();
  await expect(hint).toBeVisible();
  expect(await positions()).toEqual(before);
  await search.click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(search).toBeFocused();
  await page.keyboard.press("Control+k");
  await expect(
    page.getByRole("combobox", { name: "Search workspace" }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(search).toBeFocused();
  await page.getByRole("button", { name: "Collapse sidebar" }).click();
  await expect(search).toBeVisible();
});

test("toolbar search is reachable by its icon on narrow screens", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await page.goto("/#/qa");
  await expect(
    page.getByRole("heading", { name: "Workspace Intelligence" }),
  ).toBeVisible();
  mkdirSync("../.cache/toolbar", { recursive: true });
  await page.screenshot({
    path:
      "../.cache/toolbar/" +
      (process.env.MLW_TOOLBAR_CAPTURE ?? "after") +
      "-mobile.png",
  });
  const search = page
    .locator(".header-actions")
    .getByRole("button", { name: "Search workspace" });
  await expect(search.locator("span")).toBeHidden();
  await search.click();
  await expect(
    page.getByRole("combobox", { name: "Search workspace" }),
  ).toBeFocused();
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
      !row.parent_run_id &&
      row.parameters.model === "tree" &&
      row.metrics.validation_accuracy < 1,
  );
  const path = "/api/v1/runs/" + run.id;
  const { artifact_references: artifacts } = await (
    await request.get(path + "/detail?artifact_view=compact")
  ).json();
  const prediction = artifacts["validation-predictions.v1.json"].digest;
  const exported = artifacts["inference-model.v1.json"].digest;
  await page.goto("/#/runs/" + run.id);
  await page.getByText("Selected run", { exact: true }).click();
  await page
    .getByRole("navigation", { name: "Selected run analysis" })
    .getByRole("link", { name: "Prediction Explorer" })
    .click();
  await expect(page.getByText(/33 of 36 correct/)).toBeVisible();
  await page.getByLabel("Prediction outcome").selectOption("incorrect");
  const inspect = page.getByRole("button", {
    name: "Inspect row 25",
    exact: true,
  });
  await inspect.click();
  await expect(
    page.getByRole("heading", { name: "Validation row 25", exact: true }),
  ).toBeVisible();
  const selected = page.url();
  await page
    .getByRole("link", { name: "Open this row in Model Playground" })
    .click();
  await expect(
    page.getByText("Recorded validation prediction", { exact: true }),
  ).toBeVisible();
  await expect(page).toHaveURL("/#/runs/" + run.id + "?tab=playground&row=25");
  await page.getByText("Validation row reference", { exact: true }).click();
  await expect(
    page.getByText(
      "mlw:run:" + run.id + ":sha256:" + prediction + ":validation:25",
      { exact: true },
    ),
  ).toBeVisible();
  await page.getByText("Model identity", { exact: true }).click();
  await expect(page.getByText(exported, { exact: true })).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(selected);
  await expect(page.getByLabel("Prediction outcome")).toHaveValue("incorrect");
  await expect(
    page.getByRole("heading", { name: "Validation row 25", exact: true }),
  ).toBeVisible();
  await page.goForward();
  await expect(
    page.getByText("Recorded validation prediction", { exact: true }),
  ).toBeVisible();
});
