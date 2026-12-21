import { expect, test } from "@playwright/test";

test.skip(
  !process.env.MLW_STUDIO_HANDOFF_FIXTURE,
  "Requires the saved Studio handoff fixture",
);

for (const [digit, phase, detail, width] of [
  ["c", "Failed", "Fixture fit did not complete.", 1440],
  ["d", "Cancelled", "Fixture training was cancelled.", 360],
] as const) {
  test(`${phase} Studio jobs lead to their own saved diagnostics`, async ({
    page,
    request,
  }) => {
    const id = digit.repeat(32);
    const run = await (await request.get("/api/v1/runs/" + id)).json();
    const requested: string[] = [];
    page.on("request", (req) => requested.push(new URL(req.url()).pathname));
    await page.setViewportSize({ width, height: 820 });
    const studio = "#/studio?job=" + id;
    await page.goto("/" + studio);
    await expect(page.getByText(phase, { exact: true })).toBeVisible();
    await expect(page.getByText(detail, { exact: true })).toBeVisible();
    await page
      .getByRole("link", { name: "Training logs", exact: true })
      .press("Enter");
    await expect(page).toHaveURL(new RegExp(id + "\\?tab=logs$"));
    await expect(page.getByRole("heading", { name: "Run logs" })).toBeVisible();
    await expect(page.locator(".run-log-list").getByText(detail)).toBeVisible();
    const snapshot = page.locator(
      `a[href="#/datasets?version=${run.dataset_version_id}"]`,
    );
    await expect(snapshot.first()).toBeVisible();
    if (width === 360)
      await page
        .getByRole("button", { name: "Toggle navigation" })
        .press("Enter");
    await page.getByText("Selected run", { exact: true }).press("Enter");
    const nav = page.getByRole("navigation", { name: "Selected run analysis" });
    await expect(
      nav.getByRole("link", { name: "Prediction Explorer" }),
    ).toHaveCount(0);
    await expect(
      nav.getByRole("link", { name: "Model Playground" }),
    ).toHaveCount(0);
    await expect(nav.getByRole("link", { name: "Run logs" })).toHaveAttribute(
      "href",
      "#/runs/" + id + "?tab=logs",
    );
    await expect(nav.getByRole("link", { name: "Run logs" })).toHaveAttribute(
      "aria-current",
      "location",
    );
    if (width === 360) await page.keyboard.press("Escape");
    await page.goBack();
    await expect(page).toHaveURL(new RegExp(studio.replace("?", "\\?") + "$"));
    await expect(page.getByRole("main")).toBeFocused();
    await expect(page.getByText(detail, { exact: true })).toBeVisible();
    expect(
      requested.some((path) =>
        /\/(predictions|playground|evaluation)$/.test(path),
      ),
    ).toBe(false);
    expect(
      requested.filter((path) => path === `/api/v1/runs/${id}/logs`),
    ).toHaveLength(1);
  });
}

test("a completed Studio job with missing evidence keeps its exact refusal", async ({
  page,
}) => {
  const id = "e".repeat(32);
  await page.goto("/#/studio?job=" + id);
  await expect(
    page.getByText("Recorded evidence is missing from storage.", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Compare as baseline" }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "Training logs" }),
  ).toHaveAttribute("href", "#/runs/" + id + "?tab=logs");
  await page.goto("/#/runs/" + id + "?tab=playground");
  await expect(
    page.getByText(
      "This run is outside the qualified model recipes or training environments.",
      { exact: true },
    ),
  ).toBeVisible();
});
