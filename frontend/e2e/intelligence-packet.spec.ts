import { test, expect } from "@playwright/test";

test("packet asks and focuses the answer before explicit trace export", async ({ page }) => {
  await page.goto("/#/qa");
  const result = page.waitForResponse((response) =>
    response.url().endsWith("/api/v1/intelligence/packet") && response.ok(), { timeout: 6000 });
  await page.getByRole("button", { name: "Which runs failed?" }).click();
  const first = await (await result).json();
  expect(first.trace).toBeNull();
  await expect(page.getByRole("heading", { name: "Deterministic answer" })).toBeFocused();
  await expect(page.getByText(/source identifiers and retrieval details/i)).toHaveCount(0);
  await page.getByText("Retrieval trace", { exact: true }).click();
  await expect(page.getByText(/source identifiers and retrieval details/i)).toBeVisible();
  const receipt = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export local trace" }).click();
  expect((await receipt).suggestedFilename()).toBe("workspace-retrieval-trace.json");
});
