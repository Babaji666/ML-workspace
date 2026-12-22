import type { Run as RunRow } from "../shared";

export type Values = Record<string, unknown>;
export type Manifest = {
  classifier: string;
  parameters: Values;
  features: string[];
  target: string;
  seed: number;
  preprocessing: string;
  preprocessing_parameters: Values;
  evaluation: { split: string; labels: number[]; f1_average: string };
  python: string;
  platform: string;
  packages: Values;
};
export type ArtifactRegistration = {
  name: string;
  digest: string;
  size_bytes: number;
};

export type RunNavigationContext = {
  id: string;
  model: string;
  experiment: string;
  studioEndedWithoutResult: boolean;
};

export type RunRecord = Omit<RunRow, "dataset_name" | "artifact_count"> & {
  dataset_version_id: string;
  dataset_version: {
    dataset_name: string;
    source_name: string;
    digest: string;
    size_bytes: number;
  };
  ended_at: string | null;
  parent_run_id: string | null;
  child_count: number;
  child_runs: Pick<RunRow, "id" | "status" | "started_at" | "display_label">[];
  artifact_count: number;
  artifact_references: Partial<Record<string, ArtifactRegistration>>;
  manifest: Manifest | null;
  split_counts: Record<string, number> | null;
  evidence_issue: string | null;
  failure_log?: { message: string; recorded_at: string };
  local_runner_available: boolean;
  reproduction: {
    matched: boolean;
    absolute_tolerance: number;
    absolute_errors: Record<string, number>;
  } | null;
  reproduction_issue: string | null;
};
export type Report = {
  left: { id: string; metrics: Record<string, number> };
  right: { id: string; metrics: Record<string, number> };
  comparable: boolean;
  reasons: string[];
  differences: Record<string, string | { left: unknown; right: unknown }>;
  adjusted_rand_index?: number;
  delta_right_minus_left: Record<string, number>;
};
