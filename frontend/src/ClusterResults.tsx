import { useEffect, useRef, useState } from "react";
import { metricSummary } from "./MetricColumns";
function compact(value: number) {
  return metricSummary({ metrics: { value }, metric_units: {} }, "value")
    .number;
}
export type Cluster = {
  task: "clustering";
  history?: never;
  numerical_export_digest?: string;
  run_id: string;
  features: string[];
  axes: number[][];
  assignments: number[];
  sizes: number[];
  centroids: number[][];
  requested: number;
  realized: number;
  iterations: number;
  metrics: { inertia: number; silhouette: number | null };
};
function color(i: number) {
  return "hsl(" + ((i * 137 + 255) % 360) + " 65% 57%)";
}
function Plot({ doc }: { doc: Cluster }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (!ctx) return;
    const range = [0, 1].map((i) => {
      const v = doc.axes.map((p) => p[i]);
      return [Math.min(...v), Math.max(...v)];
    });
    function position(x: number, i: number) {
      const [lo, hi] = range[i];
      return hi === lo ? 0.5 : (x - lo) / (hi - lo);
    }
    ctx.clearRect(0, 0, 800, 400);
    doc.axes.forEach(([x, y], i) => {
      ctx.fillStyle = color(doc.assignments[i]);
      ctx.beginPath();
      ctx.arc(
        20 + 760 * position(x, 0),
        380 - 360 * position(y, 1),
        5,
        0,
        Math.PI * 2,
      );
      ctx.fill();
    });
    doc.centroids.forEach(([x, y], i) => {
      const u = 20 + 760 * position(x, 0),
        v = 380 - 360 * position(y, 1);
      ctx.fillStyle = "#fff";
      ctx.strokeStyle = color(i);
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(u, v, 15, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#111";
      ctx.font = "bold 18px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(String(i), u, v + 6);
    });
  }, [doc]);
  const axis = (i: number) => {
    const v = doc.axes.map((p) => p[i]);
    return (
      doc.features[i] + " (" + Math.min(...v) + " – " + Math.max(...v) + ")"
    );
  };
  return (
    <figure style={{ margin: "1rem 0" }}>
      <figcaption>Y ↑ {axis(1)}</figcaption>
      <canvas
        ref={ref}
        width={800}
        height={400}
        style={{
          width: "100%",
          background: "var(--surface)",
          border: "1px solid currentColor",
          borderRadius: 8,
        }}
        aria-label="Cluster scatter plot. Exact observations in Assignments below."
        role="img"
      />
      <figcaption>X → {axis(0)}</figcaption>
      <p className="rv-sub">
        Numbered centroids · original units. Points may overlap. Distances use
        all standardized features.
      </p>
    </figure>
  );
}
export function ClusterResults({ doc }: { doc: Cluster }) {
  const [exact, setExact] = useState(false);
  const [start, setStart] = useState(0);
  const n = doc.assignments.length;
  return (
    <>
      <p>
        Fitted on all {n} rows · no held-out evaluation. Cluster IDs are local
        to this fit and have no class meaning.
      </p>
      <p>
        Requested {doc.requested} · realized {doc.realized} · {doc.iterations}{" "}
        of 300 iterations{" "}
        {doc.iterations === 300
          ? "(limit reached, convergence uncertain)"
          : "(stopped early)"}
      </p>
      <p>
        Inertia <strong>{compact(doc.metrics.inertia)}</strong> · Silhouette{" "}
        <strong>
          {doc.metrics.silhouette !== null
            ? compact(doc.metrics.silhouette)
            : "Unavailable above 1,000 rows"}
        </strong>
      </p>
      {doc.features.length > 1 ? (
        <Plot doc={doc} />
      ) : (
        <p>Select at least two features for a scatter plot.</p>
      )}
      <label>
        <input
          type="checkbox"
          checked={exact}
          onChange={(e) => setExact(e.target.checked)}
        />{" "}
        Exact metrics and centroids
      </label>
      {exact && (
        <p style={{ overflowWrap: "anywhere" }}>
          Inertia {doc.metrics.inertia} · Silhouette{" "}
          {doc.metrics.silhouette ?? "Unavailable"}
        </p>
      )}
      <div
        style={{ overflowX: "auto" }}
        tabIndex={0}
        role="region"
        aria-label="Fitted centroids"
      >
        <table>
          <caption>Fitted centroids · original units</caption>
          <thead>
            <tr>
              <th>Cluster</th>
              <th>Size</th>
              {doc.features.map((f) => (
                <th key={f}>{f}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {doc.centroids.map((row, i) => (
              <tr key={i}>
                <th>
                  <span style={{ color: color(i) }}>●</span> {i}
                </th>
                <td>{doc.sizes[i]}</td>
                {row.map((v, j) => (
                  <td key={j}>{exact ? v : compact(v)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details>
        <summary>Assignments · {n} observations</summary>
        <div style={{ overflowX: "auto" }}>
          <table>
            <thead>
              <tr>
                <th>Data row</th>
                <th>Cluster</th>
                {doc.features.slice(0, 2).map((f) => (
                  <th key={f}>{f}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {doc.assignments.slice(start, start + 25).map((id, i) => (
                <tr key={i}>
                  <th>{start + i + 1}</th>
                  <td>{id}</td>
                  {doc.axes[start + i].map((x, j) => (
                    <td key={j}>{x}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="rv-actions">
          <button
            className="rv-button"
            disabled={!start}
            onClick={() => setStart(start - 25)}
          >
            Previous
          </button>
          <span aria-live="polite">
            {start + 1}–{Math.min(n, start + 25)} of {n}
          </span>
          <button
            className="rv-button"
            disabled={start + 25 >= n}
            onClick={() => setStart(start + 25)}
          >
            Next
          </button>
        </div>
      </details>
    </>
  );
}
