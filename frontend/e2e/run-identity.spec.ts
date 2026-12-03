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
        await stamp.locator("summary").press("Enter");
        await expect(stamp.locator("span")).toContainText(times[i] + ".123456");
        await expect(stamp.locator("span")).toContainText(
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
  await expect(page.locator("time").first()).toBeVisible();
});
