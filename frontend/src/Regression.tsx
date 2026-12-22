import { useState } from "react";
import { useData, ErrorBox } from "./shared";
import { Fields, Card, score, runTab } from "./runs/presentation";

type Row = {
  index: number;
  observed: number;
  predicted: number;
  residual: number;
};
type Metrics = Record<string, number | null>;
export type Regression = {
  task: "regression";
  numerical_export_digest?: string;
  run_id: string;
  recipe: string;
  target: string;
  features: string[];
  metrics: Metrics;
  baseline: { mean: number; metrics: Metrics };
  split: Record<string, number[]>;
  predictions: Row[];
  inspection?: { index: number; values: number[] };
  history?: never;
};
const path = (id: string) =>
  "/studio/jobs/" + encodeURIComponent(id) + "/evaluation";
function compact(v: number) {
  return String(Number(v.toPrecision(4)));
}

function Scatter({
  rows,
  residual = false,
}: {
  rows: Row[];
  residual?: boolean;
}) {
  const xs = rows.map((r) => r.predicted),
    ys = rows.map((r) => (residual ? r.residual : r.observed));
  const low = Math.min(...xs, ...(residual ? [] : ys)),
    high = Math.max(...xs, ...(residual ? [] : ys));
  const bottom = residual ? Math.min(0, ...ys) : low,
    top = residual ? Math.max(0, ...ys) : high;
  const x = (v: number) =>
    high === low ? 224 : 68 + (312 * (v - low)) / (high - low);
  const y = (v: number) =>
    top === bottom ? 103 : 178 - (150 * (v - bottom)) / (top - bottom);
  const title = residual ? "Residual vs predicted" : "Observed vs predicted";
  return (
    <figure style={{ margin: "1rem 0" }}>
      <figcaption>{title}</figcaption>
      <svg
        role="img"
        aria-label={
          title + ". Exact values in recorded validation predictions."
        }
        style={{
          width: "100%",
          maxWidth: 560,
          display: "block",
          margin: "auto",
        }}
        viewBox="0 0 406 226"
      >
        <path
          d="M68 28V178H380"
          stroke="currentColor"
          fill="none"
          opacity=".5"
        />
        <line
          x1={68}
          x2={380}
          y1={residual ? y(0) : 178}
          y2={residual ? y(0) : 28}
          stroke="currentColor"
          strokeDasharray="5 4"
        />
        <g fontSize="12" fill="currentColor">
          <text x={62} y={y(top) + 4} textAnchor="end">
            {compact(top)}
          </text>
          {top !== bottom && (
            <text x={62} y={182} textAnchor="end">
              {compact(bottom)}
            </text>
          )}
          <text x={x(low)} y={196} textAnchor="middle">
            {compact(low)}
          </text>
          {low !== high && (
            <text x={380} y={196} textAnchor="middle">
              {compact(high)}
            </text>
          )}
          <text x={224} y={218} textAnchor="middle">
            Predicted
          </text>
        </g>
        {rows.map((r, i) => (
          <circle
            key={r.index}
            cx={x(xs[i])}
            cy={y(ys[i])}
            r="3"
            fill="var(--accent, currentColor)"
            opacity=".75"
          >
            <title>
              Row {r.index + 1} · {xs[i]} / {ys[i]}
            </title>
          </circle>
        ))}
      </svg>
      <small>
        {residual
          ? "Observed − predicted. Above zero means underprediction."
          : "The dashed line represents a perfect prediction."}
      </small>
    </figure>
  );
}

function Inspect({ run, index }: { run: string; index: number }) {
  const data = useData<Regression>(path(run) + "?row_index=" + index);
  if (data.error) return <ErrorBox message={data.error} onRetry={data.retry} />;
  const doc = data.data;
  if (doc?.run_id !== run || doc.inspection?.index !== index)
    return <p role="status">Verifying row…</p>;
  const values = doc.inspection.values;
  return (
    <div>
      <strong>Row {index + 1} · Numeric inputs</strong>
      <Fields
        values={Object.fromEntries(
          doc.features.map((name, i) => [name, values[i]]),
        )}
      />
    </div>
  );
}
function Rows({ doc, other }: { doc: Regression; other?: Regression }) {
  const [offset, setOffset] = useState(0),
    [largest, setLargest] = useState(false),
    [index, setIndex] = useState<number | null>(null);
  const rows = doc.predictions.map((a, i) => ({ a, b: other?.predictions[i] }));
  if (largest)
    rows.sort((l, r) => Math.abs(r.a.residual) - Math.abs(l.a.residual));
  return (
    <>
      <div className="rv-actions">
        <label>
          <input
            type="checkbox"
            checked={largest}
            onChange={(e) => {
              setLargest(e.target.checked);
              setOffset(0);
            }}
          />{" "}
          Largest absolute error {other ? "(A) " : ""}first
        </label>
        <button
          className="rv-button"
          disabled={!offset}
          onClick={() => setOffset(offset - 10)}
        >
          Previous
        </button>
        <span role="status">
          {offset + 1}–{Math.min(offset + 10, rows.length)} of {rows.length}
        </span>
        <button
          className="rv-button"
          disabled={offset + 10 >= rows.length}
          onClick={() => setOffset(offset + 10)}
        >
          Next
        </button>
      </div>
      <div
        className="rv-scroll"
        style={{ whiteSpace: "nowrap" }}
        tabIndex={0}
        role="region"
        aria-label="Recorded validation predictions"
      >
        <table className="rv-table">
          <thead>
            <tr>
              <th>Data row</th>
              <th>Observed</th>
              <th>{other ? "A · " : ""}Predicted</th>
              <th>{other ? "A · " : ""}Residual</th>
              {other && (
                <>
                  <th>B · Predicted</th>
                  <th>B · Residual</th>
                </>
              )}
            </tr>
          </thead>
          <tbody>
            {rows.slice(offset, offset + 10).map(({ a, b }) => (
              <tr key={a.index}>
                <th scope="row">
                  <button
                    className="rv-button"
                    aria-pressed={index === a.index}
                    onClick={() => setIndex(index === a.index ? null : a.index)}
                  >
                    Inspect {a.index + 1}
                  </button>
                </th>
                <td>{a.observed}</td>
                <td>{a.predicted}</td>
                <td>{a.residual}</td>
                {b && (
                  <>
                    <td>{b.predicted}</td>
                    <td>{b.residual}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {index !== null && doc.numerical_export_digest && (
        <a
          className="rv-textlink"
          href={runTab(doc.run_id, "playground", index)}
        >
          Try this row in Playground
        </a>
      )}
      {index !== null && <Inspect run={doc.run_id} index={index} />}
    </>
  );
}
export function RegressionResults({
  doc,
  open,
}: {
  doc: Regression;
  open: boolean;
}) {
  return (
    <>
      <p>Ridge regression · Target {doc.target}</p>
      <p>
        {doc.split.train.length} training · {doc.split.validation.length}{" "}
        validation · {doc.split.test.length} held out and unscored
      </p>
      <div
        className="rv-scroll"
        role="region"
        aria-label="Regression metrics"
        tabIndex={0}
      >
        <table className="rv-table">
          <thead>
            <tr>
              <th>Validation</th>
              <th>Ridge</th>
              <th>Training mean</th>
            </tr>
          </thead>
          <tbody>
            {["mae", "rmse", "r2"].map((k) => (
              <tr key={k}>
                <th scope="row">
                  {k === "r2" ? "R² ↑" : k.toUpperCase() + " ↓"}
                </th>
                {[doc.metrics, doc.baseline.metrics].map((m, i) => {
                  const v = m["validation_" + k];
                  return (
                    <td key={i}>{v === null ? "Undefined" : score(k, v)}</td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="rv-sub">
        Lower MAE and RMSE are better (target units). Higher R² is better.{" "}
        {doc.metrics.validation_r2 === null
          ? "R² is undefined for a constant validation target."
          : "Negative R² means more squared error than predicting the validation mean."}
      </p>
      <details className="prediction-disclosure">
        <summary>Exact metrics</summary>
        <Fields values={doc.metrics} />
        <strong>Training mean · {doc.baseline.mean}</strong>
        <Fields values={doc.baseline.metrics} />
      </details>
      <Scatter rows={doc.predictions} />
      <Scatter rows={doc.predictions} residual />
      <details className="prediction-disclosure" open={open}>
        <summary>Recorded validation predictions</summary>
        <Rows doc={doc} />
      </details>
    </>
  );
}

export function RegressionPair({
  left,
  right,
}: {
  left: string;
  right: string;
}) {
  const a = useData<Regression>(path(left)),
    b = useData<Regression>(path(right));
  const first = a.data,
    second = b.data;
  if (a.error || b.error)
    return <p role="alert">Paired validation rows unavailable.</p>;
  if (!first || !second) return <p role="status">Checking paired rows…</p>;
  if (
    first.task !== "regression" ||
    second.task !== "regression" ||
    first.run_id !== left ||
    second.run_id !== right ||
    first.predictions.length !== second.predictions.length ||
    first.predictions.some(
      (r, i) =>
        r.index !== second.predictions[i].index ||
        r.observed !== second.predictions[i].observed,
    )
  )
    return <p>Paired rows could not be verified.</p>;
  return (
    <Card title="Paired validation predictions">
      <Rows doc={first} other={second} />
    </Card>
  );
}
