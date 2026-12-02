import { useState } from "react";
import {
  ErrorBox,
  Icon,
  labelModel,
  needsReview,
  useData,
  type Dataset,
  type Page,
  type Profile,
  type Run,
} from "./shared";
import type { RunRecord } from "./runs/types";

export function LatestEvidence({
  reportedErrors,
  refresh,
  datasetError,
  emptyWorkspace,
  latest,
  revision,
}: {
  reportedErrors: (string | undefined)[];
  refresh: () => void;
  datasetError?: string;
  emptyWorkspace: boolean;
  latest?: Dataset;
  revision: number;
}) {
  const newest = useData<Page<Run>>("/runs?status=COMPLETED&limit=1", revision);
  const run = newest.data?.items[0];
  const detail = useData<RunRecord>(
    run ? "/runs/" + encodeURIComponent(run.id) + "/detail" : null,
    revision,
  );
  const [requested, setRequested] = useState("");
  // Keep loading a large snapshot an explicit action on the explorer.
  const scan =
    latest && (latest.size_bytes <= 1024 * 1024 || requested === latest.id);
  const snapshot = useData<Profile>(
    scan
      ? "/dataset-versions/" + encodeURIComponent(latest.id) + "/profile"
      : null,
    revision,
  );
  const profile = snapshot.data;
  function failure(message: string, fallback: string) {
    return reportedErrors.includes(message) ? (
      <p className="evidence-body">{fallback}</p>
    ) : (
      <ErrorBox message={message} onRetry={refresh} />
    );
  }
  return (
    <div className="evidence-grid">
      <section className="panel evidence-card">
        <div className="panel-head">
          <h2>
            <Icon name="target" />
            Model health
          </h2>
          {run && (
            <a href={"#/runs/" + run.id} className="text-link">
              Inspect run →
            </a>
          )}
        </div>
        {newest.error || detail.error ? (
          failure(newest.error || detail.error!, "Model health unavailable.")
        ) : run ? (
          <div className="evidence-body">
            <div className="evidence-owner">
              <span className="stat-icon neutral-icon">
                <Icon name="flask" />
              </span>
              <div>
                <strong>{labelModel(run)}</strong>
                <small>Latest completed run · {run.experiment_name}</small>
              </div>
            </div>
            {detail.data ? (
              <>
                <div className="evidence-values">
                  <div>
                    <b>
                      {run.metrics.validation_accuracy === undefined
                        ? "—"
                        : run.metrics.validation_accuracy.toLocaleString(
                            undefined,
                            { style: "percent", maximumFractionDigits: 2 },
                          )}
                    </b>
                    <small>Validation accuracy</small>
                  </div>
                  <div>
                    <b>{run.metrics.validation_f1_macro?.toFixed(3) ?? "—"}</b>
                    <small>Macro-F1</small>
                  </div>
                  <div>
                    <b>{detail.data.split_counts?.validation ?? "—"}</b>
                    <small>Validation rows</small>
                  </div>
                </div>
                <p
                  className={
                    "evidence-note " +
                    (detail.data.evidence_issue ? "attention" : "")
                  }
                >
                  <Icon
                    name={detail.data.evidence_issue ? "alert" : "done"}
                    size={15}
                  />
                  {detail.data.evidence_issue ||
                    "Evaluation record available for comparison."}
                </p>
              </>
            ) : (
              <p role="status">Reading evaluation evidence…</p>
            )}
          </div>
        ) : (
          <p className="evidence-body">
            {newest.data
              ? "Completed runs will show their validation evidence here."
              : "Loading the latest completed run…"}
          </p>
        )}
      </section>
      <section className="panel evidence-card">
        <div className="panel-head">
          <h2>
            <Icon name="microscope" />
            Data quality
          </h2>
          {latest && (
            <a
              href={"#/datasets?version=" + encodeURIComponent(latest.id)}
              className="text-link"
            >
              Inspect snapshot →
            </a>
          )}
        </div>
        <div className="evidence-body">
          {datasetError ? (
            failure(datasetError, "Data quality unavailable.")
          ) : latest ? (
            <>
              <div className="evidence-owner">
                <span className="stat-icon neutral-icon">
                  <Icon name="data" />
                </span>
                <div>
                  <strong>{latest.dataset_name}</strong>
                  <small>Latest snapshot · {latest.source_name}</small>
                </div>
              </div>
              {snapshot.error ? (
                failure(snapshot.error, "Dataset profile unavailable.")
              ) : profile ? (
                <>
                  <div className="evidence-values">
                    <div>
                      <b>{profile.rows.toLocaleString()}</b>
                      <small>Rows</small>
                    </div>
                    <div>
                      <b>{profile.column_count}</b>
                      <small>Columns</small>
                    </div>
                    <div>
                      <b>
                        {
                          Object.values(profile.columns).filter(needsReview)
                            .length
                        }
                      </b>
                      <small>Flagged columns</small>
                    </div>
                  </div>
                  <p className="evidence-note">
                    <Icon name="microscope" size={15} />
                    Checks cover blanks, non-finite and constant values.
                  </p>
                </>
              ) : scan ? (
                <p role="status">Reading the CSV snapshot…</p>
              ) : (
                <button
                  className="button"
                  onClick={() => setRequested(latest.id)}
                >
                  Profile snapshot ({(latest.size_bytes / 1048576).toFixed(1)}{" "}
                  MiB)
                </button>
              )}
            </>
          ) : (
            emptyWorkspace && <p>Import a CSV to inspect column quality.</p>
          )}
        </div>
      </section>
    </div>
  );
}
