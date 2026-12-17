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
import { Copy } from "./runs/presentation";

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
type Route = {
  channel: string;
  state: string;
  items: Evidence[];
  more: boolean;
};
type Claim = {
  value: string;
  decision: string;
  citations: string[];
  category: string | null;
  restrictions: string[];
};
type Packet = {
  decision: string;
  routes: Route[];
  claims: Claim[];
  authority: Evidence[];
  ambiguity: Evidence[];
  resolved: Evidence[];
  support: Evidence[];
  reasons: string[];
  requirements: { missing: string[] };
  relationships: { source: string; target: string; meaning: string }[];
};
type Reply = { packet: Packet; trace: string | null };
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
  const scientific = record.kind === "scientific";
  const members =
    check.data?.kind === "scientific"
      ? /^(?:compare|pool|protocol|permutation)-([0-9a-f]{32})(?:-([0-9a-f]{32}))?$/
          .exec(check.data.id)
          ?.slice(1)
          .filter(Boolean) || []
      : [];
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
          {!scientific && record.href.startsWith("#/") ? (
            <a href={record.href}>
              {record.title} <ArrowUpRight size={15} aria-hidden />
            </a>
          ) : (
            <strong>{record.title}</strong>
          )}
          {!scientific && <div>{record.detail}</div>}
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
                    {scientific && (
                      <Copy
                        text={check.data.revision}
                        name="Copy source fingerprint"
                        compact
                      />
                    )}
                  </dd>
                  {members.map((member, position) => (
                    <div key={member}>
                      <dt>
                        {members.length === 1
                          ? "Run ID"
                          : position === 0
                            ? "First run ID"
                            : "Second run ID"}
                      </dt>
                      <dd>
                        <code>{member}</code>
                        <Copy
                          text={member}
                          name={`Copy run ${position + 1} ID`}
                          compact
                        />
                      </dd>
                    </div>
                  ))}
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
                  {check.data.href.startsWith("#/") && (
                    <a href={check.data.href}>Open original record →</a>
                  )}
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
import {
  legacyPair,
  needsPacket,
  scienceQuestions,
  scientificScope,
} from "./scientificRouting";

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
  const configuration = [
    "entityKind",
    "entityName",
    "entityId",
    "runA",
    "runB",
    "support",
  ] as const;
  const configured = configuration.some((key) => params.has(key));
  const [scopeDraft, setScopeDraft] = useState(() =>
    Object.fromEntries(
      configuration.map((key) => [key, params.get(key) || ""]),
    ),
  );
  const offset = Number(params.get("offset") || 0);
  const [text, setText] = useState(q),
    [response, setResponse] = useState<Reply>(),
    [error, setError] = useState(""),
    [retry, setRetry] = useState(0),
    [exporting, setExporting] = useState(false),
    [exportState, setExportState] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const caps = useData<Capability>(
    "/intelligence/capabilities",
    revision + retry + (response ? 1 : 0),
  );
  const result = useRef<HTMLHeadingElement>(null);
  const science = !search && q ? scientificScope(q, params) : undefined;
  const routingError =
    !search && q
      ? science?.error ||
        (!science && (needsPacket(q) || legacyPair(q))
          ? "This question is outside the supported patterns."
          : "")
      : "";
  function go(
    next: string,
    mode = search,
    scope = kind,
    filter = status,
    page = 0,
  ) {
    const p = new URLSearchParams();
    const pair = !mode && legacyPair(next);
    const contextual = ["run", "dataset", "left", "right"];
    if (
      pair &&
      pair[0] !== pair[1] &&
      !configuration.some((key) => key !== "support" && scopeDraft[key]) &&
      !contextual.some((key) => params.has(key))
    ) {
      p.set("left", pair[0]);
      p.set("right", pair[1]);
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
    if (next.trim() && mode === search)
      for (const key of configuration)
        if (scopeDraft[key]) p.set(key, scopeDraft[key]);
    if (!mode && next.trim())
      for (const key of contextual) {
        const value = params.get(key);
        if (value !== null) p.set(key, value);
      }
    if (page) p.set("offset", String(page));
    const target = "#/qa" + (p.size ? "?" + p : "");
    if (location.hash === target) setRetry((n) => n + 1);
    else location.hash = target;
  }
  const lookup = params.get("entityId"),
    entityName = params.get("entityName");
  const requestBody = JSON.stringify({
    version: 1,
    request: {
      mode: search ? "lexical" : "auto",
      [search ? "discovery" : "fact"]: science?.fact || q,
      ...(!search && params.get("support")
        ? { discovery: params.get("support") }
        : {}),
      kind,
      status: status || null,
      offset,
      limit: 10,
      dataset: snapshot,
      runs:
        science?.runs ||
        (model
          ? [model]
          : [params.get("runA"), params.get("runB")].filter(Boolean)),
      ...(lookup || entityName
        ? {
            entity: {
              kind: params.get("entityKind") || "run",
              ...(lookup ? { exact_id: lookup } : { name: entityName }),
            },
          }
        : {}),
    },
  });
  useEffect(() => {
    if (!q || routingError) return;
    const controller = new AbortController();
    setResponse(undefined);
    setError("");
    api<Reply>("/intelligence/packet", controller.signal, requestBody)
      .then((data) => {
        if (!controller.signal.aborted) setResponse(data);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [q, requestBody, revision, retry, routingError]);
  useEffect(() => {
    if (response || error || routingError)
      result.current?.focus({ preventScroll: true });
  }, [response, error, routingError, retry]);
  async function exportTrace() {
    const start = location.hash;
    setExporting(true);
    setExportState("");
    try {
      const exported = await api<Reply>(
        "/intelligence/packet",
        undefined,
        JSON.stringify({ ...JSON.parse(requestBody), trace: true }),
      );
      if (start !== location.hash) return;
      if (!exported.trace) throw new Error("Trace unavailable.");
      const href = URL.createObjectURL(
        new Blob([exported.trace], { type: "application/json" }),
      );
      const link = document.createElement("a");
      link.href = href;
      link.download = "workspace-retrieval-trace.json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(href), 0);
      setExportState("Trace downloaded.");
    } catch {
      setExportState("Trace unavailable. Run the request again and retry.");
    } finally {
      setExporting(false);
    }
  }
  function selectExact(record: Evidence) {
    const next = new URLSearchParams(params);
    next.set("entityId", record.id);
    next.set("entityKind", record.kind);
    next.delete("entityName");
    next.delete("offset");
    location.hash = "#/qa?" + next;
  }
  const show = !!q;
  const packet = response?.packet;
  const discovery = packet?.routes.find((route) => route.channel === "lexical");
  const authoritative = packet?.routes.find(
    (route) => route.channel === "structured",
  );
  const activeRoute = search ? discovery : authoritative;
  const supported =
    packet?.claims.filter(
      (claim) => claim.decision === "supported" && claim.value,
    ) || [];
  const refused =
    packet?.claims.filter(
      (claim) =>
        claim.decision === "abstain" &&
        claim.value &&
        !supported.some((other) => other.value === claim.value),
    ) || [];
  const reason = packet?.reasons[0];
  const messages: Record<string, string> = {
    "no-match": search
      ? "No matching records"
      : "No supporting records for this question.",
    "entity-missing": "The exact record could not be found in this scope.",
    "entity-ambiguous":
      "More than one record matches. Choose the exact source.",
    ambiguous: "Choose the exact records for this question.",
    unsupported: "This question is outside the supported patterns.",
    unavailable: "Required evidence is unavailable.",
    busy: "Search is busy or paused during training.",
    stale: "Evidence changed. Run the request again.",
    timeout: "The request timed out. Try a narrower scope.",
    incompatible: "The recorded evidence cannot support this conclusion.",
    "missing-evidence-roles": "Some required evidence is missing.",
  };
  const summary = !packet
    ? ""
    : packet.decision === "supported"
      ? search
        ? "Ranked by keyword relevance"
        : supported.length
          ? "Answer from recorded evidence"
          : "Matching recorded evidence"
      : supported.length || (discovery?.items.length && !search)
        ? "Partially supported"
        : messages[reason || ""] || "The records do not support an answer.";
  const originals = new Set(discovery?.items.map((e) => e.citation) || []);
  const related =
    packet?.support.filter((e) => !originals.has(e.citation)) || [];
  const sources = packet?.authority || [];
  const list = discovery?.items || [];
  const restrictions = new Set(
    packet?.claims.flatMap((claim) => claim.restrictions),
  );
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
            <p>Ask about recorded runs, datasets or evaluation evidence.</p>
          )}
          <details className="intel-scope" open={configured || undefined}>
            <summary>Exact sources and analysis</summary>
            <div className="intel-scope-fields">
              <label>
                Entity type
                <select
                  value={scopeDraft.entityKind || "run"}
                  onChange={(event) =>
                    setScopeDraft({
                      ...scopeDraft,
                      entityKind: event.target.value,
                      entityId: "",
                    })
                  }
                >
                  <option value="run">Run</option>
                  <option value="dataset">Dataset version</option>
                  <option value="experiment">Experiment</option>
                  <option value="model">Model</option>
                </select>
              </label>
              <label>
                Exact record name
                <input
                  value={scopeDraft.entityName}
                  maxLength={200}
                  placeholder="Optional"
                  onChange={(event) =>
                    setScopeDraft({
                      ...scopeDraft,
                      entityName: event.target.value,
                      entityId: "",
                    })
                  }
                />
              </label>
              <label>
                Exact record ID
                <input
                  value={scopeDraft.entityId}
                  maxLength={32}
                  pattern="[0-9a-f]{32}"
                  placeholder="Optional"
                  onChange={(event) =>
                    setScopeDraft({
                      ...scopeDraft,
                      entityId: event.target.value.trim().toLowerCase(),
                      entityName: "",
                    })
                  }
                />
              </label>
              {!search && (
                <>
                  <label>
                    First run ID
                    <input
                      value={scopeDraft.runA}
                      maxLength={32}
                      pattern="[0-9a-f]{32}"
                      onChange={(event) =>
                        setScopeDraft({
                          ...scopeDraft,
                          runA: event.target.value.trim().toLowerCase(),
                        })
                      }
                    />
                  </label>
                  <label>
                    Second run ID
                    <input
                      value={scopeDraft.runB}
                      maxLength={32}
                      pattern="[0-9a-f]{32}"
                      onChange={(event) =>
                        setScopeDraft({
                          ...scopeDraft,
                          runB: event.target.value.trim().toLowerCase(),
                        })
                      }
                    />
                  </label>
                  <label>
                    Supporting keywords
                    <input
                      value={scopeDraft.support}
                      maxLength={512}
                      placeholder="Optional evidence search"
                      onChange={(event) =>
                        setScopeDraft({
                          ...scopeDraft,
                          support: event.target.value,
                        })
                      }
                    />
                  </label>
                </>
              )}
            </div>
            {scopeDraft.entityId && (
              <button
                type="button"
                className="button"
                onClick={() => {
                  const next = new URLSearchParams(params);
                  next.delete("entityId");
                  location.hash = "#/qa?" + next;
                }}
              >
                Clear exact selection
              </button>
            )}
            {!search && (
              <div className="intel-actions">
                {scienceQuestions.map((question) => (
                  <button
                    key={question}
                    type="button"
                    className="button"
                    onClick={() => {
                      setText(question);
                      input.current?.focus();
                    }}
                  >
                    {question}
                  </button>
                ))}
              </div>
            )}
          </details>
        </form>
      </section>
      {!canSearch && (
        <p role="status">
          Keyword search needs SQLite FTS5. Supported questions remain
          available.
        </p>
      )}
      <div role="status" aria-live="polite" className="intel-live">
        {show && (error || summary || "Reading local records…")}
      </div>
      {show ? (
        <section className="intel-result answer">
          <h2 tabIndex={-1} ref={result}>
            {search ? "Evidence search" : "Deterministic answer"}
          </h2>
          {routingError ? (
            <p role="status">{routingError}</p>
          ) : !response && !error ? (
            <p>Reading local records…</p>
          ) : (
            <>
              <div className="intel-message">
                {packet?.decision === "supported" ? (
                  <CircleCheck size={20} aria-hidden />
                ) : (
                  <CircleAlert size={20} aria-hidden />
                )}
                <div>{error || summary}</div>
              </div>
              {supported.length > 0 && (
                <section className="intel-claims">
                  <h3>Recorded findings</h3>
                  {supported.map((claim, i) => (
                    <p key={i}>{claim.value}</p>
                  ))}
                </section>
              )}
              {refused.length > 0 && (
                <section className="intel-claims intel-restrictions">
                  <h3>Conclusions withheld</h3>
                  {refused.map((claim, i) => (
                    <p key={i}>{claim.value}</p>
                  ))}
                </section>
              )}
              {!!packet?.requirements.missing.length && (
                <p>
                  Missing evidence: {packet.requirements.missing.join(", ")}.
                </p>
              )}
              {restrictions.has("validation-scope-only") && (
                <p>
                  The finding applies only to the recorded validation
                  evaluation.
                </p>
              )}
              {!!packet?.resolved.length && (
                <p>Exact source: {packet.resolved[0].title}</p>
              )}
              {packet?.reasons.includes("entity-ambiguous") && (
                <section className="intel-claims">
                  <h3>Choose the intended record</h3>
                  {packet.ambiguity.map((e, i) => (
                    <div key={e.citation}>
                      <Source record={e} index={i + 1} revision={revision} />
                      <button
                        type="button"
                        className="button"
                        onClick={() => selectExact(e)}
                      >
                        Select {e.title} · {e.id.slice(-8)}
                      </button>
                    </div>
                  ))}
                  {(offset > 0 ||
                    packet.routes.some(
                      (route) => route.state === "ambiguous" && route.more,
                    )) && (
                    <div className="intel-actions">
                      <button
                        className="button"
                        disabled={!offset}
                        onClick={() =>
                          go(q, search, kind, status, Math.max(0, offset - 10))
                        }
                      >
                        Previous exact matches
                      </button>
                      <button
                        className="button"
                        disabled={
                          offset >= 100000 ||
                          !packet.routes.some(
                            (route) =>
                              route.state === "ambiguous" && route.more,
                          )
                        }
                        onClick={() => go(q, search, kind, status, offset + 10)}
                      >
                        Next exact matches
                      </button>
                    </div>
                  )}
                </section>
              )}
              {sources.length > 0 && (
                <>
                  <h3>Supporting evidence</h3>
                  {sources.map((record, i) => (
                    <Source
                      key={record.citation}
                      record={record}
                      index={i + 1}
                      revision={revision}
                    />
                  ))}
                </>
              )}
              {discovery && (
                <>
                  {!search && <h3>Evidence search</h3>}
                  {discovery.state !== "matches" && !search && (
                    <p>
                      {messages[discovery.state] ||
                        "No matching supporting records."}
                    </p>
                  )}
                  {list.map((record, i) => (
                    <Source
                      key={record.citation}
                      record={record}
                      index={sources.length + offset + i + 1}
                      revision={revision}
                    />
                  ))}
                </>
              )}
              {related.length > 0 && (
                <details className="intel-scope">
                  <summary>Verified relationships · {related.length}</summary>
                  {related.map((record, i) => {
                    const link = packet?.relationships.find(
                      (edge) => edge.target === record.citation,
                    );
                    const origin = list.find(
                      (e) => e.citation === link?.source,
                    );
                    return (
                      <div key={record.citation}>
                        <p>
                          {link?.meaning === "dataset-membership"
                            ? "Recorded dataset"
                            : link?.meaning === "experiment-membership"
                              ? "Recorded experiment"
                              : "Verified relationship"}
                          {origin && <> for {origin.title}</>}
                        </p>
                        <Source
                          record={record}
                          index={sources.length + offset + list.length + i + 1}
                          revision={revision}
                        />
                      </div>
                    );
                  })}
                </details>
              )}
              {reason !== "entity-ambiguous" &&
                (!!offset || activeRoute?.more) && (
                  <div className="intel-pages">
                    <button
                      disabled={!offset}
                      onClick={() => go(q, search, kind, status, offset - 10)}
                    >
                      Previous
                    </button>
                    Page {1 + offset / 10}
                    <button
                      disabled={!activeRoute?.more}
                      onClick={() => go(q, search, kind, status, offset + 10)}
                    >
                      Next
                    </button>
                  </div>
                )}
              {error ||
              ["unavailable", "stale", "busy", "timeout"].some(
                (state) => reason === state || activeRoute?.state === state,
              ) ? (
                <button
                  className="button"
                  onClick={() => setRetry((n) => n + 1)}
                >
                  Retry
                </button>
              ) : null}
              {reason === "ambiguous" &&
              !packet?.ambiguity.length &&
              /snapshot|dataset/i.test(q) ? (
                <a href="#/datasets">Choose a dataset version →</a>
              ) : (
                reason === "ambiguous" &&
                !packet?.ambiguity.length && (
                  <a href="#/compare">Choose runs to compare →</a>
                )
              )}
              {reason === "unsupported" && canSearch && !search && (
                <button className="button" onClick={() => go(q, true)}>
                  Search these keywords
                </button>
              )}
              {packet && (
                <details className="intel-scope">
                  <summary>Retrieval trace</summary>
                  <p>
                    The local export reruns this request. Source identifiers and
                    retrieval details may be sensitive.
                  </p>
                  <button
                    type="button"
                    className="button"
                    disabled={exporting}
                    onClick={exportTrace}
                  >
                    {exporting ? "Preparing trace…" : "Export local trace"}
                  </button>
                  {exportState && <p role="status">{exportState}</p>}
                </details>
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
