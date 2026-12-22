import { ClusterResults, type Cluster } from "./ClusterResults";
import { RegressionResults, type Regression } from "./Regression";
import { ExactProbabilities } from "./runs/PredictionEvidence";
import { lazy, useRef, useState } from "react";
import {
  api,
  ErrorBox,
  Pager,
  useData,
  type Dataset,
  type Profile,
  type Page,
} from "./shared";
import { ChartPanel } from "./charts/ChartPanel";
import type { History } from "./charts/history";
import {
  completedStudioPhases as completed,
  type useStudioJob,
  type StudioJob,
} from "./studioJob";
import {
  Card,
  Fields,
  cmpHref,
  runHref,
  runTab,
  score,
} from "./runs/presentation";

const HistoryChart = lazy(() =>
  import("./charts/HistoryChart").then((module) => ({
    default: module.HistoryChart,
  })),
);
type Rule = { label: string; default: number; min: number; max: number };
type Recipe = {
  label: string;
  preprocessing: string;
  history: boolean;
  parameters: Record<string, Rule>;
};
type Recipes = {
  enabled: boolean;
  task: string;
  recipes: Record<string, Recipe>;
};
type Epoch = {
  epoch: number;
  training_accuracy: number;
  validation_accuracy: number;
  training_loss: number;
  validation_loss: number;
};
type Configuration = {
  operation_id: string;
  dataset_version_id: string;
  experiment: string;
  recipe: string;
  target: string | null;
  features: string[];
  seed: number;
  parameters: Record<string, number>;
};
type Evaluation =
  | Cluster
  | Regression
  | {
      task: "classification";
      numerical_export_digest?: string;
      run_id: string;
      recipe: string;
      metrics: Record<string, number>;
      split: Record<string, number[]>;
      classes: string[];
      predictions?: {
        index: number;
        observed: string;
        predicted: string;
        probabilities: number[];
      }[];
      history?: History;
    };

const workspaceDraft = "mlw.studio.pending.v1";

function historyFrom(epochs: Epoch[]): History {
  return {
    version: 1,
    step_label: "Epoch",
    steps: epochs.map((e) => e.epoch),
    metrics: (
      [
        ["Accuracy", "fraction", "training_accuracy", "validation_accuracy"],
        ["Log loss", "number", "training_loss", "validation_loss"],
      ] as const
    ).map(([name, unit, train, valid]) => ({
      name,
      unit,
      series: [
        { name: "Training", values: epochs.map((e) => e[train]) },
        { name: "Validation", values: epochs.map((e) => e[valid]) },
      ],
    })),
  };
}

export function StudioPredictions({ run }: { run: string }) {
  const evaluation = useData<Evaluation>(
    "/studio/jobs/" + encodeURIComponent(run) + "/evaluation",
  );
  if (evaluation.error)
    return <ErrorBox message={evaluation.error} onRetry={evaluation.retry} />;
  if (!evaluation.data)
    return <p role="status">Checking recorded predictions…</p>;
  return (
    <EvaluationPanel
      key={run}
      run={run}
      evaluation={evaluation.data}
      showRows
    />
  );
}

function EvaluationPanel({
  evaluation,
  run,
  showRows = false,
}: {
  evaluation: Evaluation;
  run: string;
  showRows?: boolean;
}) {
  if (evaluation.task === "clustering")
    return (
      <Card title="Exploratory clustering">
        <ClusterResults key={run} doc={evaluation} />
        <div className="rv-actions">
          {evaluation.numerical_export_digest && (
            <a className="rv-button" href={runTab(run, "playground")}>
              Open Playground
            </a>
          )}
          <a className="rv-button" href={runHref(run)}>
            Open run
          </a>
          <a className="rv-button" href={cmpHref(run, "")}>
            Compare clusters
          </a>
          <a
            className="rv-button"
            href={"#/models?run_id=" + encodeURIComponent(run)}
          >
            Open Model Registry
          </a>
        </div>
      </Card>
    );
  return (
    <Card title="Validation evaluation">
      {evaluation.task === "regression" ? (
        <RegressionResults doc={evaluation} open={showRows} />
      ) : (
        <ClassificationResults evaluation={evaluation} showRows={showRows} />
      )}
      {evaluation.numerical_export_digest && (
        <a className="rv-button" href={runTab(run, "playground")}>
          Open Playground
        </a>
      )}
      <EvaluationLinks
        run={run}
        showRows={showRows}
        history={!!evaluation.history}
      />
    </Card>
  );
}
function ClassificationResults({
  evaluation,
  showRows,
}: {
  evaluation: Exclude<Evaluation, Regression | Cluster>;
  showRows: boolean;
}) {
  const [index, setIndex] = useState(0);
  const rows = evaluation.predictions ?? [];
  const row = rows[index];
  return (
    <>
      <p>Recorded recipe · {evaluation.recipe}</p>
      <div className="rv-scores">
        <div>
          <span>Validation accuracy</span>
          <strong>
            {score(
              "validation_accuracy",
              evaluation.metrics.validation_accuracy,
            )}
          </strong>
        </div>
        <div>
          <span>Macro-F1</span>
          <strong>
            {score(
              "validation_f1_macro",
              evaluation.metrics.validation_f1_macro,
            )}
          </strong>
        </div>
      </div>
      <p>
        {evaluation.split.train.length} training ·{" "}
        {evaluation.split.validation.length} validation ·{" "}
        {evaluation.split.test.length} held out and unscored
      </p>
      <details className="prediction-disclosure">
        <summary>Exact metrics</summary>
        <Fields values={evaluation.metrics} />
      </details>
      {row ? (
        <details className="prediction-disclosure" open={showRows}>
          <summary>Recorded validation predictions</summary>
          <div className="rv-actions">
            <button
              type="button"
              className="rv-button"
              disabled={index === 0}
              onClick={() => setIndex(index - 1)}
            >
              Previous row
            </button>
            <button
              type="button"
              className="rv-button"
              disabled={index + 1 === rows.length}
              onClick={() => setIndex(index + 1)}
            >
              Next row
            </button>
          </div>
          <p role="status">
            Row {evaluation.numerical_export_digest ? row.index + 1 : row.index}{" "}
            · Observed {row.observed} · Predicted {row.predicted}
          </p>
          {evaluation.numerical_export_digest && (
            <a
              className="rv-textlink"
              href={runTab(evaluation.run_id, "playground", row.index)}
            >
              Try this row in Playground
            </a>
          )}
          <ExactProbabilities
            columns={["Recorded probability"]}
            rows={evaluation.classes.map((label, i) => ({
              label,
              values: [row.probabilities[i]],
            }))}
          />
        </details>
      ) : (
        <p>Validation predictions unavailable.</p>
      )}
    </>
  );
}
function EvaluationLinks({
  run,
  showRows,
  history,
}: {
  run: string;
  showRows: boolean;
  history: boolean;
}) {
  return (
    <div className="rv-actions">
      {showRows ? (
        <a
          className="rv-button"
          href={"#/studio?" + new URLSearchParams({ job: run })}
        >
          Open Studio evaluation
        </a>
      ) : (
        <a className="rv-button" href={runTab(run, "predictions")}>
          View recorded predictions
        </a>
      )}
      <a className="rv-button" href={runHref(run)}>
        Open run
      </a>
      <a className="rv-button" href={cmpHref(run, "")}>
        Compare as baseline
      </a>
      <a
        className="rv-button"
        href={"#/models?run_id=" + encodeURIComponent(run)}
      >
        Open Model Registry
      </a>
      {history && (
        <a className="rv-button" href={runTab(run, "charts")}>
          Open saved learning curves
        </a>
      )}
    </div>
  );
}

export function TrainingStudio({
  params,
  request,
}: {
  params: URLSearchParams;
  request: ReturnType<typeof useStudioJob>;
}) {
  const [task, setTask] = useState("classification");
  const regression = task === "regression",
    cluster = task === "clustering";
  const catalog = useData<Recipes>(
    "/studio/recipes" + (task !== "classification" ? "?task=" + task : ""),
  );
  const [offset, setOffset] = useState(0);
  const datasets = useData<Page<Dataset>>(
    "/dataset-versions?limit=25&offset=" + offset,
  );
  const [snapshot, setSnapshot] = useState(
    params.get("dataset_version_id") ?? "",
  );
  const columns = useData<{ columns: string[] }>(
    snapshot
      ? "/studio/datasets/" + encodeURIComponent(snapshot) + "/columns"
      : null,
  );
  const [recipe, setRecipe] = useState("decision-tree");
  const [target, setTarget] = useState("");
  const [features, setFeatures] = useState<string[]>([]);
  const profile = useData<Profile>(
    columns.data
      ? "/dataset-versions/" + encodeURIComponent(snapshot) + "/profile"
      : null,
  );
  const candidates = (columns.data?.columns ?? []).filter(
    (name) => name !== target,
  );
  function column(name: string) {
    const values = profile.data?.columns;
    return values && Object.hasOwn(values, name) ? values[name] : undefined;
  }
  function featureIssue(name: string) {
    const info = column(name);
    if (info?.type === "text") return "Contains non-numeric values";
    if (info?.missing || info?.type === "empty") return "Contains blank values";
    if (info?.non_finite_count) return "Contains non-finite values";
    return "";
  }
  const eligible = candidates.filter((name) => !featureIssue(name));
  const targetInfo = column(target);
  const targetIssue =
    profile.data && profile.data.rows < 20
      ? "At least 20 data rows are required."
      : regression
        ? featureIssue(target)
        : targetInfo?.missing || targetInfo?.constant_nonblank
          ? "This target has blanks or only one class. Choose another target."
          : "";
  const checking = Boolean(columns.data && !profile.data && !profile.error);
  const [seed, setSeed] = useState(42);
  const [experiment, setExperiment] = useState("Training Studio");
  const [overrides, setOverrides] = useState<Record<string, number>>({});
  const [pending, setPending] = useState(false);
  const [actionError, setActionError] = useState("");
  const [draft, setDraft] = useState<Configuration | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(workspaceDraft) ?? "null");
    } catch {
      return null;
    }
  });
  const submitBusy = useRef(false);
  const job = request.job;
  const operation = params.get("job") ?? request.key;
  const busy = Boolean(operation && (!job || !completed.has(job.phase)));
  const evaluation = useData<Evaluation>(
    job?.phase === "completed" && operation
      ? "/studio/jobs/" + encodeURIComponent(operation) + "/evaluation"
      : null,
  );
  const selected = catalog.data?.recipes[recipe];
  const canStart = Boolean(
    catalog.data?.enabled &&
      selected &&
      snapshot &&
      columns.data &&
      (cluster || target) &&
      features.length &&
      !checking &&
      !targetIssue &&
      features.every((name) => eligible.includes(name)) &&
      !busy &&
      !pending &&
      !draft,
  );
  const epochs = job?.epochs;
  const history =
    evaluation.data?.history ??
    (epochs?.length ? historyFrom(epochs) : undefined);

  async function start(config: Configuration) {
    if (submitBusy.current) return;
    submitBusy.current = true;
    setPending(true);
    setDraft(config);
    try {
      sessionStorage.setItem(workspaceDraft, JSON.stringify(config));
    } catch {
      /* The active page retains the operation ID in memory. */
    }
    setActionError("");
    try {
      await api<StudioJob>("/studio/jobs", undefined, JSON.stringify(config));
      setDraft(null);
      try {
        sessionStorage.removeItem(workspaceDraft);
      } catch {
        /* The request was acknowledged. */
      }
      if (location.hash.startsWith("#/studio"))
        location.hash = "#/studio?job=" + config.operation_id;
    } catch (error) {
      setActionError((error as Error).message);
    } finally {
      submitBusy.current = false;
      setPending(false);
    }
  }

  async function cancel() {
    if (!operation) return;
    setActionError("");
    setPending(true);
    try {
      await api<StudioJob>(
        "/studio/jobs/" + encodeURIComponent(operation) + "/cancel",
        undefined,
        "{}",
      );
      request.retry();
    } catch (error) {
      setActionError((error as Error).message);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="rv-view">
      <h1 className="page-title">Training Studio</h1>
      <p className="rv-sub">
        Fit local classification, regression and clustering models.
      </p>
      {catalog.error && (
        <ErrorBox message={catalog.error} onRetry={catalog.retry} />
      )}
      {catalog.data?.enabled === false && (
        <p role="status">
          Training requires the installed Windows runtime with ML dependencies.
        </p>
      )}
      <div className="studio-layout">
        <Card title="New training configuration">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (!canStart) return;
              void start({
                operation_id: crypto.randomUUID(),
                dataset_version_id: snapshot,
                experiment,
                recipe,
                target: cluster ? null : target,
                features,
                seed,
                parameters: Object.fromEntries(
                  Object.entries(selected?.parameters ?? {}).map(
                    ([name, rule]) => [name, overrides[name] ?? rule.default],
                  ),
                ),
              });
            }}
          >
            <fieldset
              className="studio-controls"
              disabled={busy || pending || Boolean(draft)}
            >
              <label>
                Dataset version
                <select
                  value={snapshot}
                  onChange={(event) => {
                    setSnapshot(event.target.value);
                    setTarget("");
                    setFeatures([]);
                  }}
                >
                  <option value="">Select dataset version</option>
                  {snapshot &&
                    !datasets.data?.items.some(
                      (item) => item.id === snapshot,
                    ) && <option value={snapshot}>{snapshot}</option>}
                  {datasets.data?.items.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.dataset_name} · {item.source_name} ·{" "}
                      {item.id.slice(0, 8)}
                    </option>
                  ))}
                </select>
              </label>
              {datasets.data && datasets.data.total > datasets.data.limit && (
                <Pager {...datasets.data} onChange={setOffset} />
              )}
              {datasets.error && (
                <ErrorBox message={datasets.error} onRetry={datasets.retry} />
              )}
              {columns.error && (
                <ErrorBox message={columns.error} onRetry={columns.retry} />
              )}
              <label>
                Experiment{" "}
                <input
                  value={experiment}
                  onChange={(e) => setExperiment(e.target.value)}
                  maxLength={200}
                  required
                />
              </label>
              <label>
                Task
                <select
                  value={task}
                  onChange={(e) => {
                    const next = e.target.value;
                    setTask(next);
                    if (cluster || next === "clustering") {
                      setTarget("");
                      setFeatures([]);
                    }
                    setRecipe(
                      next === "clustering"
                        ? "kmeans"
                        : next === "regression"
                          ? "ridge"
                          : "decision-tree",
                    );
                    setOverrides({});
                  }}
                >
                  <option value="classification">Classification</option>
                  <option value="regression">Regression</option>
                  <option value="clustering">Clustering</option>
                </select>
              </label>
              <label>
                Training recipe
                <select
                  value={recipe}
                  onChange={(e) => {
                    setRecipe(e.target.value);
                    setOverrides({});
                  }}
                >
                  {Object.entries(catalog.data?.recipes ?? {}).map(
                    ([key, item]) => (
                      <option key={key} value={key}>
                        {item.label}
                      </option>
                    ),
                  )}
                </select>
              </label>
              {!cluster && (
                <label>
                  Target column
                  <select
                    value={target}
                    onChange={(e) => {
                      setTarget(e.target.value);
                      setFeatures(
                        features.filter((name) => name !== e.target.value),
                      );
                    }}
                  >
                    <option value="">Select target</option>
                    {columns.data?.columns.map((name) => (
                      <option key={name}>{name}</option>
                    ))}
                  </select>
                </label>
              )}
              {cluster && (
                <p>
                  Select numerical features only. Exclude identifiers and known
                  labels. The plot uses the first two selected features.
                </p>
              )}
              {target && (
                <p>
                  {regression
                    ? "Choose a finite numeric target. Scaling uses training rows only."
                    : "Training checks 2–8 classes with at least 10 rows each. Column names alone cannot establish eligibility."}
                  {targetIssue && <strong role="alert"> {targetIssue}</strong>}
                </p>
              )}
              {(cluster || target) && (
                <fieldset className="studio-features">
                  <legend>Input features</legend>
                  <p>
                    Choose finite numeric inputs.{" "}
                    {checking
                      ? "Checking snapshot…"
                      : profile.error
                        ? "Profile unavailable. Training will check values."
                        : ""}
                  </p>
                  <p role="status">
                    {features.length} selected · {eligible.length} available ·
                    Limit 64
                  </p>
                  <div className="rv-actions">
                    <button
                      type="button"
                      className="rv-button"
                      disabled={
                        checking ||
                        eligible.length > 64 ||
                        eligible.length === features.length
                      }
                      onClick={() =>
                        setFeatures([
                          ...features,
                          ...eligible.filter(
                            (name) => !features.includes(name),
                          ),
                        ])
                      }
                    >
                      Select all eligible
                    </button>
                    <button
                      type="button"
                      className="rv-button"
                      disabled={!features.length}
                      onClick={() => setFeatures([])}
                    >
                      Clear selection
                    </button>
                  </div>
                  {candidates.map((name) => (
                    <label key={name}>
                      <input
                        type="checkbox"
                        checked={features.includes(name)}
                        disabled={
                          checking ||
                          Boolean(featureIssue(name)) ||
                          (features.length >= 64 && !features.includes(name))
                        }
                        onChange={(e) =>
                          setFeatures(
                            e.target.checked
                              ? [...features, name]
                              : features.filter((feature) => feature !== name),
                          )
                        }
                      />{" "}
                      {name}{" "}
                      {featureIssue(name) && (
                        <small>{featureIssue(name)}</small>
                      )}
                    </label>
                  ))}
                  {features.length > 0 && (
                    <p className="rv-sub">
                      Input order · {features.join(", ")}
                    </p>
                  )}
                </fieldset>
              )}
              <p>
                {cluster
                  ? "Exploratory · standardize and fit all rows. No holdout."
                  : "Partition · about 60% training, 20% validation, 20% held out"}
              </p>
              <label>
                Random seed{" "}
                <input
                  type="number"
                  min={0}
                  max={4294967295}
                  required
                  value={seed}
                  onChange={(e) => setSeed(e.target.valueAsNumber)}
                />
              </label>
              {selected && (
                <p className="rv-sub">
                  Preprocessing · {selected.preprocessing}
                </p>
              )}
              {Object.entries(selected?.parameters ?? {}).map(
                ([name, rule]) => (
                  <label key={name}>
                    {rule.label}
                    <input
                      type="number"
                      required
                      step={regression ? "any" : 1}
                      min={rule.min}
                      max={rule.max}
                      value={overrides[name] ?? rule.default}
                      onChange={(e) =>
                        setOverrides({
                          ...overrides,
                          [name]: e.target.valueAsNumber,
                        })
                      }
                    />
                  </label>
                ),
              )}
              <button
                type="submit"
                className="rv-button rv-primary"
                disabled={!canStart}
              >
                Start training
              </button>
            </fieldset>
          </form>
          {draft && !pending && (
            <div className="rv-actions">
              <button className="rv-button" onClick={() => void start(draft)}>
                Retry start
              </button>
              <button
                className="rv-button"
                onClick={() => {
                  setDraft(null);
                  setActionError("");
                  try {
                    sessionStorage.removeItem(workspaceDraft);
                  } catch {
                    /* Draft remains cleared in this view. */
                  }
                }}
              >
                Clear pending request
              </button>
            </div>
          )}
        </Card>
        <div className="rv-stack">
          <Card
            title={
              job && completed.has(job.phase)
                ? "Saved training job"
                : "Training monitor"
            }
          >
            {!operation && !job && !request.error && (
              <p role="status">
                {pending
                  ? "Submitting training configuration…"
                  : "Ready for a training job."}
              </p>
            )}
            {request.error && (
              <ErrorBox message={request.error} onRetry={request.retry} />
            )}
            {actionError && <p role="alert">{actionError}</p>}
            {job && (
              <>
                <p role="status">
                  {job.phase[0].toUpperCase() + job.phase.slice(1)}
                  {job.elapsed_seconds !== undefined
                    ? " · " + job.elapsed_seconds.toFixed(1) + " s"
                    : ""}
                </p>
                <a
                  className="rv-textlink"
                  href={runTab(job.run_id, "configuration")}
                >
                  <code>{job.run_id}</code>
                </a>
                {job.detail && <p>{job.detail}</p>}
                {job.counts && (
                  <p>
                    {job.counts.train} training · {job.counts.validation}{" "}
                    validation · {job.counts.test} held out
                  </p>
                )}
                {epochs?.length ? (
                  <p>Completed epoch {epochs[epochs.length - 1].epoch}</p>
                ) : null}
                {!completed.has(job.phase) && (
                  <button
                    className="rv-button"
                    disabled={pending || job.phase === "cancelling"}
                    onClick={() => void cancel()}
                  >
                    Cancel training
                  </button>
                )}
                <a className="rv-textlink" href={runTab(job.run_id, "logs")}>
                  Training logs
                </a>
              </>
            )}
          </Card>
          {history && job && (
            <Card title="Recorded learning curves">
              <ChartPanel>
                <HistoryChart history={history} runId={job.run_id} />
              </ChartPanel>
            </Card>
          )}
          {evaluation.error && (
            <ErrorBox message={evaluation.error} onRetry={evaluation.retry} />
          )}
          {evaluation.data && job && (
            <EvaluationPanel
              key={job.run_id}
              run={job.run_id}
              evaluation={evaluation.data}
            />
          )}
        </div>
      </div>
    </div>
  );
}
