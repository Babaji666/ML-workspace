import {
  expect,
  test,
  type Page,
  type APIRequestContext,
} from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.use({ bypassCSP: true, trace: "off" });
const matrix = (page: Page) =>
  page.getByRole("table", {
    name: "Actual classes in rows, predicted classes in columns",
  });
async function pair(request: APIRequestContext) {
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const wine = items.filter(
    (r) => r.experiment_name === "wine-classification" && !r.parent_run_id,
  );
  return {
    tree: wine.find((r) => r.parameters.model === "tree").id,
    logistic: wine.find((r) => r.parameters.model === "logistic").id,
  };
}

for (const theme of ["light", "dark"])
  for (const width of [360, 1366]) {
    test(`maintenance ${theme} ${width}`, async ({ page, request }, info) => {
      await page.addInitScript(() => {
        Object.defineProperty(navigator.clipboard, "writeText", {
          value: async (value: string) => {
            sessionStorage.setItem("maintenance-clipboard", value);
          },
        });
      });
      const { tree, logistic } = await pair(request);
      await page.setViewportSize({ width, height: 900 });
      await page.addInitScript(
        (t) => localStorage.setItem("mlw.theme", t),
        theme,
      );
      await page.goto("/#/runs/" + tree + "?tab=predictions");
      await expect(matrix(page)).toBeVisible();
      const before = process.env.MLW_MAINTENANCE_BEFORE === "1";
      await page.screenshot({ path: info.outputPath("matrix.png") });
      if (!before) {
        if (width === 360)
          expect(
            await matrix(page)
              .locator("thead")
              .evaluate(
                (e) =>
                  e.getBoundingClientRect().right <=
                  e.closest(".prediction-scroll")!.getBoundingClientRect()
                    .right +
                    1,
              ),
          ).toBe(true);
        await expect(
          matrix(page).getByRole("button", {
            name: /Actual 0, predicted 1.*incorrect/i,
          }),
        ).toHaveCount(1);
        await expect(page.getByText(tree, { exact: true })).toBeHidden();
        await page.getByText("Run identity", { exact: true }).click();
        await expect(page.getByText(tree, { exact: true })).toBeVisible();
        await page.getByText("Run identity", { exact: true }).click();
      }
      await page.getByLabel("Prediction outcome").selectOption("incorrect");
      const inspect = page.getByRole("button", { name: "Inspect row 25" });
      await inspect.press("Enter");
      await expect(
        page.getByRole("heading", { name: "Validation row 25" }),
      ).toBeVisible();
      if (!before) {
        await expect(inspect).toBeFocused();
        await expect(inspect).toHaveText("Inspecting");
        expect(
          await inspect.evaluate((el) => {
            const box = el.getBoundingClientRect(),
              viewport = el
                .closest(".prediction-scroll")!
                .getBoundingClientRect();
            return box.left >= viewport.left && box.right <= viewport.right + 1;
          }),
        ).toBe(true);
        await expect(page.getByText("100%", { exact: true })).toBeVisible();
      }
      await page
        .getByRole("heading", { name: "Validation row 25" })
        .evaluate((el) =>
          window.scrollBy(0, el.getBoundingClientRect().top - 100),
        );
      await page.screenshot({ path: info.outputPath("inspection.png") });
      await page.goto("/#/compare?left=" + logistic + "&right=" + tree);
      await page
        .getByRole("button", { name: "Prediction disagreements" })
        .click();
      await expect(
        page.getByText(
          "3 of 36 validation rows had different predicted labels",
        ),
      ).toBeVisible();
      if (!before) {
        await page
          .getByRole("button", { name: "Prediction disagreements" })
          .evaluate((el) =>
            window.scrollBy(0, el.getBoundingClientRect().top - 90),
          );
        await page.screenshot({
          path: info.outputPath("comparison-summary.png"),
        });
      }
      await page.getByRole("button", { name: "Inspect row 25" }).click();
      await expect(
        page.getByRole("heading", { name: "Validation row 25" }),
      ).toBeVisible();
      await page
        .getByText("Recorded model probabilities", { exact: true })
        .evaluate((el) =>
          window.scrollBy(0, el.getBoundingClientRect().top - 150),
        );
      if (!before) {
        const tracks = page
          .getByRole("table", { name: "Recorded model probabilities" })
          .locator("tbody tr")
          .first()
          .locator(".probability-track");
        await expect(tracks).toHaveCount(2);
        const widths = await tracks.evaluateAll((items) =>
          items.map((item) => item.getBoundingClientRect().width),
        );
        expect(Math.abs(widths[0] - widths[1])).toBeLessThanOrEqual(1);
      }
      await page.screenshot({ path: info.outputPath("comparison.png") });
      if (before) return;
      const counts = page.getByRole("group", {
        name: "Correctness across all validation rows",
      });
      await expect(counts).toContainText(/Baseline only correct\s*3/);
      await expect(
        page.getByRole("button", { name: "Inspect row 25" }),
      ).toHaveText("Inspecting");
      const detail = await (
        await request.get(
          `/api/v1/comparisons/predictions/25?left=${logistic}&right=${tree}`,
        )
      ).json();
      await page.getByText("Exact probabilities", { exact: true }).click();
      await expect(
        page.getByText(String(detail.probabilities[0].left), { exact: true }),
      ).toBeVisible();
      await page
        .getByRole("button", { name: "Copy Baseline reference" })
        .click();
      await expect
        .poll(() =>
          page.evaluate(() => sessionStorage.getItem("maintenance-clipboard")),
        )
        .toBe(detail.left.reference);
      const filter = page.getByRole("combobox", {
        name: "Correctness",
        exact: true,
      });
      await filter.focus();
      await filter.selectOption("both_incorrect");
      await expect(
        page.getByText("No rows match these filters."),
      ).toBeVisible();
      await expect(counts).toContainText(/Baseline only correct\s*3/);
      await expect(filter).toBeFocused();
      expect(
        (
          await new AxeBuilder({ page })
            .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
            .analyze()
        ).violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
      ).toEqual([]);
    });
  }

for (const width of [360, 768, 1366]) {
  test(
    "sticky header clears keyboard focus at " + width,
    async ({ page, request }) => {
      const { tree } = await pair(request);
      await page.setViewportSize({ width, height: 800 });
      await page.goto("/#/runs/" + tree + "?tab=predictions");
      const target = page.getByRole("button", {
        name: "Next page",
        exact: true,
      });
      const previous = page
        .getByRole("button", { name: "Inspect row", exact: false })
        .last();
      await expect(target).toBeEnabled();
      await target.evaluate((el) =>
        window.scrollBy(0, el.getBoundingClientRect().top - 14),
      );
      await previous.evaluate((el) => el.focus({ preventScroll: true }));
      await page.keyboard.press("Tab");
      if (
        await page
          .getByRole("button", { name: "Previous page" })
          .evaluate((el) => el === document.activeElement)
      ) {
        await page.keyboard.press("Tab");
      }
      await expect(target).toBeFocused();
      await expect
        .poll(() =>
          target.evaluate((el) => {
            const box = el.getBoundingClientRect(),
              header = document
                .querySelector(".topbar")!
                .getBoundingClientRect();
            return (
              box.top >= header.bottom - 1 &&
              el.contains(
                document.elementFromPoint(
                  box.left + box.width / 2,
                  box.top + box.height / 2,
                ),
              )
            );
          }),
        )
        .toBe(true);
    },
  );
}

test("64-class matrix supports direct keyboard navigation and measures rendering", async ({
  page,
  request,
}, info) => {
  const { tree } = await pair(request);
  const labels = Array.from({ length: 64 }, (_, i) => i);
  const cells = labels.map((i) => labels.map((j) => Number(i === j)));
  await page.route(
    (url) => url.pathname.endsWith("/" + tree + "/predictions"),
    (route) =>
      route.fulfill({
        json: {
          available: true,
          summary: {
            labels,
            matrix: cells,
            classes: [],
            accuracy: 1,
            macro_f1: 1,
            row_count: 64,
          },
          items: [],
          total: 0,
          offset: 0,
          limit: 10,
        },
      }),
  );
  await page.goto("/#/runs/" + tree);
  const session = await page.context().newCDPSession(page);
  await session.send("Performance.enable");
  const sample = async () =>
    Object.fromEntries(
      (await session.send("Performance.getMetrics")).metrics.map((m) => [
        m.name,
        m.value,
      ]),
    );
  const start = await sample();
  const t = performance.now();
  await page.getByRole("button", { name: "Predictions", exact: true }).click();
  await expect(matrix(page).getByRole("button")).toHaveCount(4096);
  const rendered = performance.now() - t;
  const post = await sample();
  const first = matrix(page).getByRole("button").first();
  await first.focus();
  await expect(matrix(page).locator('button[tabindex="0"]')).toHaveCount(1);
  const move = performance.now();
  await page.keyboard.press("Control+End");
  const last = matrix(page).getByRole("button").last();
  await expect(last).toBeFocused();
  const navigation = performance.now() - move;
  const box = await last.boundingBox();
  const header = await page.locator(".topbar").boundingBox();
  expect(box!.y).toBeGreaterThanOrEqual(header!.y + header!.height - 1);
  await page.keyboard.press("Tab");
  await expect(matrix(page).locator("button:focus")).toHaveCount(0);
  await info.attach("matrix timing and memory", {
    body: JSON.stringify({
      rendered,
      navigation,
      heapDelta: post.JSHeapUsedSize - start.JSHeapUsedSize,
      nodes: post.Nodes - start.Nodes,
    }),
    contentType: "application/json",
  });
  console.log(
    JSON.stringify({
      rendered,
      navigation,
      heapDelta: post.JSHeapUsedSize - start.JSHeapUsedSize,
      nodes: post.Nodes - start.Nodes,
    }),
  );
});

for (const [width, zoom] of [
  [320, 1],
  [390, 1],
  [720, 2],
]) {
  test(`inspection retry restores visible keyboard focus at ${width}px and ${zoom}x CSS zoom`, async ({
    page,
    request,
  }) => {
    const { tree } = await pair(request);
    await page.setViewportSize({ width, height: 900 });
    await page.route(
      `**/runs/${tree}/predictions/25`,
      (route) =>
        route.fulfill({
          status: 503,
          json: { detail: "Temporary read failure." },
        }),
      { times: 1 },
    );
    await page.goto("/#/runs/" + tree + "?tab=predictions");
    await page.evaluate((z) => {
      document.documentElement.style.zoom = String(z);
    }, zoom);
    for (let i = 0; i < 2; i++)
      await page.getByText("Run identity", { exact: true }).click();
    await page.getByLabel("Prediction outcome").selectOption("incorrect");
    const button = page.getByRole("button", { name: "Inspect row 25" });
    const expectVisibleButton = async () =>
      expect(
        await button.evaluate((el) => {
          const box = el.getBoundingClientRect(),
            view = el.closest(".prediction-scroll")!.getBoundingClientRect();
          return (
            box.left >= view.left &&
            box.right <= view.right + 1 &&
            el.scrollWidth <= el.clientWidth
          );
        }),
      ).toBe(true);
    await button.focus();
    await button.press("Space");
    await expect(button).toHaveAttribute("aria-pressed", "true");
    await expectVisibleButton();
    await page.getByRole("button", { name: "Try again" }).press("Enter");
    await expect(page.getByRole("button", { name: "Try again" })).toHaveCount(
      0,
    );
    await expect(
      page.getByText("Snapshot features", { exact: true }),
    ).toBeVisible();
    await expect(button).toBeFocused();
    await expect(button).toHaveText("Inspecting");
    await expectVisibleButton();
  });
}
