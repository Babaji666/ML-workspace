import { useEffect, useRef, useState } from "react";
import {
  Card,
  Fields,
  Notice,
  rowFromQuery,
  runTab,
  useRecord,
} from "./presentation";
import {
  EvidenceReferences,
  PredictionPager,
  PredictionSelect,
  RecordedProbabilities,
} from "./PredictionEvidence";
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
      class_labels?: Record<string, string>;
      summary: Record<string, number>;
      items: Row[];
      total: number;
    };
type Detail =
  | Absent
  | ({
      state: "available";
      class_labels?: Record<string, string>;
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
function Inspector({
  restoreFocus,
  url,
  left,
  right,
}: {
  url: string;
  left: string;
  right: string;
  restoreFocus: () => void;
}) {
  const { data, error, retry } = useRecord<Detail>(url);
  if (!data)
    return (
      <Notice
        text={error || "Loading paired evidence…"}
        retry={
          error
            ? () => {
                restoreFocus();
                retry();
              }
            : undefined
        }
      />
    );
  if (data.state !== "available") return <Notice text={reason(data)} />;
  const label = (code: number) => data.class_labels?.[String(code)] ?? code;
  const inspectHref = (id: string) =>
    data.class_labels
      ? "#/studio?" + new URLSearchParams({ job: id })
      : runTab(id, "predictions", data.row_index);
  return (
    <Card title={"Validation row " + data.row_index}>
      <p>
        Observed class {label(data.observed)} · {names[data.outcome]}
      </p>
      <RecordedProbabilities
        columns={["Baseline", "Candidate"]}
        rows={data.probabilities.map((p) => ({
          label: label(p.label),
          values: [p.left, p.right],
        }))}
      />
      <div className="rv-actions">
        <a className="rv-textlink" href={inspectHref(left)}>
          {data.class_labels
            ? "Open baseline Studio evaluation"
            : "Inspect baseline prediction"}
        </a>
        <a className="rv-textlink" href={inspectHref(right)}>
          {data.class_labels
            ? "Open candidate Studio evaluation"
            : "Inspect candidate prediction"}
        </a>
      </div>
      <h3>Shared snapshot features</h3>
      <Fields values={data.features} />
      <EvidenceReferences
        entries={[
          { label: "Baseline", reference: data.left.reference },
          { label: "Candidate", reference: data.right.reference },
        ]}
      />
    </Card>
  );
}
export function Disagreements({
  left,
  right,
  baseline,
  candidate,
  context,
}: {
  left: string;
  right: string;
  baseline: string;
  candidate: string;
  context: URLSearchParams;
}) {
  const inspectTrigger = useRef<HTMLButtonElement>(null);
  const disclosure = useRef<HTMLButtonElement>(null);
  const open = context.get("analysis") === "predictions";
  const labelMatch = context.get("label_match");
  const match =
    labelMatch === "same" || labelMatch === "all" ? labelMatch : "different";
  const requestedOutcome = context.get("outcome");
  const outcome =
    requestedOutcome && Object.hasOwn(names, requestedOutcome)
      ? requestedOutcome
      : "all";
  const requestedOffset = Number(context.get("offset"));
  const offset =
    Number.isSafeInteger(requestedOffset) && requestedOffset >= 0
      ? requestedOffset
      : 0;
  const row = rowFromQuery(context);
  function update(changes: Record<string, string | null>) {
    const next = new URLSearchParams(location.hash.split("?")[1]);
    for (const [key, value] of Object.entries(changes)) {
      if (value === null) next.delete(key);
      else next.set(key, value);
    }
    location.hash = "/compare?" + next;
  }
  const pair = new URLSearchParams({
      left,
      right,
      include_class_labels: "true",
    }).toString(),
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
  const [lastSummary, setLastSummary] = useState<Record<string, number>>();
  useEffect(() => {
    if (error || (data && data.state !== "available"))
      setLastSummary(undefined);
    else if (data?.state === "available") setLastSummary(data.summary);
  }, [data, error]);
  const summary = data?.state === "available" ? data.summary : lastSummary;
  const available = data?.state === "available" ? data : undefined;
  return (
    <section className="panel rv-card prediction-compare">
      <h2>
        <button
          type="button"
          className="chart-disclosure"
          ref={disclosure}
          aria-expanded={open}
          onClick={() => {
            update({ analysis: open ? null : "predictions", row: null });
          }}
        >
          Prediction disagreements{" "}
          <span aria-hidden="true">{open ? "−" : "+"}</span>
        </button>
      </h2>
      {open && (
        <>
          <p className="rv-sub">
            Baseline · {baseline} ｜ Candidate · {candidate}
          </p>
          {summary && (
            <>
              <h3>
                {summary.different_predicted_labels} of{" "}
                {summary.validation_rows} validation rows had different
                predicted labels
              </h3>
              <p className="rv-sub">
                Baseline {summary.both_correct + summary.left_only_correct} of{" "}
                {summary.validation_rows} correct
                {" · "}Candidate{" "}
                {summary.both_correct + summary.right_only_correct} of{" "}
                {summary.validation_rows} correct
              </p>
              <div
                className="prediction-counts"
                role="group"
                aria-label="Correctness across all validation rows"
              >
                {Object.entries(names).map(([key, name]) => (
                  <div key={key}>
                    {name} <strong>{summary[key]}</strong>
                  </div>
                ))}
              </div>
            </>
          )}
          <div className="rv-actions">
            <PredictionSelect
              label="Predicted labels"
              value={match}
              onChange={(e) => {
                update({
                  label_match: e.target.value,
                  row: null,
                  offset: null,
                });
              }}
            >
              <option value="different">Different</option>
              <option value="same">Same</option>
              <option value="all">All labels</option>
            </PredictionSelect>
            <PredictionSelect
              label="Correctness"
              value={outcome}
              onChange={(e) => {
                update({ outcome: e.target.value, row: null, offset: null });
              }}
            >
              <option value="all">All outcomes</option>
              {Object.entries(names).map(([key, name]) => (
                <option key={key} value={key}>
                  {name}
                </option>
              ))}
            </PredictionSelect>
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
              <p role="status">
                {data.items.length
                  ? `Showing ${offset + 1}–${offset + data.items.length} of ${data.total} matching rows.`
                  : data.total
                    ? "This page is outside the matching rows."
                    : "No rows match these filters."}
              </p>
              {data.total > 0 && !data.items.length && (
                <button
                  className="rv-button"
                  onClick={() => {
                    disclosure.current?.focus();
                    update({ offset: null, row: null });
                  }}
                >
                  First page
                </button>
              )}
              {data.items.length > 0 && (
                <table
                  className="rv-table paired-results"
                  role="table"
                  aria-label="Paired validation predictions"
                >
                  <thead role="rowgroup">
                    <tr role="row">
                      <th scope="col" role="columnheader">
                        Snapshot row
                      </th>
                      <th scope="col" role="columnheader">
                        Observed
                      </th>
                      <th
                        scope="col"
                        role="columnheader"
                        aria-label={"Baseline: " + baseline}
                      >
                        Baseline
                      </th>
                      <th
                        scope="col"
                        role="columnheader"
                        aria-label={"Candidate: " + candidate}
                      >
                        Candidate
                      </th>
                      <th scope="col" role="columnheader">
                        Correctness
                      </th>
                      <th scope="col" role="columnheader">
                        Inspection
                      </th>
                    </tr>
                  </thead>
                  <tbody role="rowgroup">
                    {data.items.map((item) => (
                      <tr
                        role="row"
                        key={item.row_index}
                        data-inspected={row === item.row_index}
                      >
                        <th scope="row" role="rowheader">
                          <span
                            className="paired-mobile-label"
                            aria-hidden="true"
                          >
                            Row{" "}
                          </span>
                          {item.row_index}
                        </th>
                        <td role="cell">
                          <span
                            className="paired-mobile-label"
                            aria-hidden="true"
                          >
                            Observed{" "}
                          </span>
                          {data.class_labels?.[String(item.observed)] ??
                            item.observed}
                        </td>
                        <td role="cell">
                          <span
                            className="paired-mobile-label"
                            aria-hidden="true"
                          >
                            Baseline{" "}
                          </span>
                          {data.class_labels?.[String(item.left.predicted)] ??
                            item.left.predicted}
                        </td>
                        <td role="cell">
                          <span
                            className="paired-mobile-label"
                            aria-hidden="true"
                          >
                            Candidate{" "}
                          </span>
                          {data.class_labels?.[String(item.right.predicted)] ??
                            item.right.predicted}
                        </td>
                        <td role="cell">{names[item.outcome]}</td>
                        <td role="cell">
                          <button
                            type="button"
                            className="rv-button"
                            aria-pressed={row === item.row_index}
                            aria-label={"Inspect row " + item.row_index}
                            onClick={(event) => {
                              inspectTrigger.current = event.currentTarget;
                              update({
                                row:
                                  row === item.row_index
                                    ? null
                                    : String(item.row_index),
                              });
                            }}
                          >
                            {row === item.row_index ? "Inspecting" : "Inspect"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </>
          )}
          {summary && (
            <PredictionPager
              offset={offset}
              limit={10}
              total={available?.total ?? null}
              noun="rows"
              change={(value) => {
                update({ row: null, offset: String(value) });
              }}
            />
          )}
          {available && row !== null && (
            <Inspector
              left={left}
              right={right}
              url={path + "/" + row + "?" + pair}
              restoreFocus={() => inspectTrigger.current?.focus()}
            />
          )}
        </>
      )}
    </section>
  );
}
