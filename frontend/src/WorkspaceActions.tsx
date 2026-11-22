import { useRef, useState, type FormEvent } from "react";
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

function StorageResult({ check }: { check: Check }) {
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
        <div key={label}>
          {count ? (
            <details>
              <summary>
                {label} ({count})
              </summary>
              {items.map((item) => (
                <code key={item}>{item}</code>
              ))}
            </details>
          ) : (
            <span>{label} (0)</span>
          )}
        </div>
      ))}
    </div>
  );
}

export default function WorkspaceActions({
  onRefresh,
}: {
  onRefresh: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<"import" | "storage">("import");
  const [file, setFile] = useState<File>();
  const [name, setName] = useState("");
  const operation = useRef("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [created, setCreated] = useState("");
  const [check, setCheck] = useState<Check>();

  function open(next: typeof mode) {
    setMode(next);
    setError("");
    setCheck(undefined);
    setCreated("");
    setFile(undefined);
    setName("");
    operation.current = "";
    dialog.current?.querySelector("form")?.reset();
    dialog.current?.showModal();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      if (mode === "storage") {
        setCheck(undefined);
        const response = await fetch("/api/v1/storage/check");
        const body = await response.json();
        if (
          !response.ok &&
          !(response.status === 409 && body.status === "faults")
        )
          throw Error(body.detail || "The workspace could not be read.");
        setCheck(body);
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
        onClick={() => open("storage")}
      >
        <ShieldCheck size={18} />
      </button>
      <button
        type="button"
        className="button primary action-import"
        onClick={() => open("import")}
      >
        <Upload size={16} /> Import CSV
      </button>
      <dialog
        className="workspace-dialog"
        ref={dialog}
        aria-labelledby="action-title"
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
        <h2 id="action-title">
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
