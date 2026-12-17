import { lazy, useEffect, useRef, useState } from "react";
import {
  api,
  ErrorBox,
  Pager,
  useData,
  type Dataset,
  type Page,
} from "./shared";
import { ChartPanel } from "./charts/ChartPanel";
import type { History } from "./charts/history";
import { Card, Fields, cmpHref, runHref, runTab } from "./runs/presentation";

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
  target: string;
  features: string[];
  seed: number;
  parameters: Record<string, number>;
};
type Job = {
  run_id: string;
  phase: string;
  detail?: string;
  elapsed_seconds?: number;
  counts?: Record<string, number>;
  epochs?: Epoch[];
};
type Evaluation = {
  metrics: Record<string, number>;
  split: Record<string, number[]>;
  classes: string[];
  predictions: {
    index: number;
    observed: string;
    predicted: string;
    probabilities: number[];
  }[];
  history?: History;
};
const completed = new Set(["completed", "cancelled", "failed"]);
const formatPct = (value: number) =>
  value.toLocaleString(undefined, {
    style: "percent",
    maximumFractionDigits: 2,
  });
const workspaceDraft = "mlw.studio.pending.v1";

function historyFrom(epochs: Epoch[]): History {
  return {
    version: 1,
    step_label: "Epoch",
    steps: epochs.map((e) => e.epoch),
    metrics: [
      {
        name: "Accuracy",
        unit: "fraction",
        series: [
          { name: "Training", values: epochs.map((e) => e.training_accuracy) },
          {
            name: "Validation",
            values: epochs.map((e) => e.validation_accuracy),
          },
        ],
      },
      {
        name: "Log loss",
        unit: "number",
        series: [
          { name: "Training", values: epochs.map((e) => e.training_loss) },
          { name: "Validation", values: epochs.map((e) => e.validation_loss) },
        ],
      },
    ],
  };
}

function useJob(operation: string | null) {
  const [state, setState] = useState<{
    key: string;
    job?: Job;
    error?: string;
  }>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!operation) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const update = async () => {
      try {
        const job = await api<Job>(
          "/studio/jobs/" + encodeURIComponent(operation),
          controller.signal,
        );
        if (controller.signal.aborted) return;
        setState({ key: operation, job });
        if (!completed.has(job.phase)) timer = setTimeout(update, 750);
      } catch (error) {
        if (!controller.signal.aborted)
          setState({ key: operation, error: (error as Error).message });
      }
    };
    void update();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [operation, revision]);
  return {
    ...(state?.key === operation ? state : undefined),
    retry: () => setRevision((value) => value + 1),
  };
}

function EvaluationPanel({
  evaluation,
  run,
}: {
  evaluation: Evaluation;
  run: string;
}) {
  const [index, setIndex] = useState(0);
  const row = evaluation.predictions[index];
  return (
    <Card title="Validation evaluation">
      <div className="rv-scores">
        <div>
          <span>Validation accuracy</span>
          <strong>{formatPct(evaluation.metrics.validation_accuracy)}</strong>
        </div>
        <div>
          <span>Macro-F1</span>
          <strong>{evaluation.metrics.validation_f1_macro.toFixed(3)}</strong>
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
      <details className="prediction-disclosure">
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
            disabled={index + 1 === evaluation.predictions.length}
            onClick={() => setIndex(index + 1)}
          >
            Next row
          </button>
        </div>
        <p role="status">
          Row {row.index} · Observed {row.observed} · Predicted {row.predicted}
        </p>
        <table className="rv-table">
          <thead>
            <tr>
              <th scope="col">Class</th>
              <th scope="col">Recorded probability</th>
            </tr>
          </thead>
          <tbody>
            {evaluation.classes.map((label, classIndex) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                <td>{row.probabilities[classIndex]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
      <div className="rv-actions">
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
        {evaluation.history && (
          <a className="rv-button" href={runTab(run, "charts")}>
            Open saved learning curves
          </a>
        )}
      </div>
    </Card>
  );
}

export function TrainingStudio({ params }: { params: URLSearchParams }) {
  const catalog = useData<Recipes>("/studio/recipes");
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
  const operation = params.get("job");
  const request = useJob(operation);
  const job = request.job;
  const busy = Boolean(operation && (!job || !completed.has(job.phase)));
  const evaluation = useData<Evaluation>(
    job?.phase === "completed" && operation
      ? "/studio/jobs/" + encodeURIComponent(operation) + "/evaluation"
      : null,
  );
  const selected = catalog.data?.recipes[recipe];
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
      await api<Job>("/studio/jobs", undefined, JSON.stringify(config));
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
      await api<Job>(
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
        Configure, train and evaluate a local classification model.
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
        <Card title="Model configuration">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (draft) return;
              void start({
                operation_id: crypto.randomUUID(),
                dataset_version_id: snapshot,
                experiment,
                recipe,
                target,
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
              <p>Task · Classification</p>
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
              {target && (
                <fieldset className="studio-features">
                  <legend>Input features · {features.length}/64</legend>
                  {columns.data?.columns
                    .filter((name) => name !== target)
                    .map((name) => (
                      <label key={name}>
                        <input
                          type="checkbox"
                          checked={features.includes(name)}
                          disabled={
                            features.length >= 64 && !features.includes(name)
                          }
                          onChange={(e) =>
                            setFeatures(
                              e.target.checked
                                ? [...features, name]
                                : features.filter(
                                    (feature) => feature !== name,
                                  ),
                            )
                          }
                        />{" "}
                        {name}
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
                Partition · about 60% training, 20% validation, 20% held out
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
                disabled={
                  !catalog.data?.enabled ||
                  !snapshot ||
                  !target ||
                  !features.length
                }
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
          <Card title="Training monitor">
            {!operation && (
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
