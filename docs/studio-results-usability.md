# Studio and Results Usability checkpoint

On 2026-12-21 development build `e685567391a610213efce1c5d5cb3adb3a289041`
passed the scoped disposable checks. The preview uses synthetic records on
loopback port 18020. Port 18019 retains the previous evaluation workspace.

The idle message read the URL while the observer retained the previous job.
Studio now uses the observed operation when the URL omits it. A snapshot
profile request after column discovery supplies numeric eligibility without
changing the API. Training still enforces exact classes and row validity.
If the profile is unavailable, Studio discloses the fallback. The old
numeric error discarded the failing column during vector conversion.
The revised diagnostic names the feature and one-based data row without
logging the cell. Existing failures retain their historical text.

Explorer shortens long unknown-unit scores with exact disclosure and keeps
units separate. An absent validation count remains unavailable. The run tab
reuses the Studio evaluation endpoint and row viewer. Missing evidence
and unqualified inference remain refused. The Studio chunk loads on demand.

## Evidence

Four diagnostic failures and four installed browser failures preceded the
fixes. The initial browser command required an absolute interpreter path.
See `.cache/red-numeric.txt`, `.cache/red-studio2.txt`,
`.cache/green-studio-python.txt` and `.cache/green-studio.txt`.
36 Python checks passed with five execution-related cases excluded and
one TestClient warning. 14 installed Chromium checks passed. Scoped Ruff
lint and formatting passed. TypeScript and Vite passed at 114.25 kB gzip
entry and 3.94 kB gzip lazy Studio chunk. No end-to-end latency claim.
The installed wheel matched 73 package members, 15 served assets, schema 5
and four synthetic blobs. The manifest and live capability receipts are
in `.cache/studio-e685567/{package-verification,live}.json`.

## Self-review

Initial 7.65 and revised 8.70 out of 10 using all 100 applicable weight
points for scoped evidence. Functional correctness 7 to 9 and reliability
7 to 8 reflect saved-operation handling and retry guidance on chunk failure.
Science 9 retains exact values and class constraints, with class counts
unavailable in profiles. Security 8 reflects refusal and capability checks
only. Tests 7 to 9 and UX 7 to 9 include new keyboard and 360 px assertions.
Architecture 8 to 9 reuses the evaluation panel and isolates its loading.
Performance 8 covers bundle size only. Compatibility 9 covers the tested
schema and API paths. Documentation 6 to 9 adds receipts and recovery scope.
Human accessibility, full regression, performance under load, real training,
and managed Windows shutdown remain unverified or separately gated.

For rollback use a reviewed local revert of the application commit. Stop
only the managed disposable preview through `scripts/owner_switch.py stop
.cache/studio-e685567/hands-on-preview 18020` using its runtime Python.
On timeout preserve logs and verify marker, creation time, process command,
workspace and token before any process cleanup. No owner activation.
