export type Unit = "fraction" | "percent" | "number";
export type Series = { name: string; values: (number | null)[] };
export type Measurement = { name: string; unit: Unit; series: Series[] };
export type History = {
  version: 1;
  step_label: string;
  steps: number[];
  metrics: Measurement[];
};
export const historyFile = "metric-history.json";
export const maxHistoryBytes = 1024 * 1024;

function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== "object" || Array.isArray(value))
    throw Error("Expected an object.");
  return value as Record<string, unknown>;
}
function name(value: unknown, field: string): string {
  if (typeof value !== "string" || !value.trim() || value.trim().length > 100)
    throw Error("Invalid " + field + " name.");
  return value.trim();
}
function namedItems<T extends { name: string }>(
  raw: unknown,
  max: number,
  field: string,
  parse: (v: Record<string, unknown>) => T,
): T[] {
  if (!Array.isArray(raw) || !raw.length || raw.length > max)
    throw Error("Expected between 1 and " + max + " " + field + ".");
  const items = raw.map((v) => parse(object(v)));
  if (new Set(items.map((v) => v.name)).size !== items.length)
    throw Error("Duplicate names in " + field + ".");
  return items;
}
export function parseHistory(raw: unknown): History {
  const data = object(raw);
  if (data.version !== 1) throw Error("Unsupported training history version.");
  const step_label = name(data.step_label, "step");
  if (
    !Array.isArray(data.steps) ||
    !data.steps.length ||
    data.steps.length > 5000
  )
    throw Error("Expected 1 to 5,000 recorded steps.");
  const steps: number[] = [];
  for (const v of data.steps) {
    if (
      !Number.isSafeInteger(v) ||
      v < 0 ||
      (steps.length && v <= steps[steps.length - 1])
    )
      throw Error(
        "Recorded steps must be increasing, nonnegative whole numbers.",
      );
    steps.push(v);
  }
  const metrics = namedItems(data.metrics, 12, "metrics", (m) => {
    const metricName = name(m.name, "metric");
    const unit = m.unit;
    if (unit !== "fraction" && unit !== "percent" && unit !== "number")
      throw Error("Unknown unit for " + metricName + ".");
    const series = namedItems(m.series, 8, "series", (s) => {
      const seriesName = name(s.name, "series");
      if (!Array.isArray(s.values) || s.values.length !== steps.length)
        throw Error(seriesName + " needs one entry per recorded step.");
      const values = s.values.map((v: unknown) => {
        if (v === null) return null;
        if (typeof v !== "number" || !Number.isFinite(v))
          throw Error(
            "Expected a finite number or null in " + seriesName + ".",
          );
        if (
          (unit === "fraction" && (v < 0 || v > 1)) ||
          (unit === "percent" && (v < 0 || v > 100))
        )
          throw Error(
            metricName + " contains a score outside its declared scale.",
          );
        return v;
      });
      return { name: seriesName, values };
    });
    return { name: metricName, unit: unit as Unit, series };
  });
  return { version: 1, step_label, steps, metrics };
}
export const unitValue = (v: number | null, unit: Unit) =>
  v === null
    ? "Not recorded"
    : new Intl.NumberFormat(undefined, { maximumSignificantDigits: 6 }).format(
        v,
      ) + (unit === "percent" ? "%" : "");
