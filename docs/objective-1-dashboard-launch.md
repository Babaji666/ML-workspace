# Objective 1 implementation plan

Make the verified owner development dashboard reliably available at
`127.0.0.1:8010` from a Windows desktop shortcut. Use the existing
PowerShell launcher and installed wheel slots. Keep RC6 on port 8000,
the C4 rollback slot, frozen references and the owner workspace protected.

1. **Reproduce and resolve the managed shutdown blocker in disposable
   scope.** Use the existing reset probe and rehearsal evidence. Verify
   the listener, process exit, workspace lock release and launch-record
   cleanup under normal stop and a deterministic connection-reset case.
   Investigate the smallest supported runtime or server adjustment that
   handles the failure while preserving ownership checks and time limits.
   Keep the current gate and stop if the failing path remains unresolved.
2. **Verify the candidate and backup.** Pin the current approved application
   candidate by wheel digest, embedded commit, package bytes and assets.
   Inspect the current owner launch record. Recover only a proven stale
   record through the managed launcher. Back up and verify the owner
   database and artifacts under the existing workspace locks. Rehearse
   startup, healthy serving, shutdown, restart and rollback on a disposable
   copy. Require schema 5, matching stored identities, healthy storage and
   the existing capability refusals.
3. **Install the one-click path.** Use a small PowerShell wrapper behind
   the Windows shortcut. Reuse only the matching healthy managed instance.
   When stopped, use managed Start with the pinned slot. Open the default
   browser only after verifying the listener owner, installed build and
   health. Surface clear errors for occupied ports, unexpected builds and
   uncertain launch records. Keep recovery and refresh explicit operator
   actions.
4. **Verify the owner launch and rollback.** Check a fresh launch and
   repeated shortcut launches with the same listener PID. Verify the live
   build, assets, health and representative recorded Studio workflow.
   Preserve the previous slot for a managed rollback. Restore workspace
   data only if evidence calls for it and the owner separately approves
   overwriting current records.

Objective 1 met its development acceptance criteria at `80759b2`. The
desktop shortcut opened the verified `e685567` dashboard on port 8010,
and a repeated launch reused the same server. Disposable shutdown and C4
rollback checks passed. See the [owner launcher checkpoint](owner-review.md#objective-1-checkpoint--2026-12-21)
for access, backup, limitations and rollback. The [installed usability
checkpoint](studio-results-usability.md) records the application evidence.
