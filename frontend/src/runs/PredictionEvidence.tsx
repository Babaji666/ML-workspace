import type { ComponentProps } from "react";
import { Copy, formatValue } from "./presentation";

export function PredictionSelect({
  label,
  children,
  ...props
}: ComponentProps<"select"> & { label: string }) {
  return (
    <label className="select-wrap prediction-select">
      <span>{label}</span>
      <select {...props}>{children}</select>
    </label>
  );
}

function percent(value: number) {
  if (value === 0 || value === 1) return 100 * value + "%";
  if (value < 0.0001) return "<0.01%";
  const rounded = (100 * value).toFixed(2);
  return rounded === "100.00" ? ">99.99%" : rounded + "%";
}

export function RecordedProbabilities({
  rows,
  columns,
  kind = "Recorded",
}: {
  rows: { label: number | string; values: readonly (number | null)[] }[];
  columns: readonly string[];
  kind?: "Recorded" | "Computed";
}) {
  return (
    <>
      <table className="rv-table probability-table">
        <caption>{kind} model probabilities</caption>
        <thead>
          <tr>
            <th scope="col">Class</th>
            {columns.map((name) => (
              <th key={name} scope="col">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              {columns.map((name, index) => {
                const value = row.values[index];
                return (
                  <td key={name}>
                    {value === null ? (
                      "Unrecorded"
                    ) : (
                      <div className="probability-value">
                        <span>{percent(value)}</span>
                        <span aria-hidden="true" className="probability-track">
                          <span
                            data-side={index}
                            style={{ width: 100 * value + "%" }}
                          />
                        </span>
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.some((row) => row.values.some((value) => value !== null)) && (
        <>
          <p className="rv-sub">
            These probabilities are not necessarily calibrated confidence.
          </p>
          <details className="prediction-disclosure">
            <summary>Exact probabilities</summary>
            <ExactProbabilities
              rows={rows}
              columns={columns}
              title={"Exact " + kind.toLowerCase() + " probabilities"}
            />
            <Copy
              name={
                kind === "Recorded"
                  ? "Copy exact probabilities"
                  : "Copy exact computed probabilities"
              }
              text={
                "[\n" +
                rows
                  .map((row) => {
                    const entries = columns.map(
                      (name, index) =>
                        JSON.stringify(name) +
                        ": " +
                        formatValue(row.values[index] ?? null),
                    );
                    return (
                      '  {"class": ' +
                      JSON.stringify(row.label) +
                      ", " +
                      entries.join(", ") +
                      "}"
                    );
                  })
                  .join(",\n") +
                "\n]"
              }
            />
          </details>
        </>
      )}
    </>
  );
}

export function EvidenceReferences({
  entries,
}: {
  entries: { label: string; reference: string }[];
}) {
  return (
    <div className="prediction-citations">
      <details className="prediction-disclosure">
        <summary>Evidence references</summary>
        {entries.map((entry) => (
          <p key={entry.label}>
            {entry.label}{" "}
            <code className="prediction-reference">{entry.reference}</code>
          </p>
        ))}
      </details>
      <div className="rv-actions">
        {entries.map((entry) => (
          <Copy
            key={entry.reference}
            name={"Copy " + entry.label + " reference"}
            text={entry.reference}
          />
        ))}
      </div>
    </div>
  );
}

export function PredictionPager({
  offset,
  limit,
  total,
  change,
  noun,
  label = "Prediction pages",
  pagePosition,
}: {
  offset: number;
  limit: number;
  total: number | null;
  change: (offset: number) => void;
  noun: string;
  label?: string;
  pagePosition?: string;
}) {
  const canGoBack = offset > 0 && total !== null;
  const canGoForward = total !== null && offset + limit < total;
  return (
    <nav className="rv-actions" aria-label={label}>
      <button
        type="button"
        className="rv-button"
        aria-disabled={!canGoBack}
        onClick={() => {
          if (canGoBack) change(offset - limit);
        }}
      >
        Previous {noun}
      </button>
      {pagePosition && <span className="rv-sub">{pagePosition}</span>}
      <button
        type="button"
        className="rv-button"
        aria-disabled={!canGoForward}
        onClick={() => {
          if (canGoForward) change(offset + limit);
        }}
      >
        Next {noun}
      </button>
    </nav>
  );
}

type ProbabilityRows = {
  label: number | string;
  values: readonly (number | null)[];
}[];

export function ExactProbabilities({
  rows,
  columns,
  title,
}: {
  rows: ProbabilityRows;
  columns: readonly string[];
  title?: string;
}) {
  return (
    <table className="rv-table probability-table" aria-label={title}>
      <thead>
        <tr>
          <th scope="col">Class</th>
          {columns.map((name) => (
            <th key={name} scope="col">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.label}>
            <th scope="row">{row.label}</th>
            {columns.map((name, index) => (
              <td key={name}>
                {row.values[index] === null
                  ? "Unrecorded"
                  : formatValue(row.values[index])}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
