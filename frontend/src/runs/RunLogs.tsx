import { useState } from "react";
import { RunTime } from "../RunIdentity";
import { Card, Notice, apiRun, useRecord } from "./presentation";

type LogPage = {
  items: {
    sequence: number;
    recorded_at: string;
    level: string;
    message: string;
  }[];
  has_more: boolean;
  next_after: number;
};
export function RunLogs({ id }: { id: string }) {
  const [pages, setPages] = useState([0]);
  const after = pages[pages.length - 1];
  const state = useRecord<LogPage>(
    apiRun(id) + "/logs?after=" + after + "&limit=50",
  );
  return (
    <Card
      title="Run logs"
      extra={
        <button className="rv-button" onClick={state.retry}>
          Refresh logs
        </button>
      }
    >
      <p className="rv-sub">
        Saved messages only. Run status comes from the run record.
      </p>
      {state.error ? (
        <Notice text={state.error} retry={state.retry} />
      ) : !state.data ? (
        <Notice text="Reading saved messages…" />
      ) : state.data.items.length === 0 ? (
        <p className="rv-sub">
          No log messages were recorded on this run. Older training scripts may
          have saved a text file under Artifacts.
        </p>
      ) : (
        <>
          <ol className="run-log-list">
            {state.data.items.map((item) => (
              <li key={item.sequence}>
                <div>
                  <strong>{item.level}</strong>{" "}
                  <RunTime value={item.recorded_at} expanded />
                </div>
                <pre>{item.message}</pre>
              </li>
            ))}
          </ol>
          <div className="plot-tools">
            <button
              disabled={pages.length === 1}
              onClick={() => setPages(pages.slice(0, -1))}
            >
              Previous messages
            </button>
            <button
              disabled={!state.data.has_more}
              onClick={() => setPages([...pages, state.data!.next_after])}
            >
              Next messages
            </button>
          </div>
        </>
      )}
    </Card>
  );
}
