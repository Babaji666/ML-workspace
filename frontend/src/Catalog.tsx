import { useState } from "react";
import {
  Dataset,
  ErrorBox,
  Icon,
  Page,
  Pager,
  dateLabel,
  useData,
} from "./shared";
import { DatasetView } from "./DatasetView";

type Experiment = { id: string; name: string; run_count: number };
export function Catalog({
  kind,
  version,
  revision,
}: {
  kind: "datasets" | "experiments";
  version: string | null;
  revision: number;
}) {
  const [q, setQ] = useState(""),
    [offset, setOffset] = useState(0);
  const datasets = kind === "datasets";
  const query = new URLSearchParams({ q, limit: "12", offset: String(offset) });
  const list = useData<Page<Dataset | Experiment>>(
    datasets && version
      ? null
      : "/" + (datasets ? "dataset-versions" : "experiments") + "?" + query,
    revision,
  );
  if (datasets && version)
    return <DatasetView id={version} revision={revision} />;
  return (
    <>
      <div className="page-heading">
        <div className="section-kicker">
          <Icon name={datasets ? "data" : "layers"} size={15} /> Workspace
          library
        </div>
        <h1 className="page-title">
          {datasets ? "Dataset library" : "Experiments"}
        </h1>
        <p className="page-intro">
          {datasets
            ? "Inspect immutable snapshots and the quality of their recorded values."
            : "Find an experiment and open its training history."}
        </p>
      </div>
      <section className="panel catalog">
        <div className="panel-head">
          <h2>{datasets ? "Dataset versions" : "Experiment groups"}</h2>
          <label className="searchbox">
            <Icon name="search" size={15} />
            <input
              value={q}
              maxLength={200}
              aria-label={"Search " + kind}
              onChange={(e) => {
                setQ(e.target.value);
                setOffset(0);
              }}
              placeholder={"Search " + kind + "…"}
            />
          </label>
        </div>
        {list.error ? (
          <ErrorBox message={list.error} onRetry={list.retry} />
        ) : list.data ? (
          <>
            <div className="catalog-list">
              {list.data.items.map((item) => (
                <a
                  key={item.id}
                  href={
                    "dataset_name" in item
                      ? "#/datasets?version=" + encodeURIComponent(item.id)
                      : "#/runs?experiment_id=" + encodeURIComponent(item.id)
                  }
                >
                  <span className="stat-icon neutral-icon">
                    <Icon name={datasets ? "data" : "layers"} />
                  </span>
                  <div>
                    <b>
                      {"dataset_name" in item ? item.dataset_name : item.name}
                    </b>
                    <small title={item.id}>
                      {"dataset_name" in item
                        ? item.source_name +
                          " · " +
                          dateLabel(item.created_at) +
                          " · " +
                          item.id.slice(0, 8)
                        : "Experiment ID " + item.id.slice(0, 8)}
                    </small>
                  </div>
                  <span>
                    {item.run_count} {item.run_count === 1 ? "run" : "runs"}
                  </span>
                  <Icon name="next" size={16} />
                </a>
              ))}
            </div>
            {!list.data.total && (
              <div className="empty-state">
                {q
                  ? "No matches for this search."
                  : datasets
                    ? "Imported CSV snapshots will appear here."
                    : "Experiments appear after a run is created."}
              </div>
            )}
            <Pager
              limit={12}
              total={list.data.total}
              offset={offset}
              onChange={setOffset}
            />
          </>
        ) : (
          <div className="empty-state">Loading…</div>
        )}
      </section>
    </>
  );
}
