import { useState, type ReactNode } from "react";
import { useData } from "../shared";
import type { Values } from "./types";
import "./styles.css";

export const runHref = (id: string) => "#/runs/" + encodeURIComponent(id);
export function runTab(id: string, tab: string, row?: number) {
  const query = new URLSearchParams({ tab });
  if (row !== undefined) query.set("row", String(row));
  return runHref(id) + "?" + query;
}

export function rowFromQuery(query: URLSearchParams) {
  const row = query.get("row");
  return row !== null && /^\d+$/.test(row) && Number.isSafeInteger(Number(row))
    ? Number(row)
    : null;
}

export const apiRun = (id: string) => "/runs/" + encodeURIComponent(id);
export const cmpHref = (left: string, right: string) =>
  "#/compare?" + new URLSearchParams({ left, right }).toString();
export const shortId = (id: string) => id.slice(0, 8);

export function label(key: string) {
  const names: Record<string, string> = {
    validation_mae: "Validation MAE",
    validation_rmse: "Validation RMSE",
    validation_r2: "Validation R²",
    validation_f1_macro: "Validation macro-F1",
    validation_accuracy: "Validation accuracy",
    code_digest: "Training code fingerprint",
    dataset_digest: "Dataset fingerprint",
    dataset_version_id: "Dataset version",
    f1_average: "F1 averaging",
    python: "Python version",
  };
  return (
    names[key] ?? (key[0]?.toUpperCase() + key.slice(1)).replaceAll("_", " ")
  );
}

export function formatValue(value: unknown): string {
  if (value === undefined) return "Unrecorded";
  if (value === null) return "null";
  if (typeof value === "object") return JSON.stringify(value, null, 2);
  return Object.is(value, -0) ? "-0" : String(value);
}
export function score(key: string, value: number | undefined) {
  if (value === undefined) return "—";
  if (key === "validation_f1_macro") return value.toFixed(3);
  return key === "validation_accuracy"
    ? value.toLocaleString(undefined, {
        style: "percent",
        maximumFractionDigits: 2,
      })
    : value.toLocaleString(undefined, { maximumSignificantDigits: 8 });
}
export function date(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}
export function size(bytes: number) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KiB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MiB";
}
export function useRecord<T>(path: string) {
  const [revision, setRevision] = useState(0);
  const state = useData<T>(path || null, revision);
  return { ...state, retry: () => setRevision((n) => n + 1) };
}
export function Notice({ text, retry }: { text: string; retry?: () => void }) {
  return (
    <div role="status" className="rv-notice">
      <span>{text}</span>
      {retry && (
        <button type="button" className="rv-button" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  );
}
export function Card({
  title,
  children,
  extra,
}: {
  title: string;
  children: ReactNode;
  extra?: ReactNode;
}) {
  return (
    <section className="panel rv-card">
      <div className="rv-card-head">
        <h2>{title}</h2>
        {extra}
      </div>
      {children}
    </section>
  );
}
export function Fields({ values }: { values: Values }) {
  const entries = Object.entries(values);
  if (!entries.length) return <p className="rv-sub">No values recorded.</p>;
  return (
    <dl className="rv-fields">
      {entries.map(([key, value]) => (
        <div key={key}>
          <dt>{key}</dt>
          <dd>{formatValue(value)}</dd>
        </div>
      ))}
    </dl>
  );
}
export function Copy({
  text,
  name,
  compact = false,
}: {
  text: string;
  name: string;
  compact?: boolean;
}) {
  const [result, setResult] = useState("");
  return (
    <>
      <button
        className="rv-button"
        type="button"
        aria-label={compact ? name : undefined}
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(text);
            setResult("Copied");
          } catch {
            setResult("Select the text to copy");
          }
        }}
      >
        {compact ? "Copy" : result || name}
      </button>
      {compact && (
        <span role="status" className="rv-sub">
          {result}
        </span>
      )}
    </>
  );
}
