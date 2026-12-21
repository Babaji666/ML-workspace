import { expect, test } from "@playwright/test";

test.skip(
  !process.env.MLW_TEST_SERVER_COMMAND,
  "Requires the synthetic Studio fixture",
);

const names = [
  "Run explorer",
  "Experiments",
  "Datasets",
  "Model Registry",
  "Compare runs",
  "Training Studio",
  "LLM Laboratory",
  "Help center",
  "Workspace Intelligence",
];

test("palette finds all pages and prioritizes exact normalized names", async ({
  page,
}) => {
  const recent: string[] = [];
  await page.goto("/");
  const capture = (request: { url(): string }) => {
    const url = new URL(request.url());
    if (
      url.searchParams.get("limit") === "4" &&
      url.searchParams.get("q") === ""
    )
      recent.push(url.pathname);
  };
  page.on("request", capture);
  await page.keyboard.press("Control+k");
  const dialog = page.getByRole("dialog", { name: "Search workspace" });
  const field = dialog.getByRole("combobox");
  await expect
    .poll(() => recent.slice().sort())
    .toEqual([
      "/api/v1/dataset-versions",
      "/api/v1/experiments",
      "/api/v1/runs",
    ]);
  page.off("request", capture);
  await expect(
    dialog.getByRole("group", { name: "Pages" }).getByRole("option"),
  ).toHaveCount(9);
  await expect(
    dialog.getByRole("group", { name: "Workspace records" }),
  ).toBeVisible();
  for (const name of names)
    await expect(
      dialog
        .getByRole("option")
        .filter({ has: page.getByText(name, { exact: true }) })
        .first(),
    ).toBeVisible({ timeout: 2000 });
  for (const name of [
    "TRAINING   Studio",
    " Model registry ",
    " llm  LABORATORY  ",
  ]) {
    await field.fill(name);
    await expect(dialog.locator('[aria-selected="true"]')).toContainText(
      name.trim().replace(/\s+/g, " "),
      { ignoreCase: true },
    );
  }
  await field.press("Enter");
  await expect(page).toHaveURL(/#\/lab$/);
});

test("short sidebar scrolls independently with a selected run", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1200, height: 410 });
  await page.goto("/#/runs/" + "a".repeat(32));
  await expect(page.getByText("Selected run", { exact: true })).toBeVisible();
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  const last = nav.getByRole("link", {
    name: "Workspace Intelligence",
    exact: true,
  });
  await nav.getByRole("link", { name: "Help center", exact: true }).focus();
  await page.keyboard.press("Tab");
  await expect(last).toBeFocused();
  await expect(last).toBeInViewport();
  await page.keyboard.press("Enter");
  await expect(last).toHaveAttribute("aria-current", "page");
  await page.goBack();
  await expect(
    nav.getByRole("link", { name: "Run explorer", exact: true }),
  ).toHaveAttribute("aria-current", "page");
});

test("filtered workflow retains immutable links and handles missing records", async ({
  page,
  request,
}) => {
  const id = "a".repeat(32);
  const run = await (await request.get("/api/v1/runs/" + id)).json();
  const version = run.dataset_version_id;
  const experiment = run.experiment_id;
  await page.goto("/#/datasets?version=" + version);
  const linked = page.getByRole("link", { name: "View linked runs" });
  await expect(linked).toHaveAttribute(
    "href",
    "#/runs?dataset_version_id=" + version,
  );
  await expect(
    page.getByRole("link", { name: "Open this snapshot in Training Studio" }),
  ).toHaveAttribute("href", "#/studio?dataset_version_id=" + version);
  await expect(
    page.getByRole("link", { name: "View fitted models" }),
  ).toHaveAttribute("href", "#/models?dataset_version_id=" + version);
  await expect(
    page.getByRole("link", { name: "Ask about this data" }),
  ).toHaveAttribute("href", "#/qa?dataset=" + version);
  await linked.click();
  await expect(page).toHaveURL(
    new RegExp("dataset_version_id=" + version + "$"),
  );
  await page.goBack();
  await expect(linked).toBeVisible();
  await page.goto("/#/experiments");
  await expect(
    page.locator(".catalog-list").getByRole("link").first(),
  ).toHaveAttribute("href", "#/runs?experiment_id=" + experiment);
  await page.goto("/#/runs/" + id);
  await expect(
    page.getByRole("link", { name: run.experiment_name, exact: true }),
  ).toHaveAttribute("href", "#/runs?experiment_id=" + experiment);
  const peer = "b".repeat(32);
  const pair = new URLSearchParams({ left: id, right: peer });
  await page.goto("/#/compare?" + pair);
  await expect(
    page.getByRole("link", { name: "Ask about this comparison", exact: false }),
  ).toHaveAttribute("href", "#/qa?" + pair);
  await page.getByRole("link", { name: "Swap runs" }).click();
  await expect(page).toHaveURL(
    new RegExp("left=" + peer + "&right=" + id + "$"),
  );
  await page.goBack();
  await expect(page).toHaveURL(
    new RegExp("left=" + id + "&right=" + peer + "$"),
  );
  await page.goto("/#/runs/missing-run");
  await expect(
    page.getByText("Run does not exist.", { exact: false }).first(),
  ).toBeVisible();
});

test("narrow dark sidebar closes and restores keyboard focus", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 460 });
  await page.goto("/#/runs/" + "a".repeat(32));
  const theme = page.getByRole("button", { name: "Switch to dark theme" });
  await theme.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const menu = page.getByRole("button", { name: "Toggle navigation" });
  await menu.click();
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await expect(nav.getByRole("link")).toHaveCount(9);
  const last = nav.getByRole("link", { name: "Workspace Intelligence" });
  await last.focus();
  await expect(last).toBeInViewport();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
});

test("Laboratory distinguishes model discovery from runtime and admission", async ({
  page,
}) => {
  await page.route("**/api/v1/lab/models", (route) =>
    route.fulfill({
      json: {
        enabled: false,
        models: [
          { name: "Fixture only", digest: "f".repeat(64), qualified: true },
        ],
      },
    }),
  );
  await page.goto("/#/lab");
  const readiness = page.getByRole("region", { name: "Generation readiness" });
  await expect(readiness).toContainText("1 local model(s) found");
  await expect(readiness).toContainText("Runtime access: Unavailable");
  await expect(readiness).toContainText(
    "Resource admission: Checked when generation is requested",
  );
  await expect(
    page.getByRole("button", { name: "Run inference" }),
  ).toBeDisabled();
});

test("primary links still scroll into view at 200 percent CSS zoom", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 620 });
  await page.goto("/#/runs/" + "a".repeat(32));
  await page.evaluate(() => {
    document.documentElement.style.zoom = "2";
  });
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await expect(nav.getByRole("link")).toHaveCount(9);
  const last = nav.getByRole("link", { name: "Workspace Intelligence" });
  await last.focus();
  await expect(last).toBeFocused();
  await expect(last).toBeInViewport();
});

test("late record results keep the keyboard selection on the same destination", async ({
  page,
}) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/v1/runs?*", async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get("q") === "navigation fixture") {
      await gate;
      await route.fulfill({
        json: {
          items: [
            {
              id: "late-run",
              parameters: { model: "Late run" },
              experiment_name: "Late fixture",
            },
          ],
          total: 1,
          limit: 4,
          offset: 0,
        },
      });
    } else await route.continue();
  });
  await page.route("**/api/v1/dataset-versions?*", async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get("q") === "navigation fixture") {
      await route.fulfill({
        json: {
          items: [
            {
              id: "selected-version",
              dataset_name: "Selected fixture",
              source_name: "synthetic.csv",
            },
          ],
          total: 1,
          limit: 4,
          offset: 0,
        },
      });
    } else await route.continue();
  });
  await page.goto("/");
  await page.keyboard.press("Control+k");
  const field = page.getByRole("combobox", { name: "Search workspace" });
  await field.fill("navigation fixture");
  const selected = page.getByRole("option", { name: /Selected fixture/ });
  await expect(selected).toBeVisible();
  await field.press("ArrowDown");
  release();
  await expect(page.getByRole("option", { name: /Late run/ })).toBeVisible();
  await expect(selected).toHaveAttribute("aria-selected", "true");
  await field.press("Enter");
  await expect(page).toHaveURL(/#\/datasets\?version=selected-version$/);
});

test("desktop sidebar fits nine destinations and keeps the rail toggle focused", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1536, height: 840 });
  await page.goto("/#/runs");
  const sidebar = page.getByRole("complementary", {
    name: "Workspace sidebar",
  });
  await expect(sidebar.getByText("API connected")).toBeVisible();
  const links = sidebar.locator("nav > a");
  await expect(links).toHaveCount(9);
  expect(
    await sidebar.evaluate((el) => el.scrollHeight - el.clientHeight),
  ).toBeLessThanOrEqual(1);
  const collapse = sidebar.getByRole("button", { name: "Collapse sidebar" });
  await collapse.focus();
  await page.keyboard.press("Enter");
  const expand = sidebar.getByRole("button", { name: "Expand sidebar" });
  await expect(expand).toBeFocused();
  await expect(links.first()).toHaveAttribute("aria-current", "page");
  await expect(links.last()).toHaveAttribute("title", "Workspace Intelligence");
  await page.keyboard.press("Enter");
  await expect(collapse).toBeFocused();
  for (const width of [1536, 801]) {
    await page.setViewportSize({ width, height: 840 });
    const brand = sidebar.locator(".brand > div");
    const title = await brand.evaluate((element) => {
      const range = document.createRange();
      range.selectNode(element.firstChild!);
      const bounds = element.getBoundingClientRect();
      const lines = [...range.getClientRects()];
      return {
        lines: lines.length,
        fits: lines.every((line) => line.right <= bounds.right + 1),
      };
    });
    expect(title).toEqual({ lines: 1, fits: true });
  }
});
