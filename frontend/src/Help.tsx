import { useEffect } from "react";
import { Icon, Overview } from "./shared";
import { WorkspaceQA } from "./WorkspaceQA";

const topics = [
  {
    id: "first-run",
    title: "How do I track my first experiment?",
    answer:
      "With the local API running, open a second terminal in the project checkout. The Wine example trains two CPU models and records their dataset, settings, metrics and fitted pipelines.",
    code: ".\\.venv\\Scripts\\python.exe examples\\classification\\train.py",
  },
  {
    id: "charts",
    title: "How do I read the charts and lineage map?",
    answer:
      "Open a run and select Charts. Final validation scores use their full scale. Training history needs recorded measurements for each step. Hover or move the step slider to read the same step across series. Export PNG saves the current figure. Under Lineage, select an input, run or output to inspect its saved evidence. In Compare runs, open Compare scores visually after the evaluation checks pass.",
    code: ".\\\\.venv\\\\Scripts\\\\python.exe examples\\\\learning_curve\\\\train.py",
  },
  {
    id: "comparison",
    title: "Why can a comparison be unavailable?",
    answer:
      "Both runs need completed training and recorded evaluation evidence. The comparison checks the dataset bytes, target, exact split rows and metric definitions. Each blocking reason appears beside the selected runs.",
  },
  {
    id: "health",
    title: "What does recorded evidence tell me?",
    answer:
      "Execution status describes whether a training attempt finished. Validation accuracy and macro-F1 measure performance on a particular validation split. Inspect the sample count, class labels and preprocessing before interpreting either score. Recorded scores do not establish deployment readiness, robustness or generalization.",
  },
  {
    id: "studio",
    title: "How do I find saved Studio results?",
    answer:
      "Start from an exact dataset snapshot and select a target and input features in Training Studio. For a completed job, open its recorded validation evaluation, Model Registry entry, or Compare as baseline. The test partition is held out and unscored. The Registry shows available analysis actions beside the fitted artifact.",
  },
  {
    id: "intelligence",
    title: "How do I ask about workspace evidence?",
    answer:
      "Open Workspace Intelligence from a run, dataset snapshot or ordered comparison. Search finds recorded sources. Ask uses the supported structured evidence and can withhold an answer when required evidence is absent. Open a citation to check the source. Semantic or generated capabilities depend on separate runtime qualification.",
  },
  {
    id: "lab-readiness",
    title: "Why is Laboratory generation unavailable?",
    answer:
      "A discovered model is a local inventory result. Runtime access, model qualification and any required offline verification are separate checks. Resource admission is decided when execution is requested. Keep restricted capabilities disabled until their required checks are met.",
  },
  {
    id: "quality",
    title: "How is data quality measured?",
    answer:
      "A snapshot profile reads every CSV row and flags blanks, columns with one distinct observed string, and values that parse as NaN or infinity. The range includes finite numbers in numeric columns. Review flagged columns before choosing how to prepare your training data.",
  },
  {
    id: "run-identity",
    title: "How do I tell runs apart?",
    answer:
      "Search by generated label or full run ID. Open a run to copy its full ID or follow its parent. In the explorer, focus the Started timestamp and press Enter to keep its exact local time and original UTC timestamp open. Use Metric columns to show up to three recorded metrics. A dash means a value was not recorded. Compare checks whether the runs used matching evaluation conditions.",
  },
  {
    id: "rerun",
    title: "How do I repeat a supported run?",
    answer:
      "Open a Wine run and choose Rerun locally. A Python process checks the saved recipe and software versions before training on the original rows. Expand Verification details to see the result and the tolerance. After a server restart, Not checked can show Verification pending this session. Open the child and choose Verify evidence to check the saved result again. To use a different environment, copy the CLI command from the original run.",
  },
  {
    id: "interrupted-run",
    title: "How do I recover an interrupted run?",
    answer:
      "Open the run’s Logs tab and check the last saved message. Confirm that the trainer has stopped. Then replace RUN_ID with the run’s ID in the command below. If the dashboard is using a custom port, add --url with the dashboard address before finish-run. Refresh the run after the command succeeds.",
    code: 'mlw finish-run RUN_ID --status FAILED --error-message "Trainer stopped before completion"',
  },
  {
    id: "artifacts",
    title: "Where are my models and artifacts?",
    answer:
      "Each run detail lists its recorded files, sizes and content digests. The local API serves verified bytes from the workspace. Tracked Wine runs include a fitted pipeline, code, manifest and split.",
  },
];

export function Help({
  qa,
  params,
  overview,
  revision,
}: {
  qa: boolean;
  params: URLSearchParams;
  overview?: Overview;
  revision: number;
}) {
  const topic = params.get("topic");
  useEffect(() => {
    if (topic)
      document
        .getElementById("topic-" + topic)
        ?.scrollIntoView({ block: "nearest" });
  }, [topic]);
  if (qa)
    return (
      <WorkspaceQA
        key={params.toString()}
        params={params}
        overview={overview}
        revision={revision}
      />
    );
  return (
    <>
      <div className="page-heading">
        <h1 className="page-title">Help center</h1>
        <p className="page-intro">
          Guides to recording, tracing and comparing local experiments.
        </p>
      </div>
      <section className="panel faq">
        <div className="panel-head">
          <h2>Workflow questions</h2>
          <a href="#/qa" className="text-link">
            Open workspace Q&amp;A →
          </a>
        </div>
        {topics.map((t) => (
          <details
            key={t.id}
            id={"topic-" + t.id}
            open={t.id === topic || (!topic && t.id === "first-run")}
          >
            <summary>
              {t.title}
              <Icon name="down" size={17} />
            </summary>
            <p>{t.answer}</p>
            {t.code && <pre>{t.code}</pre>}
          </details>
        ))}
      </section>
    </>
  );
}
