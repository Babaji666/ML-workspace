import { test, expect, type APIRequestContext } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

async function winePair(request: APIRequestContext) {
  const runs = (
    await (await request.get("/api/v1/runs?sort=oldest&limit=100")).json()
  ).items.filter(
    (run: { experiment_name: string }) =>
      run.experiment_name === "wine-classification",
  );
  return runs as { id: string; dataset_version_id: string }[];
}

test("typed pooling submits one scoped packet and no legacy comparison", async ({
  page,
  request,
}) => {
  const [first, second] = await winePair(request);
  const question = `Can the validation scores of runs ${first.id} and ${second.id} be pooled?`;
  const packets: unknown[] = [];
  const comparisons: string[] = [];
  page.on("request", (sent) => {
    const path = new URL(sent.url()).pathname;
    if (path === "/api/v1/intelligence/packet")
      packets.push(sent.postDataJSON().request);
    if (path === "/api/v1/comparisons") comparisons.push(sent.url());
  });
  await page.goto("/#/qa");
  const input = page.getByRole("searchbox", { name: "Workspace question" });
  await input.fill(question);
  await input.press("Enter");
  await expect(
    page.getByRole("heading", { name: "Conclusions withheld" }),
  ).toBeVisible();
  await expect(input).toHaveValue(question);
  await expect(
    page
      .locator(".intel-claims")
      .first()
      .getByText(/same validation rows/),
  ).toBeVisible();
  await expect(
    page
      .getByText(
        /single combined score requires an authoritative pooled evaluation/i,
      )
      .first(),
  ).toBeVisible();
  await expect(page.getByText(/Candidate minus baseline/)).toHaveCount(0);
  expect(packets).toEqual([
    expect.objectContaining({
      fact: "Can these validation scores be pooled?",
      runs: [first.id, second.id],
    }),
  ]);
  expect(comparisons).toEqual([]);
  await expect(
    page.getByRole("heading", { name: "Deterministic answer" }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Inspect source 1" }).click();
  await expect(page.getByText("Matches the current record")).toBeVisible();
  const link = page.getByRole("link", { name: "Open original record" });
  await expect(link).toHaveAttribute(
    "href",
    new RegExp(`left=${first.id}&right=${second.id}`),
  );
  await page.reload();
  await expect(input).toHaveValue(question);
  await page.goBack();
  await expect(input).toHaveValue("");
});

test("legacy bookmarks and typed comparisons retain their routes", async ({
  page,
  request,
}) => {
  const [first, second] = await winePair(request);
  const input = page.getByRole("searchbox", { name: "Workspace question" });
  await page.goto("/#/qa");
  await input.fill(`Compare runs ${first.id} and ${second.id}`);
  await input.press("Enter");
  await expect(page.getByText(/Candidate minus baseline/)).toBeVisible();
  for (const [scope, suggestion] of [
    [{ run: first.id }, "Which dataset trained this model?"],
    [{ dataset: first.dataset_version_id }, "Which runs used this data?"],
    [{ left: second.id, right: first.id }, "Which scores changed?"],
  ] as const) {
    await page.goto("/#/qa?" + new URLSearchParams(scope));
    await expect(page.getByRole("button", { name: suggestion })).toBeVisible();
  }
  const context = page.getByRole("textbox", { name: "Your question" });
  await context.fill("Can these validation scores be pooled?");
  const packet = page.waitForRequest("**/api/v1/intelligence/packet");
  await context.press("Enter");
  expect((await packet).postDataJSON().request.runs).toEqual([
    second.id,
    first.id,
  ]);
  await expect(
    page.getByRole("heading", { name: "Conclusions withheld" }),
  ).toBeVisible();
  await page.goBack();
  await expect(context).toBeVisible();
});

test("scientific controls use their exact operation and ordered scope", async ({
  page,
  request,
}) => {
  const [first, second] = await winePair(request);
  for (const [fact, runs] of [
    ["Can these validation scores be pooled?", [second.id, first.id]],
    ["Can these runs be compared?", [first.id, second.id]],
    ["Are these validation protocols equivalent?", [first.id, second.id]],
    [
      "Can permutation importance establish the outcome of retraining?",
      [first.id],
    ],
  ] as const) {
    const scope = new URLSearchParams({ runA: runs[0] });
    if (runs.length === 2) scope.set("runB", runs[1]);
    await page.goto("/#/qa?" + scope);
    await page.getByRole("button", { name: fact, exact: true }).click();
    const packet = page.waitForRequest("**/api/v1/intelligence/packet");
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    expect((await packet).postDataJSON().request).toMatchObject({ fact, runs });
    await expect(
      page.getByRole("heading", { name: "Deterministic answer" }),
    ).toBeFocused();
  }
});

test("ambiguous intent and conflicting scope fail closed", async ({
  page,
  request,
}) => {
  const [first, second] = await winePair(request);
  const pool = (a: string, b: string) =>
    `Can the validation scores of runs ${a} and ${b} be pooled?`;
  const unsupported = "This question is outside the supported patterns.";
  const scopeError = "Choose the exact run scope for this question.";
  const answerPaths: string[] = [];
  page.on("request", (sent) => {
    const path = new URL(sent.url()).pathname;
    if (
      path === "/api/v1/intelligence/packet" ||
      path === "/api/v1/comparisons"
    )
      answerPaths.push(path);
  });
  for (const [question, message, scope] of [
    [pool(first.id, first.id), scopeError, {}],
    [pool(first.id, "bad"), unsupported, {}],
    [`Do not pool scores for ${first.id} and ${second.id}.`, unsupported, {}],
    [
      `Which unrelated scores were inflated, ${first.id} and ${second.id}?`,
      unsupported,
      {},
    ],
    [pool(first.id, second.id) + " Compare them too.", unsupported, {}],
    [
      pool(first.id, second.id),
      scopeError,
      { runA: second.id, runB: first.id },
    ],
    [
      pool(first.id, second.id),
      scopeError,
      { left: second.id, right: first.id },
    ],
  ] as const) {
    await page.goto("/#/qa?" + new URLSearchParams({ ...scope, q: question }));
    await expect(page.getByText(message, { exact: true })).toBeVisible();
  }
  expect(answerPaths).toEqual([]);
  const sent = page.waitForRequest("**/api/v1/intelligence/packet");
  const missing = "0".repeat(32);
  await page.goto(
    "/#/qa?" + new URLSearchParams({ q: pool(first.id, missing) }),
  );
  expect((await sent).postDataJSON().request.runs).toEqual([first.id, missing]);
  await expect(
    page.getByRole("heading", { name: "Deterministic answer" }),
  ).toBeFocused();
  await expect(
    page.getByText(/same validation rows|Candidate minus baseline/),
  ).toHaveCount(0);
  expect(answerPaths).toEqual(["/api/v1/intelligence/packet"]);
});

test("packet asks and focuses the answer before explicit trace export", async ({
  page,
}) => {
  await page.goto("/#/qa");
  const result = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/intelligence/packet") && response.ok(),
    { timeout: 6000 },
  );
  await page.getByRole("button", { name: "Which runs failed?" }).click();
  const first = await (await result).json();
  expect(first.trace).toBeNull();
  await expect(
    page.getByRole("heading", { name: "Deterministic answer" }),
  ).toBeFocused();
  await expect(
    page.getByText(/source identifiers and retrieval details/i),
  ).toBeHidden();
  await page.getByText("Retrieval trace", { exact: true }).click();
  await expect(
    page.getByText(/source identifiers and retrieval details/i),
  ).toBeVisible();
  const receipt = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export local trace" }).click();
  expect((await receipt).suggestedFilename()).toBe(
    "workspace-retrieval-trace.json",
  );
});

for (const theme of ["light", "dark"]) {
  test("scientific partial support in " + theme, async ({ page, request }) => {
    const runs = (
      await (await request.get("/api/v1/runs?sort=oldest&limit=100")).json()
    ).items;
    const changed = runs.find(
      (run) => run.experiment_name === "changed-split-fixture",
    );
    const original = runs.find(
      (run) =>
        run.experiment_name === "wine-classification" &&
        run.dataset_version_id === changed.dataset_version_id,
    );
    await page.setViewportSize({
      width: theme === "light" ? 1440 : 390,
      height: 940,
    });
    await page.addInitScript(
      (value) => localStorage.setItem("mlw.theme", value),
      theme,
    );
    const query = new URLSearchParams({
      q: "Can these validation scores be pooled?",
      runA: original.id,
      runB: changed.id,
      support: "changed-split-fixture",
    });
    await page.goto("/#/qa?" + query);
    await expect(
      page.getByText("Partially supported", { exact: true }).first(),
    ).toBeVisible();
    await expect(
      page
        .locator(".intel-claims")
        .first()
        .getByText(/different validation rows in the same dataset/),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Conclusions withheld" }),
    ).toBeVisible();
    const evidenceReads: string[] = [];
    page.on("request", (request) => {
      if (
        new URL(request.url()).pathname.startsWith(
          "/api/v1/intelligence/evidence/",
        )
      )
        evidenceReads.push(request.url());
    });
    const scientificSource = page.locator(".intel-source").filter({
      hasText: "Recorded scientific evidence",
    });
    await expect(
      scientificSource.getByText(/different validation rows/),
    ).toHaveCount(0);
    await page.getByRole("button", { name: "Inspect source 1" }).click();
    await expect(page.getByText("Matches the current record")).toBeVisible();
    await expect(
      scientificSource.getByText(original.id, { exact: true }),
    ).toBeVisible();
    await expect(
      scientificSource.getByText(changed.id, { exact: true }),
    ).toBeVisible();
    await expect(
      scientificSource.getByRole("button", { name: "Copy source fingerprint" }),
    ).toBeVisible();
    expect(evidenceReads).toHaveLength(1);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    expect(
      (await new AxeBuilder({ page }).include(".intelligence").analyze())
        .violations,
    ).toEqual([]);
    await page.getByText("Exact sources and analysis", { exact: true }).click();
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await page.screenshot({
      path: "../.cache/c4/science-" + theme + ".png",
      fullPage: true,
      animations: "disabled",
    });
  });
}

test("hostile evidence is text and ambiguity requires exact selection", async ({
  page,
}) => {
  const id = "a".repeat(32);
  let selected = "";
  await page.route("**/api/v1/intelligence/packet", (route) => {
    const body = route.request().postDataJSON().request;
    selected = body.entity?.exact_id || "";
    const hostile = {
      id,
      kind: "run",
      title: "<img src=x onerror=alert(1)>",
      detail: "<script>hostile()</script>",
      href: "javascript:alert(1)",
      citation: "fixture",
      field: "run",
      revision: "fixture",
      digest: null,
    };
    return route.fulfill({
      json: {
        trace: null,
        packet: {
          decision: selected ? "supported" : "clarify",
          routes: [],
          claims: [],
          authority: [],
          ambiguity: selected ? [] : [hostile],
          resolved: selected ? [hostile] : [],
          support: [],
          reasons: selected ? [] : ["entity-ambiguous"],
          requirements: { missing: [] },
          relationships: [],
        },
      },
    });
  });
  await page.goto("/#/qa?mode=search&q=coast&entityKind=run&entityName=Coast");
  await expect(
    page.getByText("<script>hostile()</script>", { exact: true }),
  ).toBeVisible();
  expect(
    await page.locator('.intel-source a[href^="javascript:"]').count(),
  ).toBe(0);
  const choice = page.getByRole("button", { name: /Select .*aaaaaaaa/ });
  await choice.focus();
  await choice.press("Enter");
  await expect(page.getByText(/Exact source:/)).toBeVisible();
  expect(selected).toBe(id);
});

test("mobile exact-name choices page and restore the original search", async ({
  page,
}) => {
  const requests: number[] = [];
  await page.setViewportSize({ width: 360, height: 720 });
  await page.route("**/api/v1/intelligence/packet", async (route) => {
    const request = route.request().postDataJSON().request;
    const { offset, entity } = request;
    requests.push(offset);
    const matches = Array.from({ length: offset ? 1 : 10 }, (_, i) => {
      const id = (i + offset + 1).toString(16).padStart(32, "0");
      return {
        id,
        kind: "run",
        title: "Shared experiment",
        detail: "Wine",
        field: "runs.status",
        href: "#/runs/" + id,
        citation: id,
        revision: "test",
        workspace: "test",
        digest: null,
      };
    });
    const selected = Boolean(entity?.exact_id);
    await route.fulfill({
      json: {
        packet: {
          decision: selected ? "supported" : "clarify",
          reasons: selected ? [] : ["entity-ambiguous"],
          routes: selected
            ? []
            : [{ state: "ambiguous", channel: "", more: offset === 0 }],
          resolved: selected ? [matches[0]] : [],
          ambiguity: selected ? [] : matches,
          authority: [],
          support: [],
          claims: [],
          relationships: [],
          requirements: { missing: [] },
        },
        trace: null,
      },
    });
  });
  await page.goto(
    "/#/qa?mode=search&q=shared&entityKind=run&entityName=Shared+experiment",
  );
  const next = page.getByRole("button", { name: "Next exact matches" });
  const previous = page.getByRole("button", { name: "Previous exact matches" });
  await expect(previous).toBeDisabled();
  await expect(
    page.getByRole("button", { name: /Select Shared experiment/ }),
  ).toHaveCount(10);
  await next.focus();
  await page.keyboard.press("Enter");
  await expect(next).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Previous", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: /Select Shared experiment/ }),
  ).toHaveCount(1);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await previous.click();
  await expect(previous).toBeDisabled();
  expect(requests).toEqual([0, 10, 0]);
});
