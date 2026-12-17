import { useEffect, useRef, useState } from "react";
import type { Page } from "../shared";
import {
  Card,
  Copy,
  Notice,
  apiRun,
  runHref,
  size,
  useRecord,
} from "./presentation";
import { PredictionPager } from "./PredictionEvidence";
import type { ArtifactRegistration, RunRecord } from "./types";

const isPickle = (name: string) => /\.(pkl|pickle)$/i.test(name);

function TextPreview({ url, name }: { url: string; name: string }) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{
    attempt: number;
    text?: string;
    error?: string;
  }>();
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      const response = await fetch(url, { signal: controller.signal });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw Error(
          typeof body?.detail === "string"
            ? body.detail
            : "Unable to read the saved artifact.",
        );
      }
      const text = await response.text();
      if (!controller.signal.aborted) setResult({ attempt, text });
    }
    load().catch((error) => {
      if (!controller.signal.aborted)
        setResult({ attempt, error: error.message });
    });
    return () => controller.abort();
  }, [url, attempt]);
  if (result?.attempt !== attempt)
    return <p role="status">Reading artifact…</p>;
  if (result.error)
    return (
      <Notice text={result.error} retry={() => setAttempt((n) => n + 1)} />
    );
  return (
    <pre
      className="artifact-preview"
      aria-label={"Contents of " + name}
      tabIndex={0}
    >
      {result.text || "(empty file)"}
    </pre>
  );
}

const PAGE_SIZE = 50;
const integer = new Intl.NumberFormat("en-US");

export function useArtifactPage(runId: string | null, offset: number) {
  return useRecord<Page<ArtifactRegistration>>(
    runId
      ? apiRun(runId) + "/artifacts?limit=" + PAGE_SIZE + "&offset=" + offset
      : "",
  );
}

export function Artifacts({
  run,
  offset,
  page,
}: {
  run: RunRecord;
  offset: number;
  page: ReturnType<typeof useArtifactPage>;
}) {
  const [preview, setPreview] = useState<{ offset: number; name: string }>();
  const trigger = useRef<HTMLButtonElement>(null);
  const total = page.data?.total;
  const lastOffset =
    total === undefined
      ? offset
      : Math.floor(Math.max(total - 1, 0) / PAGE_SIZE) * PAGE_SIZE;
  const displayed = offset <= lastOffset ? page.data : undefined;
  const [lastTotal, setLastTotal] = useState(run.artifact_count);
  useEffect(() => {
    if (total !== undefined) setLastTotal(total);
  }, [total]);
  const longCollection = (total ?? lastTotal) > PAGE_SIZE;
  const currentRange =
    displayed && displayed.items.length > 0
      ? integer.format(offset + 1) +
        "–" +
        integer.format(offset + displayed.items.length) +
        " of " +
        integer.format(displayed.total) +
        " artifacts"
      : "";

  function pager(label: string) {
    const pagePosition = displayed
      ? integer.format(Math.floor(offset / PAGE_SIZE) + 1) +
        " / " +
        integer.format(Math.ceil(displayed.total / PAGE_SIZE))
      : undefined;
    return (
      <PredictionPager
        offset={offset}
        limit={PAGE_SIZE}
        total={displayed?.total ?? null}
        noun="artifacts"
        label={label}
        pagePosition={pagePosition}
        change={change}
      />
    );
  }

  function change(next: number) {
    setPreview(undefined);
    location.hash =
      runHref(run.id) +
      "?tab=artifacts" +
      (next ? "&artifact_offset=" + next : "");
  }

  useEffect(() => setPreview(undefined), [offset]);
  useEffect(() => {
    if (lastOffset >= offset) return;
    const oldURL = location.href;
    history.replaceState(
      null,
      "",
      runHref(run.id) +
        "?tab=artifacts" +
        (lastOffset ? "&artifact_offset=" + lastOffset : ""),
    );
    window.dispatchEvent(
      new HashChangeEvent("hashchange", { oldURL, newURL: location.href }),
    );
  }, [lastOffset, offset, run.id]);

  function closePreview() {
    setPreview(undefined);
    trigger.current?.focus();
  }

  return (
    <Card
      title="Saved artifacts"
      extra={
        <button
          type="button"
          className="rv-button"
          onClick={() => {
            setPreview(undefined);
            page.retry();
          }}
        >
          Refresh artifacts
        </button>
      }
    >
      <p className="rv-sub">
        {integer.format(total ?? run.artifact_count)} registered artifacts
      </p>
      {!displayed && (
        <Notice
          text={page.error || "Loading artifacts…"}
          retry={page.error ? page.retry : undefined}
        />
      )}
      {displayed && !displayed.total && (
        <p className="rv-sub">No artifacts have been uploaded.</p>
      )}
      {longCollection && (
        <div
          className="artifact-footer"
          role="group"
          aria-label="Artifact pages above list"
        >
          <p aria-hidden="true" className="rv-sub">
            {currentRange}
          </p>
          {pager("Top artifact pagination")}
        </div>
      )}
      {displayed?.items.some((item) => isPickle(item.name)) && (
        <p className="rv-sub" id="pickle-download-warning">
          Loading a pickle can execute code. SHA-256 checks file integrity only.
          Load it only if you trust its source.
        </p>
      )}
      {displayed && displayed.items.length > 0 && (
        <ul
          className="rv-files artifact-page"
          aria-label="Registered artifacts"
        >
          {displayed.items.map((item) => {
            const url =
              "/api/v1" +
              apiRun(run.id) +
              "/artifacts/" +
              encodeURIComponent(item.name);
            const previewable =
              item.size_bytes <= 256 * 1024 &&
              /\.(txt|log|json|csv|py|md|ya?ml)$/i.test(item.name);
            const open =
              preview?.offset === offset && preview.name === item.name;
            return (
              <li className="artifact-row" key={item.name}>
                <div className="artifact-line">
                  <span className="rv-fileicon" aria-hidden="true">
                    {item.name.split(".").pop()?.slice(0, 5).toUpperCase()}
                  </span>
                  <div className="artifact-meta">
                    <strong>{item.name}</strong>
                    <div className="artifact-identity">
                      <small>{size(item.size_bytes)}</small>
                      <details className="artifact-digest prediction-disclosure">
                        <summary aria-label={"Show SHA-256 for " + item.name}>
                          SHA-256
                        </summary>
                        <code>{item.digest}</code>
                        <Copy
                          compact
                          text={item.digest}
                          name={"Copy SHA-256 for " + item.name}
                        />
                      </details>
                    </div>
                  </div>
                  <div className="artifact-links">
                    {previewable && (
                      <button
                        type="button"
                        className="rv-button"
                        aria-label={"Preview " + item.name}
                        aria-expanded={open}
                        onClick={(event) => {
                          trigger.current = event.currentTarget;
                          if (open) closePreview();
                          else setPreview({ offset, name: item.name });
                        }}
                      >
                        Preview
                      </button>
                    )}
                    <a
                      className="rv-textlink"
                      href={url}
                      download={item.name}
                      aria-label={"Download " + item.name}
                      aria-describedby={
                        isPickle(item.name)
                          ? "pickle-download-warning"
                          : undefined
                      }
                    >
                      Download ↓
                    </a>
                  </div>
                </div>
                {open && (
                  <>
                    <TextPreview key={url} url={url} name={item.name} />
                    <button
                      type="button"
                      className="rv-button"
                      onClick={closePreview}
                    >
                      Close preview
                    </button>
                  </>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <div className="artifact-footer">
        <p role="status" className="rv-sub">
          {currentRange}
        </p>
        {(offset > 0 || longCollection) && pager("Artifact pages")}
      </div>
      <p className="rv-sub">
        Previews and downloads verify the saved content against its registered
        SHA-256 digest.
      </p>
    </Card>
  );
}
