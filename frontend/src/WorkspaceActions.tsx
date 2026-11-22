import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { FileUp, ShieldCheck, Upload, X } from "lucide-react";
import "./WorkspaceActions.css";

type Check = {
  status: "healthy" | "warnings" | "faults";
  verified_blobs: number;
  counts: Record<"missing" | "damaged" | "unreferenced" | "temporary", number>;
  missing_blobs: { digest: string; message: string }[];
  damaged_blobs: { digest: string; message: string }[];
  orphan_blobs: string[];
  temporary_files: string[];
};

type LegacyCheck = Pick<Check, "verified_blobs" | "orphan_blobs">;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function isStringList(value: unknown): value is string[] {
  return (
    Array.isArray(value) && value.every((item) => typeof item === "string")
  );
}

function isBlobFindingList(value: unknown): value is Check["missing_blobs"] {
  return (
    Array.isArray(value) &&
    value.every(
      (item) =>
        isRecord(item) &&
        typeof item.digest === "string" &&
        typeof item.message === "string",
    )
  );
}

function isLegacyCheck(value: unknown): value is LegacyCheck {
  return (
    isRecord(value) &&
    isCount(value.verified_blobs) &&
    isStringList(value.orphan_blobs)
  );
}

function isFullCheck(value: unknown): value is Check {
  if (!isRecord(value)) return false;
  const { status, counts } = value;
  return (
    (status === "healthy" || status === "warnings" || status === "faults") &&
    isRecord(counts) &&
    ["missing", "damaged", "unreferenced", "temporary"].every((key) =>
      isCount(counts[key]),
    ) &&
    isBlobFindingList(value.missing_blobs) &&
    isBlobFindingList(value.damaged_blobs) &&
    isStringList(value.temporary_files) &&
    isLegacyCheck(value)
  );
}

function wrapDialogFocus(event: KeyboardEvent<HTMLDialogElement>) {
  if (event.key !== "Tab" || event.defaultPrevented) return;
  const controls = event.currentTarget.querySelectorAll<HTMLElement>(
    "button:enabled, input:enabled, a[href], summary",
  );
  const first = controls[0];
  const last = controls[controls.length - 1];
  const boundary = event.shiftKey ? first : last;

  // The native modal makes the page inert. Wrap before focus reaches browser chrome.
  if (
    !boundary ||
    event.target === boundary ||
    event.target === event.currentTarget.querySelector("h2")
  ) {
    event.preventDefault();
    (event.shiftKey ? last : first)?.focus();
  }
}

function FileGroup({
  label,
  count,
  items,
}: {
  label: string;
  count: number;
  items: readonly string[];
}) {
  if (count === 0) return <span>{label} (0)</span>;
  return (
    <details>
      <summary>
        {label} ({count})
      </summary>
      {items.map((item) => (
        <code key={item}>{item}</code>
      ))}
    </details>
  );
}

function StorageResult({ check }: { check: Check | LegacyCheck }) {
  if (!("status" in check)) {
    return (
      <div className="action-result" role="status">
        <strong>{check.verified_blobs} verified files</strong>
        <FileGroup
          label="Unreferenced files"
          count={check.orphan_blobs.length}
          items={check.orphan_blobs}
        />
        <span>Restart ML Workspace to see the full storage report.</span>
      </div>
    );
  }
  const groups = [
    [
      "Missing files",
      check.counts.missing,
      check.missing_blobs.map((item) => item.digest),
    ],
    [
      "Damaged files",
      check.counts.damaged,
      check.damaged_blobs.map((item) => item.digest),
    ],
    ["Unreferenced files", check.counts.unreferenced, check.orphan_blobs],
    ["Temporary files", check.counts.temporary, check.temporary_files],
  ] as const;
  return (
    <div className="action-result" role="status">
      <strong>
        {
          {
            healthy: "Healthy",
            warnings: "Needs attention",
            faults: "Integrity fault",
          }[check.status]
        }
      </strong>
      <span>{check.verified_blobs} verified files</span>
      {check.status === "warnings" && (
        <span>
          These files are safe to leave. Check again after active imports
          finish.
        </span>
      )}
      {check.status === "faults" && (
        <span>
          Record the affected fingerprints and verify a backup before restoring.
        </span>
      )}
      {groups.map(([label, count, items]) => (
        <FileGroup key={label} label={label} count={count} items={items} />
      ))}
    </div>
  );
}

export default function WorkspaceActions({
  onRefresh,
  primaryImport,
}: {
  onRefresh: () => void;
  primaryImport: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const [mode, setMode] = useState<"import" | "storage">("import");
  const [file, setFile] = useState<File>();
  const [name, setName] = useState("");
  const operation = useRef("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState("");
  const [check, setCheck] = useState<Check | LegacyCheck>();

  const needsCsv = mode === "import" && !file && !created;

  function open(next: typeof mode, launcher: HTMLButtonElement) {
    setMode(next);
    setError("");
    setCheck(undefined);
    setCreated("");
    setFile(undefined);
    setName("");
    operation.current = "";
    dialog.current?.querySelector("form")?.reset();
    launcher.focus();
    dialog.current?.showModal();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setError("");
    heading.current?.focus();
    setBusy(true);
    try {
      if (mode === "storage") {
        setCheck(undefined);
        const response = await fetch("/api/v1/storage/check");
        const body: unknown = await response.json();
        if (
          isFullCheck(body) &&
          (response.ok || (response.status === 409 && body.status === "faults"))
        ) {
          setCheck(body);
        } else if (response.ok && isLegacyCheck(body) && !("status" in body)) {
          setCheck(body);
        } else {
          throw Error(
            isRecord(body) && typeof body.detail === "string"
              ? body.detail
              : "The local server returned an unexpected storage report. Restart ML Workspace and try again.",
          );
        }
        return;
      }
      if (!file || !name.trim())
        throw Error("Choose a CSV and enter a dataset name.");
      if (file.size > 100 * 1024 * 1024)
        throw Error("Choose a CSV up to 100 MiB.");
      const body = new FormData();
      body.set("name", name.trim());
      // Keep the operation ID on a retry when a response was lost after publication.
      operation.current ||= crypto.randomUUID();
      body.set("operation_id", operation.current);
      body.set("file", file, file.name);
      const response = await fetch("/api/v1/dataset-versions", {
        method: "POST",
        body,
      });
      const result = await response.json();
      if (!response.ok)
        throw Error(
          typeof result.detail === "string"
            ? result.detail
            : "Import failed. Check the CSV format and dataset name.",
        );
      setCreated(result.id);
      onRefresh();
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "The local request failed.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="workspace-actions">
      <button
        type="button"
        className="icon-button"
        aria-label="Check storage integrity"
        title="Check storage integrity"
        onClick={(event) => open("storage", event.currentTarget)}
      >
        <ShieldCheck size={18} />
      </button>
      <button
        type="button"
        className={"button action-import" + (primaryImport ? " primary" : "")}
        onClick={(event) => open("import", event.currentTarget)}
      >
        <Upload size={16} /> Import CSV
      </button>
      <dialog
        className="workspace-dialog"
        ref={dialog}
        aria-labelledby="action-title"
        onKeyDown={wrapDialogFocus}
        onCancel={(event) => {
          if (busy) event.preventDefault();
        }}
      >
        <div className="action-heading">
          <div className="action-symbol">
            {mode === "import" ? <FileUp /> : <ShieldCheck />}
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label="Close dialog"
            disabled={busy}
            onClick={() => dialog.current?.close()}
          >
            <X size={18} />
          </button>
        </div>
        <h2 id="action-title" ref={heading} tabIndex={-1}>
          {mode === "import" ? "Import a dataset" : "Check storage integrity"}
        </h2>
        <form onSubmit={submit} aria-busy={busy}>
          {mode === "import" && !created && (
            <>
              <p>
                Save an immutable snapshot on this computer. Reuse a dataset
                name to add a new version.
              </p>
              <label>
                CSV file{" "}
                <input
                  className="action-file"
                  type="file"
                  disabled={busy}
                  accept=".csv,text/csv"
                  aria-describedby="csv-hint"
                  onChange={(event) => {
                    const selected = event.target.files?.[0];
                    if (!selected) return;
                    setFile(selected);
                    if (!name) setName(selected.name.replace(/\.csv$/i, ""));
                    operation.current = "";
                    setError("");
                  }}
                />
              </label>
              <small id="csv-hint">
                {file ? file.name + " · " : ""}UTF-8, comma-separated, with a
                header. Up to 100 MiB.
              </small>
              <label>
                Dataset name{" "}
                <input
                  required
                  maxLength={200}
                  value={name}
                  disabled={busy}
                  onChange={(event) => {
                    setName(event.target.value);
                    operation.current = "";
                  }}
                />
              </label>
            </>
          )}
          {created && (
            <p role="status">
              The snapshot for <strong>{name.trim()}</strong> is ready to
              inspect.
            </p>
          )}
          {mode === "storage" && (
            <>
              <p>
                Read the saved files and verify their contents against the
                workspace fingerprints. Large workspaces may take a moment.
              </p>
              {check && <StorageResult check={check} />}
            </>
          )}
          {error && (
            <p className="action-error" role="alert">
              {mode === "storage" && "Check could not finish. "}
              {error}
            </p>
          )}
          <div className="action-footer">
            {needsCsv && (
              <small id="save-csv-hint">Choose a CSV file to enable Save</small>
            )}
            {created ? (
              <a
                className="button primary"
                href={"#/datasets?version=" + encodeURIComponent(created)}
                onClick={() => dialog.current?.close()}
              >
                Inspect dataset
              </a>
            ) : (
              <button
                className="button primary"
                aria-describedby={needsCsv ? "save-csv-hint" : undefined}
                disabled={
                  busy || (mode === "import" && (!file || !name.trim()))
                }
              >
                {busy
                  ? mode === "import"
                    ? "Importing…"
                    : "Verifying…"
                  : mode === "import"
                    ? "Save snapshot"
                    : "Verify files"}
              </button>
            )}
          </div>
        </form>
      </dialog>
    </div>
  );
}
