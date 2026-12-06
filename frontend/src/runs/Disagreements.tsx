import { useState } from "react";
import { Card, Copy, Fields, Notice, useRecord } from "./presentation";
type Side = { predicted: number; reference: string };
type Row = {
  row_index: number;
  observed: number;
  left: Side;
  right: Side;
  outcome: string;
};
type Absent =
  | { state: "unavailable"; missing: string[] }
  | { state: "incompatible"; reasons: string[] };
type Page =
  | Absent
  | {
      state: "available";
      summary: Record<string, number>;
      items: Row[];
      total: number;
    };
type Detail =
  | Absent
  | ({
      state: "available";
      features: Record<string, string>;
      probabilities: {
        label: number;
        left: number | null;
        right: number | null;
      }[];
    } & Row);
const names: Record<string, string> = {
  both_correct: "Both correct",
  left_only_correct: "Baseline only correct",
  right_only_correct: "Candidate only correct",
  both_incorrect: "Both incorrect",
};
function reason(d: Absent) {
  return d.state === "incompatible"
    ? d.reasons.join(" ")
    : "Validation predictions were not recorded for: " +
        d.missing
          .map((s) => (s === "left" ? "baseline" : "candidate"))
          .join(", ");
}
function Inspector({ url }: { url: string }) {
  const { data, error, retry } = useRecord<Detail>(url);
  if (!data)
    return (
      <Notice
        text={error || "Loading paired evidence…"}
        retry={error ? retry : undefined}
      />
    );
  if (data.state !== "available") return <Notice text={reason(data)} />;
  return (
    <Card title={"Validation row " + data.row_index}>
      <p>
        Observed class {data.observed} · {names[data.outcome]}
      </p>
      <table className="rv-table">
        <caption>Recorded model probabilities</caption>
        <thead>
          <tr>
            {["Class", "Baseline", "Candidate"].map((h) => (
              <th scope="col" key={h}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.probabilities.map((p) => (
            <tr key={p.label}>
              <th scope="row">{p.label}</th>
              {[p.left, p.right].map((v, i) => (
                <td key={i}>
                  {v === null ? "Unrecorded" : (100 * v).toFixed(2) + "%"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <details>
        <summary>Exact probabilities and evidence references</summary>
        <pre style={{ whiteSpace: "pre-wrap" }}>
          {JSON.stringify(data.probabilities, null, 2)}
        </pre>
        {(
          [
            ["Baseline", data.left],
            ["Candidate", data.right],
          ] as const
        ).map(([s, v]) => (
          <p key={s}>
            {s} <code>{v.reference}</code>{" "}
            <Copy name={"Copy " + s + " reference"} text={v.reference} />
          </p>
        ))}
      </details>
      <h3>Shared snapshot features</h3>
      <Fields values={data.features} />
    </Card>
  );
}
export function Disagreements({
  left,
  right,
  baseline,
  candidate,
}: {
  left: string;
  right: string;
  baseline: string;
  candidate: string;
}) {
  const [open, setOpen] = useState(false),
    [match, setMatch] = useState("different"),
    [outcome, setOutcome] = useState("all"),
    [offset, setOffset] = useState(0),
    [row, setRow] = useState<number | null>(null);
  const pair = new URLSearchParams({ left, right }).toString(),
    path = "/comparisons/predictions";
  const { data, error, retry } = useRecord<Page>(
    open
      ? path +
          "?" +
          pair +
          "&" +
          new URLSearchParams({
            label_match: match,
            outcome,
            offset: String(offset),
            limit: "10",
          })
      : "",
  );
  function reset() {
    setRow(null);
    setOffset(0);
  }
  return (
    <section className="panel rv-card">
      <button
        className="chart-disclosure"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        Prediction disagreements
      </button>
      {open && (
        <>
          <p>
            Baseline · {baseline} ｜ Candidate · {candidate}
          </p>
          <div className="rv-actions">
            <label>
              Predicted labels{" "}
              <select
                value={match}
                onChange={(e) => {
                  reset();
                  setMatch(e.target.value);
                }}
              >
                {["different", "same", "all"].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            <label>
              Correctness{" "}
              <select
                value={outcome}
                onChange={(e) => {
                  reset();
                  setOutcome(e.target.value);
                }}
              >
                <option value="all">All outcomes</option>
                {Object.entries(names).map(([v, n]) => (
                  <option key={v} value={v}>
                    {n}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {!data ? (
            <Notice
              text={error || "Loading paired predictions…"}
              retry={error ? retry : undefined}
            />
          ) : data.state !== "available" ? (
            <Notice text={reason(data)} />
          ) : (
            <>
              <h3>
                {data.summary.different_predicted_labels} of{" "}
                {data.summary.validation_rows} validation rows had different
                predicted labels
              </h3>
              <p>
                {Object.entries(names)
                  .map(([v, n]) => n + " " + data.summary[v])
                  .join(" · ")}
              </p>
              <p role="status">
                {data.total
                  ? `Showing ${offset + 1}–${Math.min(offset + 10, data.total)} of ${data.total} matching rows.`
                  : "No rows match these filters."}
              </p>
              <ul className="rv-files">
                {data.items.map((r) => (
                  <li key={r.row_index}>
                    <div>
                      <strong>
                        Row {r.row_index} · {names[r.outcome]}
                      </strong>
                      <p>
                        Observed {r.observed} · Baseline {r.left.predicted} ·
                        Candidate {r.right.predicted}
                      </p>
                    </div>
                    <button
                      className="rv-button"
                      aria-pressed={row === r.row_index}
                      onClick={() =>
                        setRow(row === r.row_index ? null : r.row_index)
                      }
                    >
                      Inspect row {r.row_index}
                    </button>
                  </li>
                ))}
              </ul>
              <div className="rv-actions">
                <button
                  className="rv-button"
                  disabled={!offset}
                  onClick={() => {
                    setRow(null);
                    setOffset(offset - 10);
                  }}
                >
                  Previous rows
                </button>
                <button
                  className="rv-button"
                  disabled={offset + 10 >= data.total}
                  onClick={() => {
                    setRow(null);
                    setOffset(offset + 10);
                  }}
                >
                  Next rows
                </button>
              </div>
              {row !== null && (
                <Inspector url={path + "/" + row + "?" + pair} />
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
