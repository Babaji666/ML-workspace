# Final native diagnostic protocol

Baseline 056d714. Thirty-minute execution limit. Keep every adverse result.
Use three matched ordinary and LPAC samples per mode and three ordinary
uncapped controls. Eight CPU threads run for ten seconds after a common
release. Measure actual elapsed and process CPU deltas independently of Job
CPU accounting. Both capped estimates must stay within 27% on this 16
logical CPU host with the 25% hard cap. Demand must exceed 27%.

Run 64 MiB process-only and aggregate-only cases separately. Observe private
commit immediately after a successful 32 MiB committed allocation, after
touching it, and before and after a rejected 128 MiB request while the small
allocation is still held. Observe Job current commit where available and
peak independently. A reported peak above 64 MiB still fails its criterion.
Distinguish current commit, rejected accounting and unobserved transients.

Use only process-scoped Windows operations on the staged Python DLL,
its named dependencies and the two existing catalog keys. Compare executable
image mapping, loader resolution and Winsock enumeration across tokens.
No system-wide traces or privilege changes. Repeat matched Python attempts
if needed. Use local witnesses only.

Admission tests retain ambiguous reservations. Test a separate durable
ledger witness against rollback, lost handles, wrong creation timestamps,
controller loss and interrupted publication. Reboot remains out of scope.

