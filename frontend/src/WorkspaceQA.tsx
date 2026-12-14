import { blankColumns, quantity } from "./dataset-quality";
import { metricValue } from "./MetricColumns";
import { useState } from "react";
import { Intelligence } from "./Intelligence";
import { legacyPair, needsPacket } from "./scientificRouting";
import {
  ErrorBox,
  Icon,
  comparisonReason,
  needsReview,
  useData,
  type Dataset,
  type Overview,
  type Page,
  type Profile,
  type Run,
} from "./shared";
import type { Report, RunRecord } from "./runs/types";

type Answer = { text: string; href: string; link: string };
const workspaceQuestions = [
  "How many runs completed?",
  "What failed?",
  "Which model is best?",
  "How many datasets do I have?",
];
const runQuestions = [
  "Which dataset trained this model?",
  "How was it evaluated?",
  "Which settings were used?",
  "Did it reproduce its parent?",
];
const datasetQuestions = [
  "Which columns need attention?",
  "How complete is this snapshot?",
  "Which runs used this data?",
];
const pairQuestions = [
  "Can I compare these two runs?",
  "Which scores changed?",
  "Which settings differ?",
];
const prompt = (href: string, link: string, text: string): Answer => ({
  href,
  link,
  text,
});

function workspaceAnswer(question: string, o: Overview | undefined): Answer {
  if (/fail|error/i.test(question))
    return prompt(
      "#/runs?status=FAILED",
      "View failed runs",
      o
        ? `${o.failed} of ${o.runs} runs have a recorded failed status. Open a failed run to inspect its inputs and saved files.`
        : "The workspace totals are unavailable. Refresh to try again.",
    );
  if (/best|winner|better|compar/i.test(question))
    return prompt(
      "#/compare",
      "Choose two runs",
      "Select a baseline and a candidate. The comparison uses their recorded dataset, split rows, target and metric definitions before showing a score difference.",
    );
  if (/data|column|blank|quality/i.test(question))
    return prompt(
      "#/datasets",
      "Open dataset library",
      (o
        ? `There are ${o.datasets} datasets and ${o.dataset_versions} saved versions. `
        : "") +
        "Open a snapshot and select Ask about this data for its actual quality findings.",
    );
  if (/artifact|files?/i.test(question))
    return prompt(
      "#/runs",
      "Inspect run artifacts",
      (o ? `The workspace has ${o.artifacts} attached artifacts. ` : "") +
        "Each run lists its own files with sizes, fingerprints and downloads.",
    );
  if (/reproduc|rerun|repeat/i.test(question))
    return prompt(
      "#/help?topic=rerun",
      "View rerun instructions",
      "Open a supported Wine run to start a local rerun. Its new record links to the original and reports score agreement.",
    );
  if (/complet|status|running|summary|many (runs|experiments)/i.test(question))
    return prompt(
      "#/runs",
      "Explore runs",
      o
        ? `Across ${o.experiments} experiments, ${o.completed} of ${o.runs} recorded runs completed, ${o.running} are running and ${o.failed} failed.`
        : "The workspace totals are unavailable. Refresh to try again.",
    );
  return prompt(
    "#/help",
    "Open help",
    "Try a suggested question, open Q&A from a run or dataset, or include two run IDs to ask about their comparison.",
  );
}

function runAnswer(q: string, r: RunRecord): Answer {
  const path = "#/runs/" + r.id;
  if (/dataset|which data|source data/i.test(q))
    return prompt(
      "#/datasets?version=" + r.dataset_version_id,
      "Inspect this snapshot",
      `${r.display_label ?? "This run"} used ${r.dataset_version.dataset_name} from ${r.dataset_version.source_name}, version ${r.dataset_version_id}. The snapshot fingerprint is ${r.dataset_version.digest}.`,
    );
  if (/parent|reproduc|repeat|rerun/i.test(q)) {
    if (r.reproduction)
      return prompt(
        "#/compare?" +
          new URLSearchParams({ left: r.parent_run_id!, right: r.id }),
        "Compare with parent",
        `The two recorded validation scores ${r.reproduction.matched ? "matched" : "differed beyond"} the absolute tolerance of ${r.reproduction.absolute_tolerance}. ` +
          Object.entries(r.reproduction.absolute_errors)
            .map(([k, v]) => k + " absolute error " + v)
            .join(" · "),
      );
    return prompt(
      path + "?tab=lineage",
      "Inspect run lineage",
      r.parent_run_id
        ? `Parent ${r.parent_run_id}. ${r.reproduction_issue || "A verified score agreement report is unavailable."}`
        : `This is an original run with ${r.child_count} recorded child attempts. Open Lineage for their IDs and states.`,
    );
  }
  if (/setting|configuration|feature|parameter|algorithm|preprocess/i.test(q)) {
    if (!r.manifest)
      return prompt(
        path + "?tab=configuration",
        "Inspect recorded parameters",
        "This record has no supported training manifest. Its logged parameters remain available under Configuration.",
      );
    const m = r.manifest;
    return prompt(
      path + "?tab=configuration",
      "Inspect configuration",
      `${m.classifier} used ${m.preprocessing} with seed ${m.seed}, ${m.features.length} input features, and target ${m.target}. Configuration contains all ${Object.keys(m.parameters).length} recorded estimator settings.`,
    );
  }
  if (/evaluat|health|score|metric|split|accuracy|f1/i.test(q)) {
    if (r.evidence_issue)
      return prompt(path, "Review evidence", r.evidence_issue);
    return prompt(
      path,
      "Inspect evaluation",
      `The run scored ${r.split_counts?.validation} validation rows. Recorded accuracy was ${metricValue(r, "validation_accuracy")} and macro-F1 was ${metricValue(r, "validation_f1_macro")}. The recorded target is ${r.manifest?.target}.`,
    );
  }
  return prompt(
    path,
    "Inspect this run",
    "I can trace this model's dataset, settings, evaluation and parent or child runs. Select a suggested question to inspect the saved evidence.",
  );
}

function datasetAnswer(
  q: string,
  d: Dataset,
  p: Profile,
  used: number | undefined,
): Answer {
  const path = "#/datasets?version=" + d.id;
  if (/used|linked|runs|train/i.test(q))
    return prompt(
      "#/runs?dataset_version_id=" + d.id,
      "View linked runs",
      used === undefined
        ? "The run count is unavailable. Open the filtered explorer to inspect linked runs."
        : `${used} recorded runs reference this exact version of ${d.dataset_name}.`,
    );
  if (/complete|missing|blank/i.test(q))
    return prompt(
      path,
      "Inspect column completeness",
      `There ${p.summary.missing_cells === 1 ? "is" : "are"} ${quantity(p.summary.missing_cells, "blank cell")} out of ${quantity(p.summary.total_cells, "cell")}, across ${quantity(p.summary.columns_with_missing, "column")}. ${blankColumns(p.summary.all_blank_columns)}`,
    );
  if (/column|health|quality|attention|flag|next|constant|finite/i.test(q)) {
    const flagged = Object.entries(p.columns).filter(([, col]) =>
      needsReview(col),
    );
    const examples = flagged
      .slice(0, 5)
      .map(
        ([name, col]) =>
          name +
          " (" +
          [
            col.missing ? col.missing + " blank" : "",
            col.constant_nonblank ? "one observed value" : "",
            col.non_finite_count ? col.non_finite_count + " non-finite" : "",
          ]
            .filter(Boolean)
            .join(", ") +
          ")",
      );
    return prompt(
      path,
      "Inspect column checks",
      flagged.length
        ? `${flagged.length} of ${quantity(p.column_count, "column")} ${flagged.length === 1 ? "needs" : "need"} review. ${examples.join("; ")}${flagged.length > 5 ? " and more" : ""}. Use the column filter to inspect each finding.`
        : `${p.column_count === 1 ? "The column has" : `All ${p.column_count} columns have`} multiple observed values. No blanks or non-finite numeric tokens were found in ${quantity(p.rows, "row")}. These checks cover completeness and recorded values.`,
    );
  }
  return prompt(
    path,
    "Inspect this dataset",
    "Ask about completeness, column flags or runs that used this snapshot.",
  );
}

function comparisonAnswer(q: string, report: Report): Answer {
  const href =
    "#/compare?" +
    new URLSearchParams({ left: report.left.id, right: report.right.id });
  if (!report.comparable)
    return prompt(
      href,
      "Review the comparison",
      "Score differences are unavailable. " +
        report.reasons
          .map((reason) =>
            comparisonReason(reason, report.left.id, report.right.id),
          )
          .join(" "),
    );
  if (/setting|config|parameter|feature/i.test(q)) {
    const fields = Object.keys(report.differences).map((k) =>
      k.replaceAll("_", " "),
    );
    return prompt(
      href,
      "Inspect recorded differences",
      fields.length
        ? "The recorded differences are " +
            fields.join(", ") +
            ". Open What changed for their values."
        : "All configuration fields checked by the comparison service agree.",
    );
  }
  if (/score|chang|compar|differ|better|best|won|why/i.test(q)) {
    const scores = Object.entries(report.delta_right_minus_left).map(
      ([key, value]) => key + " " + String(value) + " (recorded units)",
    );
    return prompt(
      href,
      "Open side-by-side results",
      "The recorded evaluation conditions match. Candidate minus baseline: " +
        scores.join(", ") +
        ".",
    );
  }
  return prompt(
    href,
    "Inspect this comparison",
    "Ask whether these runs are comparable, which scores changed, or which settings differ.",
  );
}

export function WorkspaceQA(props: {
  params: URLSearchParams;
  overview?: Overview;
  revision: number;
}) {
  const { params } = props;
  const contextual = ["run", "dataset", "left", "right"].some((key) =>
    params.has(key),
  );
  const question = params.get("contextQuestion") || "";
  const pair = legacyPair(question);
  const conflictingPair =
    pair &&
    (pair[0] !== params.get("left") ||
      pair[1] !== params.get("right") ||
      params.has("run") ||
      params.has("dataset"));
  if (
    !contextual ||
    params.has("q") ||
    needsPacket(question) ||
    conflictingPair
  ) {
    const query = new URLSearchParams(params);
    if (!query.has("q") && question) query.set("q", question);
    return <Intelligence key={query.toString()} {...props} params={query} />;
  }
  return <ContextualQA {...props} />;
}

function ContextualQA({
  params,
  overview,
  revision,
}: {
  params: URLSearchParams;
  overview?: Overview;
  revision: number;
}) {
  const [input, setInput] = useState(params.get("contextQuestion") || ""),
    [question, ask] = useState(params.get("contextQuestion") || "");
  const pair = [params.get("left"), params.get("right")];
  const datasetId = params.get("dataset");
  const runId = params.get("run");
  const hasPair = Boolean(pair[0] && pair[1]);
  const kind = hasPair
    ? "pair"
    : datasetId
      ? "dataset"
      : runId
        ? "run"
        : "workspace";
  const run = useData<RunRecord>(
    kind === "run"
      ? "/runs/" + encodeURIComponent(runId!) + "/detail?artifact_view=compact"
      : null,
    revision,
  );
  const datasetPath =
    kind === "dataset"
      ? "/dataset-versions/" + encodeURIComponent(datasetId!)
      : null;
  const dataset = useData<Dataset>(datasetPath, revision),
    profile = useData<Profile>(
      datasetPath && datasetPath + "/profile",
      revision,
    );
  const used = useData<Page<Run>>(
    datasetPath
      ? "/runs?" +
          new URLSearchParams({ dataset_version_id: datasetId!, limit: "1" })
      : null,
    revision,
  );
  const report = useData<Report>(
    hasPair && pair[0] !== pair[1]
      ? "/comparisons?" +
          new URLSearchParams({ left: pair[0]!, right: pair[1]! })
      : null,
    revision,
  );
  const suggestions = {
    workspace: workspaceQuestions,
    run: runQuestions,
    dataset: datasetQuestions,
    pair: pairQuestions,
  }[kind];
  const scope =
    kind === "dataset"
      ? "Snapshot · " + (dataset.data?.dataset_name || datasetId?.slice(0, 8))
      : kind === "run"
        ? "Run · " + runId?.slice(0, 8)
        : kind === "pair"
          ? "Run comparison"
          : "Workspace";
  function getAnswer(): Answer | undefined {
    if (!question) return;
    if (kind === "workspace") return workspaceAnswer(question, overview);
    if (kind === "run" && run.data) return runAnswer(question, run.data);
    if (kind === "dataset" && dataset.data && profile.data)
      return datasetAnswer(
        question,
        dataset.data,
        profile.data,
        used.data?.total,
      );
    if (kind === "pair" && pair[0] === pair[1])
      return prompt(
        "#/compare",
        "Choose two runs",
        "These IDs refer to the same run. Select two different attempts.",
      );
    if (kind === "pair" && report.data)
      return comparisonAnswer(question, report.data);
  }
  const result = getAnswer();
  const error = run.error || dataset.error || profile.error || report.error;
  return (
    <>
      <div className="page-heading">
        <a href="#/qa" className="back-link">
          ← Workspace Intelligence
        </a>
        <h1 className="page-title">Ask about this record</h1>
        <p className="page-intro">
          Ask about your saved records. Answers are assembled locally from
          workspace evidence.
        </p>
      </div>
      <section className="panel qa">
        <div className="panel-head">
          <h2>
            <Icon name="chat" />
            Ask the workspace
          </h2>
          <span className="pill">{scope}</span>
        </div>
        <div className="qa-body">
          <div className="suggestions">
            {suggestions.map((s) => (
              <button
                key={s}
                onClick={() => {
                  setInput(s);
                  ask(s);
                }}
              >
                {s}
              </button>
            ))}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const next = input.trim();
              if (!next) return;
              if (needsPacket(next) || legacyPair(next)) {
                const query = new URLSearchParams(params);
                query.set("contextQuestion", next);
                location.hash = "#/qa?" + query;
              } else ask(next);
            }}
          >
            <label htmlFor="question">Your question</label>
            <div className="ask-row">
              <input
                id="question"
                maxLength={500}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about this workspace…"
              />
              <button className="button primary" disabled={!input.trim()}>
                Ask <Icon name="right" size={16} />
              </button>
            </div>
          </form>
          {error && <ErrorBox message={error} />}
          {question && !error && (
            <div className="answer" aria-live="polite">
              <h3>{question}</h3>
              {result ? (
                <>
                  <p>{result.text}</p>
                  <a href={result.href}>{result.link} →</a>
                </>
              ) : (
                <p>Reading the local record…</p>
              )}
            </div>
          )}
        </div>
      </section>
    </>
  );
}
