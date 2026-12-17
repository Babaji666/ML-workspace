import { expect, test } from "@playwright/test";

test.skip(
  !process.env.MLW_TEST_SERVER_COMMAND,
  "Requires synthetic Studio fixtures",
);
const id = "a".repeat(32);
const candidate = "b".repeat(32);

test("selection names include model identity and retain the full run ID", async ({
  page,
}) => {
  await page.goto("/#/runs");
  await expect(
    page.getByRole("checkbox", {
      name: new RegExp("Select Decision tree.*" + id, "i"),
    }),
  ).toBeVisible({ timeout: 3000 });
});

test("paired evidence explains probability limits and artifact downloads explain trust", async ({
  page,
}) => {
  await page.goto(
    "/#/compare?left=" +
      id +
      "&right=" +
      candidate +
      "&analysis=predictions&row=12",
  );
  await expect(
    page.getByText(
      "These probabilities are not necessarily calibrated confidence.",
    ),
  ).toBeVisible({ timeout: 3000 });
  await expect(
    page.getByRole("button", { name: "Copy baseline run ID" }),
  ).toBeVisible();
  await page.goto("/#/runs/" + id + "?tab=artifacts");
  const download = page.getByRole("link", {
    name: "Download model.pkl",
    exact: true,
  });
  await expect(download).toHaveAccessibleDescription(/pickle.*execute code/i);
  await expect(download).toHaveAttribute("download", "model.pkl");
});

test("registry shows recorded identity and preserves capability refusals", async ({
  page,
}) => {
  await page.goto("/#/models?run_id=" + id);
  const registration = page.getByRole("link", {
    name: /Decision tree.*aaaaaaaa/i,
  });
  await expect(registration).toContainText("Original", { timeout: 3000 });
  await expect(registration.locator("time")).toHaveAttribute("datetime", /.+/);
  await registration.click();
  await expect(page.getByRole("heading", { name: "Provenance" })).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Model Playground", exact: true }),
  ).toHaveCount(0);
});

test("decision paths show the verified row label and suppress conflicting receipts", async ({
  page,
}) => {
  const path = "/api/v1/models/" + id + "/model.pkl";
  const digest = "c".repeat(64);
  let reference = "";
  await page.route("**" + path, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    reference = body.reference;
    body.capabilities.decision_path = { state: "available", reason: null };
    body.inference = {
      model_digest: digest,
      adapter: "synthetic",
      evaluator_revision: "fixture",
    };
    await route.fulfill({ response, json: body });
  });
  await page.route("**" + path + "/decision-path/*", async (route) => {
    const row = Number(route.request().url().split("/").pop());
    await route.fulfill({
      json: {
        recorded: {
          row_index: row === 14 ? 99 : row,
          observed: 1,
          predicted: 0,
          reference: "fixture-row",
        },
        computed: { predicted_class: 0, probabilities: [] },
        features: {},
        steps: [],
        leaf: 3,
        export_reference: "fixture-export",
        model_reference: row === 16 ? "other-fitted-artifact" : reference,
        export_digest: row === 15 ? "d".repeat(64) : digest,
        evaluator_revision: "fixture",
      },
    });
  });
  await page.goto("/#/models/" + id + "/model.pkl?row=12");
  await expect(
    page.getByText("Observed class 1", { exact: false }),
  ).toBeVisible({ timeout: 3000 });
  await expect(
    page.getByText("Recorded prediction incorrect", { exact: false }),
  ).toBeVisible();
  for (const row of [14, 15, 16]) {
    await page.goto("/#/models/" + id + "/model.pkl?row=" + row);
    await expect(
      page.getByText(
        "Decision path evidence does not match this row or artifact.",
      ),
    ).toBeVisible();
    await expect(
      page.getByText("Observed class 1", { exact: false }),
    ).toHaveCount(0);
  }
});

test("Playground labels the numerical export fingerprint without running inference", async ({
  page,
}) => {
  const digest = "c".repeat(64);
  const path = "**/api/v1/runs/" + id + "/playground";
  await page.route(path, (route) =>
    route.fulfill({
      json: {
        state: "available",
        run_id: id,
        family: "decision-tree",
        model_reference: "fixture-export",
        model_digest: digest,
        evaluator_revision: "fixture",
        features: [],
        classes: [0, 1],
        capabilities: {
          output_kind: "classification",
          validation_samples: false,
        },
      },
    }),
  );
  await page.goto("/#/runs/" + id + "?tab=playground");
  await page.getByText("Model identity", { exact: true }).click();
  await expect(
    page.getByText("Numerical export SHA-256", { exact: false }),
  ).toContainText(digest);
});
