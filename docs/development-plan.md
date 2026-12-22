# Development plan

## Final roadmap and scope freeze

The owner approved these eight objectives as the complete active development
scope, in priority order. The product serves students, individual developers
and a small user base, with the owner's laptop as the primary environment.

| Priority | Objective | First outcome |
| --- | --- | --- |
| 1 | Reliable dashboard access and one-click launch | Verified development dashboard, managed restart and recovery, and a Windows shortcut. [Implementation plan](objective-1-dashboard-launch.md) |
| 2 | Functional LLM Laboratory | Real inference under an explicitly approved execution profile, with recorded model identity, cancellation and evidence. |
| 3 | Regression support | One bounded numeric Ridge recipe, recorded validation predictions and compatible comparisons using bundled Diabetes data. |
| 4 | Generalized Model Playground | One additional qualified numerical export and evaluator, with parity against recorded predictions. |
| 5 | Clustering support | Owner accepted bounded K-Means after hands-on review within the implemented and qualified scope. Workspace Intelligence is next for planning. |
| 6 | Workspace Intelligence | Improve the existing Intelligence workflow within its evidence, authorization and independent evaluation contracts. |
| 7 | Standard LoRA fine-tuning | Establish one approved CPU or explicitly authorized alternative profile with reproducible training and verified adapters. |
| 8 | QLoRA fine-tuning | Qualify the device, quantization and evaluator against a Standard LoRA reference. |

Historical stage plans, audit findings, failed trials and acceptance evidence
remain below and in their linked records. The order above supersedes earlier
queue positions and estimates of the next milestone. Preserve existing
classification behavior and evidence. Additional features, general
stabilization, speculative optimization and architecture redesign are outside
this roadmap. Reopen LPAC, Batch 9B, Docker or comparable infrastructure work
only when a named objective requires it and no simpler suitable path exists.

## Standing product requirement — Offline-first operation

Core workflows must work without an internet connection after installation.
Users must also be able to browse and use the internet normally while running
supported local ML workflows. Tracking, dataset inspection, recorded analysis
and supported local execution must remain usable in both conditions.

External downloads and communication require explicit user authorization.
State the destination and purpose before initiating an external action. An
unavailable network or a declined action must leave independently supported
local workflows usable.

Local execution is preferred. If local hardware, runtime compatibility or
isolation cost makes a goal disproportionate on the owner's laptop, consider
a trusted local, hybrid or explicitly authorized remote profile. The user
must approve the destination, purpose and data sent for external operations.
Previously verified local functionality remains usable without remote access.

### Runtime gate applicability

Complete isolation is no longer a universal product requirement. Approve the
trust model and operational boundary for each new execution profile before
activation. Historical gate results retain their original disposition.

| Applies to | Required evidence |
| --- | --- |
| Every execution profile | Scientific validity, verified inputs and artifacts, accountable runtime identity, authorized data access, explicit consent for external transfers, reasonable resource and concurrency limits, reliable cancellation, and failure and recovery evidence. Show what cancellation can confirm for the chosen backend. |
| Trusted local | Verify the exact trusted runtime and allowed operations, sensible filesystem and credential exposure, and the means to honor the declared communication policy. Limit this profile to approved inputs and execution. |
| Restricted or untrusted | Require enforceable confinement of the process or container, descendants and brokers, with least-privilege access, native egress controls and containment evidence for the risk being tested. |
| Hybrid or remote | Keep local project state and artifact verification local. Before any transfer, document the recipient, payload, retention and deletion terms, authentication, cancellation and returned artifact validation. Declining transfer must preserve the supported local workflow. |

S9-001 remains open for the existing offline physical-reconnection profile,
including the 1/3/4-second thresholds and single-attempt restriction.
S9-002 remains open for the existing restricted native online profile.
The failed enabled-but-disconnected preflight stays adverse evidence.
Neither gate is marked passed by this policy decision. A different
Laboratory profile requires a separate, approved qualification proposal
that names the preserved, replaced and inapplicable controls before
execution or activation. Apply the same rule to applicable AUD-009 and
fine-tuning gates. See [Runtime freeze and historical gates](runtime-freeze.md).
The single Stage 9 trial stopped before runtime startup after 119 preflight
samples rejected a default route. See the tracked
[retained-route investigation](c1/runtime-qualification-resumption.md) for
the procedure and earlier qualification context.

## Stage 1 — Define the first release

Status: initial planning baseline complete.

### Goal

Help a student answer three questions about a trained model.

- Which exact data and settings produced it?
- Can its results be compared fairly with another run?
- Can a supported experiment be repeated successfully?

The academic hypothesis is that a focused local workflow reduces the effort and mistakes involved in answering these questions. This requires evaluation against an existing workflow. Existing tools already support many related capabilities, so feature absence must be verified before claiming a gap.

### First release scope

- Initialize a local workspace.
- Import a CSV and preserve an immutable snapshot of its bytes.
- Show basic dataset statistics, with documented parsing options and limits.
- Record experiments and runs through a Python SDK and CLI.
- Track parameters, metrics, logs, and output files, including a model.
- Connect a run to its exact dataset version and its output model.
- Compare runs and flag different evaluation conditions.
- Repeat a documented scikit-learn example and report whether results match within declared tolerances.
- Browse datasets, runs, provenance, and comparisons in a local dashboard.

Later releases may add AI explanations, automated experiments, LLM fine-tuning tracking, shared workspaces, and remote storage. Scheduling those features depends on completing and evaluating the first release.

### Working technical decisions

| Part | Initial choice | Reason |
| --- | --- | --- |
| Backend | Python and FastAPI | Keeps the ML integration and application logic in Python. |
| Metadata | SQLite with migrations | Runs locally without a separate database installation. PostgreSQL compatibility can be evaluated later. |
| Files | Local filesystem with SHA-256 digests | Preserves exact bytes and allows identical content to share storage. |
| Frontend | React and TypeScript, built and bundled for users | Provides a browser dashboard without requiring users to run frontend development tools. |
| Training | User's Python process | Uses the user's environment and hardware. |
| Write ownership | Local API owns database and managed-file writes | Keeps storage rules in one place. |

Start as one Python application with clear modules for datasets, runs, storage, API, SDK, and CLI. Add the frontend after the core workflow works. Split modules into separate packages only when a concrete need appears.

The local API will bind to 127.0.0.1. Source code, dependency versions, random seeds, and exact split information will form part of the reproduction record. Recording a seed alone does not guarantee identical results across machines.

## Stage 2 — Build the first vertical slice

Status: implemented. Fifteen tests cover the first flow, installed CLI, API restart, logical version history, retry behavior, invalid input, failed writes, concurrent retries, and corrupt content. See the first-run guide for current limits.

A vertical slice is one small user action carried through all the necessary layers. Here it means saving real data and connecting it to a real run record.

### User flow

1. Initialize a workspace.
2. Start the local API.
3. Import a small CSV through the CLI.
4. Copy its bytes into managed storage and calculate SHA-256.
5. Create a dataset version pointing to that stored content.
6. Create a run linked to the dataset version.
7. Record one parameter and one metric through the SDK.
8. Complete the run and inspect its dataset provenance through the CLI.

### Terms

- A dataset is a named collection, such as a customer churn dataset.
- A dataset version is a historical record of specific content and parsing settings.
- A digest is a fingerprint calculated from file bytes. Changed bytes produce a different fingerprint with overwhelming probability.
- An experiment groups related training attempts.
- A run is one attempt, with its own settings, results, and status.
- An artifact is an output file, such as a model or chart.
- Provenance records where a result came from.

### Acceptance checks

- A restart preserves the completed run and dataset version.
- Changing or removing the source CSV leaves the stored snapshot intact.
- Two explicit logical versions with identical bytes can reference one stored blob.
- Retrying the same import operation does not accidentally create duplicate version records.
- A run identifies its exact dataset version and digest.
- Invalid identifiers and invalid status changes produce understandable errors.
- A failed file copy cannot publish a usable dataset version.
- A failed metadata commit may leave an unreferenced blob, which is detectable and safe to recover later.
- Critical storage and run behavior has integration tests using temporary files and SQLite.

### Storage rules

Publish the complete file before committing metadata that references it. Temporary and final files share a filesystem so storage can publish the bytes with an atomic hard link. See the [architecture](architecture.md) for the implementation.

The database and filesystem cannot share one atomic transaction. Recovery behavior is therefore part of this stage's design and tests.

## Stage 3 — Track a real ML experiment

Implemented and tested with the [Wine classification example](classification.md).

Build a small scikit-learn classification example with two baseline models. Record the exact split, preprocessing, parameters, metrics, environment, and fitted model pipeline. Fit preprocessing on training data only.

Completion means a saved model can be traced back to its dataset, split, pipeline configuration, and run. Basic CSV profiling belongs in this stage.

## Stage 4 — Compare and repeat experiments

Implemented and verified for the two supported Wine pipelines. See the [usage guide](comparison-and-rerun.md) and [checkpoint results](checkpoints.md).

Add a structured reproduction manifest and a supported local rerun command. Each rerun creates a new linked run. Compare dataset and split identity, metric meaning, code, and environment before interpreting score differences.

Completion means the supported example can be repeated with a documented result tolerance. Missing prerequisites and mismatches must be visible.

## Stage 5 — Build the dashboard

Delivered a bundled local dashboard for discovering runs, tracing models and datasets, checking column quality, comparing results and rerunning a supported Wine model. The Help center and rule-based Q&A link back to evidence from the current workspace. See the [dashboard guide](dashboard.md) and [checkpoint evidence](checkpoints.md).

The dashboard extension adds optional score comparisons, measured training history, CSV histograms, a selectable lineage map, keyboard search and saved display preferences. [Scientific charts](scientific-charts.md)

Acceptance includes reading older tracking-only runs, displaying reasons for incompatible comparisons, withholding misleading deltas, creating and tracing a real child run, and exercising the installed wheel at desktop and mobile widths.

### Run identity and evidence handoff

The dashboard now uses stable generated labels, shows parentage separately from execution and verification status, and lets users choose recorded metrics per workspace. The release content can use schema 5 and the existing rc5 migration history. For local review and packaging, allow half a day to inspect the screenshots, run verification and test a clean wheel install. Independent Windows installation and the student pilot are separate evaluation tasks. Their schedule depends on tester availability.

Later releases can add user-authored names, renaming, durable sequence numbers, a persistent reproduction index, and metric sorting once metric definitions and missing-value behavior have a documented contract.

## Stage 6 — Release and evaluate

The first Stage 6 checkpoint delivers dedicated run logs through the SDK, CLI and browser, including recovery of a real failed fit. A local release candidate is available for installation testing. Next, test on a second machine and run the participant pilot before finalizing the release and academic report. [Run log guide](run-logs.md)

Measure time to first run, correctness and time when tracing model provenance, successful supported reruns, comparison warnings, logging overhead, and storage usage. Pilot the tasks before setting numeric targets. Compare the same tasks with at least one documented existing-tool workflow and report the participant count and limitations.

Completion means another student can install, use, and evaluate the documented workflow without access to the developer's machine.

## Stage 7 — Model Observatory

Start with validation prediction evidence for the two supported Wine recipes, including new supported reruns. The [artifact contract](decisions/005-validation-predictions.md) keeps rc6 records readable and reserves the held-out test partition. The development branch adds a read-only prediction explorer in Stage 7.2. The checkpoint requires a safety audit, regressions, archived compatibility verification and documented acceptance results. Subsequent milestones follow the same gates. Stage 7.3 adds read-only paired validation evidence to aggregate comparisons. Local inference, explanations and a read-only model catalog require separate approval.

## Historical later-stage plans

- **Stage 8 — Training Studio.** Live measurements and configurable local training.
- **Stage 9 — LLM Laboratory, stopped before activation.** Retain the candidate,
  qualification harness and evidence. Physical reconnection remains unresolved
  and native online isolation unqualified. [Resumption gates](checkpoints.md#stage-9-stopping-checkpoint).
- **Stage 10 — Workspace Intelligence.** Packages A and B deliver structured
  answers, local keyword search and revision-bound evidence. The disposable
  candidate was activated for owner review. C2 adds an internal vector sidecar
  and a bounded relationship pilot, with disposable qualification only.
  Production semantic retrieval requires enforceable filesystem and egress
  boundaries and shared Training Studio admission. C3, generated answers,
  production embedding runtime selection and analyst execution require
  separate approval. The owner accepted the C2 internal scope. C3's
  internal orchestration, evidence packets and context packing completed
  the locked comparison within the recorded scope. The focused scientific
  implementation correction is accepted and independent explanation
  qualification remains open. C4 option C now has a model-free installed
  candidate awaiting owner review. [C2 contracts](c1/c2-contract.md) ·
  [C3 locked qualification](c1/c3-heldout-results.md) ·
  [C4 decision](c1/c4-integration-decision.md) · [C4 results](c1/c4-results.md)

### Stage 10D preparation — Independent model-free evidence qualification

Under the earlier stage ordering, Stage 10D was the next unfinished
development milestone. The accepted B1
regressions and disposable model-free qualification provide implementation
evidence. AUD-010 requires a separate independent claim-level evaluation.
Prepare that evaluation offline using the existing Intelligence packet and
citation reopening paths and a disposable schema-5 workspace.

- Have an independent reviewer author or select fresh, disjoint source
  families and adjudicate cases before seeing results. Cover population and
  split explanations, unsupported retraining claims, mixed supported and
  refused claims, and discovery that requires multiple complementary records.
  Record the source of each judgment and the reason for exclusions.
- For each case, record expected claims, refusals and uncertainty, required
  evidence roles and citation identities, and which outcomes count toward each
  denominator. Pin the judgments, fixtures, clean installed candidate and
  configuration before an owner-approved scoring run. Carry forward the
  existing clarification, abstention, authorization and context-fit gates.
  Apply the [C3 scoring protocol](c1/c3-freeze.md) and report explanations,
  complete evidence sets and retrieval quality separately.
- Use structured and lexical execution only. Keep the prior frozen holdout
  and historical adverse results intact. Report supported, failed, unmeasured
  and inapplicable cases separately. The independent set and scoring remain
  pending reviewer sign-off. AUD-009 and the Stage 9 gates still block runtime
  work that needs embedding or generation.

### Stage 11 — LLM Fine-Tuning Studio (PEFT, proposed)

Stage 11A is approved as a disabled-by-default, non-executing planning preview
in an isolated development/test entry. It can be tested before Stage 9 or 10
activation and supplies no runtime or deployment authority. It adds no public
API, persisted workspace state, migration, or released static assets.
The first Stage 11B checkpoint is approved for fixture-only development before
Stage 9 and Stage 10 activation. Scope is versioned identities and receipts,
synthetic adapter metadata, and in-process mocked lifecycle and evaluation.
It adds no subprocess execution, model or tokenizer loading, runtime integration,
production API, migration, dependency or dashboard change. Complete Stage 9,
then Stage 10 before Stage 11B execution or Stage 11C. Those packages require
separate implementation review and owner approval. Extend Training Studio and the
Model Registry with task-aware contracts that can support different
model families and qualified training backends.

- Prefer QLoRA for memory-efficient fine-tuning after qualifying the
  hardware, quantization and runtime together. Retain standard LoRA
  with frozen base weights as the reference implementation and as the
  fallback when QLoRA cannot be qualified.
- Version instruction-training data and preserve split membership. Record
  the base model, tokenizer, recipe, environment and adapter identities.
- Derive trainable parameter counts from the configured model. Record
  actual training and validation loss, with measured CPU, GPU and memory
  usage where supported. Define cancellation, checkpoint validation and
  recovery before enabling execution.
- Register adapters with explicit base-model compatibility. Qualify each
  inference export path independently, then compare the base and tuned
  models on identical held-out inputs under a fixed evaluation protocol.
- Evaluate optional PyTorch, Transformers, Hugging Face PEFT and
  Safetensors dependencies in a separate bounded training environment.
  Existing Laboratory inference stays separate from this training stack.

See the [Stage 11 architecture and acceptance gates](stage11-architecture.md)
and the [Stage 11B checkpoint plan](stage11b-implementation-plan.md).

## Time planning

The earlier 100–150 hour estimate is an optimistic planning range for a tightly constrained release. Reserve an additional 30–50% for learning, packaging, debugging, and revision. The calendar depends on available weekly hours. Update the estimate after Stage 2 using actual time spent.

## Stage review

At the end of each stage, use the [contributor checklist](../CONTRIBUTING.md#closing-a-checkpoint) and update the [checkpoint log](checkpoints.md).

Apply the [standing engineering and optimization policy](../CONTRIBUTING.md#standing-engineering-and-optimization-policy) throughout the roadmap. Reproduce defects and write focused failing regressions before fixes. Freeze relevant benchmark acceptance criteria before implementation, then measure and attribute bottlenecks before optimizing. Preserve existing safety, scientific, compatibility and resource budgets. A significant checkpoint advances only after documented verification and resolution of mandatory failures.
