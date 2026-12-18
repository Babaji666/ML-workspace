import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { readFile } from "node:fs/promises";

test.skip(!process.env.MLW_TEST_SERVER_COMMAND, "Requires synthetic fixtures");
const id = "a".repeat(32);

test.describe("synthetic recorded history", () => {
  test.use({ bypassCSP: true });
  for (const [theme, width] of [
    ["light", 360],
    ["dark", 1366],
  ] as const) {
    test(`keyboard and original chart PNG in ${theme} at ${width}px`, async ({
      page,
    }, info) => {
      await page.setViewportSize({ width, height: 768 });
      await page.addInitScript(
        (value) => localStorage.setItem("mlw.theme", value),
        theme,
      );
      await page.route(
        (url) => url.pathname === "/api/v1/runs/" + id + "/detail",
        async (route) => {
          const response = await route.fetch();
          const record = await response.json();
          record.artifact_references["metric-history.json"] = {
            size_bytes: 512,
          };
          await route.fulfill({ response, json: record });
        },
      );
      await page.route("**/artifacts/metric-history.json", (route) =>
        route.fulfill({
          json: {
            version: 1,
            step_label: "Epoch",
            steps: [2, 6, 40],
            metrics: [
              {
                name: "Accuracy",
                unit: "fraction",
                series: [
                  { name: "Training", values: [0.98, null, 1] },
                  { name: "Validation", values: [0.98, 1, 1] },
                ],
              },
              {
                name: "Log loss",
                unit: "number",
                series: [
                  {
                    name: "Validation",
                    values: [0.008310123456789, null, 0.000354],
                  },
                ],
              },
            ],
          },
        }),
      );
      await page.addInitScript(() => {
        const fillText = CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText = function (text, ...args) {
          if (text.includes(" · Run "))
            this.canvas.dataset.titleInk = String(this.fillStyle);
          if (String(text).includes("e-"))
            this.canvas.dataset.scientificTick = String(text);
          fillText.call(this, text, ...args);
        };
      });
      await page.goto("/#/runs/" + id + "?tab=charts");
      const slider = page.getByRole("slider", {
        name: "Inspect a recorded step",
      });
      await expect(slider).toBeVisible();
      await slider.focus();
      await page.keyboard.press("ArrowRight");
      await expect(slider).toBeFocused();
      await expect(slider).toHaveCSS("outline-style", "solid");
      const sliderPath = info.outputPath(theme + "-native-slider.png");
      await page.locator(".shared-step").screenshot({ path: sliderPath });
      await info.attach("native-slider", {
        path: sliderPath,
        contentType: "image/png",
      });
      const frame = page.getByRole("region", { name: "Accuracy plot" });
      await expect(frame.getByRole("table", { name: "Epoch 6" })).toContainText(
        "Not recorded",
      );
      const downloaded = page.waitForEvent("download");
      await frame.getByRole("button", { name: "Export PNG" }).click();
      const png = await downloaded;
      const path = info.outputPath(theme + ".png");
      await png.saveAs(path);
      const bytes = await readFile(path);
      expect(bytes.subarray(1, 4).toString()).toBe("PNG");
      const canvas = frame.getByRole("img");
      const ink = await page
        .locator("html")
        .evaluate((el) =>
          getComputedStyle(el).getPropertyValue("--ink").trim().toLowerCase(),
        );
      await expect(canvas).toHaveAttribute("data-title-ink", ink);
      const dimensions = await canvas.evaluate((el: HTMLCanvasElement) => [
        el.width,
        el.height,
      ]);
      expect([bytes.readUInt32BE(16), bytes.readUInt32BE(20)]).toEqual(
        dimensions,
      );
      await info.attach(theme + "-export", { path, contentType: "image/png" });
      const contrast = await new AxeBuilder({ page })
        .setLegacyMode()
        .withRules(["color-contrast"])
        .include(".shared-step")
        .analyze();
      await info.attach("slider-axe", {
        body: JSON.stringify({
          violations: contrast.violations,
          incomplete: contrast.incomplete,
        }),
        contentType: "application/json",
      });
      expect(contrast.violations).toEqual([]);
      await expect.soft(slider).toHaveAttribute("aria-valuetext", "Epoch 6");
      await page.getByLabel("Linked measurement").selectOption("1");
      const loss = page.getByRole("region", { name: "Log loss plot" });
      await expect(loss.getByRole("table", { name: "Epoch 6" })).toContainText(
        "Not recorded",
      );
      await slider.press("Home");
      await expect
        .soft(loss.getByRole("table", { name: "Epoch 2" }))
        .toContainText("0.008310123456789");
      await loss.getByLabel("Log scale").check();
      await expect(loss.getByRole("img")).toHaveAttribute(
        "data-scientific-tick",
        /e-/,
      );
      const lossDownload = page.waitForEvent("download");
      await loss.getByRole("button", { name: "Export PNG" }).click();
      const lossPath = info.outputPath(theme + "-log-loss.png");
      await (await lossDownload).saveAs(lossPath);
      await info.attach(theme + "-log-loss-export", {
        path: lossPath,
        contentType: "image/png",
      });
      await page.getByRole("button", { name: "Zoom in" }).click();
      await expect(
        page.getByRole("button", { name: "Pan right" }),
      ).toBeEnabled();
      await page.getByRole("button", { name: "Pan right" }).click();
      await page.getByRole("button", { name: "Reset view" }).click();
      await expect(
        page.getByRole("button", { name: "Reset view" }),
      ).toBeDisabled();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
    });
  }
});
test("Explorer shows readable metric labels with their raw identity", async ({
  page,
}) => {
  await page.route("**/api/v1/workspace", async (route) => {
    const response = await route.fetch();
    const workspace = await response.json();
    workspace.default_metric = "validation_accuracy";
    await route.fulfill({ response, json: workspace });
  });
  await page.goto("/#/runs");
  await expect(
    page.getByRole("columnheader", { name: "Validation accuracy" }),
  ).toHaveAttribute("title", "validation_accuracy");
  await page.getByRole("button", { name: "Metric columns" }).click();
  await expect(
    page.getByRole("checkbox", { name: "Validation accuracy" }),
  ).toBeChecked();
});

test("comparison pagination handles the visible bounds and empty filters", async ({
  page,
}) => {
  const href =
    "/#/compare?left=" +
    id +
    "&right=" +
    "b".repeat(32) +
    "&analysis=predictions";
  await page.goto(href + "&label_match=all");
  await expect(page.getByText("Showing 1–6 of 6 matching rows.")).toBeVisible();
  for (const name of ["Previous rows", "Next rows"]) {
    await expect(page.getByRole("button", { name })).toBeDisabled();
  }
  await page.getByLabel("Predicted labels").selectOption("different");
  await page
    .getByRole("combobox", { name: "Correctness", exact: true })
    .selectOption("both_correct");
  await expect(page.getByText("No rows match these filters.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Next rows" })).toBeDisabled();
  await page.goto(href + "&label_match=all&offset=100");
  await expect(
    page.getByText("This page is outside the matching rows."),
  ).toBeVisible();
  await page.getByRole("button", { name: "First page" }).press("Enter");
  await expect(page.getByText("Showing 1–6 of 6 matching rows.")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Prediction disagreements" }),
  ).toBeFocused();
});
test("distribution and final validation charts retain bounded, exact evidence", async ({
  page,
  request,
}) => {
  const run = await (await request.get("/api/v1/runs/" + id)).json();
  const dataset = run.dataset_version_id;
  const histogramRequests: string[] = [];
  page.on("request", (request) => {
    const pathname = new URL(request.url()).pathname;
    if (pathname.endsWith("/histogram")) histogramRequests.push(pathname);
  });
  await page.goto("/#/datasets?version=" + dataset);
  const distribution = page.getByRole("button", {
    name: "Explore value distribution",
  });
  await expect(distribution).toBeVisible();
  expect(histogramRequests).toEqual([]);
  await distribution.press("Enter");
  await expect(
    page.getByRole("img", { name: /Value distribution of x/ }),
  ).toBeVisible();
  await page.getByText("Exact ranges and counts").click();
  await expect(
    page.getByRole("columnheader", { name: "Value range" }),
  ).toBeVisible();
  expect(histogramRequests).toEqual([
    "/api/v1/dataset-versions/" + dataset + "/histogram",
  ]);

  await page.route(
    (url) => url.pathname === "/api/v1/runs/" + id + "/detail",
    async (route) => {
      const response = await route.fetch();
      const record = await response.json();
      record.metric_units = {
        validation_accuracy: "fraction",
        validation_f1_macro: "unitless",
      };
      await route.fulfill({ response, json: record });
    },
  );
  await page.goto("/#/runs/" + id + "?tab=charts");
  await expect(
    page.getByRole("img", { name: /Validation accuracy.*33.33%/ }),
  ).toBeVisible();
  await page.getByLabel("Score").selectOption("validation_f1_macro");
  await expect(
    page.getByRole("img", { name: /Validation macro-F1.*0.250/ }),
  ).toBeVisible();
});
