/* Local-only profile body/JSON and installed dashboard render measurement. */
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require(
  path.join(process.cwd(), "frontend/node_modules/playwright"),
);

async function main() {
  const [port, id, mode] = process.argv.slice(2);
  const origin = "http://127.0.0.1:" + port;
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({
      viewport: { width: 1366, height: 900 },
    });
    await page.addInitScript(() => {
      const json = Response.prototype.json;
      const marks = (window.profileMarks = {});
      Response.prototype.json = async function () {
        if (!this.url.endsWith("/profile")) return json.call(this);
        marks.jsonStart = performance.now();
        const result = await json.call(this);
        marks.jsonEnd = performance.now();
        return result;
      };
      new MutationObserver(() => {
        const table = document.querySelector(
          "[aria-label='Column profile table'] tbody",
        );
        if (table?.children.length === 16000 && marks.dom === undefined) {
          marks.dom = performance.now();
          requestAnimationFrame(() =>
            requestAnimationFrame(() => {
              marks.paintOpportunity = performance.now();
            }),
          );
        }
      }).observe(document, { childList: true, subtree: true });
    });
    const session = await page.context().newCDPSession(page);
    await session.send("Performance.enable");
    await page.goto(origin + "/#/datasets?version=" + id, {
      waitUntil: "domcontentloaded",
    });
    await page.waitForFunction(
      () => window.profileMarks?.paintOpportunity !== undefined,
      undefined,
      { timeout: 45000 },
    );
    const evidence = await page.evaluate(() => {
      const entry = performance
        .getEntriesByType("resource")
        .find((item) => item.name.endsWith("/profile"));
      return {
        marks: window.profileMarks,
        start: entry.startTime,
        end: entry.responseEnd,
        bytes: entry.encodedBodySize,
      };
    });
    assert.equal(evidence.bytes, 2096186);
    const metrics = (
      await session.send("Performance.getMetrics")
    ).metrics.filter(({ name }) =>
      ["JSHeapUsedSize", "Nodes", "LayoutDuration", "ScriptDuration"].includes(
        name,
      ),
    );
    console.log(
      JSON.stringify({ event: "profile_browser", mode, ...evidence, metrics }),
    );
  } finally {
    await browser.close();
  }
}
main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
