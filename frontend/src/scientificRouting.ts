export const scienceQuestions = [
  "Can these runs be compared?",
  "Can these validation scores be pooled?",
  "Are these validation protocols equivalent?",
  "Can permutation importance establish the outcome of retraining?",
] as const;

const runId = /^[a-f0-9]{32}$/i;
const pastedPair =
  /^(?:can the validation scores of runs ([a-f0-9]{32}) and ([a-f0-9]{32}) be pooled|can these validation scores be pooled for ([a-f0-9]{32}) and ([a-f0-9]{32}))$/i;
const pairComparison =
  /^(?:can i )?compare(?: runs)? ([a-f0-9]{32}) (?:and|with) ([a-f0-9]{32})$/i;

function normalized(question: string) {
  return question.trim().replace(/\s+/g, " ").replace(/\?$/, "").toLowerCase();
}

export function legacyPair(question: string) {
  return pairComparison.exec(normalized(question))?.slice(1);
}

export function needsPacket(question: string) {
  return (
    !legacyPair(question) &&
    (scienceQuestions.some(
      (item) => normalized(item) === normalized(question),
    ) ||
      /\b(?:pool\w*|permutation|retrain\w*|equivalen\w*|[a-f\d]{32}|compare runs|not\b.*\bcompar\w*)\b/i.test(
        question,
      ))
  );
}

export function scientificScope(question: string, params: URLSearchParams) {
  const query = normalized(question);
  const pair = pastedPair.exec(query)?.slice(1).filter(Boolean);
  const operation = pair
    ? scienceQuestions[1]
    : scienceQuestions.find((item) => normalized(item) === query);
  if (!operation) return;

  const fields = ["runA", "runB", "left", "right", "run"] as const;
  const values = fields.map((field) => params.get(field)?.toLowerCase() || "");
  const [first, second, left, right, run] = values;
  const count = operation === scienceQuestions[3] ? 1 : 2;
  const explicit = [first, second].filter(Boolean);
  const contextual = [left || run, right].filter(Boolean);
  const runs = pair || (explicit.length ? explicit : contextual);
  if (
    ["entityId", "entityName", "dataset", "snapshot", "model"].some((key) =>
      params.has(key),
    ) ||
    fields.some((field) => params.getAll(field).length > 1) ||
    (second && !first) ||
    (right && !left) ||
    (run && (left || right)) ||
    runs.length !== count ||
    new Set(runs).size !== count ||
    runs.some((id) => !runId.test(id)) ||
    [explicit, contextual].some(
      (scope) =>
        scope.length &&
        (scope.length !== count ||
          scope.some((id, index) => id !== runs[index])),
    )
  )
    return { error: "Choose the exact run scope for this question." } as const;
  return { fact: operation, runs };
}
