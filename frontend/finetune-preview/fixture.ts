import type { PreviewFixture } from "./preview";

const identity = { identifier: "Synthetic", revision: "fixture-v1", files: [] };
export const projections = [
  {
    name: "query",
    baseTensor: "shared",
    adapterTensor: "query",
    shape: [16, 32],
  },
  { name: "key", baseTensor: "shared", adapterTensor: "key", shape: [16, 32] },
  {
    name: "alias",
    baseTensor: "shared",
    adapterTensor: "query",
    shape: [16, 32],
  },
  { name: "unknown", baseTensor: "unknown", adapterTensor: "unknown" },
] as const;
export const fixture: PreviewFixture = {
  base: identity,
  tokenizer: identity,
  projections,
  history: {
    version: 1,
    step_label: "Optimizer step",
    steps: [1, 2],
    metrics: [
      {
        name: "Simulated loss",
        unit: "number",
        series: [
          { name: "Training", values: [1.25, 0.75] },
          { name: "Validation", values: [null, 1.5] },
        ],
      },
    ],
  },
};
