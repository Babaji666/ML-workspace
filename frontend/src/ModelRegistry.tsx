import { useState } from "react";
import { ErrorBox, Pager, useData, type Page } from "./shared";
import {
  Card,
  Copy,
  Fields,
  formatValue,
  runHref,
  runTab,
  shortId,
} from "./runs/presentation";

type Artifact = { name: string; digest: string; size_bytes: number };
type Registration = {
  run_id: string;
  dataset_version_id: string;
  dataset: string;
  experiment_id: string;
  experiment: string;
  parent_run_id: string | null;
  started_at: string;
  label: string;
  format: string;
  reference: string;
  artifact: Artifact;
};
type Capability = { state: string; reason: string | null };
type ModelDetail = Registration & {
  studio_evaluation?: boolean;
  metrics: Record<string, number>;
  capabilities: Record<
    "predictions" | "inference" | "decision_path",
    Capability
  >;
  inference: {
    model_digest: string;
    evaluator_revision: string;
    adapter: string;
  } | null;
};
type Traversal = {
  recorded: {
    row_index: number;
    observed: number;
    predicted: number;
    reference: string;
  };
  computed: {
    predicted_class: number | string;
    probabilities: { class: number | string; value: number }[];
  };
  features: Record<string, string>;
  steps: {
    node: number;
    feature: string;
    effective_input: number;
    threshold: number;
    branch: string;
    child: number;
  }[];
  leaf: number;
  export_reference: string;
  export_digest: string;
  model_reference: string;
  evaluator_revision: string;
};
type Rows =
  | {
      available: true;
      items: { row_index: number }[];
      total: number;
      limit: number;
      offset: number;
    }
  | { available: false; reason: string };

const registry = "#/models";
const modelPath = (id: string, name: string) =>
  "/models/" + encodeURIComponent(id) + "/" + encodeURIComponent(name);
const querySuffix = (params: URLSearchParams) =>
  params.size ? "?" + params : "";

function changeQuery(
  params: URLSearchParams,
  changes: Record<string, string | null>,
  path = registry,
) {
  const next = new URLSearchParams(params);
  for (const [key, value] of Object.entries(changes)) {
    if (value === null) next.delete(key);
    else next.set(key, value);
  }
  location.hash = path + querySuffix(next);
}

const reasons: Record<string, string> = {
  evidence_absent: "Prediction evidence was not recorded",
  invalid_evidence: "Evidence failed verification",
  export_not_recorded: "Numerical export was not recorded",
  family_unqualified: "Inference withheld for this model family",
  recipe_unsupported: "Recipe is outside qualified coverage",
  artifact_unbound: "This artifact has no bound evaluator",
  method_unsupported: "This adapter has no decision-path method",
};

function DecisionPath({
  model,
  params,
  path,
}: {
  model: ModelDetail;
  params: URLSearchParams;
  path: string;
}) {
  const offset = Math.max(0, Number(params.get("row_offset")) || 0);
  const rows = useData<Rows>(
    "/runs/" +
      encodeURIComponent(model.run_id) +
      "/predictions?limit=25&offset=" +
      offset,
  );
  const row = params.get("row") ?? "";
  const traversal = useData<Traversal>(
    row && /^\d+$/.test(row) ? path + "/decision-path/" + row : null,
  );
  const receipt = traversal.data;
  const result =
    receipt?.recorded.row_index === Number(row) &&
    receipt.model_reference === model.reference &&
    model.inference &&
    receipt.export_digest === model.inference.model_digest
      ? receipt
      : undefined;
  return (
    <Card title="Decision path">
      <p className="rv-sub">
        Exact traversal for a recorded validation row. Each branch describes the
        fitted model’s computation for that input.
      </p>
      {rows.error && <ErrorBox message={rows.error} onRetry={rows.retry} />}
      {rows.data?.available === false && (
        <p role="status">{rows.data.reason}</p>
      )}
      {rows.data?.available === true && (
        <>
          <label className="select-wrap prediction-select">
            <span>Validation row</span>
            <select
              value={row}
              onChange={(e) =>
                changeQuery(params, { row: e.target.value || null }, "#" + path)
              }
            >
              <option value="">Choose a validation row</option>
              {row &&
                !rows.data.items.some(
                  (item) => String(item.row_index) === row,
                ) && <option value={row}>Row {row}</option>}
              {rows.data.items.map(({ row_index }) => (
                <option key={row_index} value={row_index}>
                  Row {row_index}
                </option>
              ))}
            </select>
          </label>
          <Pager
            {...rows.data}
            onChange={(value) =>
              changeQuery(params, { row_offset: String(value) }, "#" + path)
            }
          />
        </>
      )}
      {traversal.error && (
        <ErrorBox message={traversal.error} onRetry={traversal.retry} />
      )}
      {receipt && !result && (
        <p role="status">
          Decision path evidence does not match this row or artifact.
        </p>
      )}
      {row && !receipt && !traversal.error && /^\d+$/.test(row) && (
        <p role="status">Verifying traversal…</p>
      )}
      {result && (
        <>
          <p>
            Observed class <strong>{result.recorded.observed}</strong> ·
            Recorded prediction <strong>{result.recorded.predicted}</strong>
            {" · "}
            Recorded prediction{" "}
            {result.recorded.predicted === result.recorded.observed
              ? "correct"
              : "incorrect"}{" "}
            · Computed prediction{" "}
            <strong>{result.computed.predicted_class}</strong> · Leaf{" "}
            {result.leaf}
          </p>
          <p className="rv-sub">
            Recorded inputs are saved snapshot values. Effective inputs are the
            numeric values the evaluator used for its branches.
          </p>
          <div
            className="rv-scroll registry-traversal"
            role="region"
            aria-label="Ordered tree traversal"
            tabIndex={0}
          >
            <table className="rv-table">
              <thead>
                <tr>
                  {[
                    "Node",
                    "Feature",
                    "Recorded input",
                    "Effective input",
                    "Threshold",
                    "Branch",
                  ].map((label) => (
                    <th key={label} scope="col">
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.steps.map((step) => (
                  <tr key={step.node}>
                    <th scope="row">{step.node}</th>
                    <td>{step.feature}</td>
                    <td>{result.features[step.feature]}</td>
                    <td>{formatValue(step.effective_input)}</td>
                    <td>≤ {formatValue(step.threshold)}</td>
                    <td>
                      {step.branch} → {step.child}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Computed leaf probabilities</h3>
          <p className="rv-sub">
            These probabilities are not necessarily calibrated confidence.
          </p>
          <ul>
            {result.computed.probabilities.map((probability) => (
              <li key={JSON.stringify(probability.class)}>
                Class {probability.class} · {formatValue(probability.value)}
              </li>
            ))}
          </ul>
          <details className="prediction-disclosure">
            <summary>Evidence and evaluator</summary>
            <Fields
              values={{
                Model: result.model_reference,
                Export: result.export_reference,
                "Validation row": result.recorded.reference,
                Evaluator: result.evaluator_revision,
              }}
            />
          </details>
        </>
      )}
    </Card>
  );
}

function Detail({
  path,
  params,
  revision,
}: {
  path: string;
  params: URLSearchParams;
  revision: number;
}) {
  const request = useData<ModelDetail>(path, revision);
  const model = request.data;
  const list = new URLSearchParams(params);
  list.delete("row");
  list.delete("row_offset");
  return (
    <>
      <a className="rv-back" href={registry + querySuffix(list)}>
        ← Model Registry
      </a>
      {request.error && (
        <ErrorBox message={request.error} onRetry={request.retry} />
      )}
      {!model && !request.error && (
        <p role="status">Verifying model evidence…</p>
      )}
      {model && (
        <>
          <h1 className="page-title">{model.label}</h1>
          <p>
            {model.dataset} · {model.experiment} · Run {shortId(model.run_id)}
          </p>
          <div className="rv-actions">
            <a
              className="rv-button"
              href={
                "#/datasets?version=" +
                encodeURIComponent(model.dataset_version_id)
              }
            >
              Dataset snapshot
            </a>
            <a
              className="rv-button"
              href={
                "#/runs?experiment_id=" +
                encodeURIComponent(model.experiment_id)
              }
            >
              Experiment runs
            </a>
            <a className="rv-button" href={runHref(model.run_id)}>
              Source run
            </a>
            <a
              className="rv-button"
              href={"#/compare?left=" + encodeURIComponent(model.run_id)}
            >
              Compare run
            </a>
            {model.studio_evaluation && (
              <a
                className="rv-button"
                href={"#/studio?job=" + encodeURIComponent(model.run_id)}
              >
                Studio evaluation
              </a>
            )}
            {model.capabilities.predictions.state === "verified" && (
              <a
                className="rv-button"
                href={runTab(model.run_id, "predictions")}
              >
                Prediction Explorer
              </a>
            )}
            {model.capabilities.inference.state === "available" && (
              <a
                className="rv-button"
                href={runTab(model.run_id, "playground")}
              >
                Model Playground
              </a>
            )}
          </div>
          <div className="rv-panels">
            <Card title="Capabilities">
              <Fields
                values={Object.fromEntries(
                  [
                    [
                      "Recorded predictions",
                      model.studio_evaluation
                        ? {
                            state: "Recorded in Studio evaluation",
                            reason: null,
                          }
                        : model.capabilities.predictions,
                    ],
                    ["Interactive inference", model.capabilities.inference],
                    ["Decision path", model.capabilities.decision_path],
                  ].map(([label, value]) => {
                    const capability = value as Capability;
                    return [
                      label,
                      capability.reason
                        ? (reasons[capability.reason] ?? capability.reason)
                        : capability.state,
                    ];
                  }),
                )}
              />
            </Card>
            <Card title="Provenance">
              <Fields
                values={{
                  "Registered fitted artifact": model.artifact.name,
                  "Registered artifact SHA-256": model.artifact.digest,
                  "Source run": model.run_id,
                  "Parent run": model.parent_run_id ?? "Original",
                  ...(model.inference
                    ? {
                        "Verified numerical export SHA-256":
                          model.inference.model_digest,
                        Adapter: model.inference.adapter,
                        Evaluator: model.inference.evaluator_revision,
                      }
                    : {}),
                }}
              />
              <Copy name="Copy model reference" text={model.reference} />
            </Card>
            <Card title="Recorded run metrics">
              <Fields values={model.metrics} />
            </Card>
          </div>
          {model.capabilities.decision_path.state === "available" && (
            <DecisionPath model={model} params={params} path={path} />
          )}
        </>
      )}
    </>
  );
}

function Listing({
  params,
  revision,
}: {
  params: URLSearchParams;
  revision: number;
}) {
  const q = params.get("q") ?? "";
  const [draft, setDraft] = useState(q);
  const query = new URLSearchParams(params);
  query.set("limit", "25");
  const list = useData<Page<Registration>>("/models?" + query, revision);
  return (
    <>
      <h1 className="page-title">Model Registry</h1>
      <p className="rv-sub">
        Find fitted artifacts and inspect their run provenance and capabilities.
      </p>
      <div className="panel rv-card">
        <form
          className="registry-search"
          onSubmit={(event) => {
            event.preventDefault();
            changeQuery(params, { q: draft.trim() || null, offset: null });
          }}
        >
          <label className="searchbox">
            <span className="rv-sr">Search models</span>
            <input
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              maxLength={200}
              placeholder="Search models, runs or datasets…"
            />
          </label>
          <button className="rv-button" type="submit">
            Search
          </button>
          {params.size > 0 && (
            <a className="rv-button" href={registry}>
              Clear filters
            </a>
          )}
        </form>
        {(params.has("experiment_id") || params.has("dataset_version_id")) && (
          <p className="rv-sub">
            Showing models for the linked{" "}
            {params.has("dataset_version_id")
              ? "dataset snapshot"
              : "experiment"}
            .
          </p>
        )}
        {list.error && <ErrorBox message={list.error} onRetry={list.retry} />}
        {!list.data && !list.error && <p role="status">Loading models…</p>}
        {list.data && (
          <>
            <p role="status">
              {list.data.total} registered{" "}
              {list.data.total === 1 ? "model" : "models"}
            </p>
            <ul className="registry-list">
              {list.data.items.map((model) => (
                <li key={model.reference}>
                  <a
                    href={
                      "#" +
                      modelPath(model.run_id, model.artifact.name) +
                      querySuffix(params)
                    }
                  >
                    <strong>{model.label}</strong>
                    <span>
                      {model.dataset} · {model.experiment}
                    </span>
                    <small>
                      {model.parent_run_id ? "Rerun" : "Original"} · Run{" "}
                      {shortId(model.run_id)} · {model.artifact.name}
                      <br />
                      <time
                        dateTime={model.started_at}
                        title={model.started_at}
                      >
                        {new Date(model.started_at).toLocaleString()}
                      </time>
                    </small>
                  </a>
                </li>
              ))}
            </ul>
            <Pager
              {...list.data}
              onChange={(offset) =>
                changeQuery(params, { offset: String(offset) })
              }
            />
          </>
        )}
      </div>
    </>
  );
}

export function ModelRegistry({
  id,
  name,
  params,
  revision,
}: {
  id?: string;
  name?: string;
  params: URLSearchParams;
  revision: number;
}) {
  const path = id && name ? modelPath(id, name) : null;
  return (
    <div className="rv-view model-registry">
      {path ? (
        <Detail key={path} path={path} params={params} revision={revision} />
      ) : (
        <Listing
          key={params.get("q") ?? ""}
          params={params}
          revision={revision}
        />
      )}
    </div>
  );
}
