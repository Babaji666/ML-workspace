import { useRef, useState, type FormEvent } from "react";
import { FileUp, ShieldCheck, Upload, X } from "lucide-react";
import { api } from "./shared";
import "./WorkspaceActions.css";

type Check = { verified_blobs: number; orphan_blobs: string[] };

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
        setCheck(await api<Check>("/storage/check"));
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
              {check && (
                <div className="action-result" role="status">
                  <strong>{check.verified_blobs} verified files</strong>
                  <span>{check.orphan_blobs.length} unreferenced files</span>
                  {check.orphan_blobs.length > 0 && (
                    <details>
                      <summary>Inspect fingerprints</summary>
                      {check.orphan_blobs.map((digest) => (
                        <code key={digest}>{digest}</code>
                      ))}
                    </details>
                  )}
                </div>
              )}
            </>
          )}
          {error && (
            <p className="action-error" role="alert">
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
