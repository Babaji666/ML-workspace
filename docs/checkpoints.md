# Project checkpoints

## Current handoff

Stages 1–3 are complete. The current implementation is a local CLI, Python SDK, and API with CSV snapshots, dataset profiles, run metadata, and model artifacts. The next implementation stage is comparison and reproduction. Repository documentation is the canonical reference for project handoffs.

- **Next implementation sequence.** Establish a local Git baseline, define the comparison contract, add the supported Wine rerun, and verify both flows before starting the dashboard.
- **Comparison acceptance.** Compare the two completed Wine runs using their shared dataset and evaluation split. Explain when a score delta cannot be interpreted because the evaluation differs or required metadata is missing.
- **Rerun acceptance.** Use verified saved bytes and exact split rows, retrain through an entry point shipped with the project, record a new linked run, and report the outcome against a declared tolerance. Verify the original survives an API restart. Keep the held-out rows reserved for final evaluation.
- **Release work.** The dashboard, dedicated run log capture, second-machine installation, publishing, and academic comparison study remain open.

See the [development plan](development-plan.md) for stage scope and [contributor guide](../CONTRIBUTING.md) for the update workflow.

## History

| Checkpoint | Delivered | Evidence and limitations |
| --- | --- | --- |
| Stage 1 · Scope and architecture | Defined the CSV and scikit-learn workflow, local installation model, and incremental delivery plan. | [Development plan](development-plan.md), [foundation decision](decisions/001-local-foundation.md). Workflow friction remains a hypothesis to evaluate. |
| Stage 2 · Tracking foundation | Added workspace initialization, exact CSV snapshots, linked runs, metrics, and readback. | 15 tests passed at the checkpoint. The owner retrieved a completed run and verified one stored blob with no unreferenced blobs during the smoke test. [First-run guide](first-run.md) |
| Stage 3 · Real training | Added CSV profiles, artifacts, and a two-model Wine example using one dataset and split. | 17 tests passed at the checkpoint. The training test reloaded its own fitted models and recomputed validation macro-F1. A later read-only status check found two completed Wine runs in the owner's workspace. End-to-end retraining remains Stage 4. [Training guide](classification.md) |
| Documentation baseline · 2026-11-21 | Established the documentation index, maintenance rules, architecture, API reference, runbook, and evaluation protocol. | Verified local links and heading anchors across 12 Markdown files. Verified all 12 method and path pairs and their success codes against generated OpenAPI. [Repository index](../README.md) |

## Entry template

Add a dated entry with the checkpoint name, delivered behavior, links to affected references, verification commands and results, open limitations, and the next action. Include a commit or release reference when available. Keep private run IDs and datasets out of this log.
