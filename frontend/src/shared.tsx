import { useEffect, useState } from "react";
import {
  Activity,
  BrainCircuit,
  ArrowDownUp,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Box,
  ChartNoAxesColumn,
  Check,
  CheckCheck,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  CircleAlert,
  CircleHelp,
  Columns2,
  Copy,
  Database,
  FlaskConical,
  FolderOpen,
  GitBranch,
  Layers3,
  LayoutDashboard,
  ListFilter,
  Menu,
  MessageCircle,
  Microscope,
  Monitor,
  Radio,
  RefreshCw,
  Search,
  SlidersHorizontal,
  SquareTerminal,
  Target,
  Telescope,
  X,
} from "lucide-react";

const icons = {
  intelligence: BrainCircuit,
  activity: Activity,
  sort: ArrowDownUp,
  left: ArrowLeft,
  right: ArrowRight,
  book: BookOpen,
  box: Box,
  chart: ChartNoAxesColumn,
  check: Check,
  done: CheckCheck,
  down: ChevronDown,
  prev: ChevronLeft,
  next: ChevronRight,
  alert: CircleAlert,
  help: CircleHelp,
  compare: Columns2,
  copy: Copy,
  data: Database,
  flask: FlaskConical,
  folder: FolderOpen,
  branch: GitBranch,
  layers: Layers3,
  grid: LayoutDashboard,
  filter: ListFilter,
  menu: Menu,
  chat: MessageCircle,
  microscope: Microscope,
  monitor: Monitor,
  radio: Radio,
  refresh: RefreshCw,
  search: Search,
  sliders: SlidersHorizontal,
  terminal: SquareTerminal,
  target: Target,
  telescope: Telescope,
  x: X,
};
export function Icon({
  name,
  size = 18,
}: {
  name: keyof typeof icons;
  size?: number;
}) {
  const Symbol = icons[name];
  return <Symbol size={size} strokeWidth={1.7} aria-hidden="true" />;
}
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code?: string,
    readonly field?: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  signal?: AbortSignal,
  body?: string,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch("/api/v1" + path, {
      signal,
      method: body === undefined ? "GET" : "POST",
      body,
      headers:
        body === undefined
          ? { Accept: "application/json" }
          : { Accept: "application/json", "Content-Type": "application/json" },
    });
  } catch (error) {
    if (signal?.aborted || !(error instanceof TypeError)) throw error;
    throw Error(
      "Cannot reach the local workspace. Check that mlw serve is running at this address, then try again.",
    );
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      typeof body?.detail === "string"
        ? body.detail
        : response.status >= 500
          ? "The workspace server could not complete the request (HTTP " +
            response.status +
            ")."
          : "Request failed (HTTP " + response.status + ").",
      response.status,
      body?.code,
      body?.field,
    );
  }
  return response.json();
}
export function useData<T>(path: string | null, revision = 0) {
  const [attempt, setAttempt] = useState(0);
  const retry = () => setAttempt((value) => value + 1);
  const key = revision + ":" + attempt + " " + path;
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>(
    { key: "" },
  );
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api<T>(path, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ key, data });
      })
      .catch((error) => {
        if (!controller.signal.aborted)
          setState({ key, error: String(error.message) });
      });
    return () => controller.abort();
  }, [key, path]);
  return {
    ...(state.key === key ? state : { data: undefined, error: undefined }),
    retry,
  };
}
export type Page<T> = {
  items: T[];
  total: number;
  limit: number;
  offset: number;
};
export type Run = {
  display_label?: string;
  parent_label?: string | null;
  reproduction_summary?: {
    outcome: string;
    absolute_tolerance?: number;
    reason?: string | null;
    verified_at: string | null;
  } | null;
  metric_units?: Record<string, string>;
  id: string;
  experiment_name: string;
  experiment_id: string;
  dataset_version_id: string;
  dataset_name: string;
  status: string;
  started_at: string;
  parent_run_id: string | null;
  parameters: Record<string, unknown>;
  metrics: Record<string, number>;
  artifact_count: number;
};
export type { Overview } from "./apiContracts";
export function comparisonReason(reason: string, left: string, right: string) {
  const conditions: Record<string, string> = {
    "Different validation_rows.":
      "The recorded validation rows or their order differ.",
    "Different train_rows.":
      "The training partitions contain different rows or row orders.",
    "Different test_rows.": "The held-out test partitions differ.",
    "Different dataset_digest.":
      "The saved CSV snapshots have different contents.",
    "Different target.": "The runs predict different target columns.",
    "Different evaluation.":
      "The recorded evaluation labels or metric definitions differ.",
  };
  if (Object.hasOwn(conditions, reason)) return conditions[reason];
  return reason
    .replace("Run " + left + ": ", "Baseline · ")
    .replace("Run " + right + ": ", "Candidate · ");
}
export type Dataset = {
  id: string;
  dataset_id: string;
  dataset_name: string;
  source_name: string;
  digest: string;
  created_at: string;
  size_bytes: number;
  run_count: number;
};
export type Column = {
  missing: number;
  type: "numeric" | "text" | "empty";
  constant_nonblank: boolean;
  non_finite_count: number;
  finite_min: number | null;
  finite_max: number | null;
};
export type Profile = {
  rows: number;
  column_count: number;
  columns: Record<string, Column>;
  summary: {
    missing_cells: number;
    total_cells: number;
    columns_with_missing: number;
    constant_columns: number;
    all_blank_columns: number;
    non_finite_cells: number;
  };
};

export function needsReview(column: Column) {
  return (
    column.missing > 0 ||
    column.non_finite_count > 0 ||
    column.constant_nonblank
  );
}
export const hrefId = (path: string, id: string) =>
  "#/" + path + "/" + encodeURIComponent(id);
export function recordedStudioConfiguration(
  parameters: Record<string, unknown>,
) {
  const raw = parameters["studio.config.v1"];
  if (typeof raw !== "string") return undefined;
  try {
    const value: unknown = JSON.parse(raw);
    if (value && typeof value === "object" && !Array.isArray(value))
      return value as Record<string, unknown>;
  } catch {
    // The raw field remains available to inspect.
  }
  return undefined;
}

export function labelModel(
  run: Pick<Run, "parameters">,
  manifest?: { classifier: string } | null,
) {
  const model = manifest?.classifier ?? run.parameters.model;
  if (model === "kmeans") return "K-Means";
  if (model === "ridge") return "Ridge regression";
  if (model === "logistic" || model === "LogisticRegression")
    return "Logistic regression";
  if (
    model === "tree" ||
    model === "decision-tree" ||
    model === "DecisionTreeClassifier"
  )
    return "Decision tree";
  if (model === "sgd" || model === "SGDClassifier")
    return "Stochastic gradient classifier";
  return typeof model === "string" && model ? model : "Tracked run";
}
export function dateLabel(value: string) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "Time unavailable";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(date);
}

export function formatDelta(key: string, value: number) {
  const accuracy = key === "validation_accuracy";
  const number = accuracy ? 100 * value : value;
  const magnitude = Math.abs(number);
  const formatted =
    magnitude > 0 && magnitude < 0.0001
      ? (number > 0 ? "+" : "") + number.toExponential(2)
      : number.toLocaleString(undefined, {
          signDisplay: "exceptZero",
          maximumFractionDigits: 4,
        });
  return formatted + (accuracy ? " pp" : "");
}
export function Status({ value }: { value: string }) {
  return (
    <span className={"status " + value.toLowerCase()}>
      <i />
      {value.toLowerCase()}
    </span>
  );
}
export function ErrorBox({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="notice error" role="alert">
      <Icon name="alert" />
      <span>{message}</span>
      {onRetry && (
        <button className="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
export function Pager({
  offset,
  total,
  limit,
  onChange,
}: {
  offset: number;
  total: number;
  limit: number;
  onChange: (value: number) => void;
}) {
  return (
    <div className="pager">
      <span>
        {total ? Math.min(offset + 1, total) : 0}–
        {Math.min(offset + limit, total)} of {total}
      </span>
      <div>
        <button
          aria-label="Previous page"
          disabled={offset === 0}
          onClick={() => onChange(Math.max(0, offset - limit))}
        >
          <Icon name="prev" size={16} />
        </button>
        <button
          aria-label="Next page"
          disabled={offset + limit >= total}
          onClick={() => onChange(offset + limit)}
        >
          <Icon name="next" size={16} />
        </button>
      </div>
    </div>
  );
}
