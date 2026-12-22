import { useRef, useState } from "react";
import { useData, type Page, type Run } from "./shared";
import { label } from "./runs/presentation";

export function metricValue(
  run: Pick<Run, "metrics" | "metric_units">,
  key: string,
) {
  if (!Object.hasOwn(run.metrics, key)) return "—";
  const value = run.metrics[key];
  switch (run.metric_units?.[key]) {
    case "fraction":
      return value.toLocaleString(undefined, {
        style: "percent",
        maximumFractionDigits: 2,
      });
    case "unitless":
      return value.toFixed(3) + " (unitless)";
    default:
      return (
        (Object.is(value, -0) ? "-0" : String(value)) + " (unit unrecorded)"
      );
  }
}

export function metricSummary(
  run: Pick<Run, "metrics" | "metric_units">,
  key: string,
) {
  const value = run.metrics[key];
  const unit = run.metric_units?.[key];
  if (value === undefined) return { number: "—", note: "" };
  const scaled = unit === "fraction" ? value * 100 : value;
  const number = scaled.toLocaleString(undefined, {
    maximumSignificantDigits: 4,
    useGrouping: false,
    notation:
      Math.abs(scaled) >= 100000 || (scaled !== 0 && Math.abs(scaled) < 0.0001)
        ? "scientific"
        : "standard",
  });
  return {
    number: unit === "fraction" ? number + "%" : number,
    note:
      unit === "fraction"
        ? ""
        : unit === "unitless"
          ? "Unitless"
          : "Unit unrecorded",
  };
}

export function MetricSummary({
  run,
  name,
}: {
  run: Pick<Run, "metrics" | "metric_units">;
  name: string;
}) {
  const { number, note } = metricSummary(run, name);
  return (
    <>
      <strong>{number}</strong>
      {note && <small>{note}</small>}
    </>
  );
}

export function ExplorerMetric({
  run,
  name,
}: {
  run: Pick<Run, "metrics" | "metric_units">;
  name: string;
}) {
  const exact = metricValue(run, name);
  if (!Object.hasOwn(run.metrics, name)) return <>—</>;
  const value = run.metrics[name];
  const raw = Object.is(value, -0) ? "-0" : String(value);
  const unit = run.metric_units?.[name];
  const unknown = unit !== "fraction" && unit !== "unitless";
  const short =
    unknown && raw.length > 8
      ? value.toLocaleString("en-US", {
          maximumSignificantDigits: 4,
          notation:
            Math.abs(value) < 0.0001 || Math.abs(value) >= 1000000
              ? "scientific"
              : "standard",
          useGrouping: false,
        })
      : raw;
  const display = unknown ? short : exact;
  const label = unknown ? (
    <>
      {" "}
      <small>(unit unrecorded)</small>
    </>
  ) : null;
  if (display === raw)
    return (
      <>
        <span className="metric-number">{display}</span>
        {label}
      </>
    );
  return (
    <details className="metric-disclosure">
      <summary>
        <span className="metric-number">{display}</span>
        {label}
      </summary>
      <span>Exact value </span>
      <code>{raw}</code>
    </details>
  );
}

export function useColumns() {
  const workspace = useData<{
    preference_scope: string;
    default_metric: string | null;
  }>("/workspace");
  const key =
    workspace.data &&
    "mlw.metric-columns.v1." + workspace.data.preference_scope;
  const [override, setOverride] = useState<{
    key: string;
    values: string[] | null;
  }>();
  let saved: string[] | null = null;
  try {
    const value = key && JSON.parse(localStorage.getItem(key) ?? "null");
    if (
      Array.isArray(value) &&
      value.length <= 3 &&
      value.every((v) => typeof v === "string")
    )
      saved = value;
  } catch {
    /* Browser storage can be unavailable. */
  }
  if (key && override?.key === key) saved = override.values;
  const columns =
    saved ??
    (workspace.data?.default_metric ? [workspace.data.default_metric] : []);
  function save(values: string[] | null) {
    if (!key) return;
    setOverride({ key, values });
    try {
      if (values === null) localStorage.removeItem(key);
      else localStorage.setItem(key, JSON.stringify(values));
    } catch {
      /* Session state still works. */
    }
  }
  return { columns, save, ready: Boolean(key) };
}

export function MetricColumns({
  columns,
  save,
  experiment,
}: {
  columns: string[];
  save: (values: string[] | null) => void;
  experiment: string | null;
}) {
  const [open, setOpen] = useState(false),
    [offset, setOffset] = useState(0);
  const toggle = useRef<HTMLButtonElement>(null);
  const params = new URLSearchParams({ offset: String(offset), limit: "20" });
  if (experiment) params.set("experiment_id", experiment);
  const catalog = useData<Page<{ name: string }>>(
    open ? "/metric-keys?" + params : null,
  );
  const options = [
    ...new Set([...columns, ...(catalog.data?.items ?? []).map((r) => r.name)]),
  ];
  return (
    <div className="metric-columns">
      <button
        className="button compact"
        ref={toggle}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        Metric columns
      </button>
      {open && (
        <fieldset
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              toggle.current?.focus();
              setOpen(false);
            }
          }}
        >
          <legend>Select up to three recorded metrics</legend>
          <p>
            Units follow each run’s recorded evaluation. Open Compare to check
            compatibility.
          </p>
          {options.map((name) => (
            <label key={name} title={name}>
              <input
                type="checkbox"
                checked={columns.includes(name)}
                disabled={!columns.includes(name) && columns.length === 3}
                onChange={() =>
                  save(
                    columns.includes(name)
                      ? columns.filter((k) => k !== name)
                      : [...columns, name],
                  )
                }
              />
              {label(name)}
            </label>
          ))}
          {catalog.error ? (
            <button onClick={catalog.retry}>Retry metric list</button>
          ) : !catalog.data ? (
            <p role="status">Loading metrics…</p>
          ) : null}
          {offset > 0 && (
            <button onClick={() => setOffset(offset - 20)}>
              Previous metrics
            </button>
          )}
          {catalog.data && offset + 20 < catalog.data.total && (
            <button onClick={() => setOffset(offset + 20)}>More metrics</button>
          )}
          <button onClick={() => save(null)}>Reset columns</button>
          <button
            onClick={() => {
              toggle.current?.focus();
              setOpen(false);
            }}
          >
            Close columns
          </button>
        </fieldset>
      )}
    </div>
  );
}
