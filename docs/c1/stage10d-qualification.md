# Stage 10D model-free evaluation handoff

Use the [roadmap](../development-plan.md#stage-10d-preparation--independent-model-free-evidence-qualification)
and [C3 freeze](c3-freeze.md) as the acceptance basis. The development
capture is exercised by `tests/test_intelligence_packet.py` on disposable
scientific fixtures. Those fixtures provide application evidence only.

## Reviewer-controlled run

1. Keep independent questions, source families and judgments outside this
   checkout and inaccessible to developers. Record reviewer identity, case
   selection and exclusions, ground-truth claim and refusal criteria, exact
   evidence IDs, permissible source projections, graded relevance and role
   sets. Freeze those records and the model-free candidate wheel, environment,
   fixture snapshot and configuration by digest. Obtain approval before scoring.
2. With the clean installed candidate, open the existing API in a disposable
   schema-5 workspace. Use `scripts.stage10d_capture.capture_case(client,
   request, authorize=...)` with a client bound to that workspace. Derive the
   authorization callback from the reviewer’s frozen permitted sources and
   projections before examining outputs. The helper submits one model-free
   packet with tracing off and checks exact, revision-bound citation reopening.
   Keep raw packets and audit results in a reviewer-controlled location.
3. Score explanations and forbidden assertions independently at claim level,
   including mixed supported and refused claims. Avoid scoring mixed packets
   with C3's single-factual-lane heuristic. Reuse `ranking_scores` from
   `scripts/c3_claim_scoring.py` for judged discovery and keep the C3
   denominators, complete-set ranks, matched context budgets and required-span
   accounting. Score context packing separately with the existing packer and
   frozen inputs. Record supported, failed, unmeasured and inapplicable outcomes
   by stratum. A capture or citation pass supplies no claim-level score.

No reviewer data has been collected or scored here. The frozen historical C3
results, including 0/3 explanations and 1/4 lexical complete sets, stand.

## Shortest remaining runtime qualification paths

- **Stage 9 physical reconnection (S9-001).** Seek approval for one synthetic
  disposable run on a controlled test host. Use `qualify_lab_candidate.py` and
  its physical observer. First verify installed identity and offline readiness.
  Arm the observer and require the physical transition after first streamed
  text. In that same run correlate the independent up bracket with guard
  detection, persisted partial output, tree exit, listener cleanup and
  reservation release. Include clock uncertainty in the historical ≤1 s,
  ≤3 s and ≤4 s bounds. Apply the existing compatibility and rollback gate
  once the measurement passes. Keep the run inconclusive if it ends early.
- **Native online egress (S9-002).** Keep the allowlist empty. Require a
  separately approved enforceable boundary covering native IPv4/IPv6, UDP,
  descendants and brokered DNS. Verify attribution, denial and restoration
  with synthetic data. Offline observation supplies no evidence of enforcement.
- **Embedding isolation and admission (AUD-009/S10-004).** Use an approved,
  already provisioned isolated host or guest, which the current inventory
  lacks. First prove least-privilege file access and native egress denial with
  inert synthetic inputs. Qualify authorized, bounded broker IPC and shared
  Studio admission under concurrent starts, timeout, cancellation and failure
  of the broker and supervisor. Verify reservation retention until process
  exit and cleanup after crash. Only then measure the pinned installed
  runtime against the existing capacity, latency and memory budgets. The prior
  process-control probe allowed an out-of-scope synthetic file read. Preserve
  that adverse result. [Existing containment assessment](c4-integration-decision.md)

## Stage 11 prerequisites

Complete Stage 9 then Stage 10 under the [roadmap](../development-plan.md#stage-11--llm-fine-tuning-studio-peft-proposed).
Prepare a separately reviewed plan that pins the intended hardware, base model,
tokenizer, dataset snapshots and split identities, recipe and adapter
provenance. Specify a standard LoRA comparison before considering QLoRA.
Qualify hardware, quantization and runtime together against an agreed resource
envelope. Define termination, recovery, artifact verification and safe loading
before authorizing an implementation. No training or package acquisition is
required for this planning step.
