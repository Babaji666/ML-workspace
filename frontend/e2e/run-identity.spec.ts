import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

for (const [zone, times] of [
  ["UTC", ["05:30:00", "06:30:00"]],
  ["Asia/Kolkata", ["11:00:00", "12:00:00"]],
  ["America/New_York", ["01:30:00", "01:30:00"]],
] as const) {
  test.describe(zone, () => {
    test.use({ timezoneId: zone, locale: "en-GB" });
    test("exact run times preserve microseconds and distinguish instants", async ({
      page,
    }) => {
      await page.route("**/api/v1/runs?*", async (route) => {
        const response = await route.fetch(),
          body = await response.json();
        body.items = body.items.slice(0, 2).map((r: any, i: number) => ({
          ...r,
          started_at: "2026-11-01T0" + (5 + i) + ":30:00.123456+00:00",
        }));
        await route.fulfill({ json: body });
      });
      await page.goto("/#/runs");
      const stamps = page.locator(".run-time");
      for (let i = 0; i < 2; i++) {
        const stamp = stamps.nth(i);
        await stamp.locator("summary").focus();
        await expect(
          stamp
            .locator("summary")
            .getByText(times[i] + ".123456", { exact: false }),
        ).toBeVisible();
        await expect(stamp).not.toHaveAttribute("open");
        await stamp.locator("summary").press("Enter");
        await expect(stamp.locator(":scope > span")).toContainText(
          times[i] + ".123456",
        );
        await expect(stamp.locator(":scope > span")).toContainText(
          "T0" + (5 + i) + ":30:00.123456+00:00",
        );
        if (zone === "America/New_York")
          await expect(stamp).toContainText(
            i === 0 ? "GMT-04:00" : "GMT-05:00",
          );
      }
    });
  });
}

test.describe("column preferences", () => {
  test.use({ bypassCSP: true });
  test("three raw metrics stay scoped on mobile and distinguish zero from missing", async ({
    page,
    request,
  }) => {
    const data = (
      await (await request.get("/api/v1/dataset-versions?limit=1")).json()
    ).items[0];
    const group = "user-metrics-" + crypto.randomUUID();
    for (const values of [
      { accuracy: 0.95, RMSE: 0, loss: 2 },
      { accuracy: 95 },
    ]) {
      const run = await (
        await request.post("/api/v1/runs", {
          data: { dataset_version_id: data.id, experiment: group },
        })
      ).json();
      expect(
        (
          await request.post("/api/v1/runs/" + run.id + "/values", {
            data: { metrics: values },
          })
        ).ok(),
      ).toBe(true);
    }
    let scope = "first";
    await page.route("**/api/v1/workspace", (r) =>
      r.fulfill({ json: { preference_scope: scope, default_metric: null } }),
    );
    await page.goto("/#/runs?q=" + group);
    const toggle = page.getByRole("button", { name: "Metric columns" });
    await toggle.click();
    for (const k of ["accuracy", "RMSE", "loss"])
      await page.getByRole("checkbox", { name: k, exact: true }).check();
    await page.getByRole("button", { name: "Close columns" }).press("Enter");
    await expect(toggle).toBeFocused();
    for (const text of ["0.95", "95", "0"])
      await expect(
        page.getByRole("cell", {
          name: text + " (unit unrecorded)",
          exact: true,
        }),
      ).toBeVisible();
    await expect(page.getByRole("img", { name: "Not recorded" })).toHaveCount(
      2,
    );
    await page.reload();
    await expect(
      page.getByRole("columnheader", { name: "RMSE" }),
    ).toBeVisible();
    for (const [width, height] of [
      [360, 800],
      [1366, 768],
    ]) {
      await page.setViewportSize({ width, height });
      for (const theme of ["light", "dark"]) {
        await page.evaluate((t) => {
          localStorage.setItem("mlw.theme", t);
        }, theme);
        await page.reload();
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await expect(
          page.getByRole("columnheader", { name: "RMSE" }),
        ).toBeVisible();
        const audit = await new AxeBuilder({ page })
          .withRules(["color-contrast"])
          .analyze();
        expect(audit.violations).toEqual([]);
      }
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
    }
    scope = "second";
    await page.reload();
    await expect(toggle).toBeVisible();
    await expect(page.getByRole("columnheader", { name: "RMSE" })).toHaveCount(
      0,
    );
  });
});

test("run identity and metric preferences survive navigation", async ({
  page,
}) => {
  await page.goto("/#/runs");
  await expect(
    page.getByRole("heading", { name: "Recorded evidence" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Metric columns" }).click();
  await expect(
    page.getByRole("button", { name: "Reset columns" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close columns" }).click();
  await page
    .getByRole("link", { name: /Inspect run/ })
    .first()
    .click();
  await expect(page.getByRole("button", { name: "Copy run ID" })).toBeVisible();
  const identity = page.locator("details").filter({ hasText: "Run identity" });
  await identity.locator("summary").press("Enter");
  await expect(identity.locator("time")).toBeVisible();
  await expect(identity.locator("time")).toHaveAttribute(
    "datetime",
    /^\d{4}-\d{2}-\d{2}T/,
  );
  await expect(
    identity.getByRole("button", { name: "Copy exact timestamp" }),
  ).toBeVisible();
});

test("verification explains each rerun outcome separately from execution status", async ({
  page,
  request,
}) => {
  const { items } = await (
    await request.get("/api/v1/dataset-versions?limit=1")
  ).json();
  const experiment = "rerun-evidence-" + crypto.randomUUID();
  async function completedRun(parentId?: string) {
    const created = await request.post("/api/v1/runs", {
      data: {
        dataset_version_id: items[0].id,
        experiment,
        parent_run_id: parentId,
      },
    });
    expect(created.ok()).toBe(true);
    const run = await created.json();
    const completed = await request.post(`/api/v1/runs/${run.id}/finish`, {
      data: { status: "COMPLETED" },
    });
    expect(completed.ok()).toBe(true);
    return run;
  }
  const parent = await completedRun();
  const child = await completedRun(parent.id);
  let outcome = "differs";
  await page.route(
    `**/api/v1/runs/${child.id}/detail?artifact_view=compact`,
    async (route) => {
      const response = await route.fetch();
      const record = await response.json();
      record.reproduction_summary = {
        outcome,
        absolute_tolerance: 1e-9,
        verified_at: outcome === "not_checked" ? null : record.started_at,
        reason: outcome === "not_checked" ? "missing_report" : null,
      };
      await route.fulfill({ response, json: record });
    },
  );
  await page.goto("/#/runs/" + child.id);
  await expect(page.locator(".rv-context .status")).toHaveText("completed");
  const details = page
    .locator("details")
    .filter({ hasText: "Verification details" });
  await details.locator("summary").press("Enter");
  await expect(page.getByText("Differs", { exact: true })).toBeVisible();
  await expect(details.getByText(/exceed.*1e-9/)).toBeVisible();
  await expect(details.getByText(/Last verified/)).toBeVisible();
  for (const [next, explanation] of [
    ["reproduced", /within.*1e-9/],
    ["not_checked", /No saved reproduction report/],
  ] as const) {
    outcome = next;
    await page.getByRole("button", { name: "Verify evidence" }).click();
    await expect(
      page.getByText(next === "reproduced" ? "Reproduced" : "Not checked", {
        exact: true,
      }),
    ).toBeVisible();
    await expect(details).not.toHaveAttribute("open");
    await details.locator("summary").click();
    await expect(details).toHaveAttribute("open");
    await expect(details.getByText(explanation)).toBeVisible();
  }
  const parentLink = page.getByRole("link", { name: /^Rerun of / });
  await expect(parentLink).toHaveAttribute("href", "#/runs/" + parent.id);
  await parentLink.press("Enter");
  await expect(page.getByText("Original", { exact: true })).toBeVisible();
  await expect(page.getByText("Not checked", { exact: true })).toHaveCount(0);
});
