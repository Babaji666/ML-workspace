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
  dateLabel,
  hrefId,
  labelModel,
  useData,
} from "./shared";
import { Surface } from "./Surface";
import { LatestEvidence } from "./LatestEvidence";

export function Summary({ overview }: { overview?: Overview }) {
  const cards = [
    {
      name: "Tracked runs",
      value: overview?.runs,
      icon: "flask",
      color: "violet",
      link: "#/runs",
    },
    {
      name: "Experiments",
      value: overview?.experiments,
      icon: "layers",
      color: "blue",
      link: "#/experiments",
    },
    {
      name: "Dataset versions",
      value: overview?.dataset_versions,
      icon: "data",
      color: "teal",
      link: "#/datasets",
    },
    {
      name: "Artifacts",
      value: overview?.artifacts,
      icon: "box",
      color: "apricot",
      link: "#/help?topic=artifacts",
    },
  ] as const;
  return (
    <div className="summary-grid">
      {cards.map((card) => (
        <a className="stat" key={card.name} href={card.link}>
          <div className={"stat-icon " + card.color}>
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
  const n = overview?.runs || 0,
    c = overview?.completed || 0,
    r = overview?.running || 0;
  const stops = n
    ? "conic-gradient(#7b67d9 0 " +
      (c / n) * 100 +
      "%, #e0af62 0 " +
      ((c + r) / n) * 100 +
      "%, #d77882 0 100%)"
    : "#e9e8ec";
  return (
    <section className="panel rail-card">
      <div className="panel-head">
        <h2>
          <Icon name="activity" /> Run health
        </h2>
      </div>
      <div className="pulse-body">
        <div
          className="donut"
          style={{ background: stops }}
          role="img"
          aria-label={n + " total runs; " + c + " completed, " + r + " running"}
        >
          <div>
            <strong>{overview ? n : "—"}</strong>
            <span>runs</span>
          </div>
        </div>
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
        <a
          href={
            failed
              ? "#/runs?status=FAILED"
              : latestDataset
                ? "#/datasets?version=" + encodeURIComponent(latestDataset.id)
                : "#/help?topic=first-run"
          }
        >
          <span className="mini-icon teal">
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
        <a
          href={
            (overview?.completed || 0) >= 2
              ? "#/compare"
              : "#/help?topic=comparison"
          }
        >
          <span className="mini-icon violet">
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
  revision,
  overview,
  params,
}: {
  revision: number;
  overview?: Overview;
  params: URLSearchParams;
}) {
  const route = params.toString();
  const [search, setSearch] = useState(params.get("q") || ""),
    [query, setQuery] = useState(search);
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
    const id = setTimeout(() => {
      setQuery(search.trim());
      setOffset(0);
    }, 180);
    return () => clearTimeout(id);
  }, [search]);
  const filters = new URLSearchParams({
    q: query,
    sort,
    offset: String(offset),
    limit: String(limit),
  });
  if (status) filters.set("status", status);
  for (const k of ["experiment_id", "dataset_version_id", "parent_run_id"]) {
    const value = params.get(k);
    if (value) filters.set(k, value);
  }
  const { data, error } = useData<Page<Run>>("/runs?" + filters, revision);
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
          <div className="hero-kicker">
            <span /> Experiment workspace
          </div>
          <h1>Experiment explorer</h1>
          <p>Find a run, trace its data, and compare results.</p>
        </div>
        <div className="surface-field">
          <Surface />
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
              Showing linked runs <a href="#/runs">Clear filter ×</a>
            </div>
          )}
          {error ? (
            <ErrorBox message={error} />
          ) : data ? (
            <>
              <div className="table-scroll">
                <table className="runs-table">
                  <thead>
                    <tr>
                      <th aria-label="Select runs" />
                      <th>Run / experiment</th>
                      <th>Status</th>
                      <th>Macro-F1</th>
                      <th>Started</th>
                      <th aria-label="Details" />
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((run) => (
                      <tr key={run.id}>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={"Select " + run.id}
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
                            <code>{run.id.slice(0, 7)}</code>
                          </small>
                        </td>
                        <td>
                          <Status value={run.status} />
                        </td>
                        <td className="metric">
                          {run.metrics.validation_f1_macro?.toFixed(3) ?? "—"}
                        </td>
                        <td className="table-date">
                          {dateLabel(run.started_at)}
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
              {!data.items.length && (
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
      <LatestEvidence latest={latest.data?.items[0]} revision={revision} />
    </>
  );
}
