# Project checkpoints

## Current handoff

Stages 1–4 are complete. The CLI and SDK support local tracking, run comparison and verified retraining of the two Wine baselines. Repository documentation is the canonical reference for project handoffs.

- **Next implementation sequence.** Stage 5 starts with paginated run and dataset lists, then a bundled local browser view that opens a run and shows its dataset, artifacts and parent. Reuse the comparison API for the side-by-side view.
- **Release work.** The dashboard, dedicated run log capture, second-machine installation, publishing, and academic comparison study remain open.

See the [development plan](development-plan.md) for stage scope and [contributor guide](../CONTRIBUTING.md) for the update workflow.

## History

| Checkpoint | Delivered | Evidence and limitations |
| --- | --- | --- |
| Stage 1 · Scope and architecture | Defined the CSV and scikit-learn workflow, local installation model, and incremental delivery plan. | [Development plan](development-plan.md), [foundation decision](decisions/001-local-foundation.md). Workflow friction remains a hypothesis to evaluate. |
| Stage 2 · Tracking foundation | Added workspace initialization, exact CSV snapshots, linked runs, metrics, and readback. | 15 tests passed at the checkpoint. The owner retrieved a completed run and verified one stored blob with no unreferenced blobs during the smoke test. [First-run guide](first-run.md) |
| Stage 3 · Real training | Added CSV profiles, artifacts, and a two-model Wine example using one dataset and split. | 17 tests passed at the checkpoint. The training test reloaded its own fitted models and recomputed validation macro-F1. A later read-only status check found two completed Wine runs in the owner's workspace. End-to-end retraining remains Stage 4. [Training guide](classification.md) |
| Documentation baseline · 2026-11-21 | Established the documentation index, maintenance rules, architecture, API reference, runbook, and evaluation protocol. | Verified local links and heading anchors across 12 Markdown files. Verified all 12 method and path pairs and their success codes against generated OpenAPI. [Repository index](../README.md) |

### Stage 4 · 2026-11-21

Established the local Git baseline at `6f29b48`. Added CLI and SDK comparison, a local rerun command, and a SQLite migration for parent run IDs. [Usage guide](comparison-and-rerun.md) and [decision record](decisions/002-supported-reruns.md).

- The full pytest suite passed 24 tests with one existing Starlette deprecation warning. CLI tests restarted the API before retraining both classifiers, checked the original records, and detected a deliberately altered accuracy score. Regression tests cover changed or overlapping splits, different targets, incomplete evaluation metadata, dependency preflight and invalid parent links.
- On a temporary copy of the owner's existing workspace, both original Wine runs reproduced validation accuracy and macro-F1 with absolute error 0. The tree classified three fewer validation rows correctly than logistic regression. The copy passed storage verification with 12 blobs and zero orphans.
- Ruff lint and formatting checks passed. Local link targets resolved across 14 Markdown files, and all 13 documented HTTP operations matched the generated OpenAPI paths and methods.
- Verification applies to these two CPU recipes on this setup. The dashboard, release and independent evaluation remain future stages.

## Adding the next entry

Add a dated entry with the checkpoint name, delivered behavior, links to affected references, verification commands and results, open limitations, and the next action. Include a commit or release reference when available. Keep private run IDs and datasets out of this log.
