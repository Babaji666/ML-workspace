import { useEffect, useState } from "react";
import { apiRun, Card, Copy, Fields, Notice, useRecord } from "./presentation";

type Row = {
  row_index: number;
  observed: number;
  predicted: number;
  reference: string;
};
type RowDetail = Row & {
  labels: number[];
  features: Record<string, string>;
  probabilities: number[] | null;
};
type ClassMetric = {
  label: number;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  support: number;
};
type Summary = {
  labels: number[];
  matrix: number[][];
  classes: ClassMetric[];
  accuracy: number;
  macro_f1: number;
  row_count: number;
};
type Result =
  | { available: false; reason: string }
  | {
      available: true;
      summary: Summary;
      items: Row[];
      total: number;
      offset: number;
      limit: number;
    };
const metric = (value: number | null) =>
  value === null ? "Undefined" : value.toFixed(3);

function Inspection({ path, index }: { path: string; index: number }) {
  const { data, error, retry } = useRecord<RowDetail>(path + "/" + index);
  return (
    <Card title={"Validation row " + index}>
      {data ? (
        <>
          <p>
            Observed class {data.observed} · Predicted class {data.predicted}
          </p>
          <h3>Recorded probabilities</h3>
          {data.probabilities ? (
            <dl className="rv-fields">
              {data.labels.map((label, i) => (
                <div key={label}>
                  <dt>Class {label}</dt>
                  <dd>{String(data.probabilities![i])}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p>Probabilities were not recorded.</p>
          )}
          <h3>Snapshot features</h3>
          <Fields values={data.features} />
          <h3>Evidence reference</h3>
          <code className="prediction-reference">{data.reference}</code>{" "}
          <Copy text={data.reference} name="Copy reference" />
        </>
      ) : (
        <Notice
          text={error || "Loading validation row…"}
          retry={error ? retry : undefined}
        />
      )}
    </Card>
  );
}

export function Predictions({ id }: { id: string }) {
  const path = apiRun(id) + "/predictions";
  const [offset, setOffset] = useState(0),
    [outcome, setOutcome] = useState("all");
  const [cell, setCell] = useState<[number, number] | null>(null),
    [index, setIndex] = useState<number | null>(null);
  const query = new URLSearchParams({
    limit: "10",
    offset: String(offset),
    outcome,
  });
  if (cell) {
    query.set("actual", String(cell[0]));
    query.set("predicted", String(cell[1]));
  }
  const { data, error, retry } = useRecord<Result>(path + "?" + query);
  const reset = () => {
    setOffset(0);
    setIndex(null);
  };
  // Keep the filter controls mounted while reading the next page for this run.
  // Row values always come from the current request.
  const [previousSummary, setPreviousSummary] = useState<Summary>();
  useEffect(() => {
    if (error || (data && !data.available)) setPreviousSummary(undefined);
    else if (data?.available) setPreviousSummary(data.summary);
  }, [data, error]);
  const summary = data?.available ? data.summary : previousSummary;
  if (error || (!data && !summary))
    return (
      <Notice
        text={error || "Loading validation predictions…"}
        retry={error ? retry : undefined}
      />
    );
  if (data && !data.available)
    return (
      <Card title="Prediction evidence">
        <Notice text={data.reason} />
      </Card>
    );
  if (!summary) return null;
  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const limit = data?.limit ?? 10;
  return (
    <>
      <Card title="Confusion matrix">
        <p className="rv-sub">
          {summary.row_count} recorded validation rows · Accuracy{" "}
          {(100 * summary.accuracy).toFixed(2)}% · Macro-F1{" "}
          {metric(summary.macro_f1)}
        </p>
        <p>Choose a cell to filter the prediction table.</p>
        <div className="prediction-scroll">
          <table className="rv-table">
            <caption>
              Actual classes in rows, predicted classes in columns
            </caption>
            <thead>
              <tr>
                <th scope="col">Actual class</th>
                {summary.labels.map((label) => (
                  <th scope="col" key={label}>
                    Predicted {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.labels.map((actual, i) => (
                <tr key={actual}>
                  <th scope="row">{actual}</th>
                  {summary.labels.map((predicted, j) => (
                    <td key={predicted}>
                      <button
                        className="rv-button prediction-cell"
                        type="button"
                        aria-label={`Actual ${actual}, predicted ${predicted}: ${summary.matrix[i][j]}`}
                        aria-pressed={
                          cell?.[0] === actual && cell[1] === predicted
                        }
                        onClick={() => {
                          reset();
                          setCell([actual, predicted]);
                        }}
                      >
                        {summary.matrix[i][j]}
                      </button>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <Card title="Per-class metrics">
        <div className="prediction-scroll">
          <table aria-label="Per-class metrics" className="rv-table">
            <thead>
              <tr>
                {["Class", "Precision", "Recall", "F1", "Support"].map((h) => (
                  <th scope="col" key={h}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {summary.classes.map((c) => (
                <tr key={c.label}>
                  <th scope="row">{c.label}</th>
                  <td>{metric(c.precision)}</td>
                  <td>{metric(c.recall)}</td>
                  <td>{metric(c.f1)}</td>
                  <td>{c.support}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <Card title="Validation predictions">
        <div className="rv-actions">
          <label>
            Prediction outcome{" "}
            <select
              value={outcome}
              onChange={(e) => {
                reset();
                setOutcome(e.target.value);
              }}
            >
              <option value="all">All predictions</option>
              <option value="correct">Correct</option>
              <option value="incorrect">Incorrect</option>
            </select>
          </label>
          {cell && (
            <button
              className="rv-button"
              type="button"
              onClick={() => {
                reset();
                setCell(null);
              }}
            >
              Clear cell filter
            </button>
          )}
        </div>
        <p role="status">
          {cell ? `Actual ${cell[0]}, predicted ${cell[1]} · ` : ""}
          {!data
            ? "Loading validation predictions…"
            : total
              ? `Showing ${offset + 1}–${Math.min(total, offset + limit)} of ${total} validation rows.`
              : "No validation rows match these filters."}
        </p>
        <div className="prediction-scroll">
          <table className="rv-table" aria-label="Validation predictions">
            <thead>
              <tr>
                {["Snapshot row", "Actual", "Predicted", "Inspection"].map(
                  (h) => (
                    <th key={h} scope="col">
                      {h}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr key={row.row_index}>
                  <th scope="row">{row.row_index}</th>
                  <td>{row.observed}</td>
                  <td>{row.predicted}</td>
                  <td>
                    <button
                      className="rv-button"
                      aria-label={"Inspect row " + row.row_index}
                      aria-pressed={row.row_index === index}
                      onClick={() => setIndex(row.row_index)}
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="rv-actions">
          <button
            className="rv-button"
            disabled={offset === 0}
            onClick={() => {
              setIndex(null);
              setOffset(offset - limit);
            }}
          >
            Previous page
          </button>
          <button
            className="rv-button"
            disabled={!data || offset + limit >= total}
            onClick={() => {
              setIndex(null);
              setOffset(offset + limit);
            }}
          >
            Next page
          </button>
        </div>
      </Card>
      {index !== null && <Inspection path={path} index={index} />}
    </>
  );
}
