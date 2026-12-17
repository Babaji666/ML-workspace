import { useEffect, useState } from "react";
import { api } from "./shared";

export type StudioJob = {
  run_id: string;
  phase: string;
  detail?: string;
  elapsed_seconds?: number;
  counts?: Record<string, number>;
  epochs?: {
    epoch: number;
    training_accuracy: number;
    validation_accuracy: number;
    training_loss: number;
    validation_loss: number;
  }[];
};
export const completedStudioPhases = new Set([
  "completed",
  "cancelled",
  "failed",
]);

export function useStudioJob(operation: string | null) {
  const [state, setState] = useState<{
    key: string;
    job?: StudioJob;
    error?: string;
  }>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!operation) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const update = async () => {
      try {
        const job = await api<StudioJob>(
          "/studio/jobs/" + encodeURIComponent(operation),
          controller.signal,
        );
        if (controller.signal.aborted) return;
        setState({ key: operation, job });
        if (!completedStudioPhases.has(job.phase))
          timer = setTimeout(update, 750);
      } catch (error) {
        if (!controller.signal.aborted)
          setState({ key: operation, error: (error as Error).message });
      }
    };
    void update();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [operation, revision]);
  return {
    ...(state?.key === operation ? state : undefined),
    retry: () => setRevision((value) => value + 1),
  };
}
