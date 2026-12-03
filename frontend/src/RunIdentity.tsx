import type { Run } from "./shared";

export function timeParts(value: string) {
  const instant = new Date(value);
  const local = new Intl.DateTimeFormat("en-GB", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  });
  const zone = new Intl.DateTimeFormat("en-GB", { timeZoneName: "longOffset" })
    .formatToParts(instant)
    .find((p) => p.type === "timeZoneName")?.value;
  const compact = local.format(instant);
  const fraction = (value.match(/\.(\d+)/)?.[1] ?? "").padEnd(6, "0");
  return {
    compact,
    exact:
      compact +
      "." +
      fraction +
      " " +
      zone +
      " (" +
      local.resolvedOptions().timeZone +
      ") · UTC " +
      value,
  };
}

export function RunTime({
  value,
  expanded = false,
}: {
  value: string;
  expanded?: boolean;
}) {
  const { compact, exact } = timeParts(value);
  if (expanded) return <time dateTime={value}>{exact}</time>;
  return (
    <details className="run-time">
      <summary title={exact}>
        <time dateTime={value}>{compact}</time>
      </summary>
      <span>{exact}</span>
    </details>
  );
}

export function Relationship({
  run,
}: {
  run: Pick<Run, "parent_run_id" | "parent_label" | "reproduction_summary">;
}) {
  if (!run.parent_run_id) return <span>Original</span>;
  const info = run.reproduction_summary;
  const outcome =
    info?.outcome === "reproduced"
      ? "Reproduced"
      : info?.outcome === "differs"
        ? "Differs"
        : "Not checked";
  const reason =
    info?.reason === "unfinished"
      ? "Run has not completed"
      : info?.reason === "evidence_invalid"
        ? "Evidence unavailable or invalid"
        : info?.reason === "missing_report"
          ? "No saved reproduction report"
          : "Verification pending this session";
  return (
    <div>
      <a
        href={"#/runs/" + run.parent_run_id}
        aria-label={
          "Rerun of " +
          (run.parent_label ?? run.parent_run_id) +
          " · " +
          run.parent_run_id
        }
      >
        Rerun of {run.parent_run_id.slice(0, 8).toUpperCase()}
      </a>
      <div>{outcome}</div>
      <details>
        <summary>Verification details</summary>
        <p>Parent: {run.parent_label ?? run.parent_run_id}</p>
        {outcome === "Not checked"
          ? reason
          : "Verified within the saved evaluation protocol."}
        {info?.verified_at && (
          <div>
            Last verified <RunTime value={info.verified_at} expanded />
          </div>
        )}
      </details>
    </div>
  );
}
