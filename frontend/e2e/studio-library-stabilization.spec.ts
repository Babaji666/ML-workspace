import { expect, test } from "@playwright/test";

test.skip(
  !process.env.MLW_TEST_SERVER_COMMAND,
  "Requires synthetic Studio fixtures",
);
const id = "a".repeat(32);
const columns = ["target", ...Array.from({ length: 65 }, (_, i) => "x" + i)];

test("Studio bulk selection preserves order, exclusion and the cap", async ({
  page,
  request,
}) => {
  const run = await (await request.get("/api/v1/runs/" + id)).json();
  await page.route("**/api/v1/studio/datasets/*/columns", (route) =>
    route.fulfill({ json: { columns } }),
  );
  await page.goto("/#/studio?dataset_version_id=" + run.dataset_version_id);
  const target = page.getByLabel("Target column");
  await target.selectOption("target");
  const all = page.getByRole("button", { name: "Select all eligible" });
  const clear = page.getByRole("button", { name: "Clear selection" });
  await expect(all).toBeDisabled({ timeout: 3000 });
  await expect(
    page.getByText("0 selected · 65 available · Limit 64"),
  ).toBeVisible();
  await page.getByRole("checkbox", { name: "x2", exact: true }).check();
  await target.selectOption("x2");
  await expect(
    page.getByRole("checkbox", { name: "x2", exact: true }),
  ).toHaveCount(0);
  await clear.focus();
  await expect(clear).toBeDisabled();
  await page.getByRole("checkbox", { name: "x1", exact: true }).check();
  await clear.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("checkbox", { name: "x1", exact: true }),
  ).not.toBeChecked();
  await expect(
    page.getByRole("button", { name: "Start training" }),
  ).toBeDisabled();
});

test("saved Studio job identity is separate from starting a draft", async ({
  page,
}) => {
  await page.goto("/#/studio?job=" + id);
  await expect(
    page.getByRole("heading", { name: "Saved training job" }),
  ).toBeVisible({ timeout: 3000 });
  await expect(page.getByText(id, { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "New training configuration" }),
  ).toBeVisible();
  await expect(
    page.getByText("Recorded recipe", { exact: false }),
  ).toBeVisible();
});

test("select all preserves manual order at the exact cap", async ({
  page,
  request,
}) => {
  const run = await (await request.get("/api/v1/runs/" + id)).json();
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 375, height: 850 });
  await page.route("**/api/v1/studio/datasets/*/columns", (route) =>
    route.fulfill({ json: { columns: columns.slice(0, 65) } }),
  );
  await page.goto("/#/studio?dataset_version_id=" + run.dataset_version_id);
  await page.getByLabel("Target column").selectOption("target");
  await page.getByRole("checkbox", { name: "x4", exact: true }).check();
  const all = page.getByRole("button", { name: "Select all eligible" });
  await all.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByText("64 selected · 64 available · Limit 64"),
  ).toBeVisible();
  await expect(page.getByText(/^Input order · x4, x0, x1/)).toBeVisible();
  await expect(
    page.getByRole("checkbox", { name: "target", exact: true }),
  ).toHaveCount(0);
});

test("missing snapshot data does not supply target options or submit", async ({
  page,
}) => {
  await page.route("**/api/v1/studio/datasets/missing/columns", (route) =>
    route.fulfill({
      status: 404,
      json: { detail: "Dataset version does not exist." },
    }),
  );
  await page.goto("/#/studio?dataset_version_id=missing");
  await expect(
    page.getByText("Dataset version does not exist.", { exact: false }),
  ).toBeVisible();
  await expect(page.getByLabel("Target column").locator("option")).toHaveCount(
    1,
  );
  await expect(
    page.getByRole("button", { name: "Start training" }),
  ).toBeDisabled();
});

test("linked runs use the exact version and deep links skip hidden catalog reads", async ({
  page,
  request,
}) => {
  const run = await (await request.get("/api/v1/runs/" + id)).json();
  const otherResponse = await request.post("/api/v1/dataset-versions", {
    multipart: {
      name: "test",
      operation_id: crypto.randomUUID(),
      file: {
        name: "second.csv",
        mimeType: "text/csv",
        buffer: Buffer.from("x,y\n2,new\n"),
      },
    },
  });
  expect(otherResponse.ok()).toBeTruthy();
  const other = await otherResponse.json();
  expect(other.id).not.toBe(run.dataset_version_id);
  const catalogReads: string[] = [];
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/dataset-versions")
      catalogReads.push(request.url());
  });
  await page.goto("/#/datasets?version=" + other.id);
  const linked = page.getByRole("link", { name: "View linked runs" });
  await expect(linked).toBeVisible();
  expect(catalogReads).toHaveLength(0);
  await expect(page.getByText("second.csv", { exact: false })).toBeVisible();
  await linked.click();
  await expect(
    page.getByRole("link", { name: "Snapshot · " + other.id.slice(0, 8) }),
  ).toHaveAttribute("href", "#/datasets?version=" + other.id);
  await expect(page.getByRole("checkbox", { name: /^Select / })).toHaveCount(0);
  await page.goBack();
  await expect(linked).toBeVisible();
});

for (const phase of ["failed", "cancelled"]) {
  test(
    "saved " + phase + " job retains its diagnostic and draft boundary",
    async ({ page }) => {
      await page.route("**/api/v1/studio/jobs/" + id, (route) =>
        route.fulfill({
          json: { run_id: id, phase, detail: "Fixture terminal diagnostic" },
        }),
      );
      await page.goto("/#/studio?job=" + id);
      await expect(
        page.getByRole("heading", { name: "Saved training job" }),
      ).toBeVisible();
      await expect(page.getByText("Fixture terminal diagnostic")).toBeVisible();
      await expect(
        page.getByRole("heading", { name: "New training configuration" }),
      ).toBeVisible();
      await expect(
        page.getByRole("heading", { name: "Validation evaluation" }),
      ).toHaveCount(0);
    },
  );
}
