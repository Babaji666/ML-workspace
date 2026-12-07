import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.use({ bypassCSP: true });

for (const theme of ["light", "dark"])
  for (const width of [360, 1366])
    test(`playground ${theme} ${width}`, async ({ page, request }, info) => {
      const { items } = await (
        await request.get("/api/v1/runs?limit=100")
      ).json();
      const tree = items.find(
        (r) =>
          r.experiment_name === "wine-classification" &&
          r.metrics.validation_accuracy < 1,
      );
      await page.setViewportSize({ width, height: 900 });
      await page.addInitScript(
        (value) => localStorage.setItem("mlw.theme", value),
        theme,
      );
      await page.goto("/#/runs/" + tree.id + "?tab=playground");
      await expect(
        page.getByRole("heading", { name: "Model Playground" }),
      ).toBeVisible();
      const sample = page.getByLabel("Validation sample");
      await expect(sample.locator("option")).not.toHaveCount(1);
      await sample.selectOption({ index: 1 });
      await expect(
        page.getByText("Recorded validation prediction", { exact: true }),
      ).toBeVisible();
      const alcohol = page.getByLabel("Alcohol", { exact: true });
      await expect(alcohol).not.toHaveValue("");
      const original = await alcohol.inputValue();
      await page.getByRole("button", { name: "Predict", exact: true }).click();
      await expect(
        page.getByRole("table", { name: "Computed model probabilities" }),
      ).toBeVisible();
      await page.screenshot({
        path: info.outputPath("playground-viewport.png"),
      });
      await page.screenshot({
        path: info.outputPath("playground-full.png"),
        fullPage: true,
      });
      const axe = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
        .analyze();
      expect(axe.violations).toEqual([]);
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBeTruthy();
      await alcohol.fill("-0");
      await expect(
        page.getByRole("table", { name: "Computed model probabilities" }),
      ).toHaveCount(0);
      const prediction = page.waitForResponse((res) =>
        res.url().endsWith("/playground/predict"),
      );
      await page.getByRole("button", { name: "Predict", exact: true }).click();
      const receipt = (await (await prediction).json()).receipt;
      expect(
        receipt.inputs.find((input) => input.name === "alcohol").binary64_hex,
      ).toBe("-0x0.0p+0");
      await page.getByText("Computation receipt", { exact: true }).click();
      await expect(
        page.getByText(receipt.input_sha256, { exact: true }),
      ).toBeVisible();
      await page.getByRole("button", { name: "Reset to sample" }).click();
      await expect(alcohol).toHaveValue(original);
      await expect(
        page.getByRole("table", { name: "Computed model probabilities" }),
      ).toHaveCount(0);
    });

test("synthetic capabilities drive fields, class labels and stale results", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const run = items[0];
  const digest = "a".repeat(64);
  const revision = "test-evaluator";
  const fields = ["signal_strength", "temperature"];
  await page.route("**/playground", (route) =>
    route.fulfill({
      json: {
        state: "available",
        run_id: run.id,
        family: "fixture",
        model_reference: "test-ref",
        model_digest: digest,
        evaluator_revision: revision,
        classes: ["pending", "ready"],
        capabilities: {
          output_kind: "classification",
          validation_samples: false,
        },
        features: fields.map((name) => ({
          name,
          training_min: 0,
          training_max: 2,
        })),
        range_partition: "train",
      },
    }),
  );
  const receipt = {
    version: 1,
    run_id: run.id,
    model_reference: "test-ref",
    model_digest: digest,
    evaluator_revision: revision,
    input_sha256: "b".repeat(64),
    output_kind: "classification",
    inputs: fields.map((name) => ({
      name,
      binary64_hex: "0x1.0000000000000p+0",
    })),
    predicted_class: "ready",
    probabilities: [
      { class: "pending", value: 0.1 },
      { class: "ready", value: 0.9 },
    ],
  };
  await page.goto("/#/runs/" + run.id + "?tab=playground");
  await expect(page.getByRole("textbox")).toHaveCount(2);
  await expect(page.getByLabel("Validation sample")).toHaveCount(0);
  await page.getByLabel("Signal strength", { exact: true }).fill("1");
  await page.getByLabel("Temperature", { exact: true }).fill("1");
  let respond!: () => void;
  const pending = new Promise<void>((resolve) => {
    respond = resolve;
  });
  const result = {
    kind: "computed_playground_prediction",
    persisted: false,
    range_warnings: [],
    receipt,
  };
  await page.route(
    "**/playground/predict",
    async (route) => {
      await pending;
      await route.fulfill({ json: result }).catch(() => {});
    },
    { times: 1 },
  );
  const submitted = page.waitForRequest((req) =>
    req.url().endsWith("/playground/predict"),
  );
  await page.getByRole("button", { name: "Predict", exact: true }).click();
  await submitted;
  await page.getByLabel("Temperature", { exact: true }).fill("2");
  respond();
  await page.route("**/playground/predict", (route) =>
    route.fulfill({ json: result }),
  );
  await expect(
    page.getByRole("table", { name: "Computed model probabilities" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Predict", exact: true }).click();
  const table = page.getByRole("table", {
    name: "Computed model probabilities",
  });
  await expect(table.getByRole("rowheader", { name: "ready" })).toBeVisible();
  await expect(table.getByRole("rowheader", { name: "pending" })).toBeVisible();
});
