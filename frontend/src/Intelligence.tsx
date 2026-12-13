import { useEffect, useState, useRef } from "react";
import {
  ArrowUpRight,
  BrainCircuit,
  CircleAlert,
  CircleCheck,
  FileSearch,
  ListFilter,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import { api, Icon, useData, type Overview } from "./shared";

type Evidence = {
  kind: string;
  id: string;
  title: string;
  detail: string;
  field: string;
  revision: string;
  digest: string | null;
  href: string;
  citation: string;
};
type Reply = {
  state: string;
  message: string;
  items: Evidence[];
  more: boolean;
};
type Capability = { lexical: boolean; state: string };
const kinds = {
  all: "All evidence",
  dataset: "Datasets",
  run: "Runs",
  model: "Models",
  experiment: "Experiments",
  studio: "Training",
  lab: "Laboratory",
};
const ideas = [
  ["chart", "Run summary", "How many runs completed?"],
  ["alert", "Diagnostics", "Which runs failed?"],
  ["layers", "Model Registry", "Which models are registered?"],
  ["data", "Data library", "How many datasets do I have?"],
  ["flask", "Training Studio", "Show training runs"],
  ["activity", "LLM Laboratory", "Show Laboratory experiments"],
] as const;

function Source({
  record,
  index,
  revision,
}: {
  record: Evidence;
  index: number;
  revision: number;
}) {
  const [open, setOpen] = useState(false);
  const check = useData<Evidence>(
    open ? "/intelligence/evidence/" + record.citation : null,
    revision,
  );
  return (
    <article className="intel-source">
      <div className="intel-row">
        <span className="intel-num">{index}</span>
        <div className="intel-name">
          <div className="intel-eyebrow">
            {record.kind}{" "}
            {record.id.length === 32 &&
              " · " + record.id.slice(0, 8).toUpperCase()}
          </div>
          <a href={record.href}>
            {record.title} <ArrowUpRight size={15} aria-hidden />
          </a>
          <div>{record.detail}</div>
        </div>
        <button
          type="button"
          className="intel-inspect"
          aria-label={(open ? "Close source " : "Inspect source ") + index}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          <FileSearch size={16} aria-hidden />
          <span>{open ? "Close" : "Inspect"}</span>
        </button>
      </div>
      {open && (
        <div className="intel-inspection" role="status">
          {check.error ||
            (!check.data ? (
              "Checking the original record…"
            ) : (
              <>
                <strong>
                  <CircleCheck size={16} aria-hidden /> Matches the current
                  record
                </strong>
                <dl>
                  <dt>Supporting fields</dt>
                  <dd>{check.data.field}</dd>
                  <dt>Source fingerprint</dt>
                  <dd>
                    <code>{check.data.revision}</code>
                  </dd>
                  {check.data.digest && (
                    <>
                      <dt>Registered digest</dt>
                      <dd>
                        <code>{check.data.digest}</code>
                      </dd>
                    </>
                  )}
                </dl>
                <div className="intel-actions">
                  <a href={check.data.href}>Open original record →</a>
                  {record.kind === "dataset" && (
                    <a
                      href={
                        "#/qa?q=Which+runs+used+this+dataset%3F&snapshot=" +
                        record.id
                      }
                    >
                      Find related runs →
                    </a>
                  )}
                  {record.kind === "model" && (
                    <a
                      href={
                        "#/qa?q=Does+this+model+support+inference%3F&model=" +
                        record.id
                      }
                    >
                      Check inference →
                    </a>
                  )}
                  {record.kind === "run" && (
                    <a href={"#/qa?run=" + record.id}>Ask about this run →</a>
                  )}
                </div>
              </>
            ))}
        </div>
      )}
    </article>
  );
}
export function Intelligence({
  params,
  revision,
  overview,
}: {
  params: URLSearchParams;
  revision: number;
  overview?: Overview;
}) {
  const q = params.get("q") || "",
    search = params.get("mode") === "search";
  const kind = params.get("kind") || "all",
    status = params.get("status") || "";
  const snapshot = params.get("snapshot"),
    model = params.get("model");
  const offset = Number(params.get("offset") || 0);
  const [text, setText] = useState(q),
    [response, setResponse] = useState<Reply>(),
    [error, setError] = useState(""),
    [retry, setRetry] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const caps = useData<Capability>(
    "/intelligence/capabilities",
    revision + retry + (response ? 1 : 0),
  );
  const result = useRef<HTMLHeadingElement>(null);
  function go(
    next: string,
    mode = search,
    scope = kind,
    filter = status,
    page = 0,
  ) {
    const p = new URLSearchParams();
    const ids =
      next.match(/\b[0-9a-f]{32}\b/gi)?.map((id) => id.toLowerCase()) || [];
    if (!mode && (ids.length === 1 || ids.length === 2)) {
      if (ids.length === 2) {
        p.set("left", ids[0]);
        p.set("right", ids[1]);
      } else
        p.set(/\b(snapshot|dataset)\b/i.test(next) ? "dataset" : "run", ids[0]);
      p.set("contextQuestion", next.trim());
      location.hash = "#/qa?" + p;
      return;
    }
    if (mode) p.set("mode", "search");
    if (next.trim()) p.set("q", next.trim());
    if (mode && scope !== "all") p.set("kind", scope);
    if (mode && filter) p.set("status", filter);
    if (next === q && !mode && snapshot) p.set("snapshot", snapshot);
    if (next === q && !mode && model) p.set("model", model);
    if (page) p.set("offset", String(page));
    const target = "#/qa" + (p.size ? "?" + p : "");
    if (location.hash === target) setRetry((n) => n + 1);
    else location.hash = target;
  }
  useEffect(() => {
    if (!q) return;
    const controller = new AbortController();
    setResponse(undefined);
    setError("");
    api<Reply>(
      "/intelligence/" + (search ? "search" : "query"),
      controller.signal,
      JSON.stringify({
        q,
        kind,
        status: status || null,
        offset,
        limit: 10,
        dataset: snapshot,
        runs: model ? [model] : [],
      }),
    )
      .then((data) => {
        if (!controller.signal.aborted) setResponse(data);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [q, search, kind, status, offset, revision, retry, snapshot, model]);
  useEffect(() => {
    if (response || error) result.current?.focus({ preventScroll: true });
  }, [response, error]);
  const show = !!q,
    success = response && ["answered", "matches"].includes(response.state);
  const canSearch = caps.data?.lexical !== false;
  return (
    <div className="intelligence">
      <header className="intel-head">
        <div>
          <h1 className="page-title">Workspace Intelligence</h1>
          <p>
            Explore your experiments and trace answers back to their records.
          </p>
        </div>
        <span className="intel-local">
          <ShieldCheck size={16} aria-hidden />
          Local evidence
        </span>
      </header>
      <section className="intel-console" aria-label="Query workspace">
        <div className="intel-tabs">
          {[false, true].map((mode) => (
            <button
              key={String(mode)}
              aria-pressed={mode === search}
              onClick={() => {
                if (mode !== search) go("", mode, "all", "");
              }}
              disabled={mode && !canSearch}
            >
              {mode ? (
                <Search size={17} aria-hidden />
              ) : (
                <BrainCircuit size={18} aria-hidden />
              )}
              {mode ? "Search evidence" : "Ask a question"}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            go(text);
          }}
        >
          <div className="intel-entry searchbox">
            <Search size={20} aria-hidden />
            <input
              type="search"
              ref={input}
              value={text}
              maxLength={512}
              onChange={(e) => setText(e.target.value)}
              aria-label={search ? "Evidence keywords" : "Workspace question"}
              placeholder={
                search
                  ? "Search names, runs and models…"
                  : "Ask about your recorded runs…"
              }
            />
            {text && (
              <button
                type="button"
                aria-label="Clear query"
                onClick={() => {
                  setText("");
                  if (show) go("");
                  else input.current?.focus();
                }}
              >
                <X size={17} aria-hidden />
              </button>
            )}
            <button className="button primary" disabled={!text.trim()}>
              {search ? "Search" : "Ask"} <Icon name="right" size={17} />
            </button>
          </div>
          {search ? (
            <div className="intel-filters">
              <ListFilter size={16} aria-hidden />
              <label>
                Source{" "}
                <select
                  value={kind}
                  onChange={(e) => go(text, true, e.target.value, "")}
                >
                  {Object.entries(kinds).map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Status{" "}
                <select
                  value={status}
                  disabled={["dataset", "experiment"].includes(kind)}
                  onChange={(e) => go(text, true, kind, e.target.value)}
                >
                  <option value="">Any status</option>
                  {["COMPLETED", "FAILED", "RUNNING"].map((t) => (
                    <option key={t} value={t}>
                      {t[0] + t.slice(1).toLowerCase()}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          ) : (
            <p>
              Uses supported questions and recorded facts. No generated answers.
            </p>
          )}
        </form>
      </section>
      {!canSearch && (
        <p role="status">
          Keyword search needs SQLite FTS5. Supported questions remain
          available.
        </p>
      )}
      <div role="status" aria-live="polite" className="intel-live">
        {show && (error || response?.message || "Reading local records…")}
      </div>
      {show ? (
        <section className="intel-result answer">
          <h2 tabIndex={-1} ref={result}>
            {search ? "Evidence search" : "Deterministic answer"}
          </h2>
          {!response && !error ? (
            <p>Reading local records…</p>
          ) : (
            <>
              <div className="intel-message">
                {success ? (
                  <CircleCheck size={20} aria-hidden />
                ) : (
                  <CircleAlert size={20} aria-hidden />
                )}
                <div>
                  {error || response?.message}
                  {response?.message === "Matching recorded evidence" && (
                    <> · {response.items.length} shown</>
                  )}
                </div>
              </div>
              {response?.items.length ? (
                <>
                  <h3>Supporting evidence</h3>
                  {response.items.map((r, i) => (
                    <Source
                      key={r.citation}
                      record={r}
                      index={offset + i + 1}
                      revision={revision}
                    />
                  ))}
                </>
              ) : null}
              {(!!offset || response?.more) && (
                <div className="intel-pages">
                  <button
                    disabled={!offset}
                    onClick={() => go(q, search, kind, status, offset - 10)}
                  >
                    Previous
                  </button>
                  Page {1 + offset / 10}
                  <button
                    disabled={!response?.more}
                    onClick={() => go(q, search, kind, status, offset + 10)}
                  >
                    Next
                  </button>
                </div>
              )}
              {error || response?.state === "unavailable" ? (
                <button
                  className="button"
                  onClick={() => setRetry((n) => n + 1)}
                >
                  Retry
                </button>
              ) : null}
              {response?.state === "ambiguous" &&
              /snapshot|dataset/i.test(response.message) ? (
                <a href="#/datasets">Choose a dataset version →</a>
              ) : (
                response?.state === "ambiguous" && (
                  <a href="#/compare">Choose runs to compare →</a>
                )
              )}
              {response?.state === "unsupported" && canSearch && (
                <button className="button" onClick={() => go(q, true)}>
                  Search these keywords
                </button>
              )}
            </>
          )}
        </section>
      ) : search ? (
        <div className="intel-guide">
          <h2>Find a local record</h2>
          <p>
            Enter a dataset name, experiment or model. All words must match. Raw
            rows, prompts and generated text stay out of search.
          </p>
        </div>
      ) : null}
      {!search && (
        <section className="intel-ideas">
          <h2>Suggested questions</h2>
          <div>
            {ideas.slice(0, show ? 2 : 6).map(([icon, label, question]) => (
              <button key={label} onClick={() => go(question)}>
                <span className="intel-symbol">
                  <Icon name={icon} size={19} />
                </span>
                <span>
                  <small>{label}</small>
                  <b>{question}</b>
                </span>
                <Icon name="right" size={16} />
              </button>
            ))}
          </div>
        </section>
      )}
      <details className="intel-info">
        <summary>
          <Icon name="sliders" size={17} /> Sources and capabilities{" "}
          <span>{overview && overview.runs + " runs"}</span>
        </summary>
        <p>
          Structured answers use local records. Inspect a source to check its
          revision. Recorded scores alone do not establish model superiority.
        </p>
        <p>
          Keyword index ·{" "}
          {caps.error
            ? "Status unavailable"
            : (
                {
                  pending: "Updates on the next search",
                  current: "Current at last check",
                  paused: "Paused during training",
                  recovering: "Retry to rebuild",
                  unsupported: "FTS5 unavailable",
                } as Record<string, string>
              )[caps.data?.state || ""] || "Checking…"}
        </p>
        <p>
          Semantic retrieval is not configured. Generated answers are
          unavailable.
        </p>
        <a href="#/datasets">Datasets</a> · <a href="#/runs">Run explorer</a> ·{" "}
        <a href="#/compare">Compare runs</a> ·{" "}
        <a href="#/help?topic=rerun">Rerun guide</a>
      </details>
    </div>
  );
}
