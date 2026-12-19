import { useCallback, useEffect, useRef, useState } from "react";
import {
  apiRun,
  Card,
  Fields,
  Notice,
  rowFromQuery,
  runTab,
  useRecord,
} from "./presentation";

import { ConfusionMatrix } from "./ConfusionMatrix";
import {
  EvidenceReferences,
  PredictionPager,
  PredictionSelect,
  RecordedProbabilities,
} from "./PredictionEvidence";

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

function revealInspection(button: HTMLButtonElement) {
  button.scrollIntoView({ block: "nearest", inline: "nearest" });
}

function Inspection({
  restoreFocus,
  mayHavePlayground,
  path,
  id,
  index,
}: {
  path: string;
  id: string;
  index: number;
  restoreFocus: () => void;
  mayHavePlayground: boolean;
}) {
  const { data, error, retry } = useRecord<RowDetail>(path + "/" + index);
  return (
    <Card title={"Validation row " + index}>
      {data ? (
        <>
          <p>
            Observed class {data.observed} · Predicted class {data.predicted}
          </p>
          <RecordedProbabilities
            columns={["Probability"]}
            rows={data.labels.map((label, i) => ({
              label,
              values: [data.probabilities?.[i] ?? null],
            }))}
          />
          {mayHavePlayground ? (
            <a className="rv-textlink" href={runTab(id, "playground", index)}>
              Open this row in Model Playground
            </a>
          ) : (
            <p>Playground unavailable. No inference export is registered.</p>
          )}
          <h3>Snapshot features</h3>
          <Fields values={data.features} />
          <EvidenceReferences
            entries={[
              { label: "Validation row " + index, reference: data.reference },
            ]}
          />
        </>
      ) : (
        <Notice
          text={error || "Loading validation row…"}
          retry={
            error
              ? () => {
                  restoreFocus();
                  retry();
                }
              : undefined
          }
        />
      )}
    </Card>
  );
}

export function Predictions({
  id,
  context,
  mayHavePlayground = false,
}: {
  id: string;
  mayHavePlayground?: boolean;
  context: URLSearchParams;
}) {
  const path = apiRun(id) + "/predictions";
  const inspectTrigger = useRef<HTMLButtonElement>(null);
  const pageOffset = Number(context.get("offset"));
  const offset =
    Number.isSafeInteger(pageOffset) && pageOffset >= 0 ? pageOffset : 0;
  const outcome =
    context.get("outcome") === "correct"
      ? "correct"
      : context.get("outcome") === "incorrect"
        ? "incorrect"
        : "all";
  const actual = context.get("actual");
  const predicted = context.get("predicted");
  const cell: [number, number] | null =
    actual !== null &&
    predicted !== null &&
    [actual, predicted].every(
      (value) => /^-?\d+$/.test(value) && Number.isSafeInteger(Number(value)),
    )
      ? [Number(actual), Number(predicted)]
      : null;
  const index = rowFromQuery(context);
  const update = useCallback(
    (changes: Record<string, string | null>) => {
      const next = new URLSearchParams(location.hash.split("?")[1]);
      for (const [key, value] of Object.entries(changes)) {
        if (value === null) next.delete(key);
        else next.set(key, value);
      }
      location.hash = runTab(id, "predictions").split("?")[0] + "?" + next;
    },
    [id],
  );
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
  const tableControls = useRef<HTMLDivElement>(null);
  const selectCell = useCallback(
    ([a, p]: [number, number]) => {
      update({
        actual: String(a),
        predicted: String(p),
        offset: null,
        row: null,
      });
    },
    [update],
  );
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
          {summary.matrix.reduce((total, row, i) => total + row[i], 0)} of{" "}
          {summary.row_count} correct on recorded validation rows · Accuracy{" "}
          {(100 * summary.accuracy).toFixed(2)}% · Macro-F1{" "}
          {metric(summary.macro_f1)}
        </p>
        <details className="prediction-disclosure">
          <summary>Exact metric values</summary>
          <Fields
            values={{
              Accuracy: summary.accuracy,
              "Macro-F1": summary.macro_f1,
            }}
          />
        </details>
        <ConfusionMatrix
          labels={summary.labels}
          matrix={summary.matrix}
          selection={cell}
          select={selectCell}
        />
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
        <div className="rv-actions" ref={tableControls}>
          <PredictionSelect
            label="Prediction outcome"
            value={outcome}
            onChange={(e) => {
              update({ outcome: e.target.value, offset: null, row: null });
            }}
          >
            <option value="all">All predictions</option>
            <option value="correct">Correct</option>
            <option value="incorrect">Incorrect</option>
          </PredictionSelect>
          {cell && (
            <button
              className="rv-button"
              type="button"
              onClick={() => {
                tableControls.current?.querySelector("select")?.focus();
                update({
                  actual: null,
                  predicted: null,
                  offset: null,
                  row: null,
                });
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
          <table
            className="rv-table prediction-rows"
            aria-label="Validation predictions"
          >
            <thead>
              <tr>
                {[
                  "Snapshot row (zero-based)",
                  "Actual",
                  "Predicted",
                  "Inspect",
                ].map((h) => (
                  <th key={h} scope="col">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr
                  key={row.row_index}
                  data-inspected={row.row_index === index}
                >
                  <th scope="row">{row.row_index}</th>
                  <td>{row.observed}</td>
                  <td>{row.predicted}</td>
                  <td>
                    <button
                      className="rv-button"
                      aria-label={"Inspect row " + row.row_index}
                      onFocus={({ currentTarget }) => {
                        if (currentTarget.matches(":focus-visible"))
                          revealInspection(currentTarget);
                      }}
                      aria-pressed={row.row_index === index}
                      onClick={(event) => {
                        revealInspection(event.currentTarget);
                        inspectTrigger.current = event.currentTarget;
                        update({
                          row:
                            row.row_index === index
                              ? null
                              : String(row.row_index),
                        });
                      }}
                    >
                      {row.row_index === index ? "Inspecting" : "Inspect"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PredictionPager
          offset={offset}
          limit={limit}
          total={data ? total : null}
          noun="page"
          change={(value) => {
            update({ row: null, offset: String(value) });
          }}
        />
      </Card>
      {index !== null && (
        <Inspection
          mayHavePlayground={mayHavePlayground}
          path={path}
          id={id}
          index={index}
          restoreFocus={() => inspectTrigger.current?.focus()}
        />
      )}
    </>
  );
}
