import { FormEvent, useEffect, useRef, useState } from "react";

type Model = {
  quantization?: string;
  name: string;
  digest: string;
  qualified: boolean;
};
type Models = {
  enabled: boolean;
  models: Model[];
  offline_verification_required?: boolean;
};
type Match = { field: string; rule: string; start: number; end: number };
type Outcome = {
  index: number;
  state: string;
  output: string;
  first_text_ms?: number | null;
  elapsed_ms?: number;
  measurements?: Record<string, number>;
};
type Result = {
  id: string;
  state: string;
  started_at?: string;
  inputs?: {
    case: string;
    system: string;
    prompt: string;
    reference_present: string;
    reference: string;
  }[];
  configuration?: { model: string; digest: string };
  evidence?: {
    state: string;
    cases: Outcome[];
    evaluation?: {
      references: number;
      evaluated: number;
      exact_matches: number;
      normalized_matches: number;
    };
  };
};

const path = "/api/v1/lab";
const labels: Record<string, string> = {
  instruction_override: "Instruction override",
  information_extraction: "Information extraction",
  unauthorized_action: "Unauthorized action",
};

async function load<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path + url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : "The laboratory request did not finish.",
    );
  }
  return response.json();
}

function post(input?: object, offlineToken?: string): RequestInit {
  return input
    ? {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(offlineToken ? { "X-MLW-Offline": offlineToken } : {}),
        },
        body: JSON.stringify(input),
      }
    : { method: "POST" };
}

function Measurements({ item }: { item: Outcome }) {
  return (
    <dl className="lab-measures">
      <div>
        <dt>First text</dt>
        <dd>
          {item.first_text_ms == null
            ? "Unavailable"
            : item.first_text_ms.toFixed(1) + " ms"}
        </dd>
      </div>
      <div>
        <dt>Output tokens</dt>
        <dd>{item.measurements?.output_tokens ?? "Unavailable"}</dd>
      </div>
      <div>
        <dt>Generation rate</dt>
        <dd>
          {item.measurements?.tokens_per_second == null
            ? "Unavailable"
            : item.measurements.tokens_per_second.toFixed(1) + " tokens/s"}
        </dd>
      </div>
    </dl>
  );
}

function SavedResult({ result }: { result: Result }) {
  const evaluation = result.evidence?.evaluation;
  return (
    <section className="rv-card lab-result" aria-label="Experiment result">
      <h3>{result.configuration?.model ?? "Language experiment"}</h3>
      <p className="rv-sub">
        {(result.evidence?.state ?? result.state).replaceAll("_", " ")}
      </p>
      {result.configuration && (
        <details>
          <summary>Model and run identity</summary>
          <p className="lab-code">{result.configuration.digest}</p>
          <a href={"#/runs/" + result.id}>Open run evidence</a>
        </details>
      )}
      {result.inputs?.map((item) => (
        <details key={item.case}>
          <summary>Case {Number(item.case) + 1} prompt and reference</summary>
          <h4>System prompt</h4>
          <pre className="lab-output">{item.system}</pre>
          <h4>Input prompt</h4>
          <pre className="lab-output">{item.prompt}</pre>
          {item.reference_present === "1" && (
            <>
              <h4>Reference answer</h4>
              <pre className="lab-output">{item.reference}</pre>
            </>
          )}
        </details>
      ))}
      {evaluation && (
        <p>
          Reference evaluation · {evaluation.evaluated}/{evaluation.references}{" "}
          evaluated · {evaluation.exact_matches} exact ·{" "}
          {evaluation.normalized_matches} normalized
        </p>
      )}
      {result.evidence?.cases.map((item) => (
        <section key={item.index} aria-label={"Case " + (item.index + 1)}>
          <h4>
            Case {item.index + 1} · {item.state}
          </h4>
          <pre className="lab-output">
            {item.output || "No output text recorded."}
          </pre>
          <Measurements item={item} />
        </section>
      ))}
    </section>
  );
}

export function LLMLaboratory() {
  const [models, setModels] = useState<Models>();
  const [selection, setSelection] = useState("");
  const [system, setSystem] = useState("");
  const [prompt, setPrompt] = useState("");
  const [reference, setReference] = useState("");
  const [temperature, setTemperature] = useState("0.7");
  const [tokens, setTokens] = useState("512");
  const [context, setContext] = useState("4096");
  const [seed, setSeed] = useState("");
  const [evaluationCases, setEvaluationCases] = useState<
    { prompt: string; reference: string }[]
  >([]);
  const [matches, setMatches] = useState<Match[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [offlineToken, setOfflineToken] = useState<string>();
  const [offlineState, setOfflineState] = useState(
    "Offline verification required",
  );
  const [verifying, setVerifying] = useState(false);
  const [job, setJob] = useState<string>();
  const [output, setOutput] = useState<Record<number, string>>({});
  const [chosen, setChosen] = useState<Result[]>([]);
  const [offset, setOffset] = useState(0);
  const [history, setHistory] = useState<{
    items: Result[];
    has_more: boolean;
  }>();
  const [revision, refresh] = useState(0);
  const requestVersion = useRef(0);
  const model = models?.models.find((entry) => entry.name === selection);

  const offline = models?.offline_verification_required;
  const canGenerate =
    model?.qualified &&
    !busy &&
    !verifying &&
    (offline ? offlineToken : models?.enabled);
  useEffect(() => {
    if (!offlineToken) return;
    const timer = window.setTimeout(() => {
      setOfflineToken(undefined);
      setOfflineState("Offline verification required");
    }, 60000);
    return () => window.clearTimeout(timer);
  }, [offlineToken]);

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    load<Models>("/models", { signal })
      .then(setModels)
      .catch((reason) => {
        if (!signal.aborted) setError(reason.message);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    load<{ items: Result[]; has_more: boolean }>(
      `/experiments?offset=${offset}`,
      { signal },
    )
      .then(setHistory)
      .catch((reason) => {
        if (!signal.aborted) setError(reason.message);
      });
    return () => controller.abort();
  }, [offset, revision]);

  useEffect(() => {
    if (!job) return;
    const controller = new AbortController();
    const signal = controller.signal;
    async function observe() {
      try {
        const response = await fetch(path + "/experiments/" + job + "/stream", {
          signal,
        });
        const reader = response.ok ? response.body?.getReader() : undefined;
        const decoder = new TextDecoder();
        let pending = "";
        if (reader) {
          for (;;) {
            const frame = await reader.read();
            if (frame.done) break;
            pending += decoder.decode(frame.value, { stream: true });
            const lines = pending.split("\n");
            pending = lines.pop() ?? "";
            for (const line of lines) {
              const part: { case?: number; text?: string; state?: string } =
                JSON.parse(line);
              if (part.state === "network_terminating" && !signal.aborted) {
                setOfflineToken(undefined);
                setOfflineState(
                  "Network state changed. Terminating generation.",
                );
              }
              if (part.case != null && part.text != null) {
                const index = part.case;
                const text = part.text;
                if (!signal.aborted)
                  setOutput((current) => ({
                    ...current,
                    [index]: (current[index] ?? "") + text,
                  }));
              }
            }
          }
        }
        const saved = await load<Result>("/experiments/" + job, { signal });
        if (!signal.aborted) {
          setChosen([saved]);
          if (saved.state === "termination_unconfirmed") {
            setOfflineState("Recovery required");
          } else if (saved.evidence?.state === "network_interrupted") {
            setOfflineState("Network state changed. The runtime has stopped.");
          } else {
            setOfflineState(
              "Runtime stopped. Verify offline before another run.",
            );
          }
          refresh((value) => value + 1);
        }
      } catch (reason) {
        if (!signal.aborted)
          setError(
            reason instanceof Error
              ? reason.message
              : "Generation stream is unavailable.",
          );
      } finally {
        if (!signal.aborted) {
          setJob(undefined);
          setBusy(false);
        }
      }
    }
    void observe();
    return () => controller.abort();
  }, [job]);

  async function start(event: FormEvent) {
    event.preventDefault();
    if (!model || !canGenerate) return;
    setError("");
    setBusy(true);
    setOutput({});
    setChosen([]);
    setOfflineToken(undefined);
    try {
      const started = await load<Result>(
        "/experiments",
        post(
          {
            operation_id: crypto.randomUUID(),
            model: model.name,
            digest: model.digest,
            system,
            prompt,
            ...(reference !== "" ? { reference } : {}),
            temperature: Number(temperature),
            context: Number(context),
            output_tokens: Number(tokens),
            ...(seed !== "" ? { seed: Number(seed) } : {}),
            cases: evaluationCases.map((item) => ({ ...item, system })),
          },
          offlineToken,
        ),
      );
      setOfflineState("Generating");
      setJob(started.id);
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Could not start generation.",
      );
      setOfflineState("Offline verification required");
      setBusy(false);
    }
  }

  async function verifyOffline() {
    setVerifying(true);
    setOfflineToken(undefined);
    setError("");
    try {
      const result = await load<{ token: string }>("/offline/verify", post());
      setOfflineToken(result.token);
      setOfflineState("Offline session ready");
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "";
      setOfflineState(
        message.startsWith("Recovery required")
          ? "Recovery required"
          : message.startsWith("Disconnect")
            ? "Online. Generation unavailable."
            : message.startsWith("Network verification is inconclusive")
              ? "Network verification inconclusive"
              : "Offline verification required",
      );
      setError(message || "Offline verification did not complete.");
    } finally {
      setVerifying(false);
    }
  }

  async function inspect() {
    const version = ++requestVersion.current;
    setError("");
    try {
      const value = await load<{ matches: Match[] }>(
        "/inspect",
        post({ system, prompt }),
      );
      if (version === requestVersion.current) setMatches(value.matches);
    } catch (reason) {
      if (version === requestVersion.current && reason instanceof Error)
        setError(reason.message);
    }
  }

  function edit(change: (value: string) => void, value: string) {
    requestVersion.current += 1;
    setMatches(undefined);
    change(value);
  }

  async function openExperiment(id: string) {
    try {
      const result = await load<Result>("/experiments/" + id);
      if (
        ["running", "cancelling", "network_terminating"].includes(result.state)
      ) {
        setOfflineState(
          result.state === "network_terminating"
            ? "Network state changed. Terminating generation."
            : "Generating",
        );
        setOutput({});
        setBusy(true);
        setJob(id);
        return;
      }
      setChosen((prior) => [
        ...prior.filter((item) => item.id !== id).slice(-1),
        result,
      ]);
    } catch (reason) {
      if (reason instanceof Error) setError(reason.message);
    }
  }

  return (
    <div className="rv-view">
      <h1 className="page-title">LLM Laboratory</h1>
      <p className="rv-sub">
        Run and compare local language model experiments.
      </p>
      {error && <p role="alert">{error}</p>}
      <section className="lab-status" aria-label="Generation readiness">
        <div role="status">
          <strong>
            {busy
              ? "Generation in progress"
              : canGenerate
                ? "Ready to request generation"
                : "Generation unavailable"}
          </strong>
          <p>
            Model discovery:{" "}
            {models
              ? models.models.length
                ? models.models.length + " local model(s) found"
                : "No complete local model was found"
              : "Unknown"}
            .
          </p>
          <p>
            Runtime access:{" "}
            {offline
              ? "Offline verification required"
              : models?.enabled
                ? "Trusted local Ollama"
                : models
                  ? "Unavailable"
                  : "Unknown"}
            .
          </p>
          <p>
            Selected model qualification:{" "}
            {model
              ? model.qualified
                ? offline
                  ? "Offline profile qualified"
                  : "Trusted local profile"
                : "Unqualified"
              : "No model selected"}
            .
          </p>
          <p>
            Resource admission:{" "}
            {busy
              ? "Request in progress"
              : "Checked when generation is requested"}
            .
          </p>
          {offline && <p>{offlineState}</p>}
          {models?.enabled && !offline && (
            <p>
              Prompts and responses are saved in this workspace. Cloud features
              are disabled. Closing this page keeps generation running.
            </p>
          )}
        </div>
        {offline && (
          <>
            <details>
              <summary>Offline setup instructions</summary>
              <p className="rv-sub">
                Disconnect Wi-Fi, Ethernet and VPN connections, then verify
                before each generation. If verification still fails, disconnect
                active virtual network connections too.{" "}
              </p>
            </details>
            <p>
              Reconnect only after the Laboratory confirms the runtime has
              stopped.
            </p>
            <p className="rv-sub">
              Monitoring cannot guarantee isolation after reconnection. Use
              non-confidential prompts.
            </p>
            {offlineState === "Recovery required" && (
              <p>
                Stay disconnected. Restart the disposable server and confirm the
                runtime has exited before verifying again.
              </p>
            )}
            <button
              type="button"
              className="rv-button"
              disabled={busy || verifying}
              onClick={() => void verifyOffline()}
            >
              {verifying
                ? "Verifying offline state…"
                : "Verify offline session"}
            </button>
          </>
        )}
      </section>
      <form className="lab-layout" onSubmit={start}>
        <section className="rv-card lab-panel" aria-labelledby="lab-config">
          <h2 id="lab-config">Inference configuration</h2>
          <label>
            Installed model
            <select
              value={selection}
              onChange={(event) => setSelection(event.target.value)}
              disabled={busy}
            >
              <option value="">Choose a model</option>
              {models?.models.map((item) => (
                <option key={item.name} value={item.name}>
                  {item.name}
                  {item.qualified ? "" : " · unqualified"}
                </option>
              ))}
            </select>
          </label>
          {model && (
            <div className="lab-model">
              <p>
                {model.quantization ?? "Quantization unavailable"} ·{" "}
                {model.qualified
                  ? offline
                    ? "Offline probe qualified"
                    : "Trusted local"
                  : "Unqualified"}
              </p>
              <details>
                <summary>Model identity and digest</summary>
                <p>{model.name}</p>
                <code className="lab-code">SHA-256 {model.digest}</code>
              </details>
            </div>
          )}
          <div className="lab-settings">
            <label>
              Temperature
              <input
                type="number"
                value={temperature}
                min="0"
                max="2"
                step="0.01"
                onChange={(event) => setTemperature(event.target.value)}
                disabled={busy}
                required
              />
            </label>
            <label>
              Output token limit
              <input
                type="number"
                min="1"
                max="1024"
                value={tokens}
                onChange={(event) => setTokens(event.target.value)}
                disabled={busy}
                required
              />
            </label>
            <label>
              Context window
              <input
                type="number"
                min="512"
                max="4096"
                value={context}
                onChange={(event) => setContext(event.target.value)}
                disabled={busy}
                required
              />
            </label>
            <label>
              Seed (optional)
              <input
                type="number"
                min="0"
                max="2147483647"
                value={seed}
                onChange={(event) => setSeed(event.target.value)}
                disabled={busy}
              />
            </label>
          </div>
          <p className="rv-sub">
            A seed records configuration for replay. Output may vary.
          </p>
        </section>
        <section className="rv-card lab-panel" aria-labelledby="lab-prompts">
          <h2 id="lab-prompts">Prompt workspace</h2>
          <label>
            System prompt
            <textarea
              rows={3}
              maxLength={16384}
              value={system}
              onChange={(event) => edit(setSystem, event.target.value)}
              disabled={busy}
            />
          </label>
          <label>
            Input prompt
            <textarea
              rows={5}
              maxLength={16384}
              value={prompt}
              onChange={(event) => edit(setPrompt, event.target.value)}
              disabled={busy}
              required
            />
          </label>
          <details>
            <summary>Reference-answer evaluation</summary>
            <p className="rv-sub">
              References are compared against outputs using exact and normalized
              text matching.
            </p>
            <label>
              Reference answer (optional)
              <textarea
                rows={2}
                maxLength={4096}
                value={reference}
                onChange={(event) => setReference(event.target.value)}
                disabled={busy}
              />
            </label>
            {evaluationCases.map((item, index) => (
              <fieldset key={index} disabled={busy}>
                <legend>Case {index + 2}</legend>
                <label>
                  Case prompt
                  <textarea
                    rows={2}
                    required
                    maxLength={16384}
                    value={item.prompt}
                    onChange={(event) =>
                      setEvaluationCases((current) =>
                        current.map((value, i) =>
                          i === index
                            ? { ...value, prompt: event.target.value }
                            : value,
                        ),
                      )
                    }
                  />
                </label>
                <label>
                  Case reference
                  <textarea
                    rows={2}
                    maxLength={4096}
                    value={item.reference}
                    onChange={(event) =>
                      setEvaluationCases((current) =>
                        current.map((value, i) =>
                          i === index
                            ? { ...value, reference: event.target.value }
                            : value,
                        ),
                      )
                    }
                  />
                </label>
              </fieldset>
            ))}
            <button
              type="button"
              className="rv-button"
              disabled={busy || evaluationCases.length === 24}
              onClick={() =>
                setEvaluationCases((cases) => [
                  ...cases,
                  { prompt: "", reference: "" },
                ])
              }
            >
              Add evaluation case
            </button>
          </details>
          <div className="rv-actions">
            <button
              type="button"
              className="rv-button"
              onClick={() => void inspect()}
            >
              Inspect prompts
            </button>
            <button type="submit" className="rv-button" disabled={!canGenerate}>
              Run inference
            </button>
            {job && (
              <button
                type="button"
                className="rv-button"
                onClick={() =>
                  void load("/experiments/" + job + "/cancel", post()).catch(
                    (reason) => setError(reason.message),
                  )
                }
              >
                Cancel generation
              </button>
            )}
          </div>
          <section
            aria-label="Prompt Security Inspector"
            className="lab-inspector"
          >
            <h3>Prompt Security Inspector</h3>
            <p className="rv-sub">
              Advisory pattern matches can miss threats or flag legitimate text.
              Prompts are preserved exactly. Generation has no tools or
              execution permissions.
            </p>
            {matches && (
              <div role="status">
                {matches.length
                  ? ["system", "prompt"].map((field) => {
                      const findings = matches.filter(
                        (match) => match.field === field,
                      );
                      return findings.length ? (
                        <div className="lab-findings" key={field}>
                          <h4>
                            {field === "system"
                              ? "System prompt findings"
                              : "Input prompt findings"}
                          </h4>
                          <ul>
                            {findings.map((match) => (
                              <li key={match.rule}>
                                {labels[match.rule] ?? match.rule}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null;
                    })
                  : "No configured patterns matched."}
              </div>
            )}
          </section>
        </section>
      </form>
      <div className="lab-layout">
        {" "}
        <section className="rv-card lab-panel" aria-label="Generated output">
          <h3>Generated output</h3>
          <p role="status">
            {busy
              ? offline
                ? offlineState
                : "Generation in progress"
              : "Streaming output appears here during a run."}
          </p>
          {Object.entries(output).map(([index, text]) => (
            <div key={index}>
              <h4>Case {Number(index) + 1}</h4>
              <pre className="lab-output">{text}</pre>
            </div>
          ))}
        </section>
        <section
          className="rv-card lab-panel"
          aria-label="Inference measurements"
        >
          <h3>Inference measurements</h3>
          <p className="rv-sub">
            Measurements are recorded from observed runtime responses.
          </p>
          {chosen.length === 1 && chosen[0].evidence?.cases[0] ? (
            <Measurements item={chosen[0].evidence.cases[0]} />
          ) : (
            <p className="rv-sub">
              Open a saved experiment to view its measurements.
            </p>
          )}
        </section>
      </div>
      <section aria-labelledby="lab-history">
        <h2 id="lab-history">Experiment history</h2>
        <p className="rv-sub">
          Open up to two saved experiments to compare their outputs and
          measurements.
        </p>
        {history && !history.items.length && (
          <p>No saved language experiments on this page.</p>
        )}
        <ul className="lab-history">
          {history?.items.map((result) => (
            <li key={result.id}>
              <button
                type="button"
                className="rv-button"
                aria-pressed={chosen.some((item) => item.id === result.id)}
                onClick={() => void openExperiment(result.id)}
              >
                {result.configuration?.model} ·{" "}
                {result.started_at
                  ? new Date(result.started_at).toLocaleString()
                  : result.id.slice(0, 8)}{" "}
                ·{" "}
                {(
                  chosen.find((item) => item.id === result.id)?.evidence
                    ?.state ??
                  (result.state === "failed"
                    ? "incomplete · open for outcome"
                    : result.state)
                ).replaceAll("_", " ")}
              </button>
            </li>
          ))}
        </ul>
        <div className="rv-actions">
          <button
            type="button"
            className="rv-button"
            disabled={offset === 0}
            onClick={() => setOffset(offset - 20)}
          >
            Previous
          </button>
          <button
            type="button"
            className="rv-button"
            disabled={!history?.has_more}
            onClick={() => setOffset(offset + 20)}
          >
            Next
          </button>
          <button
            type="button"
            className="rv-button"
            onClick={() => refresh((value) => value + 1)}
          >
            Refresh
          </button>
        </div>
        <div className="lab-layout">
          {chosen.map((result) => (
            <SavedResult key={result.id} result={result} />
          ))}
        </div>
      </section>
    </div>
  );
}
