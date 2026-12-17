---
name: mlw-engineering-review
description: Plan, implement, and review significant ML Workspace changes and qualification checkpoints. Use for application behavior, scientific evidence, storage, runtime, UI, performance, and release changes.
---

# ML Workspace engineering review

Use [CONTRIBUTING.md](../../../CONTRIBUTING.md) for standing engineering policy, commands, and qualification by change type. Use [the stabilization protocol](../../../docs/stabilization-protocol.md) for stabilization batches and [the development plan](../../../docs/development-plan.md) for stage boundaries. Read the relevant API, architecture, decision, issue, and checkpoint sections on demand.

## Workflow

1. Inspect the implementation, existing tests, dependencies, and contracts. Map failure modes, trust boundaries, and affected entry points. Freeze measurable acceptance criteria and any applicable baseline before editing.
2. Reproduce confirmed defects with a failing regression. Keep the failure evidence. Make the smallest complete change, then run focused checks through normal entry points with disposable fixtures.
3. Review the full diff and evidence against the original requirements. Challenge the implementation assumptions and misleading success states. Use negative and boundary tests, failure injection, and adversarial fixtures where the risks warrant them. Fix material deficiencies in scope and rerun affected checks.
4. At the checkpoint, consolidate applicable compatibility and installed-candidate qualification. Record source and environment identity, evidence paths, raw measurements, skipped or failed gates, and reviewed rollback steps. Reuse evidence only when the source, environment, and workload apply.

## Choose verification by risk

- **Design and contracts:** Check ownership, module boundaries, maintainability, normal callers, API schemas and error semantics, fresh and historical databases, atomicity, concurrent retries, cancellation, and recovery.
- **Science and ML:** Verify formulas, units, metric definitions, split membership, reproducibility, artifact provenance, and withheld claims. Keep independent holdouts separate and inaccessible during development. Preserve exact citations and existing scientific refusals.
- **Security and runtime:** Check authorization, validation, workspace and filesystem isolation, artifact paths and digests, safe model loading, process ownership, egress and resource limits. Test with synthetic inputs and disposable workspaces. A digest verifies identity, and model loading also requires a qualified safe format.
- **Performance:** Measure the affected CPU, GPU, memory, I/O, SQLite, or latency path against a matched baseline when relevant. Attribute the bottleneck before optimizing. Retain existing budgets.
- **UI and release:** Check responsive behavior, keyboard and focus, accessible names, contrast, and missing or stale evidence. For release changes verify dependency advisories separately from dependency consistency, check packaging provenance, and rehearse installed compatibility and rollback.

Use the tools already available. Prefer pytest, Ruff, TypeScript, Prettier, Playwright, SQLite, PowerShell, Git, and the existing packaging commands as applicable. Report missing tools and resulting coverage gaps. Keep detailed evidence in local ignored paths. Consolidate expensive checks and reuse fixtures. Avoid redundant builds, reviews, or agents.

## Score the checkpoint

Score each applicable, measured dimension from 0 to 10 and give the supporting evidence. Use these weights.

| Dimension | Weight |
| --- | ---: |
| Functional correctness | 20% |
| Scientific integrity | 15% |
| Security and isolation | 15% |
| Reliability and recovery | 10% |
| Testing | 10% |
| Architecture and maintainability | 10% |
| Performance | 5% |
| Compatibility | 5% |
| UX and accessibility | 5% |
| Documentation and reproducibility | 5% |

Compute the weighted score over measured, applicable weights. Report coverage as measured weight divided by applicable weight, and list unmeasured and inapplicable dimensions separately with reasons. Report no score when no dimension is measured. Record the initial assessment, evidence and correction for each deduction, improvements, revised score, remaining risks, readiness decision, and next roadmap action. Target at least 9/10 in each applicable verified dimension. Preserve the initial assessment when revising. Label self-review as such.

Continue autonomously within scope. Stop for material security or scientific conflicts, failed mandatory gates, incompatible contracts, new dependencies, architecture changes requiring approval, unsafe activation, or unauthorized owner workspace changes. Preserve frozen refs, owner data, current schema and capability gates. Never install or download without approval, weaken tests, change thresholds to obtain a pass, or conceal failed checks. Mandatory gates override scores and block advancement or activation when unmet.
