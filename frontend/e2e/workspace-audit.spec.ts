import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";

test("parallel direct reruns refuse competing fits", async ({ request }) => {
  const list = async () =>
    await (await request.get("/api/v1/runs?limit=100")).json();
  const before = await list();
  const parent = before.items.find(
    (r: { parent_run_id: string | null; parameters: { model?: string } }) =>
      !r.parent_run_id && r.parameters.model === "logistic",
  );
  const repeat = () => request.post("/api/v1/runs/" + parent.id + "/rerun");
  const pair = [repeat(), repeat()];
  const first = await Promise.race(pair);
  expect(first.status()).toBe(409);
  expect((await first.json()).detail).toMatch(/rerun is in progress/i);
  const busy = await repeat();
  expect(busy.status()).toBe(409);
  expect((await busy.json()).detail).toMatch(/rerun is in progress/i);
  const replies = await Promise.all(pair);
  expect(replies.map((r) => r.status()).sort()).toEqual([201, 409]);
  const child = await replies.find((r) => r.status() === 201)!.json();
  expect(child.parent_run_id).toBe(parent.id);
  expect(child.matched).toBe(true);
  expect((await list()).total).toBe(before.total + 1);
});

for (const lostReply of [false, true]) {
  test(
    lostReply
      ? "retry after a committed import loses its response"
      : "double-click Save snapshot",
    async ({ page, request }) => {
      const name = "audit-" + randomUUID(),
        ids: string[] = [];
      const count = async () =>
        (await (await request.get("/api/v1/dataset-versions?q=" + name)).json())
          .total;
      expect(await count()).toBe(0);
      await page.route("**/api/v1/dataset-versions", async (route) => {
        const req = route.request();
        if (req.method() !== "POST") return route.continue();
        const multipart = await new Response(
          new Uint8Array(req.postDataBuffer()!),
          { headers: { "content-type": req.headers()["content-type"] } },
        ).formData();
        ids.push(String(multipart.get("operation_id")));
        const result = await route.fetch();
        expect(result.ok()).toBe(true);
        if (lostReply && ids.length === 1) return route.abort("failed");
        await route.fulfill({ response: result });
      });
      await page.goto("/");
      await page.getByRole("button", { name: "Import CSV" }).click();
      const dialog = page.getByRole("dialog");
      await dialog.getByLabel("CSV file").setInputFiles({
        name: name + ".csv",
        mimeType: "text/csv",
        buffer: Buffer.from("a,b\n1,2\n"),
      });
      const save = dialog.getByRole("button", { name: "Save snapshot" });
      if (lostReply) {
        await save.click();
        await expect(dialog.getByRole("alert")).toBeVisible();
        expect(await count()).toBe(1);
        await save.click();
      } else await save.dblclick();
      await expect(
        dialog.getByRole("link", { name: "Inspect dataset" }),
      ).toBeVisible();
      expect(ids).toHaveLength(lostReply ? 2 : 1);
      expect(new Set(ids).size).toBe(1);
      expect(ids[0]).toMatch(
        /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i,
      );
      expect(await count()).toBe(1);
    },
  );
}

test("200-run explorer searches IDs, resets pagination and orders both ways", async ({
  page,
  request,
}) => {
  test.setTimeout(180000);
  const group = "audit-page-" + randomUUID();
  const dataset = (
    await (await request.get("/api/v1/dataset-versions?limit=1")).json()
  ).items[0].id;
  const ids: string[] = [],
    failed: string[] = [];
  // Insertion order is the expected chronology in this fixture. Give each POST
  // a distinct, fixed UTC second and verify the server stored it verbatim.
  const start = Date.UTC(2026, 0, 1);
  for (let i = 0; i < 200; i++) {
    const startedAt = new Date(start + i * 1000)
      .toISOString()
      .replace(".000Z", "+00:00");
    const response = await request.post("/api/v1/runs", {
      headers: { "X-Fixture-Time": startedAt },
      data: { dataset_version_id: dataset, experiment: group },
    });
    expect(response.status()).toBe(201);
    const { id, started_at } = await response.json();
    expect(started_at).toBe(startedAt);
    ids.push(id);
    if (i % 10 === 0) {
      expect(
        (
          await request.post("/api/v1/runs/" + id + "/finish", {
            headers: { "X-Fixture-Time": startedAt },
            data: { status: "FAILED" },
          })
        ).ok(),
      ).toBe(true);
      failed.push(id);
    }
  }
  const apiRequests: string[] = [];
  page.on("request", (request) => {
    const path = new URL(request.url()).pathname;
    if (path.startsWith("/api/v1/")) apiRequests.push(path);
  });
  await page.goto("/#/runs?q=" + group);
  const boxes = page.locator("tbody").getByRole("checkbox");
  const firstIs = (id: string) =>
    expect(boxes.first()).toHaveAttribute(
      "aria-label",
      new RegExp("Run " + id + "$"),
    );
  await expect(page.getByText("1–10 of 200")).toBeVisible();
  await expect(
    page.getByText("Validation rows", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Flagged columns", { exact: true }),
  ).toBeVisible();
  await firstIs(ids[199]);
  await page.getByLabel("Next page").click();
  await firstIs(ids[189]);
  await boxes.first().check();
  await page.getByRole("button", { name: "Metric columns" }).click();
  await page
    .getByRole("checkbox", { name: "Validation macro-F1", exact: true })
    .uncheck();
  await expect(
    page.getByRole("columnheader", { name: "Validation macro-F1" }),
  ).toHaveCount(0);
  await expect(page.getByText("11–20 of 200")).toBeVisible();
  await expect(boxes.first()).toBeChecked();
  await firstIs(ids[189]);
  await page.getByRole("button", { name: "Reset columns" }).click();
  await expect(
    page.getByRole("columnheader", { name: "Validation macro-F1" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Close columns" }).click();
  await page.getByLabel("Run status").selectOption("FAILED");
  await expect(page.getByText("1–10 of 20")).toBeVisible();
  await firstIs(failed[19]);
  await page.getByLabel("Sort runs").selectOption("oldest");
  await firstIs(failed[0]);
  await page.getByLabel("Next page").click();
  await firstIs(failed[10]);
  await page.getByLabel("Search runs").fill(failed[4]);
  await expect(boxes).toHaveCount(1);
  await firstIs(failed[4]);
  const { items } = await (
    await request.get("/api/v1/runs?q=" + failed[4])
  ).json();
  const label = items[0].display_label;
  await page.getByLabel("Search runs").fill(label);
  await expect(boxes).toHaveCount(1);
  await firstIs(failed[4]);
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Search workspace" }).fill(label);
  const match = page.getByRole("option").filter({ hasText: label });
  await expect(match).toHaveCount(1);
  const workspaceReads = apiRequests.filter((path) =>
    /^\/api\/v1\/(runs|dataset-versions)\/[^/]+(?:\/|$)/.test(path),
  );
  expect(
    workspaceReads.filter((path) =>
      /\/runs\/[^/]+\/detail(?:\?.*)?$/.test(path),
    ),
  ).toHaveLength(1);
  expect(
    workspaceReads.filter((path) =>
      /\/dataset-versions\/[^/]+\/profile$/.test(path),
    ),
  ).toHaveLength(1);
  expect(workspaceReads).toHaveLength(2);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(new RegExp(failed[4] + "$"));
});

test("keyboard focus cycles in import dialog and Escape closes it", async ({
  page,
}) => {
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Import CSV" });
  await trigger.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  const first = dialog.getByRole("button", { name: "Close dialog" });
  const last = dialog.getByLabel("Dataset name");
  await last.focus();
  await page.keyboard.press("Tab");
  const forwardWrapped = await first.evaluate(
    (element) => element === document.activeElement,
  );
  await first.focus();
  await page.keyboard.press("Shift+Tab");
  const backwardWrapped = await last.evaluate(
    (element) => element === document.activeElement,
  );
  await first.focus();
  await trigger.evaluate((element) => element.focus());
  const backgroundBlocked = await first.evaluate(
    (element) => element === document.activeElement,
  );
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(trigger).toBeFocused();
  expect(
    backgroundBlocked,
    "The modal should keep background controls inert",
  ).toBe(true);
  expect(forwardWrapped, "Tab should wrap from the last control to Close").toBe(
    true,
  );
  expect(
    backwardWrapped,
    "Shift+Tab should wrap from Close to the last control",
  ).toBe(true);
});

test("Escape dismisses the import dialog and restores focus", async ({
  page,
}) => {
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Import CSV" });
  await trigger.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(trigger).toBeFocused();
});
test("attempting Save without a CSV explains what to choose", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Import CSV" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Dataset name").fill("audit");
  const save = dialog.getByRole("button", { name: "Save snapshot" });
  await expect(save).toBeDisabled();
  const guidance = "Choose a CSV file to enable Save";
  const helper = dialog.getByText(guidance, { exact: true });
  expect(
    await helper.isVisible(),
    "The disabled Save button should have visible guidance",
  ).toBe(true);
  await expect(save).toHaveAccessibleDescription(guidance);
  await dialog.getByLabel("CSV file").setInputFiles({
    name: "audit.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("feature\n1\n"),
  });
  await expect(helper).toHaveCount(0);
  await expect(save).toHaveAccessibleDescription("");
  await expect(save).toBeEnabled();
});

test("storage dialog separates scan outcomes and retains all four categories", async ({
  page,
}) => {
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Check storage integrity" });
  await trigger.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog");
  const close = dialog.getByRole("button", { name: "Close dialog" });
  const verify = dialog.getByRole("button", { name: "Verify files" });
  await expect(close).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(verify).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(close).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await page.keyboard.press("Enter");
  const cases = [
    ["healthy", "Healthy"],
    ["warnings", "Needs attention"],
    ["faults", "Integrity fault"],
  ] as const;
  for (const [status, heading] of cases) {
    const missing = status === "faults" ? 1 : 0;
    const temp = status === "healthy" ? 0 : 1;
    await page.route("**/storage/check", (route) =>
      route.fulfill({
        status: missing ? 409 : 200,
        json: {
          status,
          verified_blobs: 3,
          counts: { missing, damaged: 0, unreferenced: 0, temporary: temp },
          missing_blobs: missing
            ? [{ digest: "missing-fingerprint", message: "Missing file" }]
            : [],
          damaged_blobs: [],
          orphan_blobs: [],
          temporary_files: temp ? ["blobs/upload-active"] : [],
        },
      }),
    );
    await dialog.getByRole("button", { name: "Verify files" }).click();
    await expect(dialog.getByText(heading, { exact: true })).toBeVisible();
    for (const label of [
      `Missing files (${missing})`,
      "Damaged files (0)",
      "Unreferenced files (0)",
      `Temporary files (${temp})`,
    ])
      await expect(dialog.getByText(label, { exact: true })).toBeVisible();
    if (temp) {
      const group = dialog
        .locator("details")
        .filter({ hasText: "Temporary files" });
      if (!(await group.getByText("blobs/upload-active").isVisible()))
        await group.locator("summary").click();
      await expect(group.getByText("blobs/upload-active")).toBeVisible();
    }
    await page.unroute("**/storage/check");
  }
  await page.route("**/storage/check", (route) =>
    route.fulfill({
      status: 500,
      json: { detail: "Workspace storage operation failed." },
    }),
  );
  await dialog.getByRole("button", { name: "Verify files" }).click();
  await expect(dialog.getByRole("alert")).toContainText(
    "Check could not finish",
  );
  await expect(dialog.getByText("Integrity fault")).toHaveCount(0);
});

test("storage dialog stays usable with an older API", async ({ page }) => {
  const errors: Error[] = [];
  page.on("pageerror", (error) => errors.push(error));
  await page.route("**/storage/check", (route) =>
    route.fulfill({
      json: { verified_blobs: 3, orphan_blobs: ["old-fingerprint"] },
    }),
  );
  await page.goto("/");
  const launcher = page.getByRole("button", {
    name: "Check storage integrity",
  });
  await launcher.click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Verify files" }).click();
  await expect(dialog.getByText("3 verified files")).toBeVisible({
    timeout: 2000,
  });
  await expect(dialog.getByText(/Restart ML Workspace/)).toBeVisible();
  await dialog.getByText("Unreferenced files (1)", { exact: true }).click();
  await expect(dialog.getByText("old-fingerprint")).toBeVisible();
  await expect(dialog.getByText("Temporary files (0)")).toHaveCount(0);

  await page.unroute("**/storage/check");
  await page.route("**/storage/check", (route) => route.fulfill({ json: {} }));
  await dialog.getByRole("button", { name: "Verify files" }).click();
  await expect(dialog.getByRole("alert")).toContainText(
    "Check could not finish.",
  );
  expect(errors).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(launcher).toBeFocused();
});

test("a lost rerun response recovers the committed child after reload", async ({
  page,
  request,
}) => {
  const runs = await (await request.get("/api/v1/runs?limit=100")).json();
  const parent = runs.items.find(
    (r: { parameters: { model?: string }; parent_run_id: string | null }) =>
      r.parameters.model === "logistic" && !r.parent_run_id,
  );
  const path = "/api/v1/runs?parent_run_id=" + parent.id;
  const before = (await (await request.get(path)).json()).total;
  let child: string;
  let deliveryLost!: () => void;
  const interrupted = new Promise<void>((resolve) => {
    deliveryLost = resolve;
  });
  const interrupt = async (route: import("@playwright/test").Route) => {
    const response = await route.fetch();
    expect(response.status()).toBe(201);
    child = (await response.json()).run_id;
    await route.abort();
    deliveryLost();
  };
  await page.route("**/rerun?*", interrupt, { times: 1 });
  // Intercept the legacy endpoint to keep the unsafe retry regression covered.
  await page.route("**/rerun", interrupt, { times: 1 });
  const url = "/#/runs/" + parent.id;
  await page.goto(url);
  const rerun = page.getByRole("button", { name: "Rerun locally" });
  await rerun.click();
  await interrupted;
  const status = page.getByRole("alert");
  await expect(status).toBeVisible();
  await page.reload();
  await page
    .getByRole("button", { name: /Rerun locally|Recover rerun/ })
    .click();
  await expect
    .poll(async () => {
      const result = await (await request.get(path)).json();
      return result.total;
    })
    .toBe(before + 1);
  await expect(page).toHaveURL(new RegExp("/runs/" + child! + "(?:[?]|$)"));
  await page.goto(url);
  // This click starts a fresh Python process. Count children after the worker
  // acknowledges the new run so interpreter startup is outside the count assertion.
  const finished = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname ===
        "/api/v1/runs/" + parent.id + "/rerun",
  );
  await rerun.click();
  const response = await finished;
  expect(response.status()).toBe(201);
  expect((await response.json()).run_id).not.toBe(child!);
  expect((await (await request.get(path)).json()).total).toBe(before + 2);
});

test("an unfinished run links to manual recovery and preserves its logs", async ({
  page,
  request,
}) => {
  const versions = await (await request.get("/api/v1/dataset-versions")).json();
  const run = await (
    await request.post("/api/v1/runs", {
      data: {
        dataset_version_id: versions.items[0].id,
        experiment: "interruption-guidance",
      },
    })
  ).json();
  const runPath = "/api/v1/runs/" + run.id;
  try {
    const message = await request.post(runPath + "/logs", {
      data: {
        event_id: crypto.randomUUID(),
        message: "Last durable training message",
      },
    });
    expect(message.ok()).toBe(true);
    await page.goto("/#/runs");
    await page.getByRole("button", { name: "Search workspace" }).waitFor();
    await page.keyboard.press("Control+k");
    const search = page.getByRole("combobox", { name: "Search workspace" });
    await search.fill(run.id);
    await expect(
      page.getByRole("option", { name: new RegExp(run.id.slice(0, 8)) }),
    ).toBeVisible();
    await page.keyboard.press("Shift+Tab");
    await expect(
      page.getByRole("button", { name: "Close search" }),
    ).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(search).toBeFocused();
    await page.route(
      "**" + runPath + "/detail?artifact_view=compact",
      (route) =>
        route.fulfill({ status: 503, body: "Temporarily unavailable" }),
    );
    await search.press("Enter");
    const retry = page.getByRole("button", { name: "Try again" });
    await expect(retry).toBeVisible();
    await page.unroute("**" + runPath + "/detail?artifact_view=compact");
    await retry.press("Enter");
    await page
      .getByRole("link", { name: "Recover an interrupted run" })
      .click();
    await expect(
      page.getByText(/Confirm that the trainer has stopped/),
    ).toBeVisible();
    await page.goto("/#/runs/" + run.id + "?tab=logs");
    await expect(page.getByText("Last durable training message")).toBeVisible();
    expect((await (await request.get(runPath)).json()).status).toBe("RUNNING");
  } finally {
    await request.post(runPath + "/finish", { data: { status: "FAILED" } });
  }
});
