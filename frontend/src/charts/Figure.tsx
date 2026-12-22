import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Chart,
  BarController,
  BarElement,
  CategoryScale,
  LineController,
  LineElement,
  PointElement,
  LinearScale,
  LogarithmicScale,
  Tooltip,
  Legend,
  Title,
  type ChartConfiguration,
  type ChartType,
} from "chart.js";
Chart.register(
  BarController,
  BarElement,
  CategoryScale,
  LineController,
  LineElement,
  PointElement,
  LinearScale,
  LogarithmicScale,
  Tooltip,
  Legend,
  Title,
);
export const seriesColors = Array.from({ length: 8 }, (_, index) =>
  getComputedStyle(document.documentElement)
    .getPropertyValue(`--chart-series-${index + 1}`)
    .trim(),
);

export function Figure<T extends ChartType>({
  config,
  label,
  filename,
  children,
  onDrag,
  onInspect,
  activeStep,
  tooltip,
  tooltipSide,
  onTooltipSide,
}: {
  config: ChartConfiguration<T>;
  label: string;
  filename: string;
  children?: ReactNode;
  onDrag?: (fraction: number) => void;
  onInspect?: (step: number) => void;
  activeStep?: number;
  tooltip?: ReactNode;
  tooltipSide?: "left" | "right" | null;
  onTooltipSide?: (side: "left" | "right" | null) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const instance = useRef<Chart<T> | null>(null);
  const anchor = useRef<number | null>(null);
  const marker = useRef(activeStep);
  useEffect(() => {
    marker.current = activeStep;
    instance.current?.draw();
  }, [activeStep]);
  const [theme, setTheme] = useState(document.documentElement.dataset.theme);
  const [issue, setIssue] = useState("");
  useEffect(() => {
    const observer = new MutationObserver(() =>
      setTheme(document.documentElement.dataset.theme),
    );
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const el = canvas.current!;
    const css = getComputedStyle(el);
    const ink = css.getPropertyValue("--ink").trim(),
      muted = css.getPropertyValue("--muted").trim(),
      grid = css.getPropertyValue("--line").trim(),
      background = css.getPropertyValue("--card").trim();
    const source = config.options as ChartConfiguration<
      "line" | "bar"
    >["options"];
    const chart = new Chart<T>(el, {
      ...config,
      // Chart.js resolves scales in place. Give each render fresh themed options.
      options: {
        ...source,
        font: { family: getComputedStyle(el).fontFamily },
        color: ink,
        borderColor: grid,
        plugins: {
          ...source?.plugins,
          title: { ...source?.plugins?.title, color: ink },
        },
        scales: Object.fromEntries(
          Object.entries(source?.scales ?? {}).map(([axis, scale]) => [
            axis,
            {
              ...scale,
              ticks: { ...scale?.ticks, color: ink },
              title: { ...scale?.title, color: ink },
              grid: { ...scale?.grid, color: grid, tickColor: grid },
              border: { ...scale?.border, color: grid },
            },
          ]),
        ),
      } as ChartConfiguration<T>["options"],
      plugins: [
        ...(config.plugins ?? []),
        {
          id: "workspaceTheme",
          beforeDraw(c) {
            const ctx = c.ctx;
            ctx.save();
            ctx.fillStyle = background;
            ctx.fillRect(0, 0, c.width, c.height);
            ctx.restore();
          },
          afterDatasetsDraw(c) {
            if (marker.current === undefined || !c.scales.x) return;
            const x = c.scales.x.getPixelForValue(marker.current);
            const { top, bottom, left, right } = c.chartArea;
            if (x < left || x > right) return;
            const ctx = c.ctx;
            ctx.save();
            ctx.strokeStyle = muted;
            ctx.setLineDash([3, 4]);
            ctx.beginPath();
            ctx.moveTo(x, top);
            ctx.lineTo(x, bottom);
            ctx.stroke();
            ctx.restore();
          },
        },
      ],
    });
    instance.current = chart;
    return () => {
      instance.current = null;
      chart.destroy();
    };
  }, [config, theme]);
  function exportPng() {
    const el = canvas.current;
    if (!el) return;
    el.toBlob((blob) => {
      if (!blob) {
        setIssue("The browser could not create the image.");
        return;
      }
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename + ".png";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 30000);
    }, "image/png");
  }
  return (
    <div className="science-figure">
      <div className="chart-surface">
        <canvas
          ref={canvas}
          role="img"
          aria-label={label}
          onPointerLeave={() => onTooltipSide?.(null)}
          onPointerDown={(e) => {
            if (onDrag) {
              onTooltipSide?.(null);
              anchor.current = e.clientX;
              e.currentTarget.setPointerCapture(e.pointerId);
            }
          }}
          onPointerCancel={() => {
            anchor.current = null;
          }}
          onPointerUp={(e) => {
            const start = anchor.current;
            anchor.current = null;
            if (start !== null && Math.abs(start - e.clientX) > 12) {
              onDrag?.(
                (start - e.clientX) /
                  (instance.current?.chartArea.width ||
                    e.currentTarget.clientWidth),
              );
            }
          }}
          onPointerMove={(e) => {
            if (!onInspect || !instance.current || anchor.current !== null)
              return;
            const chart = instance.current,
              bounds = e.currentTarget.getBoundingClientRect(),
              x = ((e.clientX - bounds.left) * chart.width) / bounds.width,
              y = ((e.clientY - bounds.top) * chart.height) / bounds.height;
            if (
              x >= chart.chartArea.left &&
              x <= chart.chartArea.right &&
              y >= chart.chartArea.top &&
              y <= chart.chartArea.bottom
            ) {
              const step = chart.scales.x.getValueForPixel(x);
              if (step !== undefined) {
                onInspect(step);
                onTooltipSide?.(
                  x < (chart.chartArea.left + chart.chartArea.right) / 2
                    ? "right"
                    : "left",
                );
              }
            } else onTooltipSide?.(null);
          }}
        />
        {tooltipSide && tooltip && (
          <div aria-hidden="true" className={"chart-tooltip at-" + tooltipSide}>
            {tooltip}
          </div>
        )}
      </div>
      <div className="chart-foot">
        {children}
        <button className="rv-button" onClick={exportPng}>
          Export PNG
        </button>
      </div>
      {issue && <p role="status">{issue}</p>}
    </div>
  );
}
