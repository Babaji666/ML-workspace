import {
  blankColumns,
  constantColumns,
  missingCells,
  nonFiniteCells,
  quantity,
} from "./dataset-quality";
import { ChartPanel } from "./charts/ChartPanel";
import { lazy, useEffect, useRef, useState } from "react";
import {
  ErrorBox,
  Icon,
  needsReview,
  useData,
  type Column,
  type Dataset,
  type Profile,
} from "./shared";

const Distribution = lazy(() => import("./charts/Distribution"));

type Filter = "all" | "flagged" | "missing" | "nonfinite" | "constant";

function matchesFilter(column: Column, filter: Filter) {
  switch (filter) {
    case "all":
      return true;
    case "flagged":
      return needsReview(column);
    case "missing":
      return column.missing > 0;
    case "nonfinite":
      return column.non_finite_count > 0;
    case "constant":
      return column.constant_nonblank;
  }
}

function ColumnTable({ profile, id }: { profile: Profile; id: string }) {
  const [showDistribution, setShowDistribution] = useState(false);
  const numeric = Object.entries(profile.columns)
    .filter(([, v]) => v.type === "numeric")
    .map(([key]) => key);
  const [filter, setFilter] = useState<Filter>("all");
  const columns = Object.entries(profile.columns);
  const flagged = columns.filter(([, col]) => needsReview(col));
  const visible = columns.filter(([, col]) => matchesFilter(col, filter));
  const stats = profile.summary;
  const scroll = useRef<HTMLDivElement>(null);
  const [overflow, setOverflow] = useState(false);
  useEffect(() => {
    const container = scroll.current!;
    const measure = () =>
      setOverflow(container.scrollWidth > container.clientWidth);
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    observer.observe(container.querySelector("table")!);
    measure();
    return () => observer.disconnect();
  }, []);
  return (
    <>
      <div className="quality-stats">
        {[
          ["Rows", profile.rows],
          ["Columns", profile.column_count],
          ["Blank cells", stats.missing_cells],
          ["Non-finite values", stats.non_finite_cells],
        ].map(([name, value]) => (
          <div className="panel" key={name}>
            <small>{name}</small>
            <strong>{value.toLocaleString()}</strong>
          </div>
        ))}
      </div>
      <section
        className={"notice " + (flagged.length ? "warning" : "good")}
        aria-label="Quality findings"
      >
        <Icon name={flagged.length ? "alert" : "done"} />
        <div>
          <strong>
            {flagged.length
              ? `Review ${flagged.length} of ${quantity(columns.length, "column")}`
              : "No flags in the column checks"}
          </strong>
          {stats.missing_cells > 0 && (
            <p>
              {missingCells(stats.missing_cells, stats.columns_with_missing)}.
              Inspect how those values were collected before choosing an
              imputation strategy.
            </p>
          )}
          {stats.all_blank_columns > 0 && (
            <p>
              {blankColumns(stats.all_blank_columns)} Check the source export
              before training.
            </p>
          )}
          {stats.non_finite_cells > 0 && (
            <p>
              {nonFiniteCells(stats.non_finite_cells)} Inspect the source
              calculation before fitting an estimator.
            </p>
          )}
          {stats.constant_columns > 0 && (
            <p>
              {constantColumns(stats.constant_columns)}
              Check whether those features can distinguish training examples.
            </p>
          )}
          {!flagged.length && (
            <p>
              Each column has multiple observed values. No blanks, NaN or
              infinity were found. Label leakage and distribution drift require
              separate evidence.
            </p>
          )}
        </div>
      </section>
      {numeric.length > 0 && (
        <section className="panel optional-chart">
          <button
            className="chart-disclosure"
            aria-expanded={showDistribution}
            onClick={() => setShowDistribution(!showDistribution)}
          >
            <span>
              <Icon name="chart" size={18} /> Explore value distribution
            </span>
            <Icon name={showDistribution ? "down" : "next"} size={16} />
          </button>
          {showDistribution && (
            <ChartPanel>
              <Distribution id={id} columns={numeric} />
            </ChartPanel>
          )}
        </section>
      )}
      <section className="panel column-panel">
        <div className="panel-head">
          <h2>Column profile</h2>
          <label className="select-wrap">
            <Icon name="filter" size={15} />
            <select
              aria-label="Filter columns"
              value={filter}
              onChange={(e) => setFilter(e.target.value as Filter)}
            >
              <option value="all">
                All ({quantity(columns.length, "column")})
              </option>
              <option value="flagged">Needs review ({flagged.length})</option>
              <option value="missing">With blanks</option>
              <option value="nonfinite">With NaN or infinity</option>
              <option value="constant">Constant values</option>
            </select>
          </label>
        </div>
        {overflow && (
          <p className="scroll-hint muted" id="column-scroll-hint">
            Scroll sideways or use the left and right arrow keys to see all
            columns.
          </p>
        )}
        <div
          ref={scroll}
          className="table-scroll"
          role="region"
          aria-label="Column profile table"
          tabIndex={overflow ? 0 : undefined}
          aria-describedby={overflow ? "column-scroll-hint" : undefined}
        >
          <table>
            <thead>
              <tr>
                <th>Column</th>
                <th>Storage type</th>
                <th>Finite range</th>
                <th>Completeness</th>
                <th>Checks</th>
              </tr>
            </thead>
            <tbody>
              {visible.map(([name, col]) => {
                const complete =
                  (100 * (profile.rows - col.missing)) / profile.rows;
                const range =
                  col.finite_min !== null && col.finite_max !== null
                    ? [col.finite_min, col.finite_max]
                        .map((value) =>
                          value.toLocaleString(undefined, {
                            maximumSignificantDigits: 6,
                          }),
                        )
                        .join(" – ")
                    : "—";
                return (
                  <tr key={name}>
                    <th scope="row">{name}</th>
                    <td>{col.type}</td>
                    <td
                      title={
                        range === "—"
                          ? undefined
                          : col.finite_min + " to " + col.finite_max
                      }
                    >
                      {range}
                    </td>
                    <td>
                      <span className="completeness">
                        {complete.toFixed(1)}%{" "}
                        <meter
                          aria-label={name + " completeness"}
                          min={0}
                          max={100}
                          value={complete}
                        />
                      </span>
                    </td>
                    <td>
                      <div className="column-findings">
                        {col.missing > 0 && <span>{col.missing} blank</span>}
                        {col.non_finite_count > 0 && (
                          <span>{col.non_finite_count} non-finite</span>
                        )}
                        {col.constant_nonblank && <span>Constant</span>}
                        {!needsReview(col) && <small>Clear</small>}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {!visible.length && (
          <p className="empty-state">No columns match this filter.</p>
        )}
      </section>
    </>
  );
}

export function DatasetView({
  id,
  revision,
}: {
  id: string;
  revision: number;
}) {
  const path = "/dataset-versions/" + encodeURIComponent(id);
  const meta = useData<Dataset>(path, revision),
    profile = useData<Profile>(meta.data ? path + "/profile" : null, revision);
  return (
    <>
      <div className="page-heading">
        <a className="back-link" href="#/datasets">
          <Icon name="left" size={15} /> Dataset library
        </a>
        <h1 className="page-title">
          {meta.data?.dataset_name || "Dataset profile"}
        </h1>
        <p className="page-intro">
          {meta.data?.source_name} · <code>{id}</code>
        </p>
      </div>
      {meta.error && <ErrorBox message={meta.error} onRetry={meta.retry} />}
      {!meta.error && !meta.data && <p role="status">Loading dataset…</p>}
      {meta.data && (
        <>
          <div className="action-bar">
            <a
              className="button primary"
              href={"#/runs?dataset_version_id=" + encodeURIComponent(id)}
            >
              <Icon name="flask" size={16} />
              View linked runs
            </a>
            <a
              className="button"
              href={"#/models?dataset_version_id=" + encodeURIComponent(id)}
            >
              View fitted models
            </a>
            <a
              className="button"
              href={"#/studio?dataset_version_id=" + encodeURIComponent(id)}
            >
              Open this snapshot in Training Studio
            </a>
            <a className="button" href={"/api/v1" + path + "/content"} download>
              <Icon name="data" size={16} />
              Download snapshot
            </a>
            <a
              className="button"
              href={"#/qa?dataset=" + encodeURIComponent(id)}
            >
              <Icon name="chat" size={16} />
              Ask about this data
            </a>
          </div>
          {profile.error ? (
            <ErrorBox message={profile.error} onRetry={profile.retry} />
          ) : profile.data ? (
            <ColumnTable key={id} id={id} profile={profile.data} />
          ) : (
            <p role="status">Reading the saved CSV…</p>
          )}
        </>
      )}
      {meta.data && (
        <section className="panel digest">
          <h2>Snapshot fingerprint</h2>
          <p className="muted">SHA-256 of the stored CSV bytes</p>
          <code>{meta.data.digest}</code>
        </section>
      )}
    </>
  );
}
