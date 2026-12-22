import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError } from "../shared";
import { apiRun, Card, Copy, label, Notice, useRecord } from "./presentation";
import {
  PredictionPager,
  PredictionSelect,
  RecordedProbabilities,
} from "./PredictionEvidence";
import { FeatureJump } from "./FeatureJump";
import "./playground.css";

type ClassIdentity = number | string;
type Feature = { name: string; training_min: number; training_max: number };
type Available = {
  state: "available";
  run_id: string;
  family: string;
  model_reference: string;
  model_digest: string;
  evaluator_revision: string;
  features: Feature[];
  classes: ClassIdentity[];
  studio?: {
    target: string | null;
    validation: number[];
    model_digest: string;
    evaluation_digest: string;
    dataset_digest: string;
  };
  capabilities: {
    output_kind: "classification" | "regression" | "clustering";
    validation_samples: boolean;
  };
};
const unavailable = {
  run_incomplete: "Inference requires a completed run.",
  family_unqualified:
    "Logistic regression inference is withheld. Recorded predictions and reruns remain available where supported.",
  export_not_recorded: "This historical run has no recorded numerical export.",
  recipe_unsupported:
    "This run is outside the qualified model recipes or training environments.",
};
type Metadata =
  | Available
  | { state: "unavailable"; reason: keyof typeof unavailable };
type Row = { row_index: number };
type Sample = Row & {
  features: Record<string, string>;
  labels: ClassIdentity[];
  observed: ClassIdentity;
  predicted: ClassIdentity;
  probabilities: number[] | null;
  residual?: number;
  reference: string;
};
type SamplePage =
  | { available: false; reason: string }
  | {
      available: true;
      items: Row[];
      offset: number;
      limit: number;
      total: number;
    };
type Receipt = {
  version: number;
  run_id: string;
  model_reference: string;
  model_digest: string;
  evaluator_revision: string;
  input_sha256: string;
  inputs: { name: string; binary64_hex: string }[];
} & (
  | { output_kind: "clustering"; cluster: number; distance: number }
  | { output_kind: "regression"; predicted_value: number }
  | {
      output_kind: "classification";
      predicted_class: ClassIdentity;
      probabilities: { class: ClassIdentity; value: number }[];
    }
);
type Result = {
  kind: "computed_playground_prediction";
  receipt: Receipt;
  range_warnings: { feature: string; direction: "below" | "above" }[];
  persisted: false;
};

const jsonNumber = /^-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?$/;
const decimal = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
const validToken = (token: string) =>
  token.length <= 64 &&
  jsonNumber.test(token) &&
  Number.isFinite(Number(token));

function sampleToken(value: string | undefined): string {
  const text = value?.trim() ?? "";
  if (validToken(text)) return text;
  if (!decimal.test(text) || !Number.isFinite(Number(text))) return "";
  const number = Number(text);
  return Object.is(number, -0) ? "-0" : String(number);
}

function binary64Hex(number: number, bits: DataView) {
  bits.setFloat64(0, number);
  const pattern = bits.getBigUint64(0);
  const sign = pattern >> 63n ? "-" : "";
  const exponent = Number((pattern >> 52n) & 0x7ffn);
  const fraction = pattern & 0xfffffffffffffn;
  if (exponent === 0 && fraction === 0n) return sign + "0x0.0p+0";
  const power = exponent === 0 ? -1022 : exponent - 1023;
  return (
    sign +
    (exponent === 0 ? "0x0." : "0x1.") +
    fraction.toString(16).padStart(13, "0") +
    "p" +
    (power >= 0 ? "+" : "") +
    power
  );
}

function matchesInputs(receipt: Receipt, model: Available, values: string[]) {
  const bits = new DataView(new ArrayBuffer(8));
  return (
    Array.isArray(receipt.inputs) &&
    receipt.inputs.length === model.features.length &&
    model.features.every(
      ({ name }, index) =>
        receipt.inputs[index]?.name === name &&
        receipt.inputs[index]?.binary64_hex ===
          binary64Hex(Number(values[index]), bits),
    )
  );
}

function predictionBody(model: Available, values: string[]) {
  const features = model.features.map(
    ({ name }, index) => JSON.stringify(name) + ":" + values[index].trim(),
  );
  return (
    JSON.stringify({
      expected_model_digest: model.model_digest,
      expected_evaluator_revision: model.evaluator_revision,
    }).slice(0, -1) +
    ',"features":{' +
    features.join(",") +
    "}}"
  );
}

function ComputedResult({ result }: { result: Result }) {
  const { receipt } = result;
  return (
    <Card title="Computed locally">
      {receipt.output_kind === "clustering" ? (
        <>
          <p className="playground-class">Cluster {receipt.cluster}</p>
          <p>Standardized distance to nearest centroid · {receipt.distance}</p>
          <p>Local group ID, not a class label.</p>
        </>
      ) : receipt.output_kind === "regression" ? (
        <p className="playground-class" style={{ overflowWrap: "anywhere" }}>
          {receipt.predicted_value}
        </p>
      ) : (
        <>
          <p className="playground-class">Class {receipt.predicted_class}</p>
          <RecordedProbabilities
            kind="Computed"
            columns={["Probability"]}
            rows={receipt.probabilities.map(({ class: identity, value }) => ({
              label: identity,
              values: [value],
            }))}
          />
        </>
      )}
      <details className="prediction-disclosure playground-receipt">
        <summary>Computation receipt</summary>
        <dl>
          <dt>Input fingerprint</dt>
          <dd>
            <code>{receipt.input_sha256}</code>
          </dd>
          <dt>Model reference</dt>
          <dd>
            <code>{receipt.model_reference}</code>
          </dd>
          <dt>Evaluator</dt>
          <dd>
            <code>{receipt.evaluator_revision}</code>
          </dd>
          {receipt.inputs.map(({ name, binary64_hex }) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>
                <code>{binary64_hex}</code>
              </dd>
            </div>
          ))}
        </dl>
        <Copy
          name="Copy computation receipt"
          text={JSON.stringify(receipt, null, 2)}
        />
      </details>
    </Card>
  );
}

function RecordedSample({
  sample,
  studio,
}: {
  sample: Sample;
  studio: boolean;
}) {
  return (
    <Card title="Recorded validation prediction">
      {sample.residual !== undefined ? (
        <p>
          Data row {sample.row_index + 1} · Observed {sample.observed} ·
          Predicted {sample.predicted} · Residual {sample.residual}
        </p>
      ) : (
        <>
          <p>
            Row {sample.row_index + (studio ? 1 : 0)} · Observed class{" "}
            {sample.observed} · Predicted class {sample.predicted}
          </p>
          <RecordedProbabilities
            columns={["Probability"]}
            rows={sample.labels.map((identity, index) => ({
              label: identity,
              values: [sample.probabilities?.[index] ?? null],
            }))}
          />
        </>
      )}
      <details className="prediction-disclosure playground-receipt">
        <summary>Validation row reference</summary>
        <p>
          <code>{sample.reference}</code>
        </p>
        <Copy name="Copy validation row reference" text={sample.reference} />
      </details>
    </Card>
  );
}

function PlaygroundForm({
  model,
  reload,
  initialRow,
}: {
  initialRow: number | null;
  model: Available;
  reload: () => void;
}) {
  const path = apiRun(model.run_id);
  const [values, setValues] = useState(() => model.features.map(() => ""));
  const [sample, setSample] = useState<Sample>();
  const [pendingSample, setPendingSample] = useState(
    initialRow === null ? "" : String(initialRow),
  );
  const [offset, setOffset] = useState(0);
  const [sampleError, setSampleError] = useState<{
    index: string;
    message: string;
  }>();
  const samplePending = Boolean(pendingSample);
  const selection = pendingSample || (sample ? String(sample.row_index) : "");
  const [result, setResult] = useState<Result>();
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<{
    message: string;
    field?: number;
    blocked?: boolean;
  }>();
  const submission = useRef<AbortController>(null);
  const sampling = useRef<AbortController>(null);
  const inputs = useRef<(HTMLInputElement | null)[]>([]);
  const summary = useRef<HTMLElement>(null);
  const predictButton = useRef<HTMLButtonElement>(null);
  const resetButton = useRef<HTMLButtonElement>(null);
  const computedResult = useRef<HTMLElement>(null);
  const [checkedInputs, setCheckedInputs] = useState(false);
  const validationMessage =
    "Enter a finite decimal number using JSON number format.";
  const fieldErrors = model.features.map((feature, index) => {
    const message =
      checkedInputs && !validToken(values[index].trim())
        ? values[index].trim()
          ? validationMessage
          : "Enter a value."
        : failure?.field === index
          ? failure.message
          : undefined;
    const reason =
      message === validationMessage
        ? "Invalid number"
        : message === "Enter a value."
          ? "Required value"
          : message;
    return message ? { name: feature.name, index, message, reason } : undefined;
  });
  const errors = fieldErrors.filter((error) => error !== undefined);

  function jump(index: number) {
    const input = inputs.current[index];
    input?.focus({ preventScroll: true });
    input?.scrollIntoView({ block: "center" });
  }

  function jumpTo(element: HTMLElement | null) {
    element?.focus({ preventScroll: true });
    element?.scrollIntoView({ block: "center" });
  }
  const predictions = path + "/predictions";
  const rows = useRecord<SamplePage>(
    model.capabilities.validation_samples && !model.studio
      ? predictions + "?limit=10&offset=" + offset
      : "",
  );

  useEffect(
    () => () => {
      submission.current?.abort();
      sampling.current?.abort();
    },
    [],
  );

  function invalidate() {
    submission.current?.abort();
    submission.current = null;
    setResult(undefined);
    setPending(false);
    setFailure((previous) => (previous?.blocked ? previous : undefined));
  }

  function reset() {
    invalidate();
    setCheckedInputs(false);
    setValues(
      model.features.map(({ name }) => sampleToken(sample?.features[name])),
    );
  }

  useEffect(() => {
    if (initialRow !== null && model.capabilities.validation_samples)
      void choose(String(initialRow));
    // A new initial row mounts a fresh form after verified model metadata loads.
  }, []);

  async function choose(index: string) {
    invalidate();
    sampling.current?.abort();
    sampling.current = null;
    setPendingSample(index);
    setSampleError(undefined);
    if (!index) {
      setSample(undefined);
      setCheckedInputs(false);
      setValues(model.features.map(() => ""));
      return;
    }
    const controller = new AbortController();
    sampling.current = controller;
    try {
      const record = model.studio
        ? await studioSample(model, Number(index), controller.signal)
        : await api<Sample>(
            predictions + "/" + encodeURIComponent(index),
            controller.signal,
          );
      if (sampling.current !== controller || controller.signal.aborted) return;
      setSample(record);
      setCheckedInputs(false);
      setValues(
        model.features.map(({ name }) => sampleToken(record.features[name])),
      );
    } catch (error) {
      if (sampling.current === controller && !controller.signal.aborted)
        setSampleError({
          index,
          message:
            error instanceof Error
              ? error.message
              : "Could not load the validation sample.",
        });
    } finally {
      if (sampling.current === controller && !controller.signal.aborted) {
        sampling.current = null;
        setPendingSample("");
      }
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (samplePending || failure?.blocked) return;
    invalidate();
    const invalid = values.flatMap((value, index) =>
      validToken(value.trim()) ? [] : [index],
    );
    setCheckedInputs(invalid.length > 0);
    if (invalid.length) {
      if (invalid.length === 1) jump(invalid[0]);
      else
        requestAnimationFrame(() => {
          summary.current?.focus({ preventScroll: true });
          summary.current?.scrollIntoView({ block: "center" });
        });
      return;
    }

    const controller = new AbortController();
    submission.current = controller;
    setPending(true);
    const active = () =>
      submission.current === controller && !controller.signal.aborted;
    try {
      const response = await api<Result>(
        path + "/playground/predict",
        controller.signal,
        predictionBody(model, values),
      );
      if (!active()) return;
      const { receipt } = response;
      if (
        receipt.output_kind !== model.capabilities.output_kind ||
        (receipt.output_kind === "clustering" &&
          (!Number.isInteger(receipt.cluster) ||
            receipt.cluster < 0 ||
            !Number.isFinite(receipt.distance) ||
            receipt.distance < 0)) ||
        (receipt.output_kind === "regression" &&
          !Number.isFinite(receipt.predicted_value)) ||
        receipt.run_id !== model.run_id ||
        receipt.model_digest !== model.model_digest ||
        receipt.evaluator_revision !== model.evaluator_revision ||
        receipt.model_reference !== model.model_reference
      ) {
        reload();
        return;
      }
      if (!matchesInputs(receipt, model, values)) {
        setFailure({
          message:
            "The computation receipt does not match the submitted inputs. Try again.",
        });
        return;
      }
      setResult(response);
    } catch (error) {
      if (!active()) return;
      if (error instanceof ApiError && error.status === 409) {
        reload();
        return;
      }
      const index =
        error instanceof ApiError
          ? model.features.findIndex(({ name }) => name === error.field)
          : -1;
      setFailure({
        message: error instanceof Error ? error.message : "Prediction failed.",
        field:
          error instanceof ApiError
            ? index < 0
              ? undefined
              : index
            : undefined,
        blocked: error instanceof ApiError && error.code === "invalid_evidence",
      });
      if (index >= 0) jump(index);
    } finally {
      if (active()) {
        submission.current = null;
        setPending(false);
      }
    }
  }

  const page = model.studio
    ? {
        offset,
        limit: 10,
        total: model.studio.validation.length,
        items: model.studio.validation
          .slice(offset, offset + 10)
          .map((row_index) => ({ row_index })),
      }
    : rows.data?.available
      ? rows.data
      : undefined;
  const edited =
    sample &&
    model.features.filter(
      ({ name }, index) => values[index] !== sampleToken(sample.features[name]),
    ).length;
  const rowLabel = (i: number) =>
    model.studio ? "Data row " + (i + 1) : "Row " + i;
  return (
    <div className="playground-layout">
      <Card title="Model inputs">
        {model.capabilities.validation_samples && (
          <div className="playground-samples">
            <PredictionSelect
              label="Validation sample"
              value={selection}
              onChange={(event) => void choose(event.target.value)}
            >
              <option value="">Manual inputs</option>
              {selection &&
                !page?.items.some(
                  (row) => String(row.row_index) === selection,
                ) && (
                  <option value={selection}>
                    {rowLabel(Number(selection))}
                  </option>
                )}
              {page?.items.map(({ row_index }) => (
                <option key={row_index} value={row_index}>
                  {rowLabel(row_index)}
                </option>
              ))}
            </PredictionSelect>
            {page && page.total > page.limit && (
              <PredictionPager
                offset={offset}
                limit={page.limit}
                total={page.total}
                change={setOffset}
                noun="samples"
              />
            )}
            {!model.studio && !rows.data && (
              <Notice
                text={rows.error || "Loading validation samples…"}
                retry={rows.error ? rows.retry : undefined}
              />
            )}
            {rows.data && !rows.data.available && (
              <Notice text={rows.data.reason} />
            )}
            {samplePending && <Notice text="Loading validation sample…" />}
            {sampleError && (
              <div className="rv-notice" role="status">
                <div>
                  <strong>
                    Could not load validation row {sampleError.index}.
                  </strong>
                  <p>{sampleError.message}</p>
                  <p>
                    {sample
                      ? "Still using validation row " + sample.row_index + "."
                      : "Manual inputs were retained."}
                  </p>
                </div>
                <button
                  type="button"
                  className="rv-button"
                  onClick={() => void choose(sampleError.index)}
                >
                  Retry row {sampleError.index}
                </button>
              </div>
            )}
            {sample && (
              <p>
                {edited
                  ? "Edited from validation row "
                  : "Loaded validation row "}
                {sample.row_index + (model.studio ? 1 : 0)}
              </p>
            )}
          </div>
        )}
        <form onSubmit={(event) => void submit(event)} noValidate>
          <div className="playground-input-meta">
            <p
              className="rv-sub"
              tabIndex={0}
              aria-label="Model input navigation"
            >
              {model.features.length}{" "}
              {model.features.length === 1 ? "feature" : "features"}
            </p>
            {typeof edited === "number" && (
              <p className="rv-sub">{edited} edited</p>
            )}
          </div>
          <FeatureJump features={model.features} jump={jump} />
          <button
            type="button"
            className="rv-button playground-action-jump"
            disabled={samplePending}
            onClick={() =>
              jumpTo(
                failure?.blocked ? resetButton.current : predictButton.current,
              )
            }
          >
            Jump to prediction actions
          </button>
          {errors.length > 1 && (
            <section
              className="playground-errors"
              ref={summary}
              tabIndex={-1}
              aria-label="Input errors"
            >
              <h4>{errors.length} inputs require correction</h4>
              <ul>
                {errors.map(({ name, index, reason }) => (
                  <li key={index}>
                    <button
                      type="button"
                      className="rv-textlink"
                      onClick={() => jump(index)}
                    >
                      {label(name)}: {reason}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <div className="playground-features">
            {model.features.map((feature, index) => {
              const id = "playground-feature-" + index;
              const text = values[index].trim();
              const fieldError = fieldErrors[index]?.message;
              const modified =
                sample &&
                values[index] !== sampleToken(sample.features[feature.name]);
              const number = Number(text);
              const warning = validToken(text)
                ? number < feature.training_min
                  ? "Below the recorded training minimum."
                  : number > feature.training_max
                    ? "Above the recorded training maximum."
                    : ""
                : "";
              return (
                <div key={feature.name} className="playground-field">
                  <label htmlFor={id}>{label(feature.name)}</label>
                  {modified && (
                    <small
                      id={id + "-modified"}
                      className="playground-modified"
                    >
                      Edited
                    </small>
                  )}
                  <input
                    id={id}
                    type="text"
                    inputMode="decimal"
                    spellCheck={false}
                    autoComplete="off"
                    aria-invalid={Boolean(fieldError) || undefined}
                    aria-describedby={
                      id +
                      "-details" +
                      (fieldError ? " " + id + "-error" : "") +
                      (modified ? " " + id + "-modified" : "")
                    }
                    ref={(element) => {
                      inputs.current[index] = element;
                    }}
                    value={values[index]}
                    onChange={(event) => {
                      const value = event.target.value;
                      invalidate();
                      sampling.current?.abort();
                      sampling.current = null;
                      setPendingSample("");
                      setValues((previous) =>
                        previous.map((entry, i) =>
                          i === index ? value : entry,
                        ),
                      );
                    }}
                  />
                  {fieldError && (
                    <p id={id + "-error"} className="playground-field-error">
                      {fieldError}
                    </p>
                  )}
                  <p id={id + "-details"}>
                    Training range {String(feature.training_min)} to{" "}
                    {String(feature.training_max)}
                    {warning && (
                      <strong className="playground-warning">{warning}</strong>
                    )}
                  </p>
                </div>
              );
            })}
          </div>
          {failure && failure.field === undefined && (
            <p id="playground-error" role="alert">
              {failure.message}
            </p>
          )}
          <div className="rv-actions playground-actions">
            <button
              className="rv-button rv-primary"
              type="submit"
              ref={predictButton}
              disabled={samplePending || failure?.blocked}
            >
              Predict
            </button>
            <button
              className="rv-button"
              type="button"
              ref={resetButton}
              onClick={reset}
              disabled={samplePending}
            >
              {sample ? "Reset to sample" : "Clear inputs"}
            </button>
            {result && (
              <button
                className="rv-button"
                type="button"
                onClick={() => jumpTo(computedResult.current)}
              >
                View computed result
              </button>
            )}
            {failure?.blocked && (
              <button className="rv-button" type="button" onClick={reload}>
                Verify again
              </button>
            )}
          </div>
        </form>
      </Card>
      <div className="playground-results">
        <div role="status" aria-live="polite">
          {pending
            ? "Computing prediction…"
            : result
              ? "Computed prediction available."
              : ""}
        </div>
        {result ? (
          <section
            ref={computedResult}
            tabIndex={-1}
            aria-label="Computed prediction result"
          >
            <ComputedResult result={result} />
          </section>
        ) : (
          !pending && (
            <Card title="Computed prediction">
              <p>Submit the feature values to compute a local prediction.</p>
            </Card>
          )
        )}
        {sample &&
          (edited && model.studio ? (
            <Notice text="Inputs changed. Reset to the original sample to see its recorded result." />
          ) : (
            <RecordedSample sample={sample} studio={!!model.studio} />
          ))}
      </div>
    </div>
  );
}

export function ModelPlayground({
  id,
  row,
}: {
  id: string;
  row: number | null;
}) {
  const { data, error, retry } = useRecord<Metadata>(
    apiRun(id) + "/playground",
  );
  return (
    <section className="model-playground" aria-labelledby="playground-heading">
      <header>
        <h2 id="playground-heading">Model Playground</h2>
        {data?.state === "available" && (
          <>
            <p>
              {label(data.family.replaceAll("-", " "))} · Local numerical
              inference{" "}
              {data.studio?.target && (
                <>
                  {" "}
                  · Target <strong>{data.studio.target}</strong>
                </>
              )}
            </p>
            <details className="prediction-disclosure playground-receipt">
              <summary>Model identity</summary>
              <p>
                Run <code>{data.run_id}</code>
              </p>
              <p>
                Numerical export SHA-256 <code>{data.model_digest}</code>
              </p>
              <p>
                Evaluator <code>{data.evaluator_revision}</code>
              </p>
              <Copy name="Copy model reference" text={data.model_reference} />
            </details>
          </>
        )}
      </header>
      {!data && (
        <Notice
          text={error || "Verifying inference model…"}
          retry={error ? retry : undefined}
        />
      )}
      {data?.state === "unavailable" && (
        <>
          <Notice text={unavailable[data.reason]} />
          {data.reason === "export_not_recorded" && (
            <p className="rv-sub">
              To generate a new export, train a compatible Ridge or decision
              tree model in Studio. This run stays unchanged.
            </p>
          )}
          <a
            className="rv-textlink"
            href={"#/runs/" + encodeURIComponent(id) + "?tab=predictions"}
          >
            View recorded predictions
          </a>
        </>
      )}
      {data?.state === "available" &&
        (!["regression", "classification", "clustering"].includes(
          data.capabilities.output_kind,
        ) ? (
          <Notice text="This output type is unavailable in the Playground." />
        ) : (
          <PlaygroundForm
            key={JSON.stringify([
              data.run_id,
              data.model_digest,
              data.evaluator_revision,
              row,
            ])}
            initialRow={data.capabilities.validation_samples ? row : null}
            model={data}
            reload={retry}
          />
        ))}
    </section>
  );
}

async function studioSample(
  model: Available,
  index: number,
  signal: AbortSignal,
): Promise<Sample> {
  const binding = model.studio;
  if (!binding?.validation.includes(index))
    throw new Error("Select a recorded validation row.");
  const doc = await api<{
    run_id: string;
    model_digest: string;
    numerical_export_digest: string;
    dataset_digest: string;
    inspection: { index: number; values: number[] };
    features: string[];
    predictions: {
      index: number;
      observed: ClassIdentity;
      predicted: ClassIdentity;
      probabilities?: number[];
      residual?: number;
    }[];
  }>(
    "/studio/jobs/" +
      encodeURIComponent(model.run_id) +
      "/evaluation?row_index=" +
      index +
      "&expected_digest=" +
      binding.evaluation_digest,
    signal,
  );
  const row = doc.predictions.find((r) => r.index === index);
  if (
    !row ||
    doc.numerical_export_digest !== model.model_digest ||
    doc.run_id !== model.run_id ||
    doc.model_digest !== binding.model_digest ||
    doc.dataset_digest !== binding.dataset_digest ||
    doc.inspection?.index !== index ||
    doc.inspection.values.length !== model.features.length ||
    doc.features.length !== model.features.length ||
    model.features.some(
      (f, i) =>
        doc.features[i] !== f.name ||
        !Number.isFinite(doc.inspection.values[i]),
    )
  )
    throw new Error("Validation row identity changed. Reload the Playground.");
  return {
    row_index: index,
    labels: model.classes,
    observed: row.observed,
    predicted: row.predicted,
    probabilities: row.probabilities ?? null,
    residual: row.residual,
    reference:
      model.run_id +
      "/studio-evaluation.v1.json@sha256:" +
      binding.evaluation_digest +
      "#index=" +
      index,
    features: Object.fromEntries(
      model.features.map(({ name }, i) => [
        name,
        Object.is(doc.inspection.values[i], -0)
          ? "-0"
          : String(doc.inspection.values[i]),
      ]),
    ),
  };
}
