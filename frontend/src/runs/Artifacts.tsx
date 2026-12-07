import { useEffect, useState } from "react";
import { Card, Notice, apiRun, size } from "./presentation";
import { PredictionPager } from "./PredictionEvidence";
import type { RunRecord } from "./types";

function TextPreview({ url, name }: { url: string; name: string }) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState("");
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
      setText(await response.text());
    }
    load().catch((error) => {
      if (!controller.signal.aborted) setError(error.message);
    });
    return () => controller.abort();
  }, [url]);
  if (error) return <Notice text={error} />;
  return text === null ? (
    <p role="status">Reading artifact…</p>
  ) : (
    <pre
      className="artifact-preview"
      aria-label={"Contents of " + name}
      tabIndex={0}
    >
      {text || "(empty file)"}
    </pre>
  );
}

const ARTIFACTS_PER_PAGE = 50;
const integer = new Intl.NumberFormat("en-US");

export function Artifacts({ run }: { run: RunRecord }) {
  const [preview, setPreview] = useState("");
  const [requestedOffset, setOffset] = useState(0);
  const total = run.artifacts.length;
  const lastOffset =
    Math.floor(Math.max(total - 1, 0) / ARTIFACTS_PER_PAGE) *
    ARTIFACTS_PER_PAGE;
  const offset = Math.min(requestedOffset, lastOffset);
  const end = Math.min(offset + ARTIFACTS_PER_PAGE, total);
  return (
    <Card
      title="Saved artifacts"
      extra={<span className="rv-count">{run.artifacts.length} files</span>}
    >
      {total > ARTIFACTS_PER_PAGE && (
        <>
          <p role="status" className="rv-sub">
            {integer.format(offset + 1)}–{integer.format(end)} of{" "}
            {integer.format(total)} artifacts
          </p>
          <PredictionPager
            offset={offset}
            limit={ARTIFACTS_PER_PAGE}
            total={total}
            noun="artifacts"
            label="Artifact pages"
            change={(next) => {
              setOffset(next);
              setPreview("");
            }}
          />
        </>
      )}
      {total ? (
        <ul className="rv-files">
          {run.artifacts.slice(offset, end).map((item) => {
            const url =
              "/api/v1" +
              apiRun(run.id) +
              "/artifacts/" +
              encodeURIComponent(item.name);
            const previewable =
              item.size_bytes <= 256 * 1024 &&
              /\.(txt|log|json|csv|py|md|ya?ml)$/i.test(item.name);
            return (
              <li className="artifact-row" key={item.name}>
                <div className="artifact-line">
                  <span className="rv-fileicon" aria-hidden="true">
                    {item.name.split(".").pop()?.slice(0, 5).toUpperCase()}
                  </span>
                  <div className="artifact-meta">
                    <strong>{item.name}</strong>
                    <small title={item.digest}>
                      {size(item.size_bytes)} · SHA-256{" "}
                      {item.digest.slice(0, 12)}
                    </small>
                  </div>
                  <div className="artifact-links">
                    {previewable && (
                      <button
                        type="button"
                        className="rv-button"
                        aria-label={"Preview " + item.name}
                        aria-expanded={preview === item.name}
                        onClick={() =>
                          setPreview(preview === item.name ? "" : item.name)
                        }
                      >
                        {preview === item.name ? "Close preview" : "Preview"}
                      </button>
                    )}
                    <a
                      className="rv-textlink"
                      href={url}
                      download={item.name}
                      aria-label={"Download " + item.name}
                    >
                      Download ↓
                    </a>
                  </div>
                </div>
                {preview === item.name && (
                  <TextPreview key={url} url={url} name={item.name} />
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="rv-sub">No artifacts have been uploaded.</p>
      )}
    </Card>
  );
}
