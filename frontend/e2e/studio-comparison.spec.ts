import { expect, test } from "@playwright/test";

test.skip(
  !process.env.MLW_TEST_SERVER_COMMAND,
  "Requires the synthetic Studio fixture",
);

test("Studio opens the exact baseline by keyboard and Back restores its job", async ({
  page,
}) => {
  const left = "a".repeat(32);
  const right = "b".repeat(32);
  await page.setViewportSize({ width: 375, height: 850 });
  await page.goto("/#/studio?job=" + left);
  const compare = page.getByRole("link", { name: "Compare as baseline" });
  await compare.focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(
    new RegExp("compare\\?left=" + left + "&right=$"),
  );
  await expect(
    page.getByRole("heading", { name: "Compare runs" }),
  ).toBeVisible();
  await page.goBack();
  await expect(page).toHaveURL(new RegExp("studio\\?job=" + left + "$"));
  await expect(compare).toBeVisible();

  await page.goto(
    "/#/compare?" +
      new URLSearchParams({ left, right, analysis: "predictions" }),
  );
  await expect(
    page.getByRole("heading", { name: "Compatible evaluation" }),
  ).toBeVisible();
  const rows = page.getByRole("table", {
    name: "Paired validation predictions",
  });
  await expect(rows.getByRole("cell", { name: "01" }).first()).toBeVisible();
  await expect(
    rows.getByRole("cell", { name: "réussi" }).first(),
  ).toBeVisible();
  await rows.getByRole("button", { name: "Inspect row 12" }).click();
  await expect(
    page.getByRole("link", { name: "Open baseline Studio evaluation" }),
  ).toHaveAttribute("href", "#/studio?job=" + left);
});
