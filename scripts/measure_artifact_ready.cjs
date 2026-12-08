/* Local-only browser phase measurements for the approved artifact screen. */
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require(
  path.join(process.cwd(), "frontend/node_modules/playwright"),
);

const [origin, id, build, block, count, implementation, activation = "direct"] =
  process.argv.slice(2);
const runUrl = origin + "/#/runs/" + id;
const row = ".artifact-row";
const preview = "Preview inference-model.v1.json";

function collectResources() {
  return performance
    .getEntriesByType("resource")
    .filter((entry) => /\/(?:detail|artifacts)(?:\?|$)/.test(entry.name))
    .map((entry) => ({
      path: new URL(entry.name).pathname.split("/").at(-1),
      start: entry.startTime,
      headers: entry.responseStart,
      end: entry.responseEnd,
      bytes: entry.encodedBodySize,
      transfer: entry.transferSize,
    }));
}

async function main() {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1366, height: 900 },
  });
  const samples = [];
  try {
    for (let i = 0; i <= Number(count); i++) {
      const page = await context.newPage();
      await page.addInitScript((selector) => {
        window.artifactMark = {};
        new MutationObserver(() => {
          const marks = window.artifactMark;
          if (
            marks.shell === undefined &&
            document.querySelector(".rv-titlebar")
          ) {
            marks.shell = performance.now() - (marks.started || 0);
          }
          if (marks.rows === undefined && document.querySelector(selector)) {
            marks.rows = performance.now() - (marks.started || 0);
            requestAnimationFrame(() =>
              requestAnimationFrame(() => {
                marks.paintOpportunity =
                  performance.now() - (marks.started || 0);
              }),
            );
          }
        }).observe(document, { childList: true, subtree: true });
      }, row);
      const devtools = await context.newCDPSession(page);
      await devtools.send("Performance.enable", { timeDomain: "timeTicks" });
      if (activation === "in-app") {
        await page.goto(runUrl, { waitUntil: "domcontentloaded" });
        const tab = page.getByRole("button", {
          name: "Artifacts",
          exact: true,
        });
        await tab.waitFor();
        await page.evaluate(() => {
          performance.clearResourceTimings();
          window.artifactMark = { shell: 0, started: performance.now() };
        });
        await tab.click();
      } else {
        await page.goto(runUrl + "?tab=artifacts", {
          waitUntil: "domcontentloaded",
        });
      }
      await page.waitForFunction(
        () => window.artifactMark?.paintOpportunity !== undefined,
      );
      const mark = await page.evaluate(() => window.artifactMark);
      const resources = (await page.evaluate(collectResources)).map(
        (entry) => ({
          ...entry,
          start: entry.start - (mark.started || 0),
          headers: entry.headers - (mark.started || 0),
          end: entry.end - (mark.started || 0),
        }),
      );
      const metrics = Object.fromEntries(
        (await devtools.send("Performance.getMetrics")).metrics
          .filter((metric) =>
            [
              "ScriptDuration",
              "LayoutDuration",
              "RecalcStyleDuration",
              "TaskDuration",
              "JSHeapUsedSize",
              "Nodes",
            ].includes(metric.name),
          )
          .map((metric) => [metric.name, metric.value]),
      );
      assert.equal(await page.locator(row).count(), 6);
      const expected =
        activation === "in-app"
          ? implementation === "compact"
            ? 1
            : 0
          : implementation === "compact"
            ? 2
            : 1;
      assert.equal(resources.length, expected);
      if (expected === 2) {
        assert.deepEqual(resources.map((item) => item.path).sort(), [
          "artifacts",
          "detail",
        ]);
      }
      let focus = null;
      if (i === 1 || i === Number(count)) {
        const trigger = page.getByRole("button", {
          name: preview,
          exact: true,
        });
        await trigger.focus();
        await trigger.press("Enter");
        await page.locator(".artifact-preview").waitFor();
        const close = page.getByRole("button", {
          name: "Close preview",
          exact: true,
        });
        const dedicated = await close.count();
        if (dedicated) await close.focus();
        const started = performance.now();
        await (dedicated ? close : trigger).press("Enter");
        await page.locator(".artifact-preview").waitFor({ state: "hidden" });
        assert.ok(
          await trigger.evaluate(
            (element) => element === document.activeElement,
          ),
        );
        focus = { ms: performance.now() - started, dedicated: !!dedicated };
      }
      if (i) samples.push({ mark, resources, metrics, focus });
      await page.close();
    }
    console.log(
      JSON.stringify({
        event: "artifact_block",
        build,
        block: +block,
        activation,
        samples,
      }),
    );
  } finally {
    await context.close();
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
