import { expect, test } from "@playwright/test";
import { parseHistory } from "../src/charts/history";

const raw = (steps: number[], values: (number | null)[], unit = "number") => ({
  version: 1,
  step_label: "Iteration",
  steps,
  metrics: [
    { name: "Validation loss", unit, series: [{ name: "Validation", values }] },
  ],
});
test("history keeps exact, irregular steps, gaps and individual points", () => {
  expect(parseHistory(raw([2, 6, 40], [0.83, null, 0.4]))).toEqual(
    raw([2, 6, 40], [0.83, null, 0.4]),
  );
  expect(parseHistory(raw([7], [null])).steps).toEqual([7]);
});
test("invalid history is rejected before plotting", () => {
  for (const invalid of [
    raw([1, 1], [1, 2]),
    raw([2, 1], [1, 2]),
    raw([1, 2], [1]),
    raw([1], [Infinity]),
    raw([1], [1.2], "fraction"),
    raw([1], [-1], "percent"),
    raw([1], [0], "unspecified"),
    { ...raw([0], [0]), version: 2 },
  ])
    expect(() => parseHistory(invalid)).toThrow();
});
