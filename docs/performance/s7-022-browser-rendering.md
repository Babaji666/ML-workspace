# S7-022 · Bounded Dataset Inspector rendering

Accepted scope is the browser rendering slice from ca840ba. Implementation
af45c1088201bd612f6b4b99a66ea65cd0e484f7. The profile table pages the filtered
results at 50 rows and adds name search on wide datasets. Search and filter
changes reset to the first page. The numeric picker pages 49 matches and retains
the currently plotted column when outside the page, up to 50 options. Search
and paging do not select a different column or trigger a histogram. Long labels
fit inside the narrow control while preserving the exact option value.
No API, storage, scientific computation or backend profiling changes.

## Installed laptop measurements

Same existing dependency environment and installed base wheel from Batch 7A.
Synthetic disposable profiles with 13, 256 and 16,000 columns, both 1440 px and
360 px Chromium. Three samples per cell and arm, followed by one baseline and
candidate control repeat. First row is from navigation to visible table row.
Picker time is disclosure to visible select. These are browser wall times with
local API and test overhead. Heap is sampled before disclosure without forced
GC. Runs were sequential blocks, with some baseline overlap from other checks.
Treat timing as indicative. The bounded DOM and request counts are deterministic.

| Viewport | Columns | First row ms, old → new | Picker ms, old → new | Nodes after picker, old → new |
| --- | ---: | ---: | ---: | ---: |
| 1440 | 13 | 180 → 195 | 391 → 391 | 937 → 938 |
| 1440 | 256 | 346 → 206 | 433 → 410 | 7,498 → 1,981 |
| 1440 | 16,000 | 3,964 → 483 | 3,132 → 378 | 432,563 → 1,981 |
| 360 | 13 | 172 → 171 | 374 → 381 | 939 → 940 |
| 360 | 256 | 276 → 201 | 504 → 391 | 7,500 → 1,983 |
| 360 | 16,000 | 5,757 → 458 | 4,011 → 374 | 432,569 → 1,983 |

The single control repeat preserved the wide improvement in both viewports.
One ordinary mobile candidate sample took 373 ms to the first row compared
with 181 ms for its baseline, despite near-identical medians in the main
blocks. No strict small-workload latency parity is claimed. Before chart
disclosure, wide sampled heap fell from 64.52 to 6.08 MB on desktop and
106.55 to 6.19 MB on mobile. This is neither peak memory nor a retention soak.

Wide mounted rows and numeric options fell from 16,000 each to 50 and 49
on the initial page. The selected option can occupy the 50th slot. Requests
per benchmark were one full profile and one histogram after disclosure.
Profile transfer remains 2,096,186 bytes at 16,000 columns. S7-022 is
**partially addressed**. The zero-full-profile requirement, bounded transfer,
other full-profile consumers and broader human/browser qualification remain
open. Backend performance and release gates retain their prior dispositions.

## Verification and review

The installed baseline red test reproduced 256 mounted rows against the
50-row assertion. The initial wider red run also had a label locator mismatch
and a timeout while recording the oversized view. Final installed verification
recorded seven focused Chromium passes across two fixtures and 13 Python
passes, including profile, histogram, API and packaged dashboard checks.
An initial chart test used a fixture without its fixed run ID and failed to
open a dataset. Rerun with the existing Batch 5 chart fixture passed.
The new test covers first/last pages, search and filter reset, keyboard and
narrow layout, Unicode and long names, exact values, fingerprint and exact
histogram selection. It asserts that search does not request a histogram.

Clean archive sdist and offline wheel from af45c108. Wheel SHA-256
7e66984d280db03081d17c19e29e90907999fcef09d4229aca10172b5c72ab2c.
Sdist SHA-256 fc7469e34b040c5355858bb87f0862d0de389b4a73a1adfa2d3d844f23f47a58.
Disposable install used existing dependency site-packages. All 71 package
members matched source and install, all 57 nonstatic members matched the
prior wheel, served assets matched, and disposable schema remained 5.
TypeScript/Vite and full frontend Prettier passed. Entry 116.19 kB gzip,
previous 115.99 and ceiling 120 kB. Trial-owned workspaces and listener were
checked after tests and leftover browser fixture roots removed.

Scoped self-review 8.10 to 8.90/10, evidence sampled across 100 rubric points.
Functional 8→9 (bounded table and stable picker), scientific 9→9 (identity
and exact values), security 9→9 (unchanged backend and existing access checks),
reliability 8→8 (filter reset and retry, no soak), testing 7→9 (red test,
correct fixture, installed checks), architecture 8→9 (existing pager and
no new backend state), performance 6→9 (repeatable DOM and wide timing gains,
small timing variability), compatibility 9→9 (exact package comparison and
schema), UX 7→9 (long-label and keyboard checks, human testing open),
documentation 8→9 (identity, adverse results and limitations recorded).

Raw evidence under .cache/s7-022, including base-retry.jsonl, after.jsonl,
both control logs, summary.txt, verify.txt and regression logs. For local
rollback, review a revert of this documentation and then af45c108, and
verify regenerated frontend assets. Owner acceptance and release remain held.
