import { useState } from "react";
import { metricValue } from "../MetricColumns";
import { timeParts } from "../RunIdentity";
import { Icon, labelModel } from "../shared";
import { Card, Fields, label, runHref, shortId, size } from "./presentation";
import type { RunRecord, Values } from "./types";

type Node = {
  id: string;
  kind: string;
  title: string;
  icon: Parameters<typeof Icon>[0]["name"];
  fields: Values;
  href?: string;
  link?: string;
};
export function LineageMap({
  run,
  artifactOffset,
}: {
  run: RunRecord;
  artifactOffset: number;
}) {
  const [selection, setSelection] = useState("run");
  const ds = run.dataset_version,
    manifest = run.manifest,
    model = run.artifact_references["model.pkl"];
  const cross = (tab: string) =>
    runHref(run.id) +
    "?tab=" +
    tab +
    (artifactOffset ? "&artifact_offset=" + artifactOffset : "");
  const inputs: Node[] = [
    {
      id: "dataset",
      kind: "Input dataset",
      title: ds.dataset_name,
      icon: "data",
      fields: {
        "Source file": ds.source_name,
        "Snapshot ID": run.dataset_version_id,
        "Dataset SHA-256": ds.digest,
        "File size": size(ds.size_bytes),
      },
      href: "#/datasets?version=" + encodeURIComponent(run.dataset_version_id),
      link: "Inspect dataset",
    },
  ];
  if (manifest || Object.keys(run.parameters).length)
    inputs.push({
      id: "config",
      kind: "Training settings",
      title: manifest ? labelModel(run, manifest) : "Recorded parameters",
      icon: "sliders",
      fields: {
        Algorithm: manifest?.classifier ?? run.parameters.model,
        Settings: manifest?.parameters ?? run.parameters,
        Preprocessing: manifest?.preprocessing,
        "Random seed": manifest?.seed ?? run.parameters.seed,
      },
      href: cross("configuration"),
      link: "Open configuration",
    });
  if (run.parent_run_id)
    inputs.push({
      id: "parent",
      kind: "Parent run",
      title: run.parent_label ?? shortId(run.parent_run_id),
      icon: "branch",
      fields: { "Parent ID": run.parent_run_id },
      href: runHref(run.parent_run_id),
      link: "Inspect original run",
    });
  const center: Node = {
    id: "run",
    kind: "Training run",
    title: labelModel(run, manifest),
    icon: "flask",
    fields: {
      Experiment: run.experiment_name,
      "Run ID": run.id,
      "Run label": run.display_label ?? run.id,
      Started: timeParts(run.started_at).exact,
      "Execution status": run.status,
      "Validation rows": run.split_counts?.validation,
    },
  };
  const outputs: Node[] = [];
  if (model)
    outputs.push({
      id: "model",
      kind: "Saved model",
      title: model.name,
      icon: "box",
      fields: {
        File: model.name,
        "Model SHA-256": model.digest,
        "File size": size(model.size_bytes),
        "Produced by": run.id,
      },
      href: cross("artifacts"),
      link: "Inspect saved file",
    });
  const others = run.artifact_count - Number(Boolean(model));
  if (others > 0)
    outputs.push({
      id: "files",
      kind: "Other saved files",
      title: others + " " + (others === 1 ? "file" : "files"),
      icon: "folder",
      fields: { "Registered files": others },
      href: cross("artifacts"),
      link: "Open artifacts",
    });
  if (run.child_count)
    outputs.push({
      id: "children",
      kind: "Reruns",
      title: run.child_count + " linked",
      icon: "branch",
      fields: {
        "Recorded child runs": run.child_count,
        "Recent IDs": run.child_runs.map((r) => r.id),
      },
      href: run.child_runs.length ? runHref(run.child_runs[0].id) : undefined,
      link: "Inspect latest rerun",
    });
  const selected =
    [...inputs, center, ...outputs].find((n) => n.id === selection) ?? center;
  const node = (n: Node) => (
    <button
      key={n.id}
      type="button"
      className="line-node"
      aria-pressed={selected.id === n.id}
      onClick={() => setSelection(n.id)}
    >
      <span className="node-icon">
        <Icon name={n.icon} size={17} />
      </span>
      <span>
        <small>{n.kind}</small>
        <strong>{n.title}</strong>
      </span>
    </button>
  );
  const split = run.artifact_references["split.json"],
    code =
      run.artifact_references[run.parent_run_id ? "reproduce.py" : "train.py"];
  const checked = run.reproduction;
  const studio = Object.hasOwn(run.parameters, "studio.config.v1");
  return (
    <div className="rv-stack">
      <Card title="How this run was produced">
        <p className="rv-sub">
          Follow the arrows from the inputs to the saved results. Select a box
          to inspect its record.
        </p>
        <div className="line-map" role="group" aria-label="Run lineage">
          <div className="node-column inputs">{inputs.map(node)}</div>
          <span className="map-arrow" aria-hidden="true">
            →
          </span>
          <div className="node-column middle">{node(center)}</div>
          {outputs.length > 0 && (
            <>
              <span className="map-arrow" aria-hidden="true">
                →
              </span>
              <div className="node-column outputs">{outputs.map(node)}</div>
            </>
          )}
        </div>
        {!outputs.length && (
          <p className="rv-sub">
            This run has no recorded output files or reruns.
          </p>
        )}
        <div className="node-detail" aria-live="polite">
          <h3>{selected.kind} details</h3>
          <Fields values={selected.fields} />
          {selected.href && (
            <a className="rv-textlink" href={selected.href}>
              {selected.link} →
            </a>
          )}
        </div>
      </Card>
      <details className="panel passport">
        <summary>Reproducibility record</summary>
        <p className="rv-sub">
          Fingerprints identify the exact files saved with this run. The score
          check compares a rerun with its recorded parent.
        </p>
        <Fields
          values={{
            "Parent score check": checked
              ? checked.matched
                ? "Matched within tolerance"
                : "Scores differ"
              : run.reproduction_issue
                ? "Check unavailable"
                : run.parent_run_id
                  ? "Not yet checked"
                  : "Original run · check results on a linked rerun",
            ...(run.reproduction_issue
              ? { Reason: run.reproduction_issue }
              : {}),
            ...(checked
              ? {
                  "Absolute tolerance": checked.absolute_tolerance,
                  "Absolute differences": checked.absolute_errors,
                }
              : {}),
            "Dataset SHA-256": ds.digest,
            ...(studio
              ? {
                  "Studio evaluation SHA-256":
                    run.artifact_references["studio-evaluation.v1.json"]
                      ?.digest,
                }
              : {
                  "Split file SHA-256": split?.digest,
                  "Training script SHA-256": code?.digest,
                }),
            "Model SHA-256": model?.digest,
            "Evaluation protocol": manifest?.evaluation,
            "Python version": manifest?.python,
            "Package versions": manifest?.packages,
            "Saved scores": Object.fromEntries(
              Object.keys(run.metrics).map((k) => [
                label(k),
                metricValue(run, k),
              ]),
            ),
          }}
        />
      </details>
    </div>
  );
}
