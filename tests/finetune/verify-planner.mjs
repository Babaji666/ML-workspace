import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  loraParameters,
  splitPreview,
} from "../../frontend/finetune-preview/plan.ts";

const vectors = JSON.parse(
  readFileSync(new URL("./planner-v1.json", import.meta.url), "utf8"),
);
for (const [index, source] of vectors.sources.entries()) {
  assert.deepEqual(
    await splitPreview(new TextEncoder().encode(source), vectors.seed),
    vectors.expected[index],
  );
}
assert.deepEqual(loraParameters(...vectors.config), vectors.parameters);
console.log(
  "Stage 11A planner matches both frozen source vectors and LoRA counts.",
);
