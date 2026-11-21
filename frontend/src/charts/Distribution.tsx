import { useMemo, useState } from "react";
import type { ChartConfiguration } from "chart.js";
import { Figure, seriesColors } from "./Figure";
import { useRecord, Notice, shortId } from "../runs/presentation";

type Histogram = {
  column: string;
  edges: number[];
  counts: number[];
  finite: number;
  missing: number;
  non_finite: number;
};
function Plot({ data, version }: { data: Histogram; version: string }) {
  const ranges = useMemo(
    () =>
      data.counts.map((_, i) =>
        data.edges[i] === data.edges[i + 1]
          ? String(data.edges[i])
          : "[" +
            data.edges[i] +
            ", " +
            data.edges[i + 1] +
            (i === data.counts.length - 1 ? "]" : ")"),
      ),
    [data],
  );
  const config = useMemo<ChartConfiguration<"bar">>(
    () => ({
      type: "bar",
      data: {
        labels: ranges,
        datasets: [
          {
            label: "Rows",
            data: data.counts,
            backgroundColor: seriesColors[1],
            categoryPercentage: 1,
            barPercentage: 0.96,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        plugins: {
          legend: { display: false },
          title: {
            display: true,
            text: data.column + " · Snapshot " + shortId(version),
          },
        },
        scales: {
          x: {
            title: { display: true, text: data.column + " (value ranges)" },
            ticks: {
              maxTicksLimit: 6,
              callback: (_, i) =>
                Number(data.edges[i].toPrecision(4)).toString(),
            },
          },
          y: {
            beginAtZero: true,
            ticks: { precision: 0 },
            title: { display: true, text: "Number of rows" },
          },
        },
      },
    }),
    [data, ranges, version],
  );
  return (
    <>
      <p className="rv-sub">
        {data.finite} finite values · {data.missing} blank · {data.non_finite}{" "}
        NaN or infinity
      </p>
      {data.finite ? (
        <>
          <Figure
            config={config}
            label={
              "Value distribution of " +
              data.column +
              ". Counts for each interval are available below."
            }
            filename={
              "mlw-distribution-" +
              shortId(version) +
              "-" +
              data.column.replace(/[^a-z0-9-]+/gi, "-")
            }
          >
            <span>
              {data.counts.length === 1 && data.edges[0] === data.edges[1]
                ? "All finite values are identical."
                : data.counts.length + " value ranges"}
            </span>
          </Figure>
          <details className="chart-data">
            <summary>Exact ranges and counts</summary>
            <p>
              Each range includes its lower edge. The last range also includes
              its upper edge.
            </p>
            <table className="rv-table">
              <thead>
                <tr>
                  <th>Value range</th>
                  <th>Rows</th>
                </tr>
              </thead>
              <tbody>
                {ranges.map((r, i) => (
                  <tr key={i}>
                    <th scope="row">{r}</th>
                    <td>{data.counts[i]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      ) : (
        <p className="chart-note">
          This column has no finite numeric values to plot.
        </p>
      )}
    </>
  );
}
export default function Distribution({
  id,
  columns,
}: {
  id: string;
  columns: string[];
}) {
  const [selected, setSelected] = useState(columns[0]),
    [bins, setBins] = useState("12");
  const path =
    "/dataset-versions/" +
    encodeURIComponent(id) +
    "/histogram?" +
    new URLSearchParams({ column: selected, bins });
  const source = useRecord<Histogram>(path);
  return (
    <div className="distribution-body">
      <div className="plot-tools">
        <label className="chart-select">
          Column{" "}
          <select
            value={selected}
            onChange={(e) => setSelected(e.target.value)}
          >
            {columns.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <label className="chart-select">
          Value ranges{" "}
          <select value={bins} onChange={(e) => setBins(e.target.value)}>
            {[6, 12, 24, 48].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
      </div>
      {source.error ? (
        <Notice text={source.error} retry={source.retry} />
      ) : source.data ? (
        <Plot version={id} data={source.data} />
      ) : (
        <Notice text="Counting the saved CSV values…" />
      )}
    </div>
  );
}
