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
      await expect(page.getByText("0 edited", { exact: true })).toBeVisible();
      await page
        .getByRole("button", { name: "Jump to prediction actions" })
        .click();
      const predict = page.getByRole("button", {
        name: "Predict",
        exact: true,
      });
      await expect(predict).toBeFocused();
      await predict.press("Enter");
      await expect(
        page.getByRole("table", { name: "Computed model probabilities" }),
      ).toBeVisible();
      await expect(predict).toBeFocused();
      await page.getByRole("button", { name: "View computed result" }).click();
      await expect(
        page.getByRole("region", { name: "Computed prediction result" }),
      ).toBeFocused();
      await page.screenshot({
        path: info.outputPath("playground-viewport.png"),
      });
      await page.screenshot({
        path: info.outputPath("playground-full.png"),
        fullPage: true,
      });
      if (width === 360) {
        await page
          .getByRole("heading", { name: "Computed locally" })
          .evaluate((element) => element.scrollIntoView({ block: "center" }));
        await page.screenshot({
          path: info.outputPath("playground-result-viewport.png"),
        });
      }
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
      await expect(page.getByText("1 edited", { exact: true })).toBeVisible();
      await expect(
        page.getByRole("button", { name: "View computed result" }),
      ).toHaveCount(0);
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
      await expect(page.getByText("0 edited", { exact: true })).toBeVisible();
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
    route.fulfill({
      json: {
        ...result,
        receipt: {
          ...receipt,
          inputs: [
            receipt.inputs[0],
            { name: "temperature", binary64_hex: "0x1.0000000000000p+1" },
          ],
        },
      },
    }),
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

  const other = items.find((item) => item.id !== run.id);
  await page.route("**/runs/" + other.id + "/playground", (route) =>
    route.fulfill({
      json: {
        state: "available",
        run_id: other.id,
        family: "another-fixture",
        model_reference: "other-model",
        model_digest: "c".repeat(64),
        evaluator_revision: "other-v1",
        classes: ["low", "high"],
        capabilities: {
          output_kind: "classification",
          validation_samples: false,
        },
        features: [{ name: "pressure", training_min: 0, training_max: 10 }],
        range_partition: "train",
      },
    }),
  );
  let finishOld!: () => void;
  const oldResponse = new Promise<void>((resolve) => {
    finishOld = resolve;
  });
  await page.route(
    "**/runs/" + run.id + "/playground/predict",
    async (route) => {
      await oldResponse;
      await route.fulfill({ json: result }).catch(() => {});
    },
    { times: 1 },
  );
  const oldSubmission = page.waitForRequest((request) =>
    request.url().endsWith("/playground/predict"),
  );
  await page.getByRole("button", { name: "Predict", exact: true }).click();
  await oldSubmission;
  await page.evaluate((id) => {
    location.hash = "#/runs/" + id + "?tab=playground";
  }, other.id);
  await expect(page.getByLabel("Pressure", { exact: true })).toBeVisible();
  finishOld();
  await expect(table).toHaveCount(0);
  await expect(page.getByLabel("Signal strength", { exact: true })).toHaveCount(
    0,
  );
});

test("playground keeps inputs on busy and copies the exact server receipt", async ({
  page,
  request,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", {
      value: {
        writeText: async (text: string) =>
          sessionStorage.setItem("copied-receipt", text),
      },
    });
  });
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const tree = items.find(
    (run) =>
      run.experiment_name === "wine-classification" &&
      run.parameters.model === "tree",
  );
  const logistic = items.find(
    (run) =>
      run.experiment_name === "wine-classification" &&
      run.parameters.model === "logistic",
  );
  await page.goto("/#/runs/" + logistic.id + "?tab=playground");
  await expect(
    page.getByText(/Logistic regression inference is withheld/),
  ).toBeVisible();
  await page.goto("/#/runs/" + tree.id + "?tab=playground");
  const predict = page.getByRole("button", { name: "Predict", exact: true });
  const alcohol = page.getByLabel("Alcohol", { exact: true });
  await predict.focus();
  await page.keyboard.press("Enter");
  const validation = page.getByRole("region", { name: "Input errors" });
  await expect(validation).toBeFocused();
  await validation.getByRole("button", { name: /^Alcohol:/ }).press("Enter");
  await expect(alcohol).toBeFocused();
  await expect(alcohol).toHaveAttribute("aria-invalid", "true");
  await expect(alcohol).toHaveAccessibleDescription(/Enter a value/);
  await alcohol.fill("not a decimal");
  await expect(alcohol).toHaveAccessibleDescription(/Enter a finite decimal/);
  await page.getByLabel("Validation sample").selectOption({ index: 1 });
  await expect(
    page.getByRole("heading", { name: "Recorded validation prediction" }),
  ).toBeVisible();
  await alcohol.fill("-0.0");
  await expect(
    page.getByText("Below the recorded training minimum.").first(),
  ).toBeVisible();
  const post = "**/playground/predict";
  await page.route(
    post,
    (route) =>
      route.fulfill({
        status: 429,
        headers: { "Retry-After": "1" },
        json: { code: "busy", detail: "Both playground slots are busy." },
      }),
    { times: 1 },
  );
  await predict.click();
  await expect(page.getByRole("alert")).toContainText(
    "Both playground slots are busy.",
  );
  await expect(alcohol).toHaveValue("-0.0");
  const response = page.waitForResponse((resp) =>
    resp.url().endsWith("/playground/predict"),
  );
  await predict.click();
  const receipt = (await (await response).json()).receipt;
  await page.getByText("Computation receipt", { exact: true }).click();
  await page.getByRole("button", { name: "Copy computation receipt" }).click();
  const copied = await page.evaluate(() =>
    sessionStorage.getItem("copied-receipt"),
  );
  expect(JSON.parse(copied!)).toEqual(receipt);
  await page.route(
    post,
    (route) =>
      route.fulfill({
        status: 500,
        json: {
          code: "invalid_evidence",
          detail: "Model evidence could not be verified.",
        },
      }),
    { times: 1 },
  );
  await predict.click();
  await expect(page.getByRole("alert")).toContainText(
    "Model evidence could not be verified.",
  );
  await expect(predict).toBeDisabled();
  await expect(
    page.getByRole("table", { name: "Computed model probabilities" }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "Verify again" }).click();
  await expect(predict).toBeEnabled();
});

test("failed or cancelled sample replacement keeps the committed sample", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const tree = items.find(
    (run) =>
      run.experiment_name === "wine-classification" &&
      run.parameters.model === "tree",
  );
  await page.goto("/#/runs/" + tree.id + "?tab=playground");
  const selector = page.getByLabel("Validation sample");
  const alcohol = page.getByLabel("Alcohol", { exact: true });
  await selector.selectOption({ index: 1 });
  const first = await selector.inputValue();
  await expect(page.getByText("Loaded validation row " + first)).toBeVisible();
  const firstValue = await alcohol.inputValue();
  const second = await selector.locator("option").nth(2).getAttribute("value");
  const path = "**/predictions/" + second;
  await page.route(
    path,
    (route) =>
      route.fulfill({
        status: 500,
        json: { detail: "Sample temporarily unavailable." },
      }),
    { times: 1 },
  );
  await selector.selectOption(second!);
  await expect(page.getByText("Sample temporarily unavailable.")).toBeVisible();
  await expect(selector).toHaveValue(first);
  await expect(alcohol).toHaveValue(firstValue);
  await expect(page.getByText("Loaded validation row " + first)).toBeVisible();

  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    path,
    async (route) => {
      await held;
      await route.continue().catch(() => {});
    },
    { times: 1 },
  );
  try {
    await selector.selectOption(second!);
    await expect(page.getByText("Loading validation sample…")).toBeVisible();
    await alcohol.fill("-0");
    await expect(selector).toHaveValue(first);
    await expect(
      page.getByText("Edited from validation row " + first),
    ).toBeVisible();
  } finally {
    release();
  }
  await expect(alcohol).toHaveValue("-0");
  await page.getByRole("button", { name: "Reset to sample" }).click();
  await expect(alcohol).toHaveValue(firstValue);
});

test("same-model receipt with a different signed-zero input is rejected", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=100")).json();
  const tree = items.find(
    (run) =>
      run.experiment_name === "wine-classification" &&
      run.parameters.model === "tree",
  );
  await page.goto("/#/runs/" + tree.id + "?tab=playground");
  await page.getByLabel("Validation sample").selectOption({ index: 1 });
  await expect(
    page.getByRole("heading", { name: "Recorded validation prediction" }),
  ).toBeVisible();
  await page.getByLabel("Alcohol", { exact: true }).fill("-0");
  await page.route(
    "**/playground/predict",
    async (route) => {
      const body = route
        .request()
        .postData()!
        .replace('"alcohol":-0', '"alcohol":0');
      const upstream = await route.fetch({ postData: body });
      expect(upstream.ok()).toBe(true);
      await route.fulfill({ response: upstream });
    },
    { times: 1 },
  );
  const predict = page.getByRole("button", { name: "Predict", exact: true });
  await predict.click();
  await expect(page.getByRole("alert")).toContainText(
    "receipt does not match the submitted inputs",
  );
  await expect(
    page.getByRole("heading", { name: "Computed locally" }),
  ).toHaveCount(0);
  await expect(page.getByLabel("Alcohol", { exact: true })).toHaveValue("-0");
  await predict.click();
  await expect(
    page.getByRole("heading", { name: "Computed locally" }),
  ).toBeVisible();
});

test("an unsupported output kind provides an accessible unavailable state", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=1")).json();
  const run = items[0];
  await page.route("**/playground", (route) =>
    route.fulfill({
      json: {
        state: "available",
        run_id: run.id,
        family: "interface-only",
        model_reference: "fixture",
        model_digest: "a".repeat(64),
        evaluator_revision: "fixture",
        features: [{ name: "pressure", training_min: 0, training_max: 2 }],
        capabilities: { output_kind: "regression", validation_samples: false },
      },
    }),
  );
  await page.goto("/#/runs/" + run.id + "?tab=playground");
  await expect(
    page.getByRole("status").filter({
      hasText: "This output type is unavailable in the Playground.",
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Predict", exact: true }),
  ).toHaveCount(0);
});

for (const count of [13, 64, 256]) {
  test(
    "synthetic " +
      count +
      "-field form preserves keyboard correction at 360 px",
    async ({ page, request }, info) => {
      const { items } = await (
        await request.get("/api/v1/runs?limit=1")
      ).json();
      const run = items[0];
      await page.setViewportSize({ width: 360, height: 900 });
      await page.route("**/playground", (route) =>
        route.fulfill({
          json: {
            state: "available",
            run_id: run.id,
            family: "interface-only",
            model_reference: "fixture",
            model_digest: "a".repeat(64),
            evaluator_revision: "fixture",
            features: Array.from({ length: count }, (_, index) => ({
              name: "long_measurement_feature_" + (index + 1),
              training_min: 0,
              training_max: 1,
            })),
            classes: ["pending", "ready"],
            capabilities: {
              output_kind: "classification",
              validation_samples: false,
            },
          },
        }),
      );
      await page.goto("/#/runs/" + run.id + "?tab=playground");
      const before = performance.now();
      const fields = page.locator(".playground-features input");
      await expect(fields).toHaveCount(count);
      const readyMs = performance.now() - before;
      const query = "long_measurement_feature_" + count;
      const jump = page.getByRole("combobox", {
        name: "Find and jump to a feature",
      });
      await page.getByLabel("Model input navigation").focus();
      await page.keyboard.press("Tab");
      await expect(jump).toBeFocused();
      const navigationRequests: string[] = [];
      page.on("request", (request) => navigationRequests.push(request.url()));
      await page.keyboard.type(query);
      await page.keyboard.press("Enter");
      await expect(fields.last()).toBeFocused();
      await expect(fields.last()).toHaveValue("");
      expect(navigationRequests).toEqual([]);
      console.log(
        "Jump interactions: 3; literal keystrokes:",
        query.length + 2,
      );
      const start = await page.evaluate(() => performance.now());
      await fields.last().fill("0.25");
      const editMs = await page.evaluate(async (start) => {
        await new Promise((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(resolve)),
        );
        return performance.now() - start;
      }, start);
      const predict = page.getByRole("button", {
        name: "Predict",
        exact: true,
      });
      await predict.focus();
      await page.keyboard.press("Enter");
      const errors = page.getByRole("region", { name: "Input errors" });
      await expect(errors).toBeFocused();
      await page.keyboard.press("Tab");
      await expect(
        errors.getByRole("button", { name: /feature 1:/i }),
      ).toBeFocused();
      await page.keyboard.press("Tab");
      await expect(
        errors.getByRole("button", { name: /feature 2:/i }),
      ).toBeFocused();
      await page.keyboard.press("Enter");
      await expect(fields.nth(1)).toBeFocused();
      const errorQuery = "long_measurement_feature_" + (count - 1);
      await page.getByLabel("Model input navigation").focus();
      await page.keyboard.press("Tab");
      await page.keyboard.type(errorQuery);
      await page.keyboard.press("Enter");
      await expect(fields.nth(count - 2)).toBeFocused();
      await expect(fields.nth(count - 2)).toHaveAttribute(
        "aria-invalid",
        "true",
      );
      console.log(
        "Named error interactions: 3; literal keystrokes:",
        errorQuery.length + 2,
      );
      await expect(fields.last()).toHaveValue("0.25");
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        ),
      ).toBe(false);
      const session = await page.context().newCDPSession(page);
      const heap = await session.send("Runtime.getHeapUsage");
      await session.detach();
      const measurement = { count, readyMs, editMs, heapBytes: heap.usedSize };
      console.log("Interface fixture " + JSON.stringify(measurement));
      await info.attach("synthetic-ui-measurement", {
        contentType: "application/json",
        body: JSON.stringify(measurement),
      });
    },
  );
}

test("feature search disambiguates display labels and retains exact drafts", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=1")).json();
  const id = items[0].id;
  await page.route("**/playground", (route) =>
    route.fulfill({
      json: {
        state: "available",
        run_id: id,
        family: "interface-only",
        model_reference: "fixture",
        model_digest: "a".repeat(64),
        evaluator_revision: "fixture",
        features: ["flow_rate", "flow rate"].map((name) => ({
          name,
          training_min: 0,
          training_max: 1,
        })),
        classes: ["one", "two"],
        capabilities: {
          output_kind: "classification",
          validation_samples: false,
        },
      },
    }),
  );
  await page.goto("/#/runs/" + id + "?tab=playground");
  const fields = page.locator(".playground-features input");
  await fields.nth(0).fill("-1e-400");
  await fields.nth(1).fill("-0.0");
  const search = page.getByRole("combobox", {
    name: "Find and jump to a feature",
  });
  await search.fill("unmatched");
  await expect(page.getByText("No matching features.")).toBeVisible();
  await search.fill("flow rate");
  await expect(page.getByRole("option")).toHaveCount(2);
  await expect(page.getByRole("option", { selected: true })).toContainText(
    "flow rate · 2",
  );
  await search.press("Enter");
  await expect(fields.nth(1)).toBeFocused();
  await expect(fields.nth(0)).toHaveValue("-1e-400");
  await expect(fields.nth(1)).toHaveValue("-0.0");
});
