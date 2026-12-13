import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("packet asks and focuses the answer before explicit trace export", async ({
  page,
}) => {
  await page.goto("/#/qa");
  const result = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/intelligence/packet") && response.ok(),
    { timeout: 6000 },
  );
  await page.getByRole("button", { name: "Which runs failed?" }).click();
  const first = await (await result).json();
  expect(first.trace).toBeNull();
  await expect(
    page.getByRole("heading", { name: "Deterministic answer" }),
  ).toBeFocused();
  await expect(
    page.getByText(/source identifiers and retrieval details/i),
  ).toBeHidden();
  await page.getByText("Retrieval trace", { exact: true }).click();
  await expect(
    page.getByText(/source identifiers and retrieval details/i),
  ).toBeVisible();
  const receipt = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export local trace" }).click();
  expect((await receipt).suggestedFilename()).toBe(
    "workspace-retrieval-trace.json",
  );
});

for (const theme of ["light", "dark"]) {
  test("scientific partial support in " + theme, async ({ page, request }) => {
    const runs = (
      await (await request.get("/api/v1/runs?sort=oldest&limit=100")).json()
    ).items;
    const changed = runs.find(
      (run) => run.experiment_name === "changed-split-fixture",
    );
    const original = runs.find(
      (run) =>
        run.experiment_name === "wine-classification" &&
        run.dataset_version_id === changed.dataset_version_id,
    );
    await page.setViewportSize({
      width: theme === "light" ? 1440 : 390,
      height: 940,
    });
    await page.addInitScript(
      (value) => localStorage.setItem("mlw.theme", value),
      theme,
    );
    const query = new URLSearchParams({
      q: "Can these validation scores be pooled?",
      runA: original.id,
      runB: changed.id,
      support: "changed-split-fixture",
    });
    await page.goto("/#/qa?" + query);
    await expect(
      page.getByText("Partially supported", { exact: true }).first(),
    ).toBeVisible();
    await expect(
      page
        .locator(".intel-claims")
        .first()
        .getByText(/different validation rows in the same dataset/),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Conclusions withheld" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Inspect source 1" }).click();
    await expect(page.getByText("Matches the current record")).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    expect(
      (await new AxeBuilder({ page }).include(".intelligence").analyze())
        .violations,
    ).toEqual([]);
    await page.getByText("Exact sources and analysis", { exact: true }).click();
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await page.screenshot({
      path: "../.cache/c4/science-" + theme + ".png",
      fullPage: true,
      animations: "disabled",
    });
  });
}

test("hostile evidence is text and ambiguity requires exact selection", async ({
  page,
}) => {
  const id = "a".repeat(32);
  let selected = "";
  await page.route("**/api/v1/intelligence/packet", (route) => {
    const body = route.request().postDataJSON().request;
    selected = body.entity?.exact_id || "";
    const hostile = {
      id,
      kind: "run",
      title: "<img src=x onerror=alert(1)>",
      detail: "<script>hostile()</script>",
      href: "javascript:alert(1)",
      citation: "fixture",
      field: "run",
      revision: "fixture",
      digest: null,
    };
    return route.fulfill({
      json: {
        trace: null,
        packet: {
          decision: selected ? "supported" : "clarify",
          routes: [],
          claims: [],
          authority: [],
          ambiguity: selected ? [] : [hostile],
          resolved: selected ? [hostile] : [],
          support: [],
          reasons: selected ? [] : ["entity-ambiguous"],
          requirements: { missing: [] },
          relationships: [],
        },
      },
    });
  });
  await page.goto("/#/qa?mode=search&q=coast&entityKind=run&entityName=Coast");
  await expect(
    page.getByText("<script>hostile()</script>", { exact: true }),
  ).toBeVisible();
  expect(
    await page.locator('.intel-source a[href^="javascript:"]').count(),
  ).toBe(0);
  const choice = page.getByRole("button", { name: /Select .*aaaaaaaa/ });
  await choice.focus();
  await choice.press("Enter");
  await expect(page.getByText(/Exact source:/)).toBeVisible();
  expect(selected).toBe(id);
});
