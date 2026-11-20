import { Artifacts } from "./Artifacts";
import { useState } from "react";
import {
  Icon,
  Status,
  labelModel,
  type Run as RunRow,
  type Page,
} from "../shared";
import type { RunRecord } from "./types";
import {
  Card,
  Copy,
  Fields,
  Notice,
  apiRun,
  cmpHref,
  date,
  label,
  runHref,
  score,
  shortId,
  size,
  useRecord,
} from "./presentation";

function RunLinks({
  items,
}: {
  items: Pick<RunRow, "id" | "status" | "started_at">[];
}) {
  return (
    <ul className="rv-runlinks">
      {items.map((child) => (
        <li key={child.id}>
          <a href={runHref(child.id)}>
            <code>{shortId(child.id)}</code>{" "}
            <span>{date(child.started_at)}</span>
          </a>
          <Status value={child.status} />
        </li>
      ))}
    </ul>
  );
}
function Children({ run }: { run: RunRecord }) {
  const [offset, setOffset] = useState(0);
  const path = offset
    ? "/runs?" +
      new URLSearchParams({
        parent_run_id: run.id,
        limit: "25",
        offset: String(offset),
      })
    : "";
  const childPage = useRecord<Page<RunRow>>(path);
  return (
    <Card
      title="Reruns"
      extra={<span className="rv-count">{run.child_count}</span>}
    >
      {offset > 0 && !childPage.data ? (
        <Notice
          text={childPage.error || "Loading reruns…"}
          retry={childPage.error ? childPage.retry : undefined}
        />
      ) : run.child_count ? (
        <RunLinks items={offset ? childPage.data!.items : run.child_runs} />
      ) : (
        <p className="rv-sub">No child runs have been recorded.</p>
      )}
      {run.child_count > 25 && (
        <div className="rv-pager">
          <button
            className="rv-button"
            disabled={!offset}
            onClick={() => setOffset(offset - 25)}
          >
            Previous
          </button>
          <span>
            {offset + 1}–{Math.min(offset + 25, run.child_count)}
          </span>
          <button
            className="rv-button"
            disabled={offset + 25 >= run.child_count}
            onClick={() => setOffset(offset + 25)}
          >
            Next
          </button>
        </div>
      )}
    </Card>
  );
}

function RerunAction({
  run,
  onCreated,
}: {
  run: RunRecord;
  onCreated: (id: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const command = "mlw --url " + location.origin + " rerun " + run.id;
  async function repeat() {
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/v1" + apiRun(run.id) + "/rerun", {
        method: "POST",
      });
      const report = await response.json();
      if (!response.ok)
        throw Error(
          typeof report.detail === "string" ? report.detail : "Rerun failed.",
        );
      onCreated(report.run_id);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "Check the local connection and inspect the parent for new attempts.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="rerun-action">
      {run.local_runner_available && (
        <button
          className="rv-button rv-primary"
          disabled={busy}
          onClick={repeat}
        >
          <Icon name="refresh" size={15} />
          {busy ? "Retraining locally…" : "Rerun locally"}
        </button>
      )}
      <details className="rv-disclosure">
        <summary>Use a different Python environment</summary>
        <div className="rv-command">
          <code>{command}</code>
          <Copy text={command} name="Copy command" />
        </div>
      </details>
      {error && (
        <p className="action-error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

function Overview({
  run,
  onCreated,
}: {
  run: RunRecord;
  onCreated: (id: string) => void;
}) {
  const manifest = run.manifest;
  const counts = run.split_counts;
  const datasetLink =
    "#/datasets?version=" + encodeURIComponent(run.dataset_version_id);
  const hasModel = run.artifacts.some((item) => item.name === "model.pkl");
  const mayRerun =
    !run.evidence_issue &&
    manifest?.target === "cultivar" &&
    ["LogisticRegression", "DecisionTreeClassifier"].includes(
      manifest.classifier,
    );
  return (
    <div className="rv-panels">
      <Card title="Evaluation metrics">
        {Object.keys(run.metrics).length ? (
          <div className="rv-scores">
            {Object.entries(run.metrics).map(([key, value]) => (
              <div key={key}>
                <span>{label(key)}</span>
                <strong>{score(key, value)}</strong>
              </div>
            ))}
          </div>
        ) : (
          <p className="rv-sub">This run has no recorded metrics.</p>
        )}
        {manifest && (
          <p className="rv-foot">
            Validation labels {manifest.evaluation.labels.join(", ")} ·{" "}
            {manifest.evaluation.f1_average} F1 averaging
            {counts ? " · " + counts.validation + " validation rows" : ""}
          </p>
        )}
      </Card>
      <Card title="Model health">
        <ul className="rv-checks">
          <li>
            <span
              className={
                "rv-light " + (!run.evidence_issue ? "ready" : "review")
              }
            ></span>
            <div>
              <strong>Evaluation evidence</strong>
              <p>
                {run.evidence_issue ||
                  "The saved record passes the comparison evidence checks."}
              </p>
            </div>
          </li>
          <li>
            <span
              className={"rv-light " + (hasModel ? "ready" : "review")}
            ></span>
            <div>
              <strong>Fitted model artifact</strong>
              <p>
                {hasModel
                  ? "model.pkl is attached to this run."
                  : "No model.pkl was recorded. Inspect Artifacts for other model formats."}
              </p>
            </div>
          </li>
          {run.reproduction && (
            <li>
              <span
                className={
                  "rv-light " + (run.reproduction.matched ? "ready" : "review")
                }
              />
              <div>
                <strong>
                  {run.reproduction.matched
                    ? "Parent scores reproduced"
                    : "Parent scores differ"}
                </strong>
                <p>
                  Absolute tolerance {run.reproduction.absolute_tolerance}.{" "}
                  {Object.entries(run.reproduction.absolute_errors)
                    .map(([key, error]) => label(key) + " error " + error)
                    .join(" · ")}
                </p>
              </div>
            </li>
          )}
          {run.reproduction_issue && (
            <li>
              <span className="rv-light review" />
              <div>
                <strong>Rerun result unavailable</strong>
                <p>{run.reproduction_issue}</p>
              </div>
            </li>
          )}
        </ul>
      </Card>
      <Card
        title="Dataset snapshot"
        extra={
          <a href={datasetLink} className="rv-textlink">
            Data quality ↗
          </a>
        }
      >
        <div className="rv-dataset">
          <span className="rv-fileicon" aria-hidden="true">
            CSV
          </span>
          <div>
            <strong>{run.dataset_version.dataset_name}</strong>
            <p>
              {run.dataset_version.source_name} ·{" "}
              {size(run.dataset_version.size_bytes)}
            </p>
          </div>
        </div>
        <Fields
          values={{
            "Version ID": run.dataset_version_id,
            "SHA-256": run.dataset_version.digest,
          }}
        />
      </Card>
      <Card title="Data split">
        {counts ? (
          <>
            <div className="rv-split" aria-hidden="true">
              {Object.entries(counts).map(([part, n]) => (
                <span
                  key={part}
                  className={"rv-part-" + part}
                  style={{ flexGrow: n }}
                />
              ))}
            </div>
            <div className="rv-partition">
              {Object.entries(counts).map(([part, n]) => (
                <div key={part}>
                  <span className={"rv-dot rv-part-" + part}></span>
                  <span>{label(part)}</span>
                  <strong>{n} rows</strong>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="rv-sub">
            No verified row counts are available for this run.
          </p>
        )}
      </Card>
      <section className="panel rv-next">
        <span className="rv-next-icon">
          <Icon name="branch" size={20} />
        </span>
        <div>
          <h2>Next step</h2>
          {run.parent_run_id && (
            <p>
              <a
                className="rv-textlink"
                href={cmpHref(run.parent_run_id, run.id)}
              >
                Compare with parent →
              </a>
            </p>
          )}
          {mayRerun ? (
            <>
              <p>
                Fit the Wine recipe again on the saved rows. The new run records
                both validation scores and links back here.
              </p>
              <RerunAction run={run} onCreated={onCreated} />
            </>
          ) : (
            <>
              <p>
                {run.status === "RUNNING"
                  ? "Refresh after training finishes to inspect the completed record."
                  : run.evidence_issue
                    ? "Review the saved inputs and confirm which evidence the trainer recorded."
                    : "Inspect the feature types and missing values in this run’s dataset."}
              </p>
              <a className="rv-textlink" href={datasetLink}>
                Inspect dataset →
              </a>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
function Configuration({ run }: { run: RunRecord }) {
  const m = run.manifest;
  return (
    <div className="rv-panels">
      <Card title="Logged parameters">
        <Fields values={run.parameters} />
      </Card>
      {m ? (
        <>
          <Card title="Pipeline">
            <Fields
              values={{
                Classifier: m.classifier,
                Preprocessing: m.preprocessing,
                Target: m.target,
                Seed: m.seed,
              }}
            />
            <details className="rv-disclosure">
              <summary>{m.features.length} input features</summary>
              <p>{m.features.join(", ")}</p>
            </details>
          </Card>
          <Card title="Estimator hyperparameters">
            <Fields values={m.parameters} />
          </Card>
          <Card title="Environment">
            <Fields
              values={{ Python: m.python, Platform: m.platform, ...m.packages }}
            />
            <details className="rv-disclosure">
              <summary>Preprocessing parameters</summary>
              <Fields values={m.preprocessing_parameters} />
            </details>
          </Card>
        </>
      ) : (
        <Card title="Training manifest">
          <p className="rv-sub">
            {run.evidence_issue || "No supported manifest is available."}
          </p>
        </Card>
      )}
    </div>
  );
}
function Lineage({ run }: { run: RunRecord }) {
  return (
    <div className="rv-panels">
      <Card title="Input and output">
        <ol className="rv-lineage">
          <li>
            <span>Dataset version</span>
            <a
              href={
                "#/datasets?version=" +
                encodeURIComponent(run.dataset_version_id)
              }
            >
              {run.dataset_version.dataset_name} ·{" "}
              {shortId(run.dataset_version_id)}
            </a>
          </li>
          <li>
            <span>Experiment</span>
            <strong>{run.experiment_name}</strong>
          </li>
          <li>
            <span>Run</span>
            <strong>
              {shortId(run.id)} · {labelModel(run, run.manifest)}
            </strong>
          </li>
          <li>
            <span>Saved outputs</span>
            <strong>{run.artifacts.length} artifacts</strong>
          </li>
        </ol>
      </Card>
      <div className="rv-stack">
        <Card title="Parent run">
          {run.parent_run_id ? (
            <>
              <a className="rv-textlink" href={runHref(run.parent_run_id)}>
                Open parent {shortId(run.parent_run_id)} ↗
              </a>
              <p>
                <a
                  className="rv-textlink"
                  href={cmpHref(run.parent_run_id, run.id)}
                >
                  Compare with parent →
                </a>
              </p>
            </>
          ) : (
            <p className="rv-sub">This run has no recorded parent.</p>
          )}
        </Card>
        <Children run={run} />
      </div>
    </div>
  );
}
const sections = ["Overview", "Configuration", "Lineage", "Artifacts"] as const;
type RunActions = {
  tab: string | null;
  onCompare: (id: string) => void;
  onCreated: (id: string) => void;
};
function LoadedRun({
  run,
  tab,
  onCompare,
  onCreated,
}: { run: RunRecord } & RunActions) {
  const section =
    sections.find((item) => item.toLowerCase() === tab) || "Overview";
  return (
    <div className="rv-view">
      <a className="rv-back" href="#/runs">
        ← Experiment explorer
      </a>
      <div className="rv-titlebar">
        <div>
          <div className="rv-context">
            {run.experiment_name} <Status value={run.status} />
          </div>
          <h1 className="page-title">{labelModel(run, run.manifest)}</h1>
          <p className="rv-sub">
            <code>{run.id}</code> · {date(run.started_at)}
          </p>
        </div>
        <div className="rv-actions">
          <Copy text={run.id} name="Copy run ID" />
          <a
            className="rv-button"
            href={"#/qa?run=" + encodeURIComponent(run.id)}
          >
            Ask about this run
          </a>
          <button
            type="button"
            className="rv-button rv-primary"
            onClick={() => onCompare(run.id)}
          >
            Compare run →
          </button>
        </div>
      </div>
      <div className="rv-tabs" role="group" aria-label="Run sections">
        {sections.map((item) => (
          <button
            type="button"
            aria-pressed={section === item}
            key={item}
            onClick={() => {
              location.hash =
                runHref(run.id) +
                (item === "Overview" ? "" : "?tab=" + item.toLowerCase());
            }}
          >
            {item}
          </button>
        ))}
      </div>
      {section === "Overview" && <Overview run={run} onCreated={onCreated} />}
      {section === "Configuration" && <Configuration run={run} />}
      {section === "Lineage" && <Lineage run={run} />}
      {section === "Artifacts" && <Artifacts run={run} />}
    </div>
  );
}
export function RunDetail({
  id,
  tab,
  onCompare,
  onCreated,
}: { id: string } & RunActions) {
  const state = useRecord<RunRecord>(apiRun(id) + "/detail");
  return state.data ? (
    <LoadedRun
      key={id}
      run={state.data}
      tab={tab}
      onCompare={onCompare}
      onCreated={onCreated}
    />
  ) : (
    <div className="rv-view">
      <a className="rv-back" href="#/runs">
        ← Experiment explorer
      </a>
      <h1 className="page-title">Run details</h1>
      <Notice
        text={state.error || "Loading run details…"}
        retry={state.error ? state.retry : undefined}
      />
    </div>
  );
}
