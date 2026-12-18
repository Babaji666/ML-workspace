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
