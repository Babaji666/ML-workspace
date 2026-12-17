export const MAX_BYTES = 256 * 1024;
export const MAX_ROWS = 1000;
const MAX_FIELD = 4096;
const fields = ["id", "instruction", "input", "response", "group"] as const;
type RecordField = (typeof fields)[number];
type Example = {
  id: string;
  instruction: string;
  response: string;
  input: string;
  group: string;
};
const partitions = ["train", "validation", "test"] as const;

function parseLine(line: string, number: number): Example {
  // The v1 grammar admits only a flat object with string keys and values.
  const token =
    /[ \t\r]*("(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"|[{}:,])/y;
  function next() {
    return token.exec(line)?.[1];
  }
  function invalid(): never {
    throw new Error(
      "Line " + number + " must be a flat object with unique string fields.",
    );
  }
  function readString(value: string | undefined): string {
    if (!value?.startsWith('"')) return invalid();
    const decoded: string = JSON.parse(value);
    if (/[\uD800-\uDFFF]/u.test(decoded) || decoded.length > MAX_FIELD)
      return invalid();
    return decoded;
  }
  const record = new Map<RecordField, string>();
  if (next() !== "{") return invalid();
  for (;;) {
    const key = readString(next());
    if (
      !fields.includes(key as RecordField) ||
      record.has(key as RecordField) ||
      next() !== ":"
    )
      return invalid();
    record.set(key as RecordField, readString(next()).trim().normalize("NFC"));
    const delimiter = next();
    if (delimiter === "}") break;
    if (delimiter !== ",") return invalid();
  }
  if (!/^[ \t\r]*$/.test(line.slice(token.lastIndex))) return invalid();
  const id = record.get("id");
  const instruction = record.get("instruction");
  const response = record.get("response");
  if (
    !id ||
    !instruction ||
    !response ||
    (record.has("group") && !record.get("group"))
  )
    return invalid();
  return {
    id,
    instruction,
    response,
    input: record.get("input") ?? "",
    group: record.get("group") ?? "",
  };
}

async function sha256(value: Uint8Array<ArrayBuffer> | string) {
  const bytes =
    typeof value === "string" ? new TextEncoder().encode(value) : value;
  return Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)),
    (byte) => byte.toString(16).padStart(2, "0"),
  ).join("");
}

export async function splitPreview(
  bytes: Uint8Array<ArrayBuffer>,
  seed: number,
) {
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xffffffff)
    throw new Error("Use a 32-bit unsigned split seed.");
  if (!bytes.length || bytes.length > MAX_BYTES)
    throw new Error("Choose a nonempty JSONL file of at most 256 KiB.");
  const snapshot = bytes.slice();
  let source: string;
  try {
    source = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
      snapshot,
    );
  } catch {
    throw new Error("The dataset must contain valid UTF-8.");
  }
  const lines = source.replace(/\r?\n$/, "").split(/\r?\n/);
  if (lines.length > MAX_ROWS)
    throw new Error("The dataset may contain at most 1,000 records.");
  const records = lines.map((line, i) => parseLine(line, i + 1));
  records.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));

  const ids = new Set<string>();
  const prompts = new Map<string, Example>();
  const groups = new Map<string, string>();
  const parent = new Map<string, string>();
  const root = (id: string) => {
    while (parent.has(id)) id = parent.get(id)!;
    return id;
  };
  function union(a: string, b: string) {
    const left = root(a);
    const right = root(b);
    if (left !== right)
      parent.set(left < right ? right : left, left < right ? left : right);
  }
  for (const example of records) {
    if (ids.has(example.id)) throw new Error("Duplicate example ID.");
    ids.add(example.id);
    const prompt = JSON.stringify([example.instruction, example.input]);
    const previous = prompts.get(prompt);
    if (previous) {
      if (previous.response !== example.response)
        throw new Error("Conflicting responses for the same prompt.");
      union(example.id, previous.id);
    } else {
      prompts.set(prompt, example);
    }
    if (example.group) {
      const previousGroup = groups.get(example.group);
      if (previousGroup) union(example.id, previousGroup);
      else groups.set(example.group, example.id);
    }
  }
  const members = new Map<string, string[]>();
  for (const item of records) {
    const key = root(item.id);
    const group = members.get(key) ?? [];
    group.push(item.id);
    members.set(key, group);
  }
  const membership = {
    train: [] as string[],
    validation: [] as string[],
    test: [] as string[],
  };
  const components = [...members.values()];
  const assignments = await Promise.all(
    components.map(async (group) => {
      const digest = await sha256(
        JSON.stringify(["group-hash-v1", seed, group]),
      );
      const bucket = Number.parseInt(digest.slice(0, 8), 16) / 0x100000000;
      return bucket < 0.6 ? "train" : bucket < 0.8 ? "validation" : "test";
    }),
  );
  components.forEach((group, i) => membership[assignments[i]].push(...group));
  partitions.forEach((partition) => membership[partition].sort());
  const rawDigest = await sha256(snapshot);
  const logicalDigest = await sha256(
    JSON.stringify(["instruction-v1", records]),
  );
  const membershipDigest = await sha256(
    JSON.stringify(["group-hash-v1", seed, components, membership]),
  );
  const receipt = await sha256(
    JSON.stringify([
      "split-receipt-v1",
      rawDigest,
      logicalDigest,
      membershipDigest,
    ]),
  );
  return {
    rawDigest,
    logicalDigest,
    membershipDigest,
    receipt,
    components,
    membership,
    empty: partitions.filter((partition) => !membership[partition].length),
  };
}

export type LocalIdentity = {
  identifier: string;
  revision: string;
  files: readonly { role: string; sha256: string; bytes: number }[];
};
export type Projection = {
  name: string;
  baseTensor: string;
  adapterTensor: string;
  shape?: readonly [number, number];
};

export function loraParameters(
  rank: number,
  alpha: number,
  dropout: number,
  targets: readonly string[],
  catalog: readonly Projection[],
) {
  if (!Number.isInteger(rank) || rank < 1 || rank > 256)
    throw new Error("Rank must be an integer from 1 to 256.");
  if (!Number.isFinite(alpha) || alpha <= 0 || alpha > 1024)
    throw new Error("Alpha must be greater than 0 and at most 1024.");
  const scaling = alpha / rank;
  if (scaling === 0)
    throw new Error("Alpha is too small for nonzero LoRA scaling.");
  if (!Number.isFinite(dropout) || dropout < 0 || dropout >= 1)
    throw new Error("Dropout must be at least 0 and less than 1.");
  if (!targets.length || new Set(targets).size !== targets.length)
    throw new Error("Select unique target modules.");
  const seen = new Map<string, Projection["shape"]>();
  let total = 0;
  let unknown = false;
  for (const name of targets) {
    const matches = catalog.filter((module) => module.name === name);
    if (matches.length !== 1)
      throw new Error("Target module is missing or ambiguous.");
    const { adapterTensor, shape } = matches[0];
    if (!adapterTensor)
      throw new Error("Target module has no adapter tensor identity.");
    if (
      shape &&
      shape.some((width) => !Number.isSafeInteger(width) || width < rank)
    )
      throw new Error(
        "Rank exceeds a target dimension or the shape is invalid.",
      );
    if (seen.has(adapterTensor)) {
      const prior = seen.get(adapterTensor);
      if (prior && shape && (prior[0] !== shape[0] || prior[1] !== shape[1]))
        throw new Error("Shared adapter tensor has conflicting shapes.");
      // Keep known dimensions for checking subsequent aliases.
      if (!prior && shape) seen.set(adapterTensor, shape);
    } else {
      seen.set(adapterTensor, shape);
      if (shape) total += rank * (shape[0] + shape[1]);
    }
    if (!shape) unknown = true;
  }
  if (!Number.isSafeInteger(total))
    throw new Error("Parameter count exceeds safe integer precision.");
  return { trainable: unknown ? null : total, scaling };
}
