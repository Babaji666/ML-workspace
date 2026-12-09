import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.use({ bypassCSP: true });

for (const theme of ["light", "dark"]) {
  test(`registry evidence and traversal in ${theme}`, async ({
    page,
    request,
  }, info) => {
    await page.setViewportSize({
      width: theme === "light" ? 1440 : 360,
      height: 900,
    });
    await page.addInitScript(
      (value) => localStorage.setItem("mlw.theme", value),
      theme,
    );
    const matched = await (await request.get("/api/v1/models?q=wine")).json();
    expect(matched.total).toBeGreaterThanOrEqual(2);
    await page.goto("/#/models");
    await page.getByRole("textbox", { name: "Search models" }).fill("wine");
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(
      page.getByText(`${matched.total} registered models`),
    ).toBeVisible();
    await page.screenshot({
      path: info.outputPath("registry-" + theme + ".png"),
      animations: "disabled",
    });
    await page.getByRole("link", { name: /Decision tree/ }).click();
    await page.getByLabel("Validation row").selectOption({ index: 1 });
    await expect(
      page.getByRole("region", { name: "Ordered tree traversal" }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Computed leaf probabilities" }),
    ).toBeVisible();
    const axe = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(axe.violations).toEqual([]);
    await page
      .getByRole("heading", { name: "Decision path" })
      .scrollIntoViewIfNeeded();
    await page.screenshot({
      path: info.outputPath("traversal-" + theme + ".png"),
      animations: "disabled",
    });
    await page.goBack();
    await expect(page.getByLabel("Validation row")).toHaveValue("");
    await page.goBack();
    await expect(
      page.getByRole("textbox", { name: "Search models" }),
    ).toHaveValue("wine");
    await page
      .getByRole("link", { name: /Logistic regression/ })
      .first()
      .click();
    await expect(
      page.getByText("Inference withheld for this model family").first(),
    ).toBeVisible();
  });
}
