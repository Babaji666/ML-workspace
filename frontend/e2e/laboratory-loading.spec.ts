import { expect, test } from "@playwright/test";

test("cold Explorer defers Laboratory code until navigation", async ({
  page,
}, info) => {
  const session = await page.context().newCDPSession(page);
  await session.send("Network.enable");
  await session.send("Network.setCacheDisabled", { cacheDisabled: true });
  const responses = new Map<
    string,
    { path: string; encoding?: string; bytes?: number }
  >();
  session.on("Network.responseReceived", ({ requestId, response }) => {
    const path = new URL(response.url).pathname;
    if (path.startsWith("/dashboard-assets/") || path.startsWith("/api/")) {
      responses.set(requestId, {
        path,
        encoding: response.headers["content-encoding"],
      });
    }
  });
  session.on("Network.loadingFinished", ({ requestId, encodedDataLength }) => {
    const record = responses.get(requestId);
    if (record) record.bytes = encodedDataLength;
  });
  await page.goto("/#/runs");
  await expect(
    page.getByRole("heading", { name: "Experiment explorer" }),
  ).toBeVisible();
  await page.waitForLoadState("networkidle");
  const initial = [...responses.values()];
  responses.clear();
  await page.getByRole("link", { name: "LLM Laboratory" }).click();
  await expect(
    page.getByRole("heading", { name: "LLM Laboratory" }),
  ).toBeVisible();
  await page.waitForLoadState("networkidle");
  const deferred = [...responses.values()];
  await info.attach("route-transfer", {
    body: JSON.stringify({ initial, deferred }, null, 2),
    contentType: "application/json",
  });
  expect(initial.some(({ path }) => path.includes("/LLMLaboratory-"))).toBe(
    false,
  );
  expect(
    deferred.filter(({ path }) => path.includes("/LLMLaboratory-")),
  ).toHaveLength(1);
  expect(
    deferred.filter(
      ({ path }) => path.startsWith("/api/") && path.includes("/lab/"),
    ).length,
  ).toBeGreaterThan(0);
  await page.goBack();
  await expect(
    page.getByRole("heading", { name: "Experiment explorer" }),
  ).toBeVisible();
});

test("Laboratory stays navigable when its code fails to load", async ({
  page,
}) => {
  const labRequests: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.startsWith("/api/v1/lab")) labRequests.push(path);
  });
  await page.route("**/LLMLaboratory-*.js", (route) => route.abort());
  await page.goto("/#/lab");
  await expect(page.getByText("Could not load LLM Laboratory.")).toBeVisible();
  expect(labRequests).toEqual([]);
  await page.getByRole("link", { name: "Run explorer" }).click();
  await expect(
    page.getByRole("heading", { name: "Experiment explorer" }),
  ).toBeVisible();
});

test("Laboratory distinguishes cancelled evidence from generic failed runs", async ({
  page,
}) => {
  const record = {
    id: "a".repeat(32),
    state: "failed",
    configuration: { model: "fixture" },
  };
  await page.route("**/lab/experiments?*", (route) =>
    route.fulfill({ json: { items: [record], has_more: false } }),
  );
  await page.route("**/lab/experiments/" + record.id, (route) =>
    route.fulfill({
      json: { ...record, evidence: { state: "cancelled", cases: [] } },
    }),
  );
  await page.goto("/#/lab");
  const item = page.locator(".lab-history button");
  await expect(item).toContainText("incomplete");
  await item.click();
  await expect(item).toContainText("cancelled");
});
