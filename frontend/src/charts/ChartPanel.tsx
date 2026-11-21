import { Component, Suspense, type ReactNode } from "react";

export function ChartPanel({ children }: { children: ReactNode }) {
  return (
    <FigureBoundary>
      <Suspense fallback={<p role="status">Opening chart…</p>}>
        {children}
      </Suspense>
    </FigureBoundary>
  );
}
class FigureBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    if (this.state.failed)
      return (
        <div className="chart-note" role="alert">
          <strong>This chart could not open.</strong>
          <p>
            Reload the dashboard to load the current chart files. The saved
            measurements are available from the run or dataset.
          </p>
          <button className="button" onClick={() => location.reload()}>
            Reload dashboard
          </button>
        </div>
      );
    return this.props.children;
  }
}
