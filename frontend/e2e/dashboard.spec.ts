import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";
import { createHash } from "node:crypto";
import { gzipSync } from "node:zlib";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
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
    .getByRole("checkbox", { name: new RegExp("Run " + ids.logistic + "$") })
    .check();
  await page
    .getByRole("checkbox", { name: new RegExp("Run " + ids.tree + "$") })
    .check();
  await page.getByRole("button", { name: /Compare.*2\/2/ }).click();
  await expect(
    page.getByRole("heading", { name: "Compatible evaluation" }),
  ).toBeVisible();
  await expect(
    page.getByRole("row", { name: /Validation accuracy/ }),
  ).toContainText("-8.3333 pp");
  await expect(page.locator("canvas")).toHaveCount(0);
  await page.getByRole("button", { name: "Compare scores visually" }).click();
  await expect(
    page.getByRole("img", {
      name: /Validation accuracy.*Logistic regression.*Decision tree/,
    }),
  ).toBeVisible();
  await page
    .getByRole("combobox", { name: "Score", exact: true })
    .selectOption("validation_f1_macro");
  await expect(
    page.getByRole("img", { name: /Validation macro-F1/ }),
  ).toBeVisible();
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
  await expect(
    page.getByRole("button", { name: "Compare scores visually" }),
  ).toHaveCount(0);
  await expect(page.locator("canvas")).toHaveCount(0);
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
  await page.getByRole("button", { name: /Input dataset wine/ }).click();
  await expect(page.locator(".node-detail")).toContainText(
    run.dataset_version.digest,
  );
  await page.getByText("Reproducibility record", { exact: true }).click();
  await expect(page.locator(".passport")).toContainText(
    "Matched within tolerance",
  );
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

test("the shell remembers theme and width, and keyboard search opens a real record", async ({
  page,
  request,
}) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  const sidebar = page.locator("#dashboard-nav");
  const originalWidth = (await sidebar.boundingBox())!.width;
  await page.getByRole("button", { name: "Collapse sidebar" }).click();
  await page.getByRole("button", { name: "Switch to dark theme" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect((await sidebar.boundingBox())!.width).toBeLessThan(originalWidth);
  await expect(
    sidebar.getByRole("link", { name: "Datasets" }),
  ).toHaveAccessibleName("Datasets");
  const search = page.getByRole("button", {
    name: "Search workspace",
    exact: true,
  });
  await search.focus();
  await page.keyboard.press("Control+k");
  const field = page.getByRole("combobox", { name: "Search workspace" });
  await expect(field).toBeFocused();
  await field.fill("zzzz-unrecorded");
  await expect(page.getByText("No matching results")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(search).toBeFocused();
  const { tree } = await baselines(request);
  await page.keyboard.press("Control+k");
  await field.fill(tree.slice(0, 14));
  await expect(
    page.getByRole("option", { name: /Decision tree/ }),
  ).toBeVisible();
  await field.press("ArrowDown");
  await field.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Decision tree", exact: true }),
  ).toBeVisible();
  await expect(page).toHaveURL(new RegExp(tree));
  await page.getByRole("button", { name: "Expand sidebar" }).click();
  await page.getByRole("button", { name: "Switch to light theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("opening screens stay light and a scalar-only run never displays a training curve", async ({
  page,
  request,
}) => {
  const resources: string[] = [];
  page.on("request", (r) => resources.push(r.url()));
  const { logistic } = await baselines(request);
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Experiment explorer", exact: true }),
  ).toBeVisible();
  await page.goto("/#/runs/" + logistic);
  await expect(
    page.getByRole("heading", { name: "Evaluation metrics" }),
  ).toBeVisible();
  await expect(page.locator("canvas")).toHaveCount(0);
  expect(
    resources.some((u) =>
      /assets\/(?:Figure|HistoryChart|ScoreBars|Distribution)-/.test(u),
    ),
  ).toBe(false);
  const entry = resources.find((u) => /\/assets\/index-[\w-]+\.js$/.test(u));
  expect(entry).toBeTruthy();
  expect(
    gzipSync(await (await request.get(entry!)).body()).length,
  ).toBeLessThan(120 * 1024);
  await page.getByRole("button", { name: "Charts", exact: true }).click();
  await expect(
    page.getByText("No step-by-step measurements recorded"),
  ).toBeVisible();
  await expect(
    page.getByRole("img", { name: /Validation accuracy/ }),
  ).toBeVisible();
  await expect(
    page.getByRole("slider", { name: "Inspect a recorded step" }),
  ).toHaveCount(0);
  expect(resources.some((u) => u.includes("metric-history.json"))).toBe(false);
});

test("recorded history supports shared inspection, zoom, pan, series selection and PNG", async ({
  page,
  request,
}) => {
  const { items } = await (
    await request.get("/api/v1/runs?q=iris-learning-curve")
  ).json();
  const run = items[0];
  const source = await (
    await request.get(
      "/api/v1/runs/" + run.id + "/artifacts/metric-history.json",
    )
  ).json();
  expect(source.steps).toHaveLength(20);
  await page.goto("/#/runs/" + run.id + "?tab=charts");
  const plot = page.getByRole("img", { name: /Log loss by Epoch/ });
  await expect(plot).toBeVisible();
  const markers = page.locator(".series-controls i");
  await expect(markers).toHaveCount(2);
  const swatches = await markers.evaluateAll((elements) =>
    elements.map((element, index) => {
      const style = getComputedStyle(element);
      const probe = document.createElement("span");
      probe.style.color = `var(--chart-series-${index + 1})`;
      document.body.append(probe);
      const series = getComputedStyle(probe).color;
      probe.remove();
      return {
        actual: style.backgroundColor,
        series,
        size: element.getBoundingClientRect().width,
      };
    }),
  );
  expect(new Set(swatches.map(({ actual }) => actual)).size).toBe(2);
  for (const { actual, series, size } of swatches) {
    expect(actual).toBe(series);
    expect(size).toBe(8);
  }
  const slider = page.getByRole("slider", { name: "Inspect a recorded step" });
  await slider.focus();
  await slider.press("End");
  await expect(page.locator(".step-readout caption")).toHaveText("Epoch 20");
  const lastLoss = source.metrics[0].series[1].values.at(-1);
  await expect(
    page.locator(".step-readout").getByRole("row", { name: /Validation/ }),
  ).toContainText(
    new Intl.NumberFormat("en-US", { maximumSignificantDigits: 6 }).format(
      lastLoss,
    ),
  );
  await page.getByRole("button", { name: "Zoom in" }).click();
  await expect(page.getByText("Epoch 11–20 · 10 recorded steps")).toBeVisible();
  await page.getByRole("button", { name: "Pan left" }).click();
  await expect(page.getByText("Epoch 6–15 · 10 recorded steps")).toBeVisible();
  await plot.hover({ position: { x: 140, y: 100 } });
  await expect(page.locator(".chart-tooltip")).toContainText("Training");
  await expect(page.locator(".chart-tooltip")).toContainText("Validation");
  await page
    .getByRole("combobox", { name: "Linked measurement" })
    .selectOption({ label: "Accuracy" });
  const linked = page.getByRole("img", { name: /Accuracy by Epoch/ });
  await linked.hover({ position: { x: 140, y: 120 } });
  await expect(page.locator(".chart-tooltip")).toHaveCount(2);
  const stepLabels = await page
    .locator(".chart-tooltip strong")
    .allTextContents();
  expect(stepLabels[0]).toBe(stepLabels[1]);
  await page
    .getByRole("combobox", { name: "Linked measurement" })
    .selectOption("");
  await page.getByRole("button", { name: "Reset view" }).click();
  await page.getByRole("checkbox", { name: "Log scale" }).check();
  await page.getByRole("checkbox", { name: "Training", exact: true }).uncheck();
  await expect(
    page.locator(".step-readout").getByRole("row", { name: /Training/ }),
  ).toHaveCount(0);
  await page
    .getByRole("combobox", { name: "Measurement", exact: true })
    .selectOption({ label: "Accuracy" });
  await expect(
    page.getByRole("img", { name: /Accuracy by Epoch/ }),
  ).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Log scale" })).toHaveCount(
    0,
  );
  await slider.focus();
  await slider.press("End");
  expect(source.metrics[1].series[1].values.at(-1)).toBe(
    run.metrics.validation_accuracy,
  );
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export PNG" }).first().click();
  const download = await downloadEvent;
  const bytes = await readFile((await download.path())!);
  expect(download.suggestedFilename()).toMatch(/Accuracy\.png$/);
  expect(bytes.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  expect(bytes.length).toBeGreaterThan(1000);
  await page.setViewportSize({ width: 360, height: 800 });
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
});

test("a numeric distribution opens on demand and reports the stored row counts", async ({
  page,
  request,
}) => {
  const { items } = await (
    await request.get("/api/v1/dataset-versions?q=iris")
  ).json();
  const version = items[0],
    histRequests: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/histogram?")) histRequests.push(r.url());
  });
  await page.goto("/#/datasets?version=" + version.id);
  const show = page.getByRole("button", { name: "Explore value distribution" });
  await expect(show).toBeVisible();
  expect(histRequests).toHaveLength(0);
  await show.click();
  await page
    .getByRole("combobox", { name: "Column", exact: true })
    .selectOption("species");
  await page
    .getByRole("combobox", { name: "Value ranges", exact: true })
    .selectOption("6");
  await expect(
    page.getByRole("img", { name: /Value distribution of species/ }),
  ).toBeVisible();
  await page.getByText("Exact ranges and counts").click();
  const counts = await page.locator(".chart-data tbody td").allTextContents();
  expect(counts.map(Number)).toEqual([50, 0, 0, 50, 0, 50]);
  await show.click();
  await expect(page.locator("canvas")).toHaveCount(0);
});

test("a failed history request can retry and malformed evidence leaves final scores available", async ({
  page,
  request,
}) => {
  const { items } = await (
    await request.get("/api/v1/runs?q=iris-learning-curve")
  ).json();
  let attempts = 0;
  await page.route("**/artifacts/metric-history.json", (route) =>
    ++attempts === 1
      ? route.fulfill({
          status: 503,
          json: { detail: "Temporary read failure." },
        })
      : route.fulfill({
          json: { version: 1, step_label: "Epoch", steps: [2, 1], metrics: [] },
        }),
  );
  await page.goto("/#/runs/" + items[0].id + "?tab=charts");
  await expect(page.getByText(/Temporary read failure/)).toBeVisible();
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(
    page.getByText(/Recorded steps must be increasing/),
  ).toBeVisible();
  await expect(
    page.getByRole("img", { name: /Validation accuracy/ }),
  ).toBeVisible();
  await expect(page.getByRole("slider")).toHaveCount(0);
});

test("failed training messages are recoverable from the run overview", async ({
  page,
  request,
}) => {
  const { items } = await (
    await request.get("/api/v1/runs?q=failed-fit-fixture&status=FAILED")
  ).json();
  await page.goto("/#/runs/" + items[0].id);
  await page.getByRole("link", { name: "Read failure logs" }).click();
  await expect(page.getByRole("heading", { name: "Run logs" })).toBeVisible();
  await expect(page.locator(".run-log-list li")).toHaveCount(2);
  await expect(page.locator(".run-log-list li").first()).toContainText(
    "Preparing the classifier.",
  );
  await expect(page.locator(".run-log-list li").last()).toContainText(
    "ValueError:",
  );
  await page.reload();
  await expect(page.locator(".run-log-list li").last()).toContainText("ERROR");
});

test("opening the source HTML directly explains how to reach the dashboard", async ({
  page,
}) => {
  await page.goto(pathToFileURL(resolve("index.html")).href);
  await expect(
    page.getByRole("heading", { name: "Open your local dashboard" }),
  ).toBeVisible();
  await expect(page.getByText(/open the address.*prints/i)).toBeVisible();
});

test("first-use suggestions require a confirmed empty overview", async ({
  page,
}) => {
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  let mode = "pending";
  await page.route("**/api/v1/dataset-versions?limit=1", (route) =>
    route.fulfill({ json: { items: [], total: 0 } }),
  );
  await page.route("**/api/v1/overview", async (route) => {
    if (mode === "pending") await held;
    if (mode === "failed")
      return route.fulfill({
        status: 503,
        json: { detail: "Overview unavailable" },
      });
    return route.fulfill({
      json: {
        runs: mode === "populated" ? 3 : 0,
        completed: 0,
        failed: 0,
        running: 0,
        experiments: 0,
        dataset_versions: 0,
        artifacts: 0,
      },
    });
  });
  await page.goto("/");
  const suggestions = page.getByText(
    /^(Track your first run|Import a CSV to inspect column quality\.)$/,
  );
  await expect(page.getByRole("heading", { name: "Next steps" })).toBeVisible();
  try {
    await expect(suggestions).toHaveCount(0);
  } finally {
    release();
  }
  await expect(suggestions).toHaveCount(2);
  mode = "failed";
  await page.getByRole("button", { name: "Refresh workspace" }).click();
  await expect(
    page.getByText(/Workspace overview: Overview unavailable/),
  ).toBeVisible();
  await expect(suggestions).toHaveCount(0);
  mode = "populated";
  await page.getByRole("button", { name: "Refresh workspace" }).click();
  await expect(
    page.getByRole("link", { name: "Tracked runs 3" }),
  ).toBeVisible();
  await expect(suggestions).toHaveCount(0);
});

test("missing snapshot has a single recovery path", async ({ page }) => {
  await page.goto("/#/datasets?version=invalid");
  await expect(
    page.getByText("Dataset version does not exist.", { exact: true }),
  ).toHaveCount(1);
  await expect(
    page.getByRole("link", {
      name: /Download snapshot|View linked runs|Ask about this data/,
    }),
  ).toHaveCount(0);
  await page
    .getByRole("link", { name: "Dataset library", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Dataset library" }),
  ).toBeVisible();
});
test("missing comparison side has one working retry", async ({
  page,
  request,
}) => {
  const { logistic } = await baselines(request);
  for (const [left, right] of [
    ["invalid", logistic],
    [logistic, "invalid"],
  ]) {
    await page.goto("/#/compare?left=" + left + "&right=" + right);
    await expect(
      page.getByText("Run does not exist.", { exact: true }),
    ).toHaveCount(1);
    const retry = page.getByRole("button", { name: "Try again" });
    await expect(retry).toHaveCount(1);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/runs/invalid/detail?artifact_view=compact"),
    );
    await retry.click();
    expect((await response).status()).toBe(404);
    await expect(retry).toHaveCount(1);
    await expect(
      page.getByRole("columnheader", { name: "B − A", exact: true }),
    ).toHaveCount(0);
  }
});
test("HTTP startup has zero console errors or file-opening instructions", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  const response = await page.goto("/");
  expect(await response!.text()).not.toContain("Open your local dashboard");
  await expect(
    page.getByRole("heading", { name: "Experiment explorer" }),
  ).toBeVisible();
  await expect(page.getByText("Open your local dashboard")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("audit recovery retries the run list and dependent evidence together", async ({
  page,
}) => {
  await page.route("**/api/v1/runs?*", (route) =>
    route.abort("connectionrefused"),
  );
  await page.goto("/#/runs");
  const alert = page.getByRole("alert");
  await expect(alert).toHaveCount(1);
  await expect(alert).toContainText("mlw serve");
  await page.unroute("**/api/v1/runs?*");
  await alert.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: /Inspect run/ }).first(),
  ).toBeVisible();
});

test("audit recovery retries library and profile reads in place", async ({
  page,
}) => {
  await page.route("**/api/v1/dataset-versions?*", (route) =>
    route.fulfill({ status: 503, body: "Unavailable" }),
  );
  await page.goto("/#/datasets");
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("503");
  await page.unroute("**/api/v1/dataset-versions?*");
  await alert.getByRole("button", { name: "Try again" }).click();
  await page.route("**/profile", (route) =>
    route.fulfill({
      status: 500,
      json: { detail: "Workspace storage operation failed." },
    }),
  );
  await page.locator(".catalog-list a").first().click();
  await expect(alert).toContainText("Workspace storage operation failed.");
  await page.unroute("**/profile");
  await alert.getByRole("button", { name: "Try again" }).click();
  await expect(
    page.getByRole("heading", { name: "Column profile" }),
  ).toBeVisible();
});

test("audit keyboard wraps search and mobile navigation in both directions", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/#/runs");
  const toggle = page.getByRole("button", { name: "Toggle navigation" });
  await toggle.click();
  const menu = page.locator("#dashboard-nav");
  const first = menu.getByRole("link").first(),
    last = menu.locator("summary", { hasText: "Build information" });
  await first.focus();
  await page.keyboard.press("Shift+Tab");
  await expect(last).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(first).toBeFocused();
  await last.focus();
  await page.keyboard.press("Enter");
  await first.focus();
  await page.keyboard.press("Shift+Tab");
  await expect(
    menu.getByRole("button", { name: "Copy diagnostics" }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(toggle).toBeFocused();
  await page.keyboard.press("Control+k");
  const input = page.getByRole("combobox", { name: "Search workspace" });
  await expect(input).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(
    page.getByRole("button", { name: "Close search" }),
  ).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(input).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(toggle).toBeFocused();
});

test("audit column profile gives keyboard guidance only when columns overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/#/datasets");
  await page.locator(".catalog-list a").first().click();
  const region = page.getByRole("region", { name: "Column profile table" });
  await expect(region).toHaveAccessibleDescription(/arrow keys/);
  await page.getByRole("combobox", { name: "Filter columns" }).focus();
  await page.keyboard.press("Tab");
  await expect(region).toBeFocused();
  const last = region.getByRole("columnheader", { name: "Checks" });
  for (let i = 0; i < 12; i++) await page.keyboard.press("ArrowRight");
  await expect
    .poll(() =>
      last.evaluate(
        (el) =>
          el.getBoundingClientRect().right <=
          el.closest(".table-scroll")!.getBoundingClientRect().right + 1,
      ),
    )
    .toBe(true);
  for (const width of [768, 1024, 1366, 1920]) {
    await page.setViewportSize({ width, height: 768 });
    const overflow = await region.evaluate(
      (el) => el.scrollWidth > el.clientWidth,
    );
    await expect(region).toHaveAccessibleDescription(
      overflow ? /arrow keys/ : "",
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width);
  }
});

test("large artifact collections keep a bounded and keyboard-accessible page", async ({
  page,
  request,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const { items } = await (await request.get("/api/v1/runs?limit=1")).json();
  const run = items[0];
  await page.route(
    "**/api/v1/runs/" + run.id + "/artifacts?*",
    async (route) => {
      const offset = Number(
        new URL(route.request().url()).searchParams.get("offset"),
      );
      const items = Array.from({ length: 50 }, (_, index) => ({
        name: "artifact-" + String(index + offset).padStart(5, "0") + ".txt",
        digest: "a".repeat(64),
        size_bytes: 42,
      }));
      await route.fulfill({ json: { items, total: 10000, limit: 50, offset } });
    },
  );
  await page.setViewportSize({ width: 360, height: 900 });
  const start = Date.now();
  await page.goto("/#/runs/" + run.id + "?tab=artifacts");
  const rows = page.locator(".artifact-row");
  await expect(rows.first()).toBeVisible();
  console.log(
    "Artifact arrival ms",
    Date.now() - start,
    "mounted rows",
    await rows.count(),
  );
  expect(await rows.count()).toBeLessThanOrEqual(50);
  const top = page.getByRole("group", {
    name: "Artifact pages above list",
  });
  const bottom = page.getByRole("navigation", { name: "Artifact pages" });
  await expect(top).toContainText("1–50 of 10,000 artifacts");
  const next = top.getByRole("button", { name: "Next artifacts" });
  await next.focus();
  await page.keyboard.press("Enter");
  await expect(next).toBeFocused();
  await expect(
    page.getByRole("status").filter({ hasText: "51–100 of 10,000" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Download artifact-00050.txt" }),
  ).toBeVisible();
  await expect(top).toContainText("51–100 of 10,000 artifacts");
  await expect(
    bottom.getByRole("button", { name: "Previous artifacts" }),
  ).toBeEnabled();
  await rows.first().locator("summary").click();
  const copy = rows.first().getByRole("button", {
    name: "Copy SHA-256 for artifact-00050.txt",
  });
  await expect(copy).toHaveText("Copy");
  await copy.press("Enter");
  await expect(rows.first().getByRole("status")).toHaveText("Copied");
  await expect(copy).toBeFocused();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
    "a".repeat(64),
  );
});

test("artifact navigation uses compact detail and restores history", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const id = items.find((run) => run.parameters.model === "tree").id;
  const seen: string[] = [];
  page.on("request", (req) => {
    if (req.url().includes("/detail")) seen.push(req.url());
  });
  await page.route("**/runs/" + id + "/artifacts?*", async (route) => {
    const offset = Number(
      new URL(route.request().url()).searchParams.get("offset"),
    );
    await route.fulfill({
      json: {
        offset,
        limit: 50,
        total: 51,
        items: [
          {
            name: `page-${offset}.txt`,
            digest: "a".repeat(64),
            size_bytes: 42,
          },
        ],
      },
    });
  });
  await page.goto("/#/runs/" + id + "?tab=artifacts");
  const next = page
    .getByRole("navigation", { name: "Artifact pages", exact: true })
    .getByRole("button", { name: "Next artifacts" });
  await expect(page.getByText("page-0.txt", { exact: true })).toBeVisible({
    timeout: 3000,
  });
  await next.click();
  await expect(page).toHaveURL(/artifact_offset=50/);
  await expect(page.getByText("page-50.txt", { exact: true })).toBeVisible();
  await page.goBack();
  await expect(page.getByText("page-0.txt", { exact: true })).toBeVisible();
  await page.goForward();
  await expect(page.getByText("page-50.txt", { exact: true })).toBeVisible();
  const digest = page.getByLabel("Show SHA-256 for page-50.txt");
  await digest.click();
  await expect(page.getByText("a".repeat(64), { exact: true })).toBeVisible();
  await page.route("**/artifacts/page-50.txt", (route) =>
    route.fulfill({ contentType: "text/plain", body: "Recorded fixture" }),
  );
  const preview = page.getByRole("button", { name: "Preview page-50.txt" });
  await preview.click();
  await expect(page.getByText("Recorded fixture")).toBeVisible();
  await page.getByRole("button", { name: "Close preview" }).click();
  await expect(preview).toBeFocused();
  await page.getByRole("button", { name: "Lineage", exact: true }).click();
  await page.getByRole("button", { name: /Saved model.*model.pkl/ }).click();
  await page.getByRole("link", { name: "Inspect saved file" }).click();
  await expect(page).toHaveURL(/artifact_offset=50/);
  await expect(page.getByText("page-50.txt", { exact: true })).toBeVisible();
  expect(seen.length).toBeGreaterThan(0);
  expect(
    seen.every(
      (url) => new URL(url).searchParams.get("artifact_view") === "compact",
    ),
  ).toBe(true);
});

test("older artifact page responses cannot replace the current history entry", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=1")).json();
  const id = items[0].id;
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  let started!: () => void;
  const firstPage = new Promise<void>((resolve) => {
    started = resolve;
  });
  await page.route("**/runs/" + id + "/artifacts?*", async (route) => {
    const offset = Number(
      new URL(route.request().url()).searchParams.get("offset"),
    );
    if (offset === 50) {
      started();
      await held;
    }
    await route.fulfill({
      json: {
        offset,
        limit: 50,
        total: 101,
        items: [
          {
            name: "record-" + offset + ".txt",
            digest: "a".repeat(64),
            size_bytes: 42,
          },
        ],
      },
    });
  });
  await page.goto("/#/runs/" + id + "?tab=artifacts");
  try {
    await expect(page.getByText("record-0.txt", { exact: true })).toBeVisible();
    await page
      .getByRole("navigation", { name: "Artifact pages", exact: true })
      .getByRole("button", { name: "Next artifacts" })
      .click();
    await firstPage;
    await expect(page.getByText("Loading artifacts…")).toBeVisible();
    await page.goBack();
    await expect(page.getByText("record-0.txt", { exact: true })).toBeVisible();
  } finally {
    release();
  }
  await expect(page.getByText("record-50.txt", { exact: true })).toHaveCount(0);
});

test("artifact page starts while the compact shell is loading", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=1")).json();
  const id = items[0].id;
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  const detail = (url: URL) =>
    url.pathname === "/api/v1/runs/" + id + "/detail";
  await page.route(detail, async (route) => {
    await held;
    await route.continue();
  });
  let artifactRequested = false;
  page.on("request", (req) => {
    if (new URL(req.url()).pathname === "/api/v1/runs/" + id + "/artifacts")
      artifactRequested = true;
  });
  try {
    await page.goto("/#/runs/" + id + "?tab=artifacts", {
      waitUntil: "commit",
    });
    await expect.poll(() => artifactRequested, { timeout: 2000 }).toBe(true);
  } finally {
    release();
  }
  await expect(
    page.getByRole("heading", { name: "Saved artifacts" }),
  ).toBeVisible();
});

test("evaluation cards keep long metrics compact and expose the exact value", async ({
  page,
  request,
}) => {
  const { logistic } = await baselines(request);
  const exact = 0.24522857012590457;
  await page.route(
    "**/api/v1/runs/" + logistic + "/detail?*",
    async (route) => {
      const response = await route.fetch();
      const run = await response.json();
      await route.fulfill({
        response,
        json: {
          ...run,
          metrics: { validation_mae: exact, validation_r2: -1.23456789 },
          metric_units: {},
        },
      });
    },
  );
  await page.goto("/#/runs/" + logistic);
  const numbers = page.locator(".rv-scores strong");
  await expect(numbers).toHaveText(["0.2452", "-1.235"]);
  await page.getByText("Exact recorded metrics", { exact: true }).click();
  await expect(page.getByText(String(exact), { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  await expect(numbers.first()).toBeVisible();
  expect(
    await numbers
      .first()
      .evaluate((node) => node.scrollWidth <= node.clientWidth),
  ).toBe(true);
  const session = await page.context().newCDPSession(page);
  await session.send("DOM.enable");
  await session.send("CSS.enable");
  const { root } = await session.send("DOM.getDocument");
  const { nodeId } = await session.send("DOM.querySelector", {
    nodeId: root.nodeId,
    selector: ".rv-scores strong",
  });
  await expect
    .poll(async () => {
      const { fonts } = await session.send("CSS.getPlatformFontsForNode", {
        nodeId,
      });
      return fonts.some(
        (font) =>
          font.familyName === "MLW Slashed Zero" && font.glyphCount === 1,
      );
    })
    .toBe(true);
  await session.detach();
});
