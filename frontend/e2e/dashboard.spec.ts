import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";

type Run = {
  id: string;
  experiment_name: string;
  parent_run_id: string | null;
  parameters: Record<string, unknown>;
};

async function baselines(request: APIRequestContext) {
  const result = await request.get("/api/v1/runs");
  expect(result.ok()).toBe(true);
  const { items } = (await result.json()) as { items: Run[] };
  const original = items.filter((run) => !run.parent_run_id);
  return {
    logistic: original.find((run) => run.parameters.model === "logistic")!.id,
    tree: original.find((run) => run.parameters.model === "tree")!.id,
    different: original.find(
      (run) => run.experiment_name === "changed-split-fixture",
    )!.id,
  };
}

const errorsByPage = new WeakMap<Page, string[]>();
test.beforeEach(async ({ page, baseURL }) => {
  const errors: string[] = [];
  errorsByPage.set(page, errors);
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (request) => {
    if (
      request.url().startsWith("http") &&
      new URL(request.url()).origin !== baseURL
    )
      errors.push("External request: " + request.url());
  });
});
test.afterEach(async ({ page }) => {
  expect(errorsByPage.get(page)).toEqual([]);
});

test("search, compare, swap, and withhold deltas for changed validation rows", async ({
  page,
  request,
}) => {
  const ids = await baselines(request);
  await page.goto("/");
  await page
    .getByRole("textbox", { name: "Search runs" })
    .fill("wine-classification");
  await page
    .getByRole("checkbox", { name: "Select " + ids.logistic, exact: true })
    .check();
  await page
    .getByRole("checkbox", { name: "Select " + ids.tree, exact: true })
    .check();
  await page.getByRole("button", { name: /Compare.*2\/2/ }).click();
  await expect(
    page.getByRole("heading", { name: "Compatible evaluation" }),
  ).toBeVisible();
  await expect(
    page.getByRole("row", { name: /Validation accuracy/ }),
  ).toContainText("-8.3333 pp");
  await page.getByRole("link", { name: "Swap runs" }).click();
  await expect(
    page.getByRole("row", { name: /Validation accuracy/ }),
  ).toContainText("+8.3333 pp");
  await page.getByRole("button", { name: "Change run" }).nth(1).click();
  await page
    .getByRole("searchbox", { name: "Find a candidate run" })
    .fill(ids.different);
  await page.getByRole("button", { name: /changed-split-fixture/ }).click();
  await expect(
    page.getByRole("heading", { name: "Comparison unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByText("The recorded validation rows or their order differ."),
  ).toBeVisible();
  await expect(page.getByRole("columnheader", { name: "B − A" })).toHaveCount(
    0,
  );
  await page.getByRole("link", { name: "Ask about this comparison" }).click();
  await page
    .getByRole("button", { name: "Can I compare these two runs?" })
    .click();
  await expect(page.locator(".answer")).toContainText(
    "Score differences are unavailable",
  );
});

test("trace a fitted model, download its manifest, rerun and follow the parent", async ({
  page,
  request,
}) => {
  const { logistic } = await baselines(request);
  await page.goto("/#/runs/" + logistic);
  await page
    .getByRole("button", { name: "Configuration", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Estimator hyperparameters" }),
  ).toBeVisible();
  await expect(page.getByText("StandardScaler", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Artifacts", exact: true }).click();
  await page.getByRole("button", { name: "Preview manifest.json" }).click();
  await expect(page.getByLabel("Contents of manifest.json")).toContainText(
    "LogisticRegression",
  );
  await expect(
    page.getByRole("button", { name: "Preview model.pkl" }),
  ).toHaveCount(0);
  const received = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download manifest.json" }).click();
  const download = await received;
  expect(download.suggestedFilename()).toBe("manifest.json");
  const downloadPath = await download.path();
  const run = await (await request.get("/api/v1/runs/" + logistic)).json();
  const digest = createHash("sha256")
    .update(await readFile(downloadPath!))
    .digest("hex");
  expect(digest).toBe(
    run.artifacts.find((a: { name: string }) => a.name === "manifest.json")
      .digest,
  );
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await page
    .getByRole("button", { name: "Rerun locally", exact: true })
    .click();
  await expect(
    page.getByText("Parent scores reproduced", { exact: true }),
  ).toBeVisible({ timeout: 25000 });
  expect(page.url()).not.toContain(logistic);
  const child = page.url().split("/").pop()!;
  await page.getByRole("link", { name: "Ask about this run" }).click();
  await page
    .getByRole("button", { name: "Which dataset trained this model?" })
    .click();
  await expect(page.locator(".answer")).toContainText(
    run.dataset_version.digest,
  );
  await page.goto("/#/runs/" + child);
  await page.getByRole("button", { name: "Lineage", exact: true }).click();
  await page.getByRole("link", { name: /Open parent/ }).click();
  await page.getByRole("button", { name: "Lineage", exact: true }).click();
  await expect(page.locator('a[href="#/runs/' + child + '"]')).toBeVisible();
});

test("import a local CSV, inspect real quality flags and verify stored files", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Import CSV" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("CSV file").setInputFiles({
    name: "sensors.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("sensor,temp,empty\nA,NaN,\nA,2,\nA,3,\n"),
  });
  await dialog.getByLabel("Dataset name").fill("Sensor readings");
  await dialog.getByRole("button", { name: "Save snapshot" }).click();
  await dialog.getByRole("link", { name: "Inspect dataset" }).click();
  await expect(
    page.getByRole("heading", { name: "Sensor readings" }),
  ).toBeVisible();
  await expect(page.getByText("Review 3 of 3 columns")).toBeVisible();
  await page
    .getByRole("combobox", { name: "Filter columns" })
    .selectOption("nonfinite");
  await expect(
    page.getByRole("rowheader", { name: "temp", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("rowheader", { name: "sensor", exact: true }),
  ).toHaveCount(0);
  await page.getByRole("link", { name: "Ask about this data" }).click();
  await page
    .getByRole("button", { name: "Which columns need attention?" })
    .click();
  await expect(page.locator(".answer")).toContainText("temp (1 non-finite)");
  await page.getByRole("button", { name: "Check storage integrity" }).click();
  await dialog.getByRole("button", { name: "Verify files" }).click();
  await expect(dialog.getByText(/\d+ verified files/)).toBeVisible();
  await dialog.getByRole("button", { name: "Close dialog" }).click();
});

test("a narrow screen can reach the explorer, help and a grounded workspace answer", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page
    .getByRole("textbox", { name: "Search runs" })
    .fill("unmatched text");
  await expect(
    page.getByRole("heading", { name: "No matching runs" }),
  ).toBeVisible();
  await page.getByRole("link", { name: /Reset filters/ }).click();
  await expect(page.locator("table tbody tr").first()).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await page
    .getByRole("navigation")
    .getByRole("link", { name: "Help center" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Help center" }),
  ).toBeVisible();
  await page.getByRole("link", { name: /Open workspace Q&A/ }).click();
  await page.getByRole("button", { name: "How many runs completed?" }).click();
  const summary = await (await request.get("/api/v1/overview")).json();
  await expect(page.locator(".answer")).toContainText(
    summary.completed + " of " + summary.runs + " recorded runs completed",
  );
});
