import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.use({ bypassCSP: true, trace: "off" });

for (const theme of ["light", "dark"] as const) {
  for (const width of [360, 1366]) {
    const height = width === 360 ? 800 : 768;
    test(`contrast ${theme} ${width}x${height}`, async ({
      page,
      request,
    }, info) => {
      test.setTimeout(180000);
      const { items } = await (
        await request.get("/api/v1/runs?limit=100")
      ).json();
      const iris = items.find(
        (run) => run.experiment_name === "iris-learning-curve",
      );
      const wine = items.filter(
        (run) => run.experiment_name === "wine-classification",
      );
      const mismatch = items.find(
        (run) => run.experiment_name === "changed-split-fixture",
      );
      expect(iris).toBeTruthy();
      expect(wine.length).toBeGreaterThanOrEqual(2);
      expect(mismatch).toBeTruthy();
      await page.setViewportSize({ width, height });
      await page.addInitScript(
        (value) => localStorage.setItem("mlw.theme", value),
        theme,
      );
      const views = [
        "runs",
        "experiments",
        "datasets",
        "compare",
        "help",
        "qa",
        "missing-route",
        "datasets?version=" + iris.dataset_version_id,
        "compare?left=" + wine[0].id + "&right=" + wine[1].id,
        "compare?left=" + wine[0].id + "&right=" + mismatch.id,
        ...[
          "overview",
          "configuration",
          "lineage",
          "charts",
          "artifacts",
          "logs",
        ].map((tab) => "runs/" + iris.id + "?tab=" + tab),
      ];
      const results: {
        view: string;
        violations: unknown[];
        incomplete: unknown[];
      }[] = [];
      const settle = async () => {
        await expect(page.locator("main h1")).toBeVisible();
        await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
        await page.waitForLoadState("networkidle");
        await page.evaluate(() => document.fonts.ready);
      };
      const scan = async (view: string) => {
        const { violations, incomplete } = await new AxeBuilder({ page })
          .setLegacyMode()
          .withRules(["color-contrast"])
          .analyze();
        const nodes = (findings: typeof violations) =>
          findings.flatMap((rule) =>
            rule.nodes.map(({ target, html, any, failureSummary }) => ({
              target,
              html,
              details: any.map(({ data }) => data),
              failureSummary,
            })),
          );
        const reviewed = await Promise.all(
          nodes(incomplete).map(async (node) => {
            const selector = node.target[0];
            if (typeof selector !== "string")
              throw Error("Unexpected axe frame selector");
            const measured = await page
              .locator(selector)
              .evaluate((element) => {
                const layers = [];
                let surface: Element | null = element;
                while (surface) {
                  layers.push(getComputedStyle(surface).backgroundColor);
                  surface = surface.parentElement;
                }
                const style = getComputedStyle(element);
                return {
                  text: element.textContent?.trim(),
                  color: style.color,
                  gradient:
                    style.backgroundClip === "text"
                      ? style.backgroundImage
                      : "none",
                  layers,
                };
              });
            return { ...node, measured };
          }),
        );
        results.push({
          view,
          violations: nodes(violations),
          incomplete: reviewed,
        });
      };
      for (const view of views) {
        await page.goto("/#/" + view);
        await settle();
        console.log("Scanning " + theme + " " + width + " " + view);
        await scan(view);
      }
      for (const name of [
        "Import CSV",
        "Check storage integrity",
        "Search workspace",
      ]) {
        await page.goto("/#/runs");
        await settle();
        await page.getByRole("button", { name, exact: false }).click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await scan(name);
        await page.keyboard.press("Escape");
        await expect(page.getByRole("dialog")).toBeHidden();
      }
      const report = JSON.stringify({ theme, width, height, results }, null, 2);
      await info.attach("contrast", {
        body: report,
        contentType: "application/json",
      });
      expect(
        results.reduce((count, view) => count + view.violations.length, 0),
        "See contrast attachment",
      ).toBe(0);
    });
  }
}

test("metallic heading stops meet 4.5:1", async ({ page }) => {
  const luminance = (rgb: number[]) =>
    rgb.reduce((sum, value, index) => {
      const s = value / 255;
      const linear = s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
      return sum + linear * [0.2126, 0.7152, 0.0722][index];
    }, 0);
  for (const theme of ["light", "dark"]) {
    await page.emulateMedia({ colorScheme: theme });
    await page.goto("/#/runs");
    const heading = page.getByRole("heading", { level: 1 });
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    const colors = await heading.evaluate((element) => {
      const foreground = getComputedStyle(element);
      let surface: Element | null = element;
      while (
        surface &&
        getComputedStyle(surface).backgroundColor === "rgba(0, 0, 0, 0)"
      ) {
        surface = surface.parentElement;
      }
      return {
        stops: foreground.backgroundImage.match(/rgb\([^)]+\)/g) ?? [
          foreground.color,
        ],
        surface: surface
          ? getComputedStyle(surface).backgroundColor
          : "rgb(255, 255, 255)",
      };
    });
    const light = (color: string) =>
      luminance(color.match(/\d+/g)!.slice(0, 3).map(Number));
    for (const stop of new Set(colors.stops)) {
      const pair = [light(stop), light(colors.surface)].sort((a, b) => b - a);
      const ratio = (pair[0] + 0.05) / (pair[1] + 0.05);
      console.log(
        theme +
          " " +
          stop +
          " over " +
          colors.surface +
          " = " +
          ratio.toFixed(2),
      );
      expect.soft(ratio).toBeGreaterThanOrEqual(4.5);
    }
  }
});
