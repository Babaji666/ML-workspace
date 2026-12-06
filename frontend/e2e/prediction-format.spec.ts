import { expect, test } from "@playwright/test";

test("recorded probability boundaries preserve numerical meaning and disclosures are local", async ({
  page,
  request,
}) => {
  const runs = (await (await request.get("/api/v1/runs?limit=100")).json())
    .items;
  const tree = runs.find(
    (r) => r.parameters.model === "tree" && !r.parent_run_id,
  ).id;
  const route = "/api/v1/runs/" + tree + "/predictions/25";
  const recorded = await (await request.get(route)).json();
  let reads = 0;
  await page.route(
    (url) => url.pathname === route,
    (route) => {
      reads++;
      return route.fulfill({
        json: {
          ...recorded,
          labels: [0, 1, 2, 3, 4],
          probabilities: [0, 1, 0.000000001, 0.999999999, 0.25],
        },
      });
    },
  );
  await page.goto("/#/runs/" + tree + "?tab=predictions");
  await page.getByLabel("Prediction outcome").selectOption("incorrect");
  await page.getByRole("button", { name: "Inspect row 25" }).click();
  const probabilities = page.getByRole("table", {
    name: "Recorded model probabilities",
  });
  for (const value of ["0%", "100%", "<0.01%", ">99.99%", "25.00%"]) {
    await expect(probabilities.getByText(value, { exact: true })).toBeVisible();
  }
  await page.getByText("Exact probabilities", { exact: true }).click();
  const exact = page.getByRole("table", {
    name: "Exact recorded probabilities",
  });
  await expect(exact.getByText("1e-9", { exact: true })).toBeVisible();
  await expect(exact.getByText("0.999999999", { exact: true })).toBeVisible();
  await page.getByText("Evidence references", { exact: true }).click();
  await expect(
    page.getByText(recorded.reference, { exact: true }),
  ).toBeVisible();
  expect(reads).toBeLessThanOrEqual(2);
  await page.getByRole("button", { name: "Inspect row 25" }).press("Enter");
  await expect(
    page.getByRole("button", { name: "Inspect row 25" }),
  ).toBeFocused();
  await expect(probabilities).toHaveCount(0);
});
