import { ChartPanel } from "./ChartPanel";
import { lazy, useMemo } from "react";
import { labelModel } from "../shared";
import { Card, Notice, apiRun, shortId, useRecord } from "../runs/presentation";
import type { RunRecord } from "../runs/types";
import { historyFile, maxHistoryBytes, parseHistory } from "./history";
const HistoryChart = lazy(() =>
  import("./HistoryChart").then((m) => ({ default: m.HistoryChart })),
);
export const ScoreBars = lazy(() =>
  import("./ScoreBars").then((m) => ({ default: m.ScoreBars })),
);

function RecordedHistory({ id }: { id: string }) {
  const source = useRecord<unknown>(apiRun(id) + "/artifacts/" + historyFile);
  const parsed = useMemo(() => {
    if (source.data === undefined) return null;
    try {
      return { history: parseHistory(source.data) };
    } catch (e) {
      return { error: e instanceof Error ? e.message : "Malformed history." };
    }
  }, [source.data]);
  if (source.error)
    return (
      <Notice
        text={"Could not read the training history. " + source.error}
        retry={source.retry}
      />
    );
  if (!parsed) return <Notice text="Reading saved training measurements…" />;
  if (!parsed.history)
    return (
      <Notice text={"Can't plot this training history. " + parsed.error} />
    );
  return (
    <ChartPanel>
      <HistoryChart history={parsed.history} runId={id} />
    </ChartPanel>
  );
}
export function RunCharts({ run }: { run: RunRecord }) {
  const source = run.artifacts.find((a) => a.name === historyFile);
  const keys = ["validation_accuracy", "validation_f1_macro"].filter(
    (key) =>
      Boolean(run.metric_units?.[key]) &&
      Object.hasOwn(run.metrics, key) &&
      run.metrics[key] >= 0 &&
      run.metrics[key] <= 1,
  );
  const entries = useMemo(
    () => [
      {
        id: run.id,
        name: labelModel(run, run.manifest) + " · " + shortId(run.id),
        metrics: run.metrics,
      },
    ],
    [run],
  );
  return (
    <div className="rv-stack">
      <Card title="Training history">
        {!source ? (
          <div className="chart-note">
            <strong>No step-by-step measurements recorded</strong>
            <p>
              This run saved no training history. A final score tells you how
              training ended. To see how it changed, record measurements at each
              step.
            </p>
            <a href="#/help?topic=charts">Chart guide →</a>
          </div>
        ) : source.size_bytes > maxHistoryBytes ? (
          <Notice text="This training history exceeds the 1 MiB chart limit. Download the file from Artifacts to inspect it locally." />
        ) : (
          <RecordedHistory id={run.id} />
        )}
      </Card>
      {keys.length > 0 && (
        <Card title="Final validation scores">
          <ChartPanel>
            <ScoreBars entries={entries} keys={keys} />
          </ChartPanel>
        </Card>
      )}
      {!keys.length && (
        <p className="rv-sub">
          All recorded scalar metrics are listed in Overview.
        </p>
      )}
    </div>
  );
}
