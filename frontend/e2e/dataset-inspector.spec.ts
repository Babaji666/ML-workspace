import { expect, test } from "@playwright/test";
import { createHash, randomUUID } from "node:crypto";

for (const [count, width] of [
  [13, 1440],
  [256, 360],
  [16000, 360],
]) {
  test(`dataset inspector preserves exact evidence across ${count} columns`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width, height: 900 });
    const last = "last μ & + " + "long column identity ".repeat(10).trim();
    const names = Array.from({ length: count }, (_, i) =>
      i === count - 1 ? last : `feature_${String(i).padStart(5, "0")}`,
    );
    const row = names.map((_, i) => (i === 51 ? "" : "-0"));
    const next = names.map((_, i) => (i === count - 1 ? "1.23456789123" : "2"));
    const bytes = Buffer.from(
      [names.join(","), row.join(","), next.join(",")].join("\n") + "\n",
    );
    const digest = createHash("sha256").update(bytes).digest("hex");
    const uploaded = await request.post("/api/v1/dataset-versions", {
      multipart: {
        name: "Inspector scope",
        operation_id: randomUUID(),
        file: { name: "data.csv", mimeType: "text/csv", buffer: bytes },
      },
    });
    expect(uploaded.ok()).toBeTruthy();
    const { id } = await uploaded.json();
    const profilePath = `/api/v1/dataset-versions/${id}/profile`;
    const histogramPath = `/api/v1/dataset-versions/${id}/histogram`;
    const profiles: string[] = [];
    const histograms: URL[] = [];
    page.on("request", (r) => {
      const url = new URL(r.url());
      if (url.pathname === profilePath) profiles.push(url.pathname);
      if (url.pathname === histogramPath) histograms.push(url);
    });
    const response = page.waitForResponse(
      (r) => new URL(r.url()).pathname === profilePath,
    );
    await page.goto("/#/datasets?version=" + id);
    const profile = await (await response).json();
    const table = page.getByRole("region", { name: "Column profile table" });
    const rows = table.locator("tbody tr");
    await expect(rows).toHaveCount(Math.min(count, 50));
    await expect(rows.first().getByRole("rowheader")).toHaveText(names[0]);
    await expect(page.getByText(digest, { exact: true })).toBeVisible();
    expect(Object.keys(profile.columns)).toEqual(names);
    expect(profile.columns[last].finite_max).toBe(1.23456789123);
    expect(histograms).toHaveLength(0);

    if (count > 50) {
      const section = page.getByRole("region", { name: "Column profile" });
      const nextPage = section.getByRole("button", { name: "Next page" });
      await nextPage.press("Enter");
      await expect(rows.first().getByRole("rowheader")).toHaveText(names[50]);
      await expect(nextPage).toBeFocused();
      if (count === 256) {
        for (let i = 0; i < 4; i++) await nextPage.press("Enter");
        await expect(rows).toHaveCount(6);
        await expect(rows.last().getByRole("rowheader")).toHaveText(last);
        await expect(nextPage).toBeDisabled();
      }
      const search = section.getByRole("searchbox", { name: "Find columns" });
      await search.fill(last);
      await expect(rows).toHaveCount(1);
      await expect(rows.first().getByRole("rowheader")).toHaveText(last);
      await expect(
        rows.first().locator('[title="0 to 1.23456789123"]'),
      ).toBeVisible();
      await expect(search).toBeFocused();
      await search.fill("noSuchColumn");
      await expect(rows).toHaveCount(0);
      await search.clear();
      await expect(rows).toHaveCount(50);
      await expect(rows.first().getByRole("rowheader")).toHaveText(names[0]);
      await page.getByLabel("Filter columns").selectOption("missing");
      await expect(rows).toHaveCount(1);
      await expect(rows.first().getByRole("rowheader")).toHaveText(names[51]);
      await page.getByLabel("Filter columns").selectOption("all");
      await expect(rows).toHaveCount(50);
    }

    await page
      .getByRole("button", { name: "Explore value distribution" })
      .press("Enter");
    const picker = page.getByLabel("Column", { exact: true });
    await expect(picker).toHaveValue(names[0]);
    await expect(
      page.getByText("Exact ranges and counts", { exact: true }),
    ).toBeVisible();
    const originalRequests = histograms.length;
    if (count > 50) {
      const search = page.getByRole("searchbox", {
        name: "Find numeric columns",
      });
      expect(await picker.locator("option").count()).toBeLessThanOrEqual(50);
      await search.fill(last);
      await expect(picker).toHaveValue(names[0]);
      await expect(picker.locator("option")).toHaveCount(2);
      expect(histograms).toHaveLength(originalRequests);
    }
    await picker.selectOption(last);
    await expect(picker).toHaveValue(last);
    await expect(
      page.getByRole("img", { name: /Value distribution of last μ & \+/ }),
    ).toBeVisible();
    expect(histograms.at(-1)?.searchParams.get("column")).toBe(last);
    expect(histograms.at(-1)?.pathname).toBe(histogramPath);
    expect(
      await picker.evaluate((select) => {
        const bounds = select.getBoundingClientRect();
        const panel = select
          .closest(".distribution-body")!
          .getBoundingClientRect();
        return bounds.left >= panel.left && bounds.right <= panel.right;
      }),
    ).toBe(true);
    expect(profiles).toEqual([profilePath]);
  });
}
