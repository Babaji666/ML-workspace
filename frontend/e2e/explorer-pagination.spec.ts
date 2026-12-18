import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("an unchanged search keeps the next page when the first list response is delayed", async ({
  page,
  request,
}) => {
  const group = "page-reset-" + randomUUID();
  const dataset = (
    await (await request.get("/api/v1/dataset-versions?limit=1")).json()
  ).items[0];
  for (let i = 0; i < 12; i++) {
    const result = await request.post("/api/v1/runs", {
      data: { dataset_version_id: dataset.id, experiment: group },
    });
    expect(result.status()).toBe(201);
  }
  const clockStart = new Date("2026-01-01T00:00:00Z");
  await page.clock.install({ time: clockStart });
  await page.clock.pauseAt(new Date(clockStart.getTime() + 1000));
  const isList = (url: URL) =>
    url.pathname === "/api/v1/runs" && url.searchParams.get("q") === group;
  // Hold the initial page. Changing sort makes another first page available for navigation.
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  let delivered!: () => void;
  const delivery = new Promise<void>((resolve) => {
    delivered = resolve;
  });
  await page.route(
    (url) => isList(url) && url.searchParams.get("sort") === "newest",
    async (route) => {
      const response = await route.fetch();
      await gate;
      try {
        await route.fulfill({ response });
      } finally {
        delivered();
      }
    },
    { times: 1 },
  );
  try {
    const initial = page.waitForRequest((req) => isList(new URL(req.url())));
    await page.goto("/#/runs?q=" + group);
    await initial;
    await page.getByLabel("Sort runs").selectOption("oldest");
    await expect(page.getByText("1–10 of 12")).toBeVisible();
    const next = page.waitForResponse(
      (r) =>
        isList(new URL(r.url())) &&
        new URL(r.url()).searchParams.get("offset") === "10",
    );
    await page.getByLabel("Next page").click();
    const expected = (await (await next).json()).items[0].id;
    await expect(page.getByText("11–12 of 12")).toBeVisible();
    release();
    await delivery;
    // Fire the original search debounce after page two is on screen.
    await page.clock.runFor(200);
    await expect(page.getByText("11–12 of 12")).toBeVisible();
    await expect(
      page.locator("tbody").getByRole("checkbox").first(),
    ).toHaveAccessibleName(
      "Select Tracked run · " + group + " · Run " + expected,
    );
  } finally {
    release();
  }
});
