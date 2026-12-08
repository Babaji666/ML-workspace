import { expect, test } from "@playwright/test";

test("a healthy API can report a different dashboard build", async ({
  page,
}) => {
  await page.route("**/api/v1/build", (route) =>
    route.fulfill({
      json: {
        revision: 1,
        designation: "development",
        installed_version: "0.2.0rc7.dev1",
        frontend_input_id: "a".repeat(64),
        verification: "matched",
        reasons: [],
        workspace_schema: 5,
      },
    }),
  );
  await page.goto("/#/runs");
  await expect(page.getByText("API connected", { exact: true })).toBeVisible();
  const disclosure = page.locator("summary", { hasText: "Build information" });
  await disclosure.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText("Build mismatch", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Retry build check" }),
  ).toBeVisible();
});
