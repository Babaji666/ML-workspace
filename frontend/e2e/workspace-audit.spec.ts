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
  for (let i = 0; i < 200; i++) {
    const response = await request.post("/api/v1/runs", {
      data: { dataset_version_id: dataset, experiment: group },
    });
    expect(response.status()).toBe(201);
    const { id } = await response.json();
    ids.push(id);
    if (i % 10 === 0) {
      expect(
        (
          await request.post("/api/v1/runs/" + id + "/finish", {
            data: { status: "FAILED" },
          })
        ).ok(),
      ).toBe(true);
      failed.push(id);
    }
  }
  await page.goto("/#/runs?q=" + group);
  const boxes = page.locator("tbody").getByRole("checkbox");
  const firstIs = (id: string) =>
    expect(boxes.first()).toHaveAttribute("aria-label", "Select " + id);
  await expect(page.getByText("1–10 of 200")).toBeVisible();
  await firstIs(ids[199]);
  await page.getByLabel("Next page").click();
  await firstIs(ids[189]);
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
  await first.focus();
  for (const _ of [1, 2, 3]) {
    await page.keyboard.press("Tab");
    expect(
      await dialog.evaluate((d) => d.contains(document.activeElement)),
    ).toBe(true);
  }
  await expect(first).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
  await expect(trigger).toBeFocused();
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
  await save.scrollIntoViewIfNeeded();
  const box = await save.boundingBox();
  if (!box) throw Error("Save button is missing");
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(
    dialog.getByText(
      /(?:choose|select|required).*?(?:CSV|file)|(?:CSV|file).*?required/i,
    ),
  ).toBeVisible();
});

test("storage dialog separates scan outcomes and retains all four categories", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Check storage integrity" }).click();
  const dialog = page.getByRole("dialog");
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
