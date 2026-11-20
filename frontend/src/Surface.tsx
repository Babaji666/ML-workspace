import { useEffect, useRef } from "react";

// A decorative analytic surface, independent of workspace metrics.
export function Surface() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const draw = () => {
      const box = canvas.getBoundingClientRect(),
        scale = Math.min(window.devicePixelRatio || 1, 2);
      if (!box.width || !box.height) return;
      canvas.width = box.width * scale;
      canvas.height = box.height * scale;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.scale(scale, scale);
      const s = Math.min(box.width / 390, box.height / 154);
      ctx.translate(box.width * 0.54, box.height * 0.52);
      ctx.scale(s, s);
      const project = (x: number, y: number) => {
        const z =
          Math.exp(-((x - 0.23) ** 2 / 0.22 + (y + 0.08) ** 2 / 0.38)) * 73 +
          Math.exp(-((x + 0.68) ** 2 / 0.17 + (y - 0.08) ** 2 / 0.22)) * 26;
        return [(x - y) * 87, (x + y) * 31 - z + 35] as const;
      };
      const n = 34;
      for (let j = n; j >= 0; j--) {
        const y = (j / n) * 2 - 1;
        ctx.beginPath();
        for (let i = 0; i <= n; i++) {
          const [x1, y1] = project((i * 2) / n - 1, y);
          if (!i) ctx.moveTo(x1, y1);
          else ctx.lineTo(x1, y1);
        }
        ctx.strokeStyle = "rgba(210,201,255,.76)";
        ctx.lineWidth = 0.72;
        ctx.stroke();
      }
      for (let i = 0; i <= n; i++) {
        const x = (i * 2) / n - 1;
        ctx.beginPath();
        for (let j = 0; j <= n; j++) {
          const [px, py] = project(x, (j * 2) / n - 1);
          if (!j) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        }
        ctx.strokeStyle = "rgba(189,177,255,.51)";
        ctx.lineWidth = 0.6;
        ctx.stroke();
      }
    };
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    draw();
    return () => observer.disconnect();
  }, []);
  return <canvas ref={ref} className="surface" aria-hidden="true" />;
}
