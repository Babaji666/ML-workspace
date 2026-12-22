import { RegressionPair } from "../Regression";
import { Disagreements } from "./Disagreements";
import { ChartPanel } from "../charts/ChartPanel";
import { ScoreBars } from "../charts/RunCharts";
import { metricSummary } from "../MetricColumns";
import { RunTime } from "../RunIdentity";
import { useMemo, useState } from "react";
import {
  Icon,
  Pager,
  Status,
  comparisonReason,
  formatDelta,
  labelModel,
  type Run as RunRow,
  type Page,
} from "../shared";
import type { RunRecord, Report } from "./types";
import {
  Card,
  Copy,
  Fields,
  Notice,
  apiRun,
  cmpHref,
  formatValue,
  label,
  runHref,
  runTab,
  shortId,
  useRecord,
} from "./presentation";

type PickProps = {
  side: "Baseline" | "Candidate";
  value: string;
  other: string;
  choose: (id: string) => void;
  selected: ReturnType<typeof useRecord<RunRecord>>;
};
function RunPicker({ side, value, other, choose, selected }: PickProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 6;
  const search = useRecord<Page<RunRow>>(
    open
      ? "/runs?" +
          new URLSearchParams({
            q: query,
            offset: String(offset),
            limit: String(limit),
          })
      : "",
  );
  const record = selected.data;
  const heading = value
    ? record
      ? labelModel(record, record.manifest)
      : shortId(value)
    : "Choose a run";
  return (
    <section
      className={
        "panel rv-picker " + (side === "Candidate" ? "rv-picker-b" : "")
      }
    >
      <div className="rv-pickhead">
        <span className="rv-side">{side === "Baseline" ? "A" : "B"}</span>
        <strong>{side}</strong>
        {record && <Status value={record.status} />}
      </div>
      <div className="rv-pickbody">
        <h2>{heading}</h2>
        <p>
          {record ? (
            <>
              {record.experiment_name} · {record.display_label}
            </>
          ) : value ? (
            "Run " + value
          ) : (
            "Select a tracked run from the workspace."
          )}
        </p>
        {record && (
          <div className="rv-sub">
            <RunTime value={record.started_at} />
          </div>
        )}
        {value && selected.error && (
          <Notice text={selected.error} retry={selected.retry} />
        )}
        <div className="rv-pickactions">
          <button
            className="rv-button"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            <Icon name={open ? "x" : "search"} size={15} />
            {open ? "Close picker" : value ? "Change run" : "Select run"}
          </button>
          {record && (
            <>
              <Copy
                text={value}
                name={"Copy " + side.toLowerCase() + " run ID"}
              />
              <a href={runHref(value)} className="rv-textlink">
                View run ↗
              </a>
              <a
                href={"#/models?run_id=" + encodeURIComponent(value)}
                className="rv-textlink"
              >
                Fitted models
              </a>
              {record.status === "COMPLETED" &&
              record.artifact_references["studio-evaluation.v1.json"] ? (
                <a
                  href={"#/studio?" + new URLSearchParams({ job: value })}
                  className="rv-textlink"
                >
                  Studio evaluation
                </a>
              ) : record.status === "COMPLETED" &&
                record.artifact_references["validation-predictions.v1.json"] ? (
                <a href={runTab(value, "predictions")} className="rv-textlink">
                  Prediction Explorer
                </a>
              ) : (
                <span className="rv-sub">Recorded predictions unavailable</span>
              )}
            </>
          )}
        </div>
      </div>
      {open && (
        <div className="rv-picklist">
          <label>
            <span className="rv-inputlabel">
              Find a {side.toLowerCase()} run
            </span>
            <input
              autoFocus
              type="search"
              value={query}
              placeholder="Search by ID or experiment"
              maxLength={200}
              onKeyDown={(e) => {
                if (e.key === "Escape") setOpen(false);
              }}
              onChange={(e) => {
                setQuery(e.target.value);
                setOffset(0);
              }}
            />
          </label>
          {search.error ? (
            <Notice text={search.error} retry={search.retry} />
          ) : !search.data ? (
            <p role="status">Loading runs…</p>
          ) : (
            <>
              <ul>
                {search.data.items.map((item) => (
                  <li key={item.id}>
                    <button
                      disabled={item.id === other}
                      onClick={() => {
                        choose(item.id);
                        setOpen(false);
                      }}
                    >
                      <span>
                        <strong>{labelModel(item)}</strong>
                        <small>
                          {item.experiment_name} · {shortId(item.id)}
                        </small>
                      </span>
                      <span>
                        {item.id === other
                          ? "Selected on other side"
                          : item.id === value
                            ? "Selected"
                            : "→"}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
              {!search.data.total && <p>No matching runs.</p>}
              {search.data.total > limit && (
                <Pager
                  offset={offset}
                  limit={limit}
                  total={search.data.total}
                  onChange={setOffset}
                />
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}

function ComparisonResult({
  units,
  context,
  report,
  baseline,
  candidate,
}: {
  context: URLSearchParams;
  units: [RunRow["metric_units"], RunRow["metric_units"]];
  report: Report;
  baseline: string;
  candidate: string;
}) {
  const [chart, setChart] = useState(false);
  const ari = report.adjusted_rand_index;
  const regression =
    report.comparable &&
    Object.hasOwn(report.delta_right_minus_left, "validation_mae");
  const chartKeys = Object.keys(report.delta_right_minus_left).filter((k) =>
    Boolean(units[0]?.[k] && units[1]?.[k]),
  );
  const entries = useMemo(
    () => [
      { ...report.left, name: "A · " + baseline },
      { ...report.right, name: "B · " + candidate },
    ],
    [report, baseline, candidate],
  );
  const differences = Object.entries(report.differences);
  const metrics = [
    ...new Set([
      ...Object.keys(report.left.metrics),
      ...Object.keys(report.right.metrics),
    ]),
  ];
  return (
    <>
      <div
        role="status"
        className={
          "rv-verdict " + (report.comparable ? "rv-agree" : "rv-review")
        }
      >
        <span className="rv-verdict-icon">
          <Icon name={report.comparable ? "check" : "alert"} size={22} />
        </span>
        <div>
          <h2>
            {report.comparable
              ? "Compatible evaluation"
              : "Comparison unavailable"}
          </h2>
          {report.comparable ? (
            <p>
              {ari !== undefined ? (
                <>
                  Adjusted Rand Index <strong>{ari}</strong> · Same observations
                  and ordered features. Cluster IDs may differ. Inertia tends to
                  decrease with larger k. These are internal measures only.
                </>
              ) : (
                "Both runs use the same recorded data, split rows, target and metric definitions."
              )}
            </p>
          ) : (
            <>
              <p>
                Score differences are hidden. Review the recorded evidence
                below.
              </p>
              <ul>
                {report.reasons.map((reason, i) => (
                  <li key={i}>
                    {comparisonReason(reason, report.left.id, report.right.id)}
                  </li>
                ))}
              </ul>
            </>
          )}
          <a
            className="rv-textlink"
            href={
              "#/qa?" +
              new URLSearchParams({
                left: report.left.id,
                right: report.right.id,
              })
            }
          >
            Ask about this comparison →
          </a>
        </div>
      </div>
      <Card
        title={
          report.comparable
            ? "Evaluation results"
            : "Individually recorded scores"
        }
      >
        {metrics.length ? (
          <div
            className="rv-scroll"
            tabIndex={0}
            role="region"
            aria-label="Recorded metrics for baseline and candidate"
          >
            <table className="rv-table">
              <caption className="rv-sr">
                Metrics for baseline and candidate
              </caption>
              <thead>
                <tr>
                  <th>Metric</th>
                  <th>A · Baseline</th>
                  <th>B · Candidate</th>
                  {report.comparable && <th>B − A</th>}
                </tr>
              </thead>
              <tbody>
                {metrics.map((key) => (
                  <tr key={key}>
                    <th scope="row">{label(key)}</th>
                    <td title={formatValue(report.left.metrics[key])}>
                      {
                        metricSummary(
                          { ...report.left, metric_units: units[0] },
                          key,
                        ).number
                      }
                    </td>
                    <td title={formatValue(report.right.metrics[key])}>
                      {
                        metricSummary(
                          { ...report.right, metric_units: units[1] },
                          key,
                        ).number
                      }
                    </td>
                    {report.comparable && (
                      <td>
                        {Object.hasOwn(report.delta_right_minus_left, key) ? (
                          <span
                            className="rv-delta"
                            title={formatValue(
                              report.delta_right_minus_left[key],
                            )}
                          >
                            {ari !== undefined ||
                            regression ||
                            (units[0]?.[key] && units[1]?.[key])
                              ? formatDelta(
                                  key,
                                  report.delta_right_minus_left[key],
                                )
                              : String(report.delta_right_minus_left[key]) +
                                " (raw)"}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="rv-sub">Neither run has recorded metrics.</p>
        )}
        {regression && (
          <p className="rv-foot">
            B − A · Lower MAE and RMSE are better. Higher R² is better.{" "}
            {!metrics.includes("validation_r2") &&
              "R² undefined for constant validation targets."}
          </p>
        )}
        {report.comparable && chartKeys.length === 2 && (
          <p className="rv-foot">
            Accuracy differences are in percentage points (pp). Macro-F1 uses a
            0–1 scale. Each difference is the candidate score minus the
            baseline.
          </p>
        )}
      </Card>
      {regression ? (
        <RegressionPair
          key={report.left.id + report.right.id}
          left={report.left.id}
          right={report.right.id}
        />
      ) : (
        report.comparable &&
        ari === undefined && (
          <Disagreements
            left={report.left.id}
            right={report.right.id}
            baseline={baseline}
            candidate={candidate}
            context={context}
          />
        )
      )}
      {report.comparable && chartKeys.length > 0 && (
        <section className="panel optional-chart">
          <button
            className="chart-disclosure"
            aria-expanded={chart}
            onClick={() => setChart(!chart)}
          >
            <span>
              <Icon name="chart" size={18} /> Compare scores visually
            </span>
            <Icon name={chart ? "down" : "next"} size={16} />
          </button>
          {chart && (
            <ChartPanel>
              <ScoreBars entries={entries} keys={chartKeys} />
            </ChartPanel>
          )}
        </section>
      )}
      <Card
        title="What changed"
        extra={
          differences.length > 0 || report.comparable ? (
            <span className="rv-count">
              {differences.length} recorded differences
            </span>
          ) : undefined
        }
      >
        {differences.length ? (
          <div
            className="rv-scroll"
            tabIndex={0}
            role="region"
            aria-label="Recorded configuration differences"
          >
            <table className="rv-table rv-differences">
              <caption className="rv-sr">
                Recorded configuration differences
              </caption>
              <thead>
                <tr>
                  <th>Field</th>
                  <th>A · Baseline</th>
                  <th>B · Candidate</th>
                </tr>
              </thead>
              <tbody>
                {differences.map(([key, value]) => (
                  <tr key={key}>
                    <th scope="row">{label(key)}</th>
                    {typeof value === "string" ? (
                      <td colSpan={2}>{value}</td>
                    ) : (
                      <>
                        <td>
                          <DifferenceValue value={value.left} />
                        </td>
                        <td>
                          <DifferenceValue value={value.right} />
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="rv-sub">
            {report.comparable
              ? "All configuration fields checked by the comparison service agree."
              : "Configuration equality could not be verified from the available evidence."}
          </p>
        )}
      </Card>
    </>
  );
}
export function Comparison({
  left,
  right,
  context,
}: {
  left: string;
  right: string;
  context: URLSearchParams;
}) {
  const baseline = useRecord<RunRecord>(
    left ? apiRun(left) + "/detail?artifact_view=compact" : "",
  );
  const candidate = useRecord<RunRecord>(
    right ? apiRun(right) + "/detail?artifact_view=compact" : "",
  );
  const ready = left && right && left !== right;
  const state = useRecord<Report>(
    ready && baseline.data && candidate.data
      ? "/comparisons?" + new URLSearchParams({ left, right })
      : "",
  );
  return (
    <div className="rv-view">
      <div className="rv-titlebar">
        <div>
          <h1 className="page-title">Compare runs</h1>
          <p className="rv-sub">
            Choose a baseline and a candidate to inspect their results and
            training conditions.
          </p>
        </div>
        {ready && (
          <a className="rv-button" href={cmpHref(right, left)}>
            <Icon name="sort" size={16} /> Swap runs
          </a>
        )}
      </div>
      <div className="rv-pair">
        <RunPicker
          side="Baseline"
          selected={baseline}
          value={left}
          other={right}
          choose={(id) => {
            window.location.hash = cmpHref(id, right);
          }}
        />
        <RunPicker
          side="Candidate"
          selected={candidate}
          value={right}
          other={left}
          choose={(id) => {
            window.location.hash = cmpHref(left, id);
          }}
        />
      </div>
      {!ready ? (
        <div className="rv-empty">
          <span>
            <Icon name="compare" size={26} />
          </span>
          <h2>
            {left && left === right
              ? "Choose two different runs"
              : "Select a pair to compare"}
          </h2>
          <p>
            {left || right
              ? "Choose a different run for the other side."
              : "Select runs from the same evaluation split to see their score differences."}
          </p>
        </div>
      ) : baseline.error || candidate.error ? null : state.error ? (
        <Notice text={state.error} retry={state.retry} />
      ) : state.data ? (
        <ComparisonResult
          key={left + "-" + right}
          report={state.data}
          context={context}
          units={[baseline.data?.metric_units, candidate.data?.metric_units]}
          baseline={
            baseline.data
              ? labelModel(baseline.data, baseline.data.manifest)
              : shortId(left)
          }
          candidate={
            candidate.data
              ? labelModel(candidate.data, candidate.data.manifest)
              : shortId(right)
          }
        />
      ) : (
        <Notice text="Checking comparison evidence…" />
      )}
    </div>
  );
}

function DifferenceValue({ value }: { value: unknown }) {
  if (value === undefined) return <span>Unrecorded</span>;
  if (value !== null && typeof value === "object" && !Array.isArray(value)) {
    return (
      <>
        <Fields values={value as Record<string, unknown>} />
        <details>
          <summary>Exact recorded JSON</summary>
          <pre>{formatValue(value)}</pre>
        </details>
      </>
    );
  }
  return <pre>{formatValue(value)}</pre>;
}
