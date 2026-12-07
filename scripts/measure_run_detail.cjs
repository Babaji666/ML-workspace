const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const path = require("node:path");
const { chromium } = require("../frontend/node_modules/playwright");

const [python, workspace] = process.argv.slice(2);
const tabs = [
  "overview",
  "configuration",
  "lineage",
  "charts",
  "predictions",
  "playground",
  "artifacts",
  "logs",
];
const headings = {
  overview: "Evaluation metrics",
  lineage: "Run lineage",
  playground: "Model Playground",
  artifacts: "Saved artifacts",
};
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const address = "http://127.0.0.1:18821";

async function fixture(extra, body) {
  const child = spawn(
    path.resolve(python),
    [
      "-B",
      "scripts/measure_browser_fixture.py",
      workspace,
      "18821",
      String(extra),
    ],
    { windowsHide: true, stdio: "inherit" },
  );
  try {
    let tree = null;
    for (let i = 0; i < 100; i++) {
      try {
        const response = await fetch(address + "/__benchmark__/run");
        if (response.ok) {
          tree = (await response.json()).tree;
          break;
        }
      } catch (error) {
        if (child.exitCode != null || error instanceof assert.AssertionError)
          throw error;
      }
      await wait(50);
    }
    if (!tree) throw Error("Browser fixture never started");
    return await body(tree);
  } finally {
    await fetch(address + "/__benchmark__/stop", { method: "POST" }).catch(
      () => {},
    );
    if (child.exitCode == null) {
      await Promise.race([
        new Promise((resolve) => child.once("exit", resolve)),
        wait(4000),
      ]);
    }
    if (child.exitCode == null) child.kill();
  }
}

async function tabMetrics(browser, tree, extra, run, width) {
  // Fresh context and page for each direct navigation. Parse timings are separately instrumented.
  for (const tab of tabs) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    await page.addInitScript(
      (theme) => localStorage.setItem("mlw.theme", theme),
      width === 360 ? "light" : "dark",
    );
    const record = "/api/v1/runs/" + tree + "/detail";
    const start = performance.now();
    const pending = page.waitForResponse((response) =>
      response.url().endsWith(record),
    );
    await page.goto(address + "/#/runs/" + tree + "?tab=" + tab);
    const response = await pending;
    assert.ok(response.ok());
    const pressed = page
      .locator('button[aria-pressed="true"]')
      .filter({ hasText: new RegExp("^" + tab + "$", "i") });
    await pressed.waitFor();
    if (headings[tab] && tab !== "lineage") {
      await page
        .getByRole("heading", { name: headings[tab], exact: true })
        .waitFor();
    }
    const readyMs = performance.now() - start;
    const raw = await response.text();
    const decoded = await page.evaluate(
      ({ raw, record }) => {
        const times = Array.from({ length: 12 }, () => {
          const start = performance.now();
          JSON.parse(raw);
          return performance.now() - start;
        });
        const resource = performance
          .getEntriesByType("resource")
          .find((entry) => entry.name.endsWith(record));
        return {
          parse_ms: times,
          transfer_ms: resource?.duration,
          encoded: resource?.encodedBodySize,
          nodes: document.getElementsByTagName("*").length,
        };
      },
      { raw, record },
    );
    const detail = JSON.parse(raw);
    console.log(
      JSON.stringify({
        workload: "detail",
        run,
        tab,
        width,
        extra_artifacts: extra,
        artifacts: detail.artifacts.length,
        payload_bytes: Buffer.byteLength(raw),
        ready_ms: readyMs,
        ...decoded,
      }),
    );
    await page.close();
  }
}

async function journeys(browser, tree, width) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  const run = address + "/#/runs/" + tree;
  await page.goto(run + "?tab=artifacts");
  const next = page.getByRole("button", { name: "Next artifacts" });
  await next.focus();
  const start = performance.now();
  await page.keyboard.press("Enter");
  await page
    .getByRole("status")
    .filter({ hasText: /^51–100/ })
    .waitFor();
  const nextMs = performance.now() - start;
  assert.ok(await next.evaluate((button) => document.activeElement === button));
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await page.getByRole("heading", { name: "Evaluation metrics" }).waitFor();
  await page.goBack();
  await page.getByRole("button", { name: "Artifacts", exact: true }).waitFor();
  await page.getByRole("status").filter({ hasText: /^1–50/ }).waitFor();
  const artifactsBackHash = new URL(page.url()).hash;
  assert.ok(artifactsBackHash.includes(tree));
  await page.close();
  console.log(
    JSON.stringify({
      workload: "artifact_navigation",
      width,
      next_ms: nextMs,
      selected_run_preserved: true,
      page_restored: 1,
      artifacts_back_hash: artifactsBackHash,
    }),
  );

  for (const count of [13, 64, 256]) {
    const form = await browser.newPage({ viewport: { width, height: 900 } });
    await form.route("**/playground", async (route) => {
      const response = await route.fetch();
      const result = await response.json();
      assert.equal(result.state, "available");
      result.features = Array.from({ length: count }, (_, index) => ({
        name: "feature_" + String(index).padStart(3, "0"),
        training_min: -1,
        training_max: 1,
      }));
      result.capabilities.validation_samples = false;
      await route.fulfill({ response, json: result });
    });
    await form.goto(run + "?tab=playground");
    const inputs = form.locator(".playground-features input");
    await inputs.nth(count - 1).waitFor();
    const target = Math.floor(count * 0.8);
    await inputs.first().focus();
    const keyboardStart = performance.now();
    for (let i = 0; i < target; i++) await form.keyboard.press("Tab");
    const keyboardMs = performance.now() - keyboardStart;
    assert.ok(
      await inputs
        .nth(target)
        .evaluate((input) => document.activeElement === input),
    );
    // Fill in batches through actual React input events. Leave a distant field invalid.
    for (let i = 0; i < count; i++) {
      if (i !== target) await inputs.nth(i).fill("0.25");
    }
    const beforeError = performance.now();
    await form.getByRole("button", { name: "Predict", exact: true }).click();
    assert.ok(
      await inputs
        .nth(target)
        .evaluate((input) => document.activeElement === input),
    );
    const focusMs = performance.now() - beforeError;
    const edit = performance.now();
    await inputs.nth(target).fill("-0");
    await form.evaluate(
      () =>
        new Promise((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(resolve)),
        ),
    );
    const editMs = performance.now() - edit;
    assert.equal(await inputs.nth(target).inputValue(), "-0");
    assert.equal(await inputs.nth(count - 1).inputValue(), "0.25");
    assert.ok(
      await form.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    const session = await form.context().newCDPSession(form);
    const heap = await session.send("Runtime.getHeapUsage");
    console.log(
      JSON.stringify({
        workload: "feature_journey",
        width,
        count,
        keyboard_steps: target,
        keyboard_ms: keyboardMs,
        invalid_focus_ms: focusMs,
        edit_ms: editMs,
        heap_bytes: heap.usedSize,
        retained_values: true,
      }),
    );
    await form.close();
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    console.log(
      JSON.stringify({ chromium: browser.version(), node: process.version }),
    );
    for (const [run, extra] of [
      [1, 0],
      [2, 10000],
      [3, 10000],
      [4, 0],
    ]) {
      await fixture(extra, async (tree) => {
        for (const width of [360, 1366]) {
          await tabMetrics(browser, tree, extra, run, width);
          if (run === 2) await journeys(browser, tree, width);
        }
      });
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
