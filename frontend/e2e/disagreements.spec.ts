import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test.use({ bypassCSP: true, trace: "off" });
for (const theme of ["light", "dark"])
  for (const width of [360, 1366]) {
    test(
      "paired evidence " + theme + " " + width,
      async ({ page, request }, info) => {
        const runs = (
          await (await request.get("/api/v1/runs?limit=100")).json()
        ).items.filter(
          (r) =>
            r.experiment_name === "wine-classification" && !r.parent_run_id,
        );
        const left = runs.find((r) => r.parameters.model === "logistic").id,
          right = runs.find((r) => r.parameters.model === "tree").id;
        const url = "/#/compare?left=" + left + "&right=" + right;
        await page.setViewportSize({ width, height: 900 });
        await page.addInitScript(
          (t) => localStorage.setItem("mlw.theme", t),
          theme,
        );
        await page.goto(url);
        const toggle = page.getByRole("button", {
          name: "Prediction disagreements",
        });
        await toggle.press("Enter");
        await expect(
          page.getByText(
            "3 of 36 validation rows had different predicted labels",
          ),
        ).toBeVisible();
        const pending = "**/comparisons/predictions?**label_match=same**";
        let release!: () => void;
        const hold = new Promise<void>((r) => (release = r));
        await page.route(
          pending,
          async (route) => {
            const response = await route.fetch();
            await hold;
            await route.fulfill({ response }).catch(() => {});
          },
          { times: 1 },
        );
        const requested = page.waitForRequest((req) =>
          req.url().includes("label_match=same"),
        );
        await page
          .getByRole("combobox", { name: "Predicted labels", exact: true })
          .selectOption("same");
        await requested;
        await page
          .getByRole("combobox", { name: "Predicted labels", exact: true })
          .selectOption("all");
        await page.getByRole("link", { name: /Swap runs/ }).click();
        await toggle.click();
        release();
        await expect(
          page.getByRole("group", {
            name: "Correctness across all validation rows",
          }),
        ).toContainText(
          /Baseline only correct\s*0.*Candidate only correct\s*3/,
        );
        const detailRoute = (url: URL) =>
          url.pathname === "/api/v1/comparisons/predictions/25";
        await page.route(detailRoute, (route) =>
          route.fulfill({
            status: 503,
            json: { detail: "Temporary paired read error" },
          }),
        );
        const failedDetail = page.waitForResponse((response) =>
          detailRoute(new URL(response.url())),
        );
        await page
          .getByRole("button", { name: "Inspect row 25" })
          .press("Enter");
        expect((await failedDetail).status()).toBe(503);
        await expect(
          page.getByText("Temporary paired read error"),
        ).toBeVisible();
        await page.unroute(detailRoute);
        await page.getByRole("button", { name: "Try again" }).click();
        await expect(
          page.getByRole("button", { name: "Inspect row 25" }),
        ).toBeFocused();
        await expect(
          page.getByRole("heading", { name: "Validation row 25" }),
        ).toBeVisible();
        await expect(page.getByText("Shared snapshot features")).toBeVisible();
        expect(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        ).toBeTruthy();
        expect(
          (
            await new AxeBuilder({ page })
              .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
              .analyze()
          ).violations.map((v) => ({
            id: v.id,
            nodes: v.nodes.map((n) => [n.target, n.failureSummary]),
          })),
        ).toEqual([]);
        await page
          .getByRole("table", { name: "Recorded model probabilities" })
          .scrollIntoViewIfNeeded();
        await page.screenshot({
          path: info.outputPath("paired-" + theme + "-" + width + ".png"),
        });
        // Re-select a different pair while the old detail is still outstanding.
        let finishOld!: () => void;
        const pausedOld = new Promise<void>((resolve) => {
          finishOld = resolve;
        });
        const oldDetail = page.waitForRequest((r) =>
          r.url().includes("/comparisons/predictions/65?"),
        );
        await page.route(
          "**/comparisons/predictions/65?*",
          async (route) => {
            const response = await route.fetch();
            await pausedOld;
            await route.fulfill({ response }).catch(() => {});
          },
          { times: 1 },
        );
        await page.getByRole("button", { name: "Inspect row 65" }).click();
        await oldDetail;
        try {
          await page.goto("/#/compare?left=" + left);
          await expect(
            page.getByRole("heading", { name: "Select a pair to compare" }),
          ).toBeVisible();
          await page.goto(url);
          await toggle.click();
        } finally {
          finishOld();
        }
        await expect(
          page.getByRole("group", {
            name: "Correctness across all validation rows",
          }),
        ).toContainText(
          /Baseline only correct\s*3.*Candidate only correct\s*0/,
        );
        await expect(
          page.getByRole("heading", { name: "Validation row 65" }),
        ).toHaveCount(0);
      },
    );
  }
