import { MetricSummary } from "../MetricColumns";
import { RunTime, Relationship } from "../RunIdentity";
import { RunCharts } from "../charts/RunCharts";
import { RunLogs } from "./RunLogs";
import { LineageMap } from "./LineageMap";
import { Predictions } from "./Predictions";
import { ModelPlayground } from "./ModelPlayground";
import { Artifacts, useArtifactPage } from "./Artifacts";
import { lazy, Suspense, useEffect, useState } from "react";
import {
  Icon,
  Status,
  labelModel,
  recordedStudioConfiguration,
  type Run as RunRow,
  type Page,
} from "../shared";
import type { RunNavigationContext, RunRecord } from "./types";
import {
  Card,
  Copy,
  Fields,
  Notice,
  apiRun,
  cmpHref,
  label,
  runHref,
  rowFromQuery,
  shortId,
  size,
  useRecord,
} from "./presentation";

const StudioPredictions = lazy(() =>
  import("../TrainingStudio").then(
    ({ StudioPredictions }) => ({
      default: StudioPredictions,
    }),
    () => ({
      default: () => (
        <Notice
          text="Could not load Studio predictions."
          retry={() => location.reload()}
        />
      ),
    }),
  ),
);

function RunLinks({
  items,
}: {
  items: Pick<RunRow, "id" | "status" | "started_at" | "display_label">[];
}) {
  return (
    <ul className="rv-runlinks">
      {items.map((child) => (
        <li key={child.id}>
          <a href={runHref(child.id)}>
            <code>{child.display_label ?? shortId(child.id)}</code>{" "}
            <span>
              <RunTime value={child.started_at} expanded />
            </span>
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
  const storageKey = "mlw.rerun." + run.id;
  const [pending, setPending] = useState(() => {
    try {
      return localStorage.getItem(storageKey);
    } catch {
      return null;
    }
  });
  function rememberAttempt(operation: string | null) {
    setPending(operation);
    try {
      if (operation) localStorage.setItem(storageKey, operation);
      else localStorage.removeItem(storageKey);
    } catch {
      // This visit can still recover the same operation in memory.
    }
  }
  const command = "mlw --url " + location.origin + " rerun " + run.id;
  async function repeat() {
    setBusy(true);
    setError("");
    try {
      const operation = pending ?? crypto.randomUUID();
      rememberAttempt(operation);
      const query = new URLSearchParams({ operation_id: operation });
      const response = await fetch(
        "/api/v1" + apiRun(run.id) + "/rerun?" + query,
        {
          method: "POST",
        },
      );
      const report = await response.json();
      if (!response.ok) {
        if (response.status === 422) rememberAttempt(null);
        setError(
          typeof report.detail === "string" ? report.detail : "Rerun failed.",
        );
        return;
      }
      if (typeof report.run_id !== "string")
        throw Error("Missing rerun result.");
      rememberAttempt(null);
      onCreated(report.run_id);
    } catch {
      setError(
        "The rerun result could not be confirmed. Choose Recover rerun to check the same attempt.",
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
          {busy
            ? "Checking rerun…"
            : pending
              ? "Recover rerun"
              : "Rerun locally"}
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
  const studio = Object.hasOwn(run.parameters, "studio.config.v1");
  const studioEvaluation =
    studio &&
    run.status === "COMPLETED" &&
    Boolean(run.artifact_references["studio-evaluation.v1.json"]);
  const datasetLink =
    "#/datasets?version=" + encodeURIComponent(run.dataset_version_id);
  const hasModel = Boolean(run.artifact_references["model.pkl"]);
  const mayRerun =
    !run.evidence_issue &&
    manifest?.target === "cultivar" &&
    ["LogisticRegression", "DecisionTreeClassifier"].includes(
      manifest.classifier,
    );
  return (
    <div className="rv-panels">
      {run.status === "FAILED" && (
        <Card title="Recorded failure">
          {run.failure_log ? (
            <>
              <p>{run.failure_log.message}</p>
              <RunTime value={run.failure_log.recorded_at} expanded />
            </>
          ) : (
            <p>No error message was recorded.</p>
          )}
          <p>
            <a className="rv-textlink" href={runHref(run.id) + "?tab=logs"}>
              Open run logs
            </a>
          </p>
        </Card>
      )}
      <Card
        title={
          run.parameters.model === "kmeans"
            ? "Exploratory metrics · all rows"
            : "Evaluation metrics"
        }
      >
        {run.parameters.model === "kmeans" && run.status === "COMPLETED" && (
          <a
            className="rv-textlink"
            href={"#/runs/" + run.id + "?tab=predictions"}
          >
            Inspect assignments and centroids
          </a>
        )}
        {Object.keys(run.metrics).length ? (
          <div className="rv-scores">
            {Object.keys(run.metrics).map((key) => (
              <div key={key}>
                <span>{label(key)}</span>
                <MetricSummary run={run} name={key} />
              </div>
            ))}
          </div>
        ) : (
          <p className="rv-sub">This run has no recorded metrics.</p>
        )}
        {Object.keys(run.metrics).length > 0 && (
          <details className="prediction-disclosure">
            <summary>Exact recorded metrics</summary>
            <Fields values={run.metrics} />
          </details>
        )}
        {manifest && (
          <p className="rv-foot">
            Validation labels {manifest.evaluation.labels.join(", ")} ·{" "}
            {manifest.evaluation.f1_average} F1 averaging
            {counts
              ? " · " +
                counts.validation +
                " validation rows · " +
                counts.test +
                " held out and unscored"
              : ""}
          </p>
        )}
      </Card>
      <Card title="Recorded evidence">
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
                  (studio
                    ? "A Studio evaluation is registered. Open Studio to inspect the recorded evidence."
                    : "The saved record passes the comparison evidence checks.")}
              </p>
              {studioEvaluation && (
                <a
                  className="rv-textlink"
                  href={"#/studio?" + new URLSearchParams({ job: run.id })}
                >
                  Open Studio evaluation
                </a>
              )}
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
                  <span>
                    {part === "test"
                      ? "Test (held out, unscored)"
                      : label(part)}
                  </span>
                  <strong>{n} rows</strong>
                </div>
              ))}
            </div>
          </>
        ) : (
          <p className="rv-sub">
            {run.parameters.model === "kmeans"
              ? "All observations used for fitting. No held-out performance."
              : studioEvaluation
                ? "Open Studio evaluation for the recorded training, validation and held-out test counts."
                : "No verified row counts are available for this run."}
          </p>
        )}
      </Card>
      <section className="panel rv-next">
        <span className="rv-next-icon">
          <Icon name="branch" size={20} />
        </span>
        <div>
          <h2>Next step</h2>
          {run.status === "FAILED" && (
            <p>
              <a className="rv-textlink" href={runHref(run.id) + "?tab=logs"}>
                Read failure logs →
              </a>
            </p>
          )}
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
                  ? "If training is still active, refresh after it finishes. If it stopped, open the recovery instructions."
                  : run.evidence_issue
                    ? "Review the saved inputs and confirm which evidence the trainer recorded."
                    : "Inspect the feature types and missing values in this run’s dataset."}
              </p>
              {run.status === "RUNNING" && (
                <p>
                  <a
                    className="rv-textlink"
                    href="#/help?topic=interrupted-run"
                  >
                    Recover an interrupted run
                  </a>
                </p>
              )}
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
  const studio = Object.hasOwn(run.parameters, "studio.config.v1");
  const config = recordedStudioConfiguration(run.parameters);
  const features = config?.features ?? m?.features;
  const orderedFeatures =
    Array.isArray(features) &&
    features.every((item) => typeof item === "string")
      ? (features as string[])
      : [];
  const parameters = config?.parameters ?? m?.parameters;
  const settings =
    parameters && typeof parameters === "object" && !Array.isArray(parameters)
      ? (parameters as Record<string, unknown>)
      : undefined;
  const fields = Object.fromEntries(
    Object.entries(settings ?? {}).map(([key, value]) => [
      label(key) === key ? key : label(key) + " (" + key + ")",
      value,
    ]),
  );
  return (
    <div className="rv-panels">
      <Card title="Logged parameters">
        <details className="rv-disclosure">
          <summary>Exact logged values</summary>
          <Fields values={run.parameters} />
        </details>
      </Card>
      {studio ? (
        <Card title="Studio configuration">
          {config ? (
            <>
              <Fields
                values={{
                  Recipe: config.recipe,
                  Target:
                    config.recipe === "kmeans"
                      ? "None · feature-only"
                      : config.target,
                  Seed: config.seed,
                }}
              />
              <h3>Ordered input features</h3>
              <ol>
                {orderedFeatures.map((name, index) => (
                  <li key={index}>{name}</li>
                ))}
              </ol>
              {settings && (
                <>
                  <h3>Recorded hyperparameters</h3>
                  <Fields values={fields} />
                </>
              )}
            </>
          ) : (
            <p>
              Structured Studio configuration unavailable. See the exact logged
              values.
            </p>
          )}
        </Card>
      ) : m ? (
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
              <ol>
                {orderedFeatures.map((name, index) => (
                  <li key={index}>{name}</li>
                ))}
              </ol>
            </details>
          </Card>
          <Card title="Estimator hyperparameters">
            <Fields values={fields} />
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
function Lineage({
  run,
  artifactOffset,
}: {
  run: RunRecord;
  artifactOffset: number;
}) {
  return (
    <div className="rv-stack">
      <LineageMap run={run} artifactOffset={artifactOffset} />
      <div className="rv-panels">
        <Card title="Parent run">
          {run.parent_run_id ? (
            <>
              <a className="rv-textlink" href={runHref(run.parent_run_id)}>
                Open parent {run.parent_label ?? shortId(run.parent_run_id)} ↗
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
const sections = [
  "Overview",
  "Configuration",
  "Lineage",
  "Charts",
  "Predictions",
  "Playground",
  "Artifacts",
  "Logs",
] as const;
type RunActions = {
  tab: string | null;
  context: URLSearchParams;
  onContext: (run: RunNavigationContext) => void;
  artifactOffset: number;
  onCompare: (id: string) => void;
  onCreated: (id: string) => void;
};
function LoadedRun({
  verify,
  artifactPage,
  run,
  context,
  onContext,
  tab,
  artifactOffset,
  onCompare,
  onCreated,
}: {
  run: RunRecord;
  verify: () => void;
  artifactPage: ReturnType<typeof useArtifactPage>;
} & RunActions) {
  useEffect(() => {
    onContext({
      id: run.id,
      model: labelModel(run, run.manifest),
      experiment: run.experiment_name,
      studioEndedWithoutResult:
        run.status === "FAILED" &&
        Object.hasOwn(run.parameters, "studio.config.v1"),
    });
  }, [run, onContext]);
  const section =
    sections.find((item) => item.toLowerCase() === tab) || "Overview";
  return (
    <div className="rv-view">
      <a className="rv-back" href="#/runs">
        ← Run explorer
      </a>
      <div className="rv-titlebar">
        <div>
          <div className="rv-context">
            <a
              className="rv-textlink"
              href={
                "#/runs?" +
                new URLSearchParams({ experiment_id: run.experiment_id })
              }
            >
              {run.experiment_name}
            </a>{" "}
            <Status value={run.status} />
          </div>
          <h1 className="page-title">{labelModel(run, run.manifest)}</h1>
          <div>
            {" "}
            <a
              className="rv-textlink"
              href={
                "#/datasets?version=" +
                encodeURIComponent(run.dataset_version_id)
              }
            >
              Dataset snapshot · {run.dataset_version.dataset_name}
            </a>
          </div>
          <Relationship run={run} />
          <p className="rv-sub">{run.display_label}</p>
          <details className="prediction-disclosure run-identity-details">
            <summary>Run identity</summary>
            <p>
              <code>{run.id}</code>
            </p>
            <p>
              Started <RunTime value={run.started_at} expanded />
            </p>
            {run.ended_at && (
              <p>
                Ended <RunTime value={run.ended_at} expanded />
              </p>
            )}
            <Copy text={run.started_at} name="Copy exact timestamp" />
          </details>
        </div>
        <div className="rv-actions">
          {run.parent_run_id && run.status === "COMPLETED" && (
            <button className="rv-button" onClick={verify}>
              Verify evidence
            </button>
          )}
          <Copy text={run.id} name="Copy run ID" />
          {Object.hasOwn(run.parameters, "studio.config.v1") && (
            <a
              className="rv-button"
              href={"#/studio?job=" + encodeURIComponent(run.id)}
            >
              Open Training Studio
            </a>
          )}
          <a
            className="rv-button"
            href={"#/models?run_id=" + encodeURIComponent(run.id)}
          >
            Fitted models
          </a>
          <a
            className="rv-button"
            href={"#/qa?run=" + encodeURIComponent(run.id)}
          >
            Ask about this run
          </a>
          <button
            type="button"
            className={
              section === "Overview" && run.local_runner_available
                ? "rv-button"
                : "rv-button rv-primary"
            }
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
              const params = new URLSearchParams();
              if (item !== "Overview") params.set("tab", item.toLowerCase());
              if (artifactOffset)
                params.set("artifact_offset", String(artifactOffset));
              location.hash =
                runHref(run.id) + (params.size ? "?" + params : "");
            }}
          >
            {item}
          </button>
        ))}
      </div>
      {section === "Overview" && <Overview run={run} onCreated={onCreated} />}
      {section === "Configuration" && <Configuration run={run} />}
      {section === "Lineage" && (
        <Lineage run={run} artifactOffset={artifactOffset} />
      )}
      {section === "Charts" && <RunCharts run={run} />}
      {section === "Predictions" &&
        (Object.hasOwn(run.parameters, "studio.config.v1") ? (
          <>
            {run.status === "COMPLETED" &&
            run.artifact_references["studio-evaluation.v1.json"] ? (
              <Suspense
                fallback={<p role="status">Opening recorded predictions…</p>}
              >
                <StudioPredictions key={run.id} run={run.id} />
              </Suspense>
            ) : (
              <Card title="Studio predictions">
                <Notice text="Studio validation predictions are unavailable for this run." />
              </Card>
            )}
          </>
        ) : (
          <Predictions
            id={run.id}
            context={context}
            mayHavePlayground={Boolean(
              run.artifact_references["inference-model.v1.json"],
            )}
          />
        ))}
      {section === "Playground" && (
        <ModelPlayground key={run.id} id={run.id} row={rowFromQuery(context)} />
      )}
      {section === "Logs" && <RunLogs id={run.id} />}
      {section === "Artifacts" && (
        <Artifacts run={run} offset={artifactOffset} page={artifactPage} />
      )}
    </div>
  );
}
export function RunDetail({
  id,
  context,
  onContext,
  tab,
  artifactOffset,
  onCompare,
  onCreated,
}: { id: string } & RunActions) {
  const state = useRecord<RunRecord>(
    apiRun(id) + "/detail?artifact_view=compact",
  );
  const artifactPage = useArtifactPage(
    tab === "artifacts" ? id : null,
    artifactOffset,
  );
  return state.data ? (
    <LoadedRun
      key={id}
      verify={state.retry}
      artifactPage={artifactPage}
      run={state.data}
      tab={tab}
      context={context}
      onContext={onContext}
      artifactOffset={artifactOffset}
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
