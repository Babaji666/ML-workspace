# Stage 11B standard LoRA implementation plan

Assessment baseline `6d8f2d952e63da417797393c372f42abdef5c51c`. The
[roadmap](development-plan.md#stage-11--llm-fine-tuning-studio-peft-proposed)
and [Stage 11 architecture](stage11-architecture.md) remain in force. This
plan submits an amendment for review. It carries no execution authority.

## Host and candidate profile

Read-only inspection confirmed Windows 11 Home build 26300, AMD Ryzen AI 7
350 (8 cores, 16 logical processors), 23.29 GiB physical RAM and Radeon 860M
driver `32.0.22024.3004`. The existing Python 3.12.10 environment listed no
PyTorch, Transformers, PEFT, Accelerate or Safetensors. The existing AMD SMI
utility failed enumeration with `Error LoadLibraryA`. No CUDA or ROCm tools
were found on PATH. AMD's Windows Ryzen matrix did not list this exact APU.
Windows CPU PyTorch is a candidate platform. Neither that distribution nor
any training speed, memory envelope or device execution was tested here.
[AMD Windows matrix](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/windows/windows_compatibility.html) ·
[PyTorch platform selection](https://pytorch.org/get-started/locally/)

Start qualification with a pinned small decoder architecture on CPU in FP32,
frozen base, rank 4, two approved dense projections, one sequence per
microbatch, accumulation 1, sequence cap 128, four worker threads and a
two-step synthetic lifecycle trial. Select the exact model and upper parameter
bound after reviewing licensing, manifest and resource headroom. For example,
50 million FP32 base scalars account for about 191 MiB of tensor payload alone.
Propose a 4 GiB whole-worker-tree private-commit cap and 120-second wall cap
for the first trial, subject to owner review and demonstrated fail-closed
enforcement. Measure peak commit and scratch separately. Fail admission if
the approved envelope or host headroom cannot be established. No automatic
CPU/GPU fallback. Device probing, driver changes and packages require separate
approval. Keep GPU disabled on this host until exact backward, optimizer,
device memory and lifecycle evidence exists for an approved stack.

## Contract review and implementation sequence

1. **Fixture contracts.** Introduce versioned, strict `plan`, `job`, `adapter`
   and `evaluation` records with bounded canonical JSON and SHA-256 references.
   Bind dataset byte digest, normalization and split version, ordered member
   IDs, split seed and receipt. Pin base revision, architecture, config and
   each weight shard digest/size, tokenizer vocabulary and config, special
   tokens and rendered template. Resolve modules by exact name and layout,
   count distinct adapter tensors, and bind seed, ordering, masks, truncation
   policy, precision, optimizer, schedule, limits and backend build. Share
   explicit golden vectors with 11A for NFC, exact field handling, UTF-16 ID
   ordering, alias counts and source-bound receipts. Freeze serialization
   vectors before introducing any Python encoder. Treat browser counts as
   estimates and verify actual trainable tensors in the fitted worker later.
   Candidate files are isolated `tests/finetune/` and `scripts/finetune_qualification/`
   with no application imports from production entry points.
2. **Reservation and worker.** Design one host execution authority for the
   approved CPU slot, including competing Studio and Lab processes and
   relevant workspaces. Current `studio_runs.py` and `llm_records.py` use
   schema-5 `BEGIN IMMEDIATE` and reciprocal checks in the same database.
   `.studio.lock` and `.lab.lock` scope ownership to a workspace. Reuse these
   transaction patterns. Require a fault-tested cross-workspace broker before
   production integration. Accept a durable lease before spawn with operation
   ID, plan digest and owner/process identity using creation time as well as
   PID. Bind launch before any training work starts. Authenticate the bounded
   versioned IPC channel and constrain sequence numbers, frame size, total
   output and deadlines. Acquire the OS process-tree and memory limits first.
   Worker takes verified immutable inputs and bounded scratch. Deny host data,
   credentials and egress through a separately proved OS boundary. Reject
   publication on cancellation, terminate only the owned tree if necessary,
   and keep the lease on unconfirmed exit. Define the completed-publication
   transaction as the cancellation cutover. Reconcile leases and interrupted
   attempts by owner identity and confirmed tree exit after restart. The
   first supported checkpoint recovery preserves verified tensor-only snapshots
   and explicitly restarts from scratch. Optimizer or RNG restoration needs
   a separate format and replay qualification.
3. **Evidence and adapters.** Record real optimizer step, monotonic elapsed
   time, train/validation summed response-token negative log likelihood and
   denominators with masks and no held-out rows. Record utilization sample
   window and provenance, peak process-tree commit, scratch bytes and, on a
   qualified GPU, backend allocated/reserved bytes separately from OS host
   commit. Mark unavailable metrics as unavailable. Preserve cancellation and
   failed attempts without publishing a valid adapter. Start with Safetensors
   as a candidate, bound header, keys, ranks, sizes, dtypes, offsets, shards
   and adapter shapes, and reject symlinks, unexpected files, pickle/custom code
   and digest or base mismatches. Validate bytes actually passed to the loader.
   Never publish temporary checkpoints as completed adapters. Use versioned
   evidence, `metric-history.json` where the current contract fits, and
   digest-addressed artifacts. Legacy Registry selects completed `model.pkl`
   entries. Introduce a separately approved metadata-only adapter projection
   with exact authorized reopening and no implicit inspection or loading.
4. **Persistence, evaluation and qualification.** Prefer existing run, parameter,
   metric and artifact tables for typed receipts and atomic publication. Review
   structured JSONL ingestion and discovery first, because `runs` requires a
   dataset version and existing public dataset paths assume CSV. Prove safe
   filtering, scope, no extra listing blob reads, recovery and phase mapping
   before schema-5 sign-off. If those invariants require a migration, submit it
   separately. Review any added endpoint and capability shape before mounting
   it. Freeze reviewer-owned exact held-out inputs, tokenization, response mask,
   model identities and ordering before scoring. Primary outcome is the paired
   base→adapter response-token cross-entropy difference using identical
   targets, valid denominators and without generation. Retain per-case sums,
   denominators, failures and paired uncertainty at example-group level. Set
   reproducibility and quality criteria before the run. Runtime or quality
   failure withholds a positive comparison. Keep independent evaluation inputs
   out of model selection and checkpoint choice.

## Acceptance by checkpoint

| Checkpoint | Evidence required |
| --- | --- |
| Fixture-only development, after amendment approval | Before-edit 11A baseline and passing golden vectors for split, config, receipt and adapter identity. Reject truncated or duplicate frames, path and digest mismatch, missing telemetry reason and incomplete paired results. Mock contention and duplicate operation/replay, cancellation at publication, lease retention when exit is uncertain, and restart recovery with inert fixtures. No changes to public OpenAPI, database schema, dependency lock, shipped assets or runtime calls. |
| Disposable CPU execution, separately approved | Exact environment, software advisories, license, model and host identity. Demonstrated OS-bound input isolation, egress denial, durable bidirectional admission, owned-tree shutdown and cleanup. Two-step control produces finite masked losses, actual adapter-only gradients and verified tensor counts; reject non-finite loss, wrong tensors and over-limit requests. Qualify repeatability, failure injection and adapter load before paired held-out scoring. Sample actual CPU, process-tree commit, wall time and scratch against the frozen envelope. |
| Installed candidate and activation | Consolidate compatibility, schema and rollback tests, old API and released-dashboard parity, metadata-only Registry and security/advisory checks. Pin clean wheel, worker profile and reviewed environment. Report unmeasured or adverse outcomes. Obtain separate owner approval for activation. |

Reuse the 11A focused fixture and byte-identical production baseline for
unchanged scope. Use existing supervisor fault-injection patterns as design
references rather than marking PEFT qualified. No installed PEFT candidate
exists to test yet. Stage 11C remains outside this package.

## Dependency decision and proposed roadmap amendment

The retained Windows routes and S9-001 physical reconnection gate constrain
Lab offline activation. S9-002 remains a separate online egress gate. A CPU
LoRA worker does not need Laboratory generation, semantic embeddings or
Stage 10D independent explanation scores to compute supervised loss. It
does need enforceable native egress and filesystem containment, owned-tree
recovery and durable resource admission, the control classes still open
under AUD-009. The prior out-of-scope file read excludes reusing Job Objects
as the security boundary. The current roadmap remains stricter than this
technical dependency analysis and still governs 11B execution.

> With explicit owner approval, allow a fixture-only first checkpoint of
> Stage 11B before Stage 9 and Stage 10 activation. Scope it to versioned
> identities and receipts, synthetic adapter manifest verification and an
> in-process mocked lifecycle and admission harness using disposable fixtures.
> Do not add an execution backend, launch a worker subprocess, load tensors
> or models, add dependencies, mount routes, change schema or integrate the
> dashboard. Retain the existing stage order and separate approval for any
> actual training, device probe, installed execution or activation.

## Self-review and disposition

Design-document self-review only. Initial → revised scores were architecture
8→9, scientific integrity 8→9, security 7→8, recovery 7→8, compatibility
8→9 and reproducibility 8→9, weighted **7.58→8.58/10** over 60 of 95 applicable
weight points. The revision separated workspace transactions from device
admission, added token denominators and golden vectors, specified the
cancellation cutover and tracked the JSONL/CSV persistence conflict. Security
and recovery remain below target because no boundary, broker implementation
or lifecycle evidence exists. Functional implementation, tests and performance
were unmeasured. UX was outside scope. No mandatory gate is waived by the
score. Host evidence is in `.cache/stage11b-assessment/`. A reviewed revert
of the documentation commit removes this proposal without runtime effects.
