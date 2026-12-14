# Stabilization batch protocol

Plan once per approved batch using the relevant issue records, the master
audit plan and the standing engineering policy in CONTRIBUTING.md. Preserve
original issue IDs, acceptance thresholds, and release and workspace
protections.

1. Establish applicable pre-edit baselines. Reuse measurements only when
   source identity, environment and workload still apply.
2. Reproduce confirmed defects with failing regressions before production
   changes. Run focused tests after each correction.
3. Make small, independently reversible local commits with explicit file
   staging.
4. Consolidate broader tests, offline packaging and installed qualification
   at the batch boundary. Qualify critical changes earlier when needed.
5. Benchmark affected paths only. Keep raw evidence in local ignored paths
   and report concise summaries, commit hashes and evidence links.

Continue autonomously within the approved scope. Stop for owner review on
public or database contract changes, scientific interpretation changes
outside scope, security or runtime changes, new dependencies, material
performance regressions, failed acceptance criteria, conflicting evidence,
owner workspace mutations or remote operations. Distinguish verified,
deferred and inconclusive results.
