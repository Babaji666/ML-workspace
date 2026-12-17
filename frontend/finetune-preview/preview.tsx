import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { HistoryChart } from "../src/charts/HistoryChart";
import type { History } from "../src/charts/history";
import { loraParameters, MAX_BYTES, splitPreview } from "./plan";
import { fixture as sampleFixture } from "./fixture";
import type { LocalIdentity, Projection } from "./plan";
import "../src/theme.css";
import "../src/style.css";
import "../src/runs/styles.css";
import "./preview.css";

export type PreviewFixture = {
  base: LocalIdentity;
  tokenizer: LocalIdentity;
  projections: readonly Projection[];
  history: History;
};

function App({ fixture }: { fixture: PreviewFixture }) {
  const [result, setResult] = useState<{
    split: Awaited<ReturnType<typeof splitPreview>>;
    lora: ReturnType<typeof loraParameters>;
    rank: number;
    alpha: number;
    dropout: number;
    seed: number;
    targets: string[];
  }>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const revision = useRef(0);
  function reset() {
    ++revision.current;
    setResult(undefined);
    setError("");
    setBusy(false);
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    reset();
    const current = revision.current;
    setBusy(true);
    const data = new FormData(event.currentTarget);
    try {
      const number = (name: string) => {
        const value = String(data.get(name) ?? "").trim();
        return value ? Number(value) : NaN;
      };
      const rank = number("rank");
      const alpha = number("alpha");
      const dropout = number("dropout");
      const seed = number("seed");
      const targets = data.getAll("target").map(String);
      const lora = loraParameters(
        rank,
        alpha,
        dropout,
        targets,
        fixture.projections,
      );
      const file = data.get("dataset");
      if (!(file instanceof File) || !file.size || file.size > MAX_BYTES)
        throw new Error("Choose a nonempty JSONL file of at most 256 KiB.");
      const split = await splitPreview(
        new Uint8Array(await file.arrayBuffer()),
        seed,
      );
      if (current === revision.current)
        setResult({ lora, split, rank, alpha, dropout, seed, targets });
    } catch (cause) {
      if (current === revision.current)
        setError(
          cause instanceof Error
            ? cause.message
            : "Could not preview this configuration.",
        );
    } finally {
      if (current === revision.current) setBusy(false);
    }
  }
  return (
    <main className="planning">
      <header>
        <h1>Fine-Tuning Studio</h1>
        <p>
          Planning preview with fixture model identities. The dataset stays in
          this tab.
        </p>
      </header>
      <section className="panel planning-card" aria-labelledby="config">
        <h2 id="config">Dataset and LoRA configuration</h2>
        <form onSubmit={submit} onChange={reset} noValidate>
          <label>
            Instruction JSONL{" "}
            <input
              name="dataset"
              type="file"
              accept=".jsonl"
              aria-describedby="format"
            />
          </label>
          <p id="format">
            Up to 256 KiB and 1,000 records. Each line needs id, instruction and
            response. Input and group are optional.
          </p>
          <div className="planning-fields">
            <label>
              Split seed
              <input name="seed" type="number" defaultValue={42} />
            </label>
            <label>
              Rank
              <input name="rank" type="number" defaultValue={8} />
            </label>
            <label>
              Alpha
              <input name="alpha" type="number" step="any" defaultValue={16} />
            </label>
            <label>
              Dropout
              <input name="dropout" type="number" step="any" defaultValue={0} />
            </label>
          </div>
          <fieldset>
            <legend>Target modules</legend>
            {fixture.projections.map((module, index) => (
              <label key={module.name}>
                <input
                  type="checkbox"
                  name="target"
                  value={module.name}
                  defaultChecked={index === 0}
                />{" "}
                {module.name}
              </label>
            ))}
          </fieldset>
          <button className="btn" type="submit" disabled={busy}>
            Preview configuration
          </button>
          {busy && <p role="status">Computing preview…</p>}
          {error && <p role="alert">{error}</p>}
        </form>
        <details>
          <summary>Fixture model and tokenizer identities</summary>
          {[
            ["Base model", fixture.base],
            ["Tokenizer", fixture.tokenizer],
          ].map(([label, identity]) => {
            const item = identity as LocalIdentity;
            return (
              <section key={String(label)}>
                <h3>{String(label)}</h3>
                <p>
                  {item.identifier} · {item.revision}
                </p>
                <ul>
                  {item.files.map((file) => (
                    <li key={file.role}>
                      {file.role} · {file.bytes} bytes ·{" "}
                      <code>{file.sha256}</code>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </details>
      </section>
      {result && (
        <section className="panel planning-card" aria-labelledby="summary">
          <h2 id="summary">Configuration preview</h2>
          <p role="status">
            Preview ready.{" "}
            {result.split.empty.length
              ? "Empty partitions: " + result.split.empty.join(", ") + "."
              : "All partitions contain examples."}
          </p>
          <dl>
            <dt>Fixture-derived trainable parameters</dt>
            <dd>{result.lora.trainable ?? "Unknown target shape"}</dd>
            <dt>LoRA scaling</dt>
            <dd>{result.lora.scaling}</dd>
            <dt>Rank, alpha, dropout and split seed</dt>
            <dd>
              {[result.rank, result.alpha, result.dropout, result.seed].join(
                ", ",
              )}
            </dd>
            <dt>Targets</dt>
            <dd>{result.targets.join(", ")}</dd>
            <dt>Raw byte SHA-256</dt>
            <dd>
              <code>{result.split.rawDigest}</code>
            </dd>
            <dt>Canonical dataset SHA-256</dt>
            <dd>
              <code>{result.split.logicalDigest}</code>
            </dd>
            <dt>Canonical split SHA-256</dt>
            <dd>
              <code>{result.split.membershipDigest}</code>
            </dd>
            <dt>Source-bound split receipt</dt>
            <dd>
              <code>{result.split.receipt}</code>
            </dd>
          </dl>
          <table>
            <caption>Split membership</caption>
            <thead>
              <tr>
                <th scope="col">Partition</th>
                <th scope="col">Examples</th>
                <th scope="col">Example IDs</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(result.split.membership).map(([name, ids]) => (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td>{ids.length}</td>
                  <td>{ids.join(", ") || "Empty"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      <section className="panel planning-card" aria-labelledby="loss">
        <h2 id="loss">Simulated training and validation loss</h2>
        <p>
          Fixture values illustrate the chart. Token counts, runtime, memory and
          hardware compatibility are unmeasured.
        </p>
        <HistoryChart history={fixture.history} runId="simulated-loss" />
      </section>
    </main>
  );
}

const element = document.getElementById("root");
if (element) {
  const fixture =
    new URLSearchParams(location.search).get("fixture") === "sample"
      ? sampleFixture
      : undefined;
  createRoot(element).render(
    fixture ? (
      <App fixture={fixture} />
    ) : (
      <main className="planning">
        <h1>Planning preview unavailable</h1>
        <p>This development entry requires an explicit fixture.</p>
      </main>
    ),
  );
}
