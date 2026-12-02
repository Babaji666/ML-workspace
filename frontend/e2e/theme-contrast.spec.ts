import { readFile } from "node:fs/promises";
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
        targeted: { ratio: number | null; target: number }[];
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
        await page.keyboard.press("Tab");
        const targeted = await page.evaluate(() => {
          const channel = (value: number) => {
            const s = value / 255;
            return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
          };
          const rgb = (s: string) => (s.match(/[\d.]+/g) ?? []).map(Number);
          const blend = (top: number[], below: number[]) =>
            below.map(
              (value, index) =>
                (top[3] ?? 1) * top[index] + (1 - (top[3] ?? 1)) * value,
            );
          const surface = (element: Element | null): number[] =>
            element
              ? blend(
                  rgb(getComputedStyle(element).backgroundColor),
                  surface(element.parentElement),
                )
              : [255, 255, 255];
          const ratio = (raw: string, bg: number[]) => {
            const luminance = (values: number[]) =>
              values.reduce(
                (sum, value, i) =>
                  sum + channel(value) * [0.2126, 0.7152, 0.0722][i],
                0,
              );
            const [high, low] = [
              luminance(blend(rgb(raw), bg)),
              luminance(bg),
            ].sort((a, b) => b - a);
            return (high + 0.05) / (low + 0.05);
          };
          const modal = document.querySelector("dialog[open]");
          const visible = (element: Element) =>
            element.checkVisibility({
              visibilityProperty: true,
              opacityProperty: true,
            }) && element.getBoundingClientRect().width > 0;
          const results = [];
          const active = document.activeElement;
          const add = (
            element: Element,
            kind: string,
            value: number | null,
            target: number,
          ) => {
            results.push({
              name:
                element.getAttribute("aria-label") ||
                element.textContent?.trim().slice(0, 48),
              element: element.tagName + "." + element.className,
              kind,
              ratio: value,
              target,
            });
          };
          const scope = modal ?? document;
          for (const control of scope.querySelectorAll<HTMLElement>(
            "a[href], button, input, select, summary, textarea, [tabindex]",
          )) {
            if (
              !visible(control) ||
              control.closest("[inert]") ||
              control.matches(":disabled") ||
              control.tabIndex < 0
            )
              continue;
            const adjacent = surface(control.parentElement);
            const border =
              control.closest(".searchbox, .select-wrap, .jump-input") ??
              control;
            const borderStyle = getComputedStyle(border);
            if (control.matches("input,select,textarea")) {
              add(
                control,
                "control boundary",
                borderStyle.appearance === "auto" &&
                  control.matches('[type="checkbox"]')
                  ? null
                  : parseFloat(borderStyle.borderTopWidth)
                    ? ratio(
                        borderStyle.borderTopColor,
                        surface(border.parentElement),
                      )
                    : 0,
                3,
              );
            }
            if (control.matches("input[placeholder], textarea[placeholder]")) {
              add(
                control,
                "placeholder",
                ratio(
                  getComputedStyle(control, "::placeholder").color,
                  surface(control),
                ),
                4.5,
              );
            }
            control.focus({ preventScroll: true });
            const focus = getComputedStyle(
              getComputedStyle(control).outlineStyle === "none" &&
                border !== control
                ? border
                : control,
            );
            add(
              control,
              "focus",
              document.activeElement === control &&
                focus.outlineStyle !== "none" &&
                parseFloat(focus.outlineWidth)
                ? ratio(focus.outlineColor, adjacent)
                : 0,
              3,
            );
          }
          if (active instanceof HTMLElement)
            active.focus({ preventScroll: true });
          for (const pill of scope.querySelectorAll(".status")) {
            if (visible(pill))
              add(
                pill,
                "status",
                ratio(getComputedStyle(pill).color, surface(pill)),
                4.5,
              );
          }
          for (const button of scope.querySelectorAll(
            ".results-panel button:disabled",
          )) {
            if (button.textContent?.trim() === "Compare" && visible(button)) {
              const style = getComputedStyle(button);
              const alpha = Number(style.opacity);
              const rgbColor = rgb(style.color);
              add(
                button,
                "disabled compare",
                ratio(
                  `rgba(${rgbColor.slice(0, 3).join(",")}, ${alpha})`,
                  surface(button),
                ),
                4.5,
              );
            }
          }
          for (const dot of scope.querySelectorAll(".legend i")) {
            if (visible(dot))
              add(
                dot,
                "run health dot",
                ratio(
                  getComputedStyle(dot).backgroundColor,
                  surface(dot.parentElement),
                ),
                3,
              );
          }
          for (const icon of scope.querySelectorAll(".stat .stat-icon")) {
            if (visible(icon))
              add(
                icon,
                "stat icon",
                ratio(getComputedStyle(icon).color, surface(icon)),
                4.5,
              );
          }
          if (scope.querySelector(".chart-surface canvas")) {
            const probe = document.createElement("span");
            document.body.append(probe);
            const card = surface(scope.querySelector(".chart-surface"));
            for (let i = 1; i <= 8; i++) {
              probe.style.color = `var(--chart-series-${i})`;
              probe.setAttribute("aria-label", `Chart series ${i}`);
              add(
                probe,
                "chart series",
                ratio(getComputedStyle(probe).color, card),
                3,
              );
            }
            probe.remove();
          }
          return results;
        });
        results.push({
          view,
          violations: nodes(violations),
          incomplete: reviewed,
          targeted,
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
      if (width === 360) {
        await page.goto("/#/runs");
        await settle();
        await page.getByRole("button", { name: "Toggle navigation" }).click();
        await expect(
          page.getByRole("link", { name: "Experiments" }).first(),
        ).toBeVisible();
        await scan("expanded mobile navigation");
        await page.keyboard.press("Escape");
      }

      const runsList = /\/api\/v1\/runs\?.*limit=10(?:&|$)/;
      await page.route(runsList, async (route) => {
        const response = await route.fetch();
        const data = await response.json();
        data.items[0].status = "RUNNING";
        await route.fulfill({ response, json: data });
      });
      await page.reload();
      await settle();
      await expect(page.locator("tbody .status.running").first()).toBeVisible();
      await scan("running status");
      await page.unroute(runsList);
      const report = JSON.stringify({ theme, width, height, results }, null, 2);
      await info.attach("contrast", {
        body: report,
        contentType: "application/json",
      });
      const failedTargeted = results.flatMap(({ targeted, view }) =>
        targeted
          .filter((entry) => entry.ratio === null || entry.ratio < entry.target)
          .map((entry) => ({ view, ...entry })),
      );
      expect.soft(failedTargeted, "Targeted contrast").toEqual([]);
      expect(
        results.reduce((count, view) => count + view.violations.length, 0),
        "See contrast attachment",
      ).toBe(0);
    });
  }
}

test("page headings use solid ink in both themes", async ({ page }) => {
  for (const [theme, ink] of [
    ["light", "rgb(36, 37, 34)"],
    ["dark", "rgb(241, 241, 237)"],
  ] as const) {
    await page.emulateMedia({ colorScheme: theme });
    for (const route of [
      "runs",
      "experiments",
      "datasets",
      "compare",
      "help",
      "qa",
    ]) {
      await page.goto("/#/" + route);
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
      const heading = page.getByRole("heading", { level: 1 });
      await expect(heading).toHaveCSS("color", ink);
      await expect(heading).toHaveCSS("background-image", "none");
    }
  }
});

test("dark chart PNG remains legible on a white page", async ({
  page,
  request,
}) => {
  const { items } = await (
    await request.get("/api/v1/runs?q=iris-learning-curve")
  ).json();
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/#/runs/" + items[0].id + "?tab=charts");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export PNG" }).first().click();
  const bytes = await readFile((await (await download).path())!);
  const evidence = await page.evaluate(async (encoded) => {
    const img = new Image();
    img.src = "data:image/png;base64," + encoded;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = img.width;
    canvas.height = img.height;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = "white";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0);
    const bg = ctx.getImageData(0, 0, 1, 1).data;
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    let brightInk = 0;
    for (let index = 0; index < pixels.length; index += 4) {
      if (
        pixels[index] > 220 &&
        pixels[index + 1] > 220 &&
        pixels[index + 2] > 220
      )
        brightInk++;
    }
    return { background: [...bg], brightInk };
  }, bytes.toString("base64"));
  expect(evidence.background).toEqual([35, 36, 37, 255]);
  expect(evidence.brightInk).toBeGreaterThan(100);
});

test("dashboard polish keeps import priority and neutral surfaces route-specific", async ({
  page,
  request,
}) => {
  const { items } = await (await request.get("/api/v1/runs?limit=10")).json();
  const run = items[0];
  for (const theme of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: theme });
    for (const [route, isPrimary] of [
      ["runs", true],
      ["datasets", true],
      ["experiments", false],
      ["compare", false],
      ["help", false],
      ["qa", false],
      ["runs/" + run.id + "?tab=lineage", false],
      ["datasets?version=" + run.dataset_version_id, false],
    ] as const) {
      await page.goto("/#/" + route);
      const importButton = page.getByRole("button", { name: "Import CSV" });
      if (isPrimary) await expect(importButton).toHaveClass(/\bprimary\b/);
      else await expect(importButton).not.toHaveClass(/\bprimary\b/);
      if (route === "runs") {
        await expect(page.locator(".stat").first()).toHaveCSS(
          "background-color",
          theme === "light" ? "rgb(255, 255, 255)" : "rgb(46, 47, 49)",
        );
        const compare = page.getByRole("button", {
          name: "Compare",
          exact: true,
        });
        const colors = () =>
          compare.evaluate((el) => {
            const style = getComputedStyle(el);
            return [style.color, style.backgroundColor, style.borderColor];
          });
        await expect(compare).toBeDisabled();
        const muted = await colors();
        const rows = page.locator("tbody").getByRole("checkbox");
        await rows.nth(0).check();
        await rows.nth(1).check();
        const enabled = page.getByRole("button", { name: /Compare.*2/ });
        await expect(enabled).toBeEnabled();
        const normal = await enabled.evaluate((el) => {
          const style = getComputedStyle(el);
          return [style.color, style.backgroundColor, style.borderColor];
        });
        for (const [index, value] of muted.entries())
          expect(value).not.toBe(normal[index]);
      }
      if (route.startsWith("datasets?")) {
        const row = page.locator(".column-panel tbody tr").first();
        const size = await row
          .locator("td")
          .first()
          .evaluate((el) => getComputedStyle(el).fontSize);
        await expect(row.locator("th")).toHaveCSS("font-size", size);
      }
    }
  }
});

test("chart axes repaint on both theme switches", async ({ page, request }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.addInitScript(() => {
    const fillText = CanvasRenderingContext2D.prototype.fillText;
    CanvasRenderingContext2D.prototype.fillText = function (text, ...args) {
      if (text === "Epoch" || /^0\.\d+$/.test(text)) {
        this.canvas.dataset[text === "Epoch" ? "axisTitleInk" : "axisTickInk"] =
          String(this.fillStyle);
      }
      fillText.call(this, text, ...args);
    };
  });
  const { items } = await (
    await request.get("/api/v1/runs?q=iris-learning-curve")
  ).json();
  await page.goto("/#/runs/" + items[0].id + "?tab=charts");
  const chart = page.getByRole("img", { name: /Log loss by Epoch/ });
  for (const [theme, next] of [
    ["light", "dark"],
    ["dark", "light"],
    ["light", null],
  ] as const) {
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    const ink = await page
      .locator("html")
      .evaluate((el) => getComputedStyle(el).getPropertyValue("--ink").trim());
    await expect(chart).toHaveAttribute(
      "data-axis-title-ink",
      ink.toLowerCase(),
    );
    await expect(chart).toHaveAttribute(
      "data-axis-tick-ink",
      ink.toLowerCase(),
    );
    if (next)
      await page
        .getByRole("button", { name: "Switch to " + next + " theme" })
        .click();
  }
});
