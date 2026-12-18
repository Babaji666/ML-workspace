import { useCallback, useMemo, useState } from "react";
import { Ticks, type ChartConfiguration, type PointStyle } from "chart.js";
import { Figure, seriesColors } from "./Figure";
import { unitValue, type History, type Measurement } from "./history";
import { shortId } from "../runs/presentation";

const seriesMarkers: PointStyle[] = [
  "circle",
  "rect",
  "triangle",
  "crossRot",
  "rectRot",
  "star",
  "cross",
  "line",
];

function nearest(steps: number[], value: number, first: number, last: number) {
  let low = first,
    high = last;
  while (low < high) {
    const mid = Math.floor((low + high) / 2);
    if (steps[mid] < value) low = mid + 1;
    else high = mid;
  }
  return low > first &&
    Math.abs(value - steps[low - 1]) <= Math.abs(value - steps[low])
    ? low - 1
    : low;
}
function useStepWindow(h: History) {
  const [range, setRange] = useState<[number, number]>([0, h.steps.length - 1]);
  const [cursor, setCursor] = useState(0);
  const [start, end] = range,
    length = end - start + 1;
  const shown = Math.max(start, Math.min(end, cursor));
  function move(first: number, width: number) {
    const n = Math.max(0, Math.min(h.steps.length - width, first));
    setRange([n, n + width - 1]);
  }
  function zoom(width: number) {
    const target = Math.max(2, Math.min(h.steps.length, width));
    move(shown - Math.floor((target - 1) / 2), target);
  }
  const [tooltipSide, setTooltipSide] = useState<"left" | "right" | null>(null);
  return {
    start,
    end,
    length,
    shown,
    setCursor,
    move,
    zoom,
    tooltipSide,
    setTooltipSide,
    reset: () => setRange([0, h.steps.length - 1]),
    inspect: (step: number) => setCursor(nearest(h.steps, step, start, end)),
  };
}
function Plot({
  history: h,
  metric: m,
  runId,
  view,
}: {
  history: History;
  metric: Measurement;
  runId: string;
  view: ReturnType<typeof useStepWindow>;
}) {
  const { start, end, length, shown } = view;
  const [hidden, setHidden] = useState<string[]>([]);
  const [log, setLog] = useState(false);
  const series = useMemo(
    () => m.series.map((s, i) => ({ ...s, color: seriesColors[i] })),
    [m],
  );
  const visible = useMemo(
    () => series.filter((s) => !hidden.includes(s.name)),
    [series, hidden],
  );
  const toggle = useCallback(
    (name: string) =>
      setHidden((old) =>
        old.includes(name)
          ? old.filter((v) => v !== name)
          : old.length + 1 < series.length
            ? [...old, name]
            : old,
      ),
    [series.length],
  );
  const values = useMemo(
    () =>
      visible.flatMap((s) =>
        s.values.slice(start, end + 1).filter((v): v is number => v !== null),
      ),
    [visible, start, end],
  );
  const canLog =
    m.unit === "number" && values.length > 0 && values.every((v) => v > 0);
  const logarithmic = log && canLog;
  const config = useMemo<ChartConfiguration<"line">>(
    () => ({
      type: "line",
      data: {
        labels: h.steps.slice(start, end + 1),
        datasets: series.map((s, index) => ({
          label: s.name,
          hidden: hidden.includes(s.name),
          data: s.values.slice(start, end + 1),
          borderColor: s.color,
          backgroundColor: s.color,
          borderWidth: 2,
          borderDash: [[], [7, 4], [2, 3], [9, 3, 2, 3]][index % 4],
          pointStyle: seriesMarkers[index],
          // The first series draws last. A larger hollow marker keeps the
          // second series visible when their values coincide.
          pointRadius: length > 150 ? 1 : index === 1 ? 5 : 3,
          pointBackgroundColor: index === 1 ? "transparent" : s.color,
          pointBorderWidth: 1.5,
          clip: 6,
          spanGaps: false,
          tension: 0,
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        normalized: true,
        plugins: {
          tooltip: { enabled: false },
          legend: {
            display: true,
            onClick: (_, item) => toggle(item.text),
            labels: { usePointStyle: true, pointStyleWidth: 8, boxHeight: 8 },
          },
          title: { display: true, text: m.name + " · Run " + shortId(runId) },
        },
        scales: {
          x: {
            type: "linear",
            min: h.steps[start] - (length === 1 ? 0.5 : 0),
            max: h.steps[end] + (length === 1 ? 0.5 : 0),
            title: { display: true, text: h.step_label },
            ticks: { precision: 0, maxTicksLimit: 8 },
          },
          y: {
            type: logarithmic ? "logarithmic" : "linear",
            ...(logarithmic && {
              ticks: {
                callback(value, index, ticks) {
                  const number = Number(value);
                  const label = Ticks.formatters.logarithmic.call(
                    this,
                    number,
                    index,
                    ticks,
                  );
                  return label && (number < 0.01 || number >= 10000)
                    ? number.toExponential(1).replace(".0e", "e")
                    : label;
                },
              },
            }),
            ...(m.unit !== "number"
              ? { min: 0, max: m.unit === "fraction" ? 1 : 100 }
              : {}),
            title: {
              display: true,
              text:
                m.name +
                (m.unit === "percent"
                  ? " (%)"
                  : m.unit === "fraction"
                    ? " (0–1)"
                    : logarithmic
                      ? " (log scale)"
                      : ""),
            },
          },
        },
      },
    }),
    [series, hidden, toggle, h, start, end, length, m, logarithmic, runId],
  );
  return (
    <section className="history-plot" aria-label={m.name + " plot"}>
      <h3>{m.name}</h3>
      <fieldset className="series-controls">
        <legend>Visible series</legend>
        {m.series.map((s, i) => (
          <label key={s.name}>
            <input
              type="checkbox"
              checked={!hidden.includes(s.name)}
              disabled={visible.length === 1 && !hidden.includes(s.name)}
              onChange={() => toggle(s.name)}
            />
            <i style={{ background: seriesColors[i] }} />
            {s.name}
          </label>
        ))}
      </fieldset>
      <div className="plot-tools">
        {" "}
        {m.unit === "number" && (
          <label>
            <input
              type="checkbox"
              checked={logarithmic}
              disabled={!canLog}
              onChange={(e) => setLog(e.target.checked)}
            />{" "}
            Log scale
          </label>
        )}
      </div>
      <Figure
        config={config}
        activeStep={h.steps[shown]}
        label={m.name + " by " + h.step_label + "; exact values below"}
        filename={
          "mlw-" + shortId(runId) + "-" + m.name.replace(/[^a-z0-9-]+/gi, "-")
        }
        tooltip={
          <>
            <strong>
              {h.step_label} {h.steps[shown]}
            </strong>
            {visible.map((s) => (
              <div key={s.name}>
                <i style={{ background: s.color }} />
                {s.name}
                <b>{unitValue(s.values[shown], m.unit)}</b>
              </div>
            ))}
          </>
        }
        onInspect={view.inspect}
        tooltipSide={view.tooltipSide}
        onTooltipSide={view.setTooltipSide}
        onDrag={(fraction) => {
          if (length < h.steps.length)
            view.move(start + Math.round(fraction * length), length);
        }}
      >
        <span>
          {h.step_label} {h.steps[start]}–{h.steps[end]} · {length} recorded{" "}
          {length === 1 ? "step" : "steps"}
        </span>
      </Figure>
      <div className="step-readout">
        <table className="rv-table">
          <caption>
            {h.step_label} {h.steps[shown]}
          </caption>
          <thead>
            <tr>
              <th>Series</th>
              <th>{m.name}</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((s) => (
              <tr key={s.name}>
                <th scope="row">{s.name}</th>
                <td>{unitValue(s.values[shown], m.unit)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!values.length && (
        <p className="rv-foot">
          No values were recorded for the visible series in this range.
        </p>
      )}
    </section>
  );
}
export function HistoryChart({
  history,
  runId,
}: {
  history: History;
  runId: string;
}) {
  const [index, setIndex] = useState(0);
  const [second, setSecond] = useState<number | null>(null);
  const view = useStepWindow(history);
  const { start, end, shown, length, move, zoom, setCursor } = view,
    stride = Math.max(1, Math.floor(length / 2));
  const linked = second !== null && second !== index;
  const metrics = linked ? [index, second] : [index];
  return (
    <>
      <div className="measurement-selects">
        <label className="chart-select">
          Measurement{" "}
          <select
            value={index}
            onChange={(e) => {
              const next = Number(e.target.value);
              if (next === second) setSecond(null);
              setIndex(next);
            }}
          >
            {history.metrics.map((m, i) => (
              <option value={i} key={m.name}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
        {history.metrics.length > 1 && (
          <label className="chart-select">
            Linked measurement{" "}
            <select
              value={linked ? second : ""}
              onChange={(e) =>
                setSecond(e.target.value === "" ? null : Number(e.target.value))
              }
            >
              <option value="">None</option>
              {history.metrics.map(
                (m, i) =>
                  i !== index && (
                    <option key={m.name} value={i}>
                      {m.name}
                    </option>
                  ),
              )}
            </select>
          </label>
        )}
      </div>
      {history.metrics[index].name === "Log loss" && (
        <p className="rv-sub">
          Log loss penalizes a model for giving the correct class a low
          probability. A lower value is better.
        </p>
      )}
      {history.metrics[index].name === "Accuracy" && (
        <p className="rv-sub">
          Accuracy is the share of predictions that match the correct class.
        </p>
      )}
      <div className="plot-tools" role="group" aria-label="Chart navigation">
        <button
          disabled={length <= 2}
          onClick={() => zoom(Math.ceil(length / 2))}
        >
          Zoom in
        </button>
        <button
          disabled={length === history.steps.length}
          onClick={() => zoom(length * 2)}
        >
          Zoom out
        </button>
        <button
          disabled={start === 0}
          onClick={() => move(start - stride, length)}
        >
          Pan left
        </button>
        <button
          disabled={end === history.steps.length - 1}
          onClick={() => move(start + stride, length)}
        >
          Pan right
        </button>
        <button disabled={length === history.steps.length} onClick={view.reset}>
          Reset view
        </button>
      </div>
      <div className="shared-step">
        {" "}
        <label>
          Inspect a recorded step{" "}
          <input
            aria-label="Inspect a recorded step"
            type="range"
            min={start}
            max={end}
            value={shown}
            aria-valuetext={history.step_label + " " + history.steps[shown]}
            disabled={start === end}
            onChange={(e) => setCursor(Number(e.target.value))}
          />
        </label>
      </div>
      <div className={"history-plots" + (linked ? " linked" : "")}>
        {metrics.map((i) => (
          <Plot
            key={i}
            history={history}
            metric={history.metrics[i]}
            runId={runId}
            view={view}
          />
        ))}
      </div>
      <p className="rv-foot">
        Point at a plot or use the step slider to inspect the same recorded step
        across all visible series and measurements. Zoom in before dragging to
        pan. A gap marks a missing observation.
      </p>
    </>
  );
}
