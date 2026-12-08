import { useState } from "react";
import { Info } from "lucide-react";
import { useData } from "./shared";

declare const __MLW_FRONTEND_INPUT_ID__: string;

type Build = {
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

export function useBuildInformation(revision: number) {
  return useData<Build>("/build", revision);
}

export function BuildInformation({
  request,
}: {
  request: ReturnType<typeof useBuildInformation>;
}) {
  const [copyStatus, setCopyStatus] = useState("");
  const build = request.data;
  const clientId = __MLW_FRONTEND_INPUT_ID__;
  const staleClient =
    build?.frontend_input_id != null && build.frontend_input_id !== clientId;
  const supported = build?.revision === 1;
  const status = request.error
    ? "Build information unavailable"
    : !build
      ? "Checking build information…"
      : !supported
        ? "Build information unavailable"
        : staleClient || build.verification === "mismatch"
          ? "Build mismatch"
          : build.verification === "matched"
            ? "Dashboard build ID matches"
            : "Build verification unavailable";
  const facts =
    supported && build
      ? [
          ["Installed distribution", build.installed_version],
          ["Expected distribution", build.expected_version],
          ["Designation", build.designation],
          ["Source checkpoint", build.commit],
          ["Source capture", build.source_capture],
          ["Backend SHA-256", build.backend_id],
          ["Expected dashboard input SHA-256", build.frontend_input_id],
          ["Shipped assets SHA-256", build.shipped_asset_id],
          ["Database schema", build.workspace_schema],
        ]
      : [];
  const diagnostics = [
    ...facts,
    ["Running dashboard input SHA-256", clientId],
    ["Build status", status],
  ];
  const retryable =
    !!request.error || status.includes("unavailable") || staleClient;
  return (
    <details className="build-information">
      <summary aria-label="Build information">
        <Info size={16} aria-hidden="true" />
        <span>Build information</span>
      </summary>
      <div className="build-diagnostics">
        <p role="status">{status}</p>
        {staleClient && (
          <p>
            This tab loaded a different dashboard build. Reload the page to
            retry.
          </p>
        )}
        {retryable && (
          <button type="button" onClick={request.retry}>
            Retry build check
          </button>
        )}
        <dl>
          {diagnostics.slice(0, -1).map(([name, value]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value ?? "Unavailable"}</dd>
            </div>
          ))}
        </dl>
        <button
          type="button"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(
                diagnostics
                  .map(
                    ([name, value]) => name + ": " + (value ?? "Unavailable"),
                  )
                  .join("\n"),
              );
              setCopyStatus("Diagnostics copied.");
            } catch {
              setCopyStatus(
                "Copy unavailable. Select the values above to copy them.",
              );
            }
          }}
        >
          Copy diagnostics
        </button>
        <p role="status">{copyStatus}</p>
      </div>
    </details>
  );
}
