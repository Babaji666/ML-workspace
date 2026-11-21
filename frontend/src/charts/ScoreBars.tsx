import { useMemo, useState } from "react";
import type { ChartConfiguration } from "chart.js";
import { Figure, seriesColors } from "./Figure";
import { label, score, shortId } from "../runs/presentation";

export type ScoreEntry = {
  id: string;
  name: string;
  metrics: Record<string, number>;
};
export function ScoreBars({
  entries,
  keys,
}: {
  entries: ScoreEntry[];
  keys: string[];
}) {
  const [selected, setSelected] = useState(keys[0]);
  const metric = keys.includes(selected) ? selected : keys[0];
  const isAccuracy = metric === "validation_accuracy";
  const rows = entries.map((e) => ({
    name: e.name,
    id: e.id,
    value: e.metrics[metric],
  }));
  const config = useMemo<ChartConfiguration<"bar">>(
    () => ({
      type: "bar",
      data: {
        labels: entries.map((e) => e.name),
        datasets: [
          {
            label: label(metric),
            data: entries.map(
              (e) => e.metrics[metric] * (isAccuracy ? 100 : 1),
            ),
            backgroundColor: entries.map((_, i) => seriesColors[i]),
            borderRadius: 5,
            maxBarThickness: 27,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        plugins: {
          legend: { display: false },
          title: {
            display: true,
            text:
              label(metric) +
              " · " +
              entries.map((e) => shortId(e.id)).join(" / "),
          },
          tooltip: {
            callbacks: {
              label: (item) =>
                label(metric) +
                ": " +
                score(metric, entries[item.dataIndex].metrics[metric]),
            },
          },
        },
        scales: {
          x: {
            type: "linear",
            min: 0,
            max: isAccuracy ? 100 : 1,
            title: {
              display: true,
              text: isAccuracy ? "Correct predictions (%)" : "Macro-F1 (0–1)",
            },
            ticks: { maxTicksLimit: 6 },
          },
          y: { ticks: { autoSkip: false } },
        },
      },
    }),
    [entries, metric, isAccuracy],
  );
  return (
    <div className="score-bars">
      <label className="chart-select">
        Score{" "}
        <select value={metric} onChange={(e) => setSelected(e.target.value)}>
          {keys.map((key) => (
            <option value={key} key={key}>
              {label(key)}
            </option>
          ))}
        </select>
      </label>
      <p className="rv-sub">
        {isAccuracy
          ? "Accuracy is the share of validation examples predicted correctly."
          : "Macro-F1 averages the F1 score of each class equally. It ranges from 0 to 1."}
      </p>
      <Figure
        config={config}
        label={
          label(metric) +
          ". " +
          rows.map((r) => r.name + " " + score(metric, r.value)).join(". ")
        }
        filename={
          "mlw-" + metric + "-" + entries.map((e) => shortId(e.id)).join("-")
        }
      >
        <span>
          {entries.length > 1
            ? "Same evaluation rows and scoring rules"
            : "Final validation score"}
        </span>
      </Figure>
      <dl className="bar-values">
        {rows.map((r, i) => (
          <div key={r.id}>
            <dt>
              <i style={{ background: seriesColors[i] }} />
              {r.name}
            </dt>
            <dd>{score(metric, r.value)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
