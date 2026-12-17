import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { loraParameters, MAX_BYTES, splitPreview } from "./plan";
import { projections } from "./fixture";

const lines = [
  { id: "a", instruction: "shared", response: "answer", group: "first" },
  { id: "b", instruction: "shared", response: "answer", group: "second" },
  { id: "c", instruction: "distinct", response: "answer", group: "second" },
  { id: "d", instruction: "separate", response: "answer" },
].map((value) => JSON.stringify(value));
const encode = (value: string) => new TextEncoder().encode(value);

test("rejects malformed, ambiguous, nested, numeric and oversized input", async () => {
  for (const source of [
    '{"id":"a","id":"b","instruction":"x","response":"y"}',
    '{"id":"a","instructio\\u006e":"x","instruction":"x","response":"y"}',
    '{" id ":"a","instruction":"x","response":"y"}',
    '{"id":"a","instruction":"x","response":1e999}',
    '{"id":"a","instruction":"x","response":"\\uD800"}',
    '{"id":"a","instruction":"x","response":{"nested":"y"}}',
    '{"id":"a","instruction":"x","response":NaN}',
    '{"id":"a","instruction":"x","response":"y",}',
    lines[0] + "\u00a0",
    lines[0] + "\n\n" + lines[2],
    lines[0] + "\n" + lines[0],
    lines[0] + "\n" + lines[1].replace('"answer"', '"other"'),
  ])
    await expect(splitPreview(encode(source), 42)).rejects.toThrow();
  await expect(splitPreview(new Uint8Array([0xff]), 42)).rejects.toThrow(
    /UTF-8/,
  );
  await expect(splitPreview(new Uint8Array(MAX_BYTES + 1), 42)).rejects.toThrow(
    /256 KiB/,
  );
  await expect(
    splitPreview(encode(Array(1001).fill(lines[0]).join("\n")), 42),
  ).rejects.toThrow(/1,000/);
  await expect(splitPreview(encode(lines[0]), -1)).rejects.toThrow(/seed/);
});

test("separates source and canonical identities and groups transitive leakage", async () => {
  const original = await splitPreview(encode(lines.join("\n")), 42);
  const reordered = await splitPreview(
    encode(lines.toReversed().join("\r\n") + "\r\n"),
    42,
  );
  expect(original.logicalDigest).toBe(reordered.logicalDigest);
  expect(original.membershipDigest).toBe(reordered.membershipDigest);
  expect(original.rawDigest).not.toBe(reordered.rawDigest);
  expect(original.receipt).not.toBe(reordered.receipt);
  expect(original.components).toEqual([["a", "b", "c"], ["d"]]);
  const partitions = Object.values(original.membership);
  expect(partitions.find((members) => members.includes("a"))).toEqual(
    expect.arrayContaining(["b", "c"]),
  );
  expect(partitions.flat().sort()).toEqual(["a", "b", "c", "d"]);
  expect(original.empty.length).toBeGreaterThan(0);
  const mutable = encode(lines.join("\n"));
  const pending = splitPreview(mutable, 42);
  mutable.fill(0);
  expect(await pending).toEqual(original);
});

test("counts adapter aliases once independently of base sharing", () => {
  expect(
    loraParameters(8, 16, 0, ["query", "key", "alias"], projections),
  ).toEqual({ trainable: 768, scaling: 2 });
  expect(
    loraParameters(8, 16, 0, ["unknown"], projections).trainable,
  ).toBeNull();
  for (const [rank, alpha, dropout] of [
    [0, 16, 0],
    [1.5, 16, 0],
    [17, 16, 0],
    [8, Infinity, 0],
    [8, 16, 1],
  ]) {
    expect(() =>
      loraParameters(rank, alpha, dropout, ["query"], projections),
    ).toThrow();
  }
  expect(() =>
    loraParameters(8, 16, 0, ["query", "query"], projections),
  ).toThrow();
  expect(() =>
    loraParameters(8, Number.MIN_VALUE, 0, ["query"], projections),
  ).toThrow(/scaling/);
  expect(() =>
    loraParameters(
      8,
      16,
      0,
      ["query", "alias"],
      [projections[0], { ...projections[2], shape: [16, 64] }],
    ),
  ).toThrow(/conflicting/);
});

test("is disabled without fixture injection", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Planning preview unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Preview configuration" }),
  ).toHaveCount(0);
});

test("supports narrow keyboard preview, errors and exact loss values", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 900 });
  await page.goto("/?fixture=sample");
  const preview = page.getByRole("button", { name: "Preview configuration" });
  await preview.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toContainText(
    "Choose a nonempty JSONL",
  );
  await page.getByLabel("Instruction JSONL").setInputFiles({
    name: "fixture.jsonl",
    mimeType: "application/jsonl",
    buffer: Buffer.from(lines.join("\n")),
  });
  await preview.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("table", { name: "Split membership" }),
  ).toBeVisible();
  await expect(page.getByText("384", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", {
      name: "Simulated training and validation loss",
    }),
  ).toBeVisible();
  await expect(page.locator("canvas").first()).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "1.25", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("cell", { name: "Not recorded" })).toBeVisible();
  await page.getByRole("slider", { name: "Inspect a recorded step" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(
    page.getByRole("cell", { name: "0.75", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "1.5", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  await page.getByLabel("Rank", { exact: true }).fill("0");
  await expect(
    page.getByRole("heading", { name: "Configuration preview" }),
  ).toHaveCount(0);
  await preview.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("alert")).toContainText(
    "Rank must be an integer",
  );
});
