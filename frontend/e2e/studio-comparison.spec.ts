import { expect, test } from "@playwright/test";

test.skip(
  !process.env.MLW_TEST_SERVER_COMMAND,
  "Requires the synthetic Studio fixture",
);

test("Studio opens the exact baseline by keyboard and Back restores its job", async ({
  page,
}) => {
  const left = "a".repeat(32);
  const right = "b".repeat(32);
  await page.setViewportSize({ width: 375, height: 850 });
  await page.goto("/#/studio?job=" + left);
  const compare = page.getByRole("link", { name: "Compare as baseline" });
  await compare.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(
    new RegExp("compare\\?left=" + left + "&right=$"),
  );
  await expect(
    page.getByRole("heading", { name: "Compare runs" }),
  ).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(new RegExp("studio\\?job=" + left + "$"));
  await expect(compare).toBeVisible();

  await page.goto(
    "/#/compare?" +
      new URLSearchParams({ left, right, analysis: "predictions" }),
  );
  await expect(
    page.getByRole("heading", { name: "Compatible evaluation" }),
  ).toBeVisible();
  const rows = page.getByRole("table", {
    name: "Paired validation predictions",
  });
  await expect(rows.getByRole("cell", { name: "01" }).first()).toBeVisible();
  await expect(
    rows.getByRole("cell", { name: "réussi" }).first(),
  ).toBeVisible();
  await rows.getByRole("button", { name: "Inspect row 12" }).click();
  await expect(
    page.getByRole("link", { name: "Open baseline Studio evaluation" }),
  ).toHaveAttribute("href", "#/studio?job=" + left);
});

for (const terminal of ["completed", "failed", "cancelled"]) {
  test(
    "refreshes the authoritative overview once after " + terminal,
    async ({ page }) => {
      const id = "a".repeat(32);
      let overviewReads = 0;
      let jobReads = 0;
      let release!: () => void;
      const finish = new Promise<void>((resolve) => {
        release = resolve;
      });
      await page.route("**/api/v1/overview", (route) => {
        overviewReads++;
        return route.fulfill({
          json: {
            runs: 29,
            experiments: 6,
            artifacts: overviewReads === 1 ? 17 : 21,
            datasets: 1,
            dataset_versions: 1,
            running: overviewReads === 1 ? 1 : 0,
            completed: terminal === "completed" && overviewReads > 1 ? 20 : 19,
            failed: terminal !== "completed" && overviewReads > 1 ? 10 : 9,
          },
        });
      });
      await page.route("**/api/v1/studio/jobs/" + id, async (route) => {
        jobReads++;
        if (jobReads > 1) await finish;
        await route.fulfill({
          json: { run_id: id, phase: jobReads === 1 ? "running" : terminal },
        });
      });
      await page.goto("/#/studio?job=" + id);
      await expect.poll(() => jobReads).toBe(1);
      await page
        .getByRole("link", { name: "Run explorer", exact: true })
        .first()
        .click();
      await expect(page).toHaveURL(/#\/runs$/);
      release();
      await expect.poll(() => overviewReads).toBe(2);
      await expect(page.getByText("21", { exact: true })).toBeVisible();
      await expect.poll(() => jobReads).toBe(2);
      await page.goBack();
      await expect(
        page.getByText(new RegExp("^" + terminal + "$", "i")).first(),
      ).toBeVisible();
      expect(overviewReads).toBe(2);
    },
  );
}

test("Studio run detail labels registered evidence and shows structured settings", async ({
  page,
}) => {
  await page.goto("/#/runs/" + "a".repeat(32));
  await expect(
    page.getByText("A Studio evaluation is registered.", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByText("Missing manifest.json", { exact: false }),
  ).toHaveCount(0);
  await page
    .getByRole("button", { name: "Configuration", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Studio configuration" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Ordered input features" }),
  ).toBeVisible();
});

test("incomplete comparison never implies configuration equality", async ({
  page,
}) => {
  const left = "a".repeat(32);
  const right = "b".repeat(32);
  await page.route("**/api/v1/comparisons?*", (route) =>
    route.fulfill({
      json: {
        left: { id: left, metrics: {} },
        right: { id: right, metrics: {} },
        comparable: false,
        reasons: ["Comparison evidence unavailable."],
        differences: {},
        delta_right_minus_left: {},
      },
    }),
  );
  await page.goto("/#/compare?left=" + left + "&right=" + right);
  await expect(
    page.getByText(
      "Configuration equality could not be verified from the available evidence.",
    ),
  ).toBeVisible();
  await expect(page.getByText("0 recorded differences")).toHaveCount(0);
});
