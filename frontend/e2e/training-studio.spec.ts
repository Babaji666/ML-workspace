import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.use({ bypassCSP: true });

test("trains a real imported dataset and publishes the model", async ({
  page,
  request,
}, info) => {
  const imported = await request.post("/api/v1/dataset-versions", {
    multipart: {
      name: "Factory sensor e2e",
      operation_id: crypto.randomUUID(),
      file: {
        name: "sensor.csv",
        mimeType: "text/csv",
        buffer: Buffer.from(
          "voltage,state,noise\n" + "0,idle,3\n1,active,2\n".repeat(30),
        ),
      },
    },
  });
  expect(imported.ok()).toBeTruthy();
  const dataset = await imported.json();
  await page.setViewportSize({ width: 360, height: 900 });
  await page.goto("/#/studio?dataset_version_id=" + dataset.id);
  await page.getByLabel("Training recipe").selectOption("sgd");
  await page.getByLabel("Target column").selectOption("state");
  await page.getByRole("checkbox", { name: "voltage" }).check();
  await page.getByLabel("Epochs").fill("6");
  await page.getByRole("button", { name: "Start training" }).click();
  await expect(
    page.getByRole("heading", { name: "Validation evaluation" }),
  ).toBeVisible({ timeout: 20000 });
  await expect(
    page.getByText("36 training · 12 validation · 12 held out and unscored"),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Recorded learning curves" }),
  ).toBeVisible();
  const violations = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(violations.violations).toEqual([]);
  await page.screenshot({
    path: info.outputPath("studio-mobile.png"),
    animations: "disabled",
  });
  await page.getByRole("link", { name: "Open Model Registry" }).click();
  await expect(page.getByText("1 registered model")).toBeVisible();
});
