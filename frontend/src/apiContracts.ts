export type Build = {
  revision: number;
  installed_version: string;
  expected_version: string | null;
  designation: "development" | "release" | null;
  commit: string | null;
  source_capture: "clean" | "dirty" | null;
  backend_id: string | null;
  frontend_input_id: string | null;
  shipped_asset_id: string | null;
  workspace_schema: number;
  verification: "matched" | "mismatch" | "unavailable";
  reasons: string[];
};

export type Overview = {
  runs: number;
  completed: number;
  running: number;
  failed: number;
  experiments: number;
  datasets: number;
  dataset_versions: number;
  artifacts: number;
};

export type Health = { status: "ok"; api_version: "1" };
