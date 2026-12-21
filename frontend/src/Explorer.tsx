import { useEffect, useState } from "react";
import {
  Dataset,
  ErrorBox,
  Icon,
  Overview,
  Page,
  Pager,
  Run,
  Status,
  hrefId,
  labelModel,
  recordedStudioConfiguration,
  useData,
} from "./shared";
import { RunTime, Relationship } from "./RunIdentity";
import { MetricColumns, useColumns, ExplorerMetric } from "./MetricColumns";
import { LatestEvidence } from "./LatestEvidence";
import { label } from "./runs/presentation";

export function Summary({ overview }: { overview?: Overview }) {
  const cards = [
    {
      name: "Tracked runs",
      value: overview?.runs,
      icon: "flask",
      link: "#/runs",
    },
    {
      name: "Experiments",
      value: overview?.experiments,
      icon: "layers",
      link: "#/experiments",
    },
    {
      name: "Dataset versions",
      value: overview?.dataset_versions,
      icon: "data",
      link: "#/datasets",
    },
    {
      name: "Artifacts",
      value: overview?.artifacts,
      icon: "box",
      link: "#/help?topic=artifacts",
    },
  ] as const;
  return (
    <div className="summary-grid">
      {cards.map((card) => (
        <a className="stat" key={card.name} href={card.link}>
          <div className="stat-icon">
            <Icon name={card.icon} size={20} />
          </div>
          <div>
            <span>{card.name}</span>
            <strong>{card.value?.toLocaleString() ?? "—"}</strong>
          </div>
        </a>
      ))}
    </div>
  );
}
function Pulse({ overview }: { overview?: Overview }) {
  return (
    <section className="panel rail-card">
      <div className="panel-head">
        <h2>
          <Icon name="activity" /> Run status
        </h2>
      </div>
      <div className="pulse-body">
        <div className="legend">
          {(["completed", "running", "failed"] as const).map((v) => (
            <a key={v} href={"#/runs?status=" + v.toUpperCase()}>
              <i className={v} />
              <span>{v}</span>
              <b>{overview?.[v] ?? "—"}</b>
            </a>
          ))}
        </div>
      </div>
      <p className="rail-foot">Execution status across this workspace.</p>
    </section>
  );
}
function NextSteps({
  latestDataset,
  overview,
}: {
  latestDataset?: Dataset;
  overview?: Overview;
}) {
  const failed = Boolean(overview?.failed);
  return (
    <section className="panel rail-card">
      <div className="panel-head">
        <h2>
          <Icon name="target" /> Next steps
        </h2>
      </div>
      <div className="action-list">
        {(failed || latestDataset || overview?.runs === 0) && (
          <a
            href={
              failed
                ? "#/runs?status=FAILED"
                : latestDataset
                  ? "#/datasets?version=" + encodeURIComponent(latestDataset.id)
                  : "#/help?topic=first-run"
            }
          >
            <span
              className={"mini-icon " + (failed ? "failed" : "neutral-icon")}
            >
              <Icon
                name={failed ? "alert" : latestDataset ? "microscope" : "flask"}
              />
            </span>
            <span>
              <b>
                {failed
                  ? "Review failed runs"
                  : latestDataset
                    ? "Inspect data quality"
                    : "Track your first run"}
              </b>
              <small>
                {failed
                  ? "Open the failed run records"
                  : latestDataset
                    ? "Check missing cells and types"
                    : "Start with the local example"}
              </small>
            </span>
            <Icon name="next" size={15} />
          </a>
        )}
        <a
          href={
            (overview?.completed || 0) >= 2
              ? "#/compare"
              : "#/help?topic=comparison"
          }
        >
          <span className="mini-icon neutral-icon">
            <Icon name="compare" />
          </span>
          <span>
            <b>
              {(overview?.completed || 0) >= 2
                ? "Compare completed runs"
                : "Prepare a comparison"}
            </b>
            <small>Check splits and metric definitions</small>
          </span>
          <Icon name="next" size={15} />
        </a>
      </div>
    </section>
  );
}

export function Explorer({
  refresh,
  overviewError,
  revision,
  overview,
  params,
}: {
  refresh: () => void;
  overviewError?: string;
  revision: number;
  overview?: Overview;
  params: URLSearchParams;
}) {
  const prefs = useColumns();
  const route = params.toString();
  const [search, setSearch] = useState(params.get("q") || ""),
    [query, setQuery] = useState(search.trim());
  const [status, setStatus] = useState(params.get("status") || ""),
    [sort, setSort] = useState("newest");
  const [offset, setOffset] = useState(0),
    [selected, setSelected] = useState<string[]>([]);
  const limit = 10;
  useEffect(() => {
    setStatus(params.get("status") || "");
    setSearch(params.get("q") || "");
    setOffset(0);
  }, [route]);
  useEffect(() => {
    const nextQuery = search.trim();
    if (nextQuery === query) return;
    const id = setTimeout(() => {
      setQuery(nextQuery);
      setOffset(0);
    }, 180);
    return () => clearTimeout(id);
  }, [search, query]);
  const filters = new URLSearchParams({
    q: query,
    sort,
    offset: String(offset),
    limit: String(limit),
  });
  if (status) filters.set("status", status);
  const modelFilters = new URLSearchParams();
  for (const k of ["experiment_id", "dataset_version_id", "parent_run_id"]) {
    const value = params.get(k);
    if (value) {
      filters.set(k, value);
      if (k !== "parent_run_id") modelFilters.set(k, value);
    }
  }
  const { data, error } = useData<Page<Run>>("/runs?" + filters, revision);
  const version = params.get("dataset_version_id");
  const linked = data?.items[0];
  const latest = useData<Page<Dataset>>("/dataset-versions?limit=1", revision);
  const choose = (id: string) =>
    setSelected((current) =>
      current.includes(id)
        ? current.filter((v) => v !== id)
        : current.length < 2
          ? [...current, id]
          : current,
    );
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <h1>Experiment explorer</h1>
          <p>Find a run, trace its data, and compare results.</p>
        </div>
      </section>
      <Summary overview={overview} />
      <div className="explorer-grid">
        <section className="panel results-panel">
          <div className="panel-head">
            <div className="title-row">
              <h2>Run explorer</h2>
              {data && <span className="count">{data.total}</span>}
            </div>
            <button
              className="button compact"
              disabled={selected.length !== 2}
              onClick={() => {
                location.hash =
                  "/compare?" +
                  new URLSearchParams({
                    left: selected[0],
                    right: selected[1],
                  });
              }}
            >
              <Icon name="compare" size={15} />
              Compare{selected.length > 0 ? " (" + selected.length + "/2)" : ""}
            </button>
          </div>
          {prefs.ready && (
            <MetricColumns
              key={params.get("experiment_id")}
              experiment={params.get("experiment_id")}
              {...prefs}
            />
          )}
          <div className="filters">
            <label className="searchbox">
              <Icon name="search" size={16} />
              <input
                aria-label="Search runs"
                maxLength={200}
                placeholder="Search runs, experiments, datasets…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <label className="select-wrap">
              <Icon name="filter" size={15} />
              <select
                aria-label="Run status"
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value);
                  setOffset(0);
                }}
              >
                <option value="">All statuses</option>
                {["COMPLETED", "RUNNING", "FAILED"].map((v) => (
                  <option key={v} value={v}>
                    {v.toLowerCase()}
                  </option>
                ))}
              </select>
            </label>
            <label className="select-wrap">
              <Icon name="sort" size={14} />
              <select
                aria-label="Sort runs"
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setOffset(0);
                }}
              >
                <option value="newest">Newest</option>
                <option value="oldest">Oldest</option>
              </select>
            </label>
          </div>
          {["experiment_id", "dataset_version_id", "parent_run_id"].some((k) =>
            params.has(k),
          ) && (
            <div className="scoped-filter">
              {version ? (
                <a
                  href={"#/datasets?version=" + encodeURIComponent(version)}
                  title={version}
                >
                  {linked?.dataset_version_id === version
                    ? linked.dataset_name
                    : "Snapshot"}{" "}
                  · {version.slice(0, 8)}
                </a>
              ) : (
                "Showing linked runs"
              )}{" "}
              <a href="#/runs">Clear filter ×</a>
              {modelFilters.size > 0 && (
                <a href={"#/models?" + modelFilters}>View fitted models</a>
              )}
            </div>
          )}
          {error ? (
            error === overviewError ? (
              <p className="empty-state">Run list unavailable.</p>
            ) : (
              <ErrorBox message={error} onRetry={refresh} />
            )
          ) : data ? (
            <>
              <div
                className="table-scroll"
                tabIndex={0}
                role="region"
                aria-label="Runs, scroll horizontally for more columns"
              >
                <table className="runs-table">
                  <thead>
                    <tr>
                      <th scope="col">Select</th>
                      <th>Run / experiment</th>
                      <th>Status</th>
                      {prefs.columns.map((k) => (
                        <th key={k} scope="col" title={k}>
                          {label(k)}
                        </th>
                      ))}
                      <th>Started</th>
                      <th scope="col">Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((run) => (
                      <tr key={run.id}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={
                              "Select " +
                              labelModel(run) +
                              " · " +
                              run.experiment_name +
                              " · Run " +
                              run.id
                            }
                            checked={selected.includes(run.id)}
                            disabled={
                              !selected.includes(run.id) &&
                              selected.length === 2
                            }
                            onChange={() => choose(run.id)}
                          />
                        </td>
                        <td>
                          <a className="run-name" href={hrefId("runs", run.id)}>
                            {labelModel(run)}
                          </a>
                          <small title={run.experiment_name}>
                            {run.experiment_name} ·{" "}
                            <code title={run.display_label}>
                              {run.id.slice(0, 8)}
                            </code>
                          </small>
                          {run.status === "FAILED" && (
                            <FailedRunContext parameters={run.parameters} />
                          )}
                          <Relationship run={run} />
                        </td>
                        <td>
                          <Status value={run.status} />
                        </td>
                        {prefs.columns.map((k) => (
                          <td className="metric" key={k}>
                            {Object.hasOwn(run.metrics, k) ? (
                              <ExplorerMetric run={run} name={k} />
                            ) : (
                              <span aria-label="Not recorded" role="img">
                                —
                              </span>
                            )}
                          </td>
                        ))}
                        <td className="table-date">
                          <RunTime value={run.started_at} />
                        </td>
                        <td>
                          <a
                            className="row-open"
                            href={hrefId("runs", run.id)}
                            aria-label={"Inspect run " + run.id}
                          >
                            <Icon name="next" size={15} />
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {!data.items.length && overview && (
                <div className="empty-state">
                  <Icon name="telescope" size={28} />
                  <h3>
                    {overview?.runs
                      ? "No matching runs"
                      : "Your first run starts here"}
                  </h3>
                  <p>
                    {overview?.runs
                      ? "Try another search or clear the filters."
                      : "Run the local tracking example to populate this explorer."}
                  </p>
                  <a
                    href={overview?.runs ? "#/runs" : "#/help?topic=first-run"}
                    onClick={() => {
                      setSearch("");
                      setStatus("");
                      setOffset(0);
                    }}
                  >
                    {overview?.runs ? "Reset filters" : "Open the quick start"}{" "}
                    →
                  </a>
                </div>
              )}
              <Pager
                offset={offset}
                limit={limit}
                total={data.total}
                onChange={setOffset}
              />
            </>
          ) : (
            <div className="empty-state" role="status">
              Loading runs…
            </div>
          )}
        </section>
        <aside className="insight-rail">
          <Pulse overview={overview} />
          <NextSteps
            latestDataset={latest.data?.items[0]}
            overview={overview}
          />
        </aside>
      </div>
      <LatestEvidence
        refresh={refresh}
        reportedErrors={[error, overviewError]}
        datasetError={latest.error}
        emptyWorkspace={overview?.runs === 0}
        latest={latest.data?.items[0]}
        revision={revision}
      />
    </>
  );
}

function FailedRunContext({
  parameters,
}: {
  parameters: Record<string, unknown>;
}) {
  const config = recordedStudioConfiguration(parameters);
  if (!config || typeof config.target !== "string") return null;
  return (
    <small>
      Target: {config.target}
      {typeof config.seed === "number" ? " · Seed " + config.seed : ""}
    </small>
  );
}
