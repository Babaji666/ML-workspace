# Dataset Inspector scalability proposal

**Read-only design for separate review.** The 16,000-column fixture returned 2,096,186 profile bytes and produced 336,340 page-wide Chromium nodes and about 44.3 MB of post-render JavaScript heap. Both worker transports showed substantially the same rendering footprint. The Dataset View loads the full profile after metadata, repeatedly enumerates its columns, mounts the entire filtered collection and builds an option for each numeric column when the distribution panel opens. Latest Evidence and Workspace QA also request full profiles for their quality summaries. The histogram itself is already on demand. [Dataset view](../../frontend/src/DatasetView.tsx) · [Histogram view](../../frontend/src/charts/Distribution.tsx) · [Measurements](stage-74e-worker-remediation/loopback.jsonl).

## Layout

~~~text
Desktop
Dataset library / Dataset version                           View linked runs
Name · version ID · verified snapshot                      Download snapshot
Rows           Columns           Numeric columns           Blank cells
[Columns] [Distributions] [Data quality] [Provenance]
Search column names                 Filter: All    Showing 1–50 of 16,000
Column                  Type          Blank cells         Finite range
… one page in snapshot order …
Previous     Page 1 of 320     Next

Mobile
Dataset name · source
Version ID and contextual actions
Rows              Columns
Numeric columns   Blank cells
[Columns] [Distributions] [Quality] [Provenance]
Search column names
Filter · 1–50 of 16,000
Column label
Type · Blank cells
Inspect exact range and identity
[Previous] [Next]
~~~

Use the existing panels, context links, navigation tabs, notices and focus patterns. Announce each page change once, preserve focus on pagination and place focused column details below the sticky header. Keep the dataset version, filter, query and selected column through Back/Forward. The linked Run Explorer already carries the selected version. Obtain experiment links from a bounded lookup of actual runs for that version. Separate global from filtered totals. The visual reference's numbers are illustrative. The current profile reports numeric, text and empty columns. A distinct mixed type requires separate scientific approval.

## Proposed requests and component dependencies

| View | Proposed contract | Dependencies and recovery |
| --- | --- | --- |
| Header and provenance | Existing dataset-version detail and verified snapshot download | Version ID, timestamp, source name and full copyable digest |
| Summary cards, quality and workspace summaries | Additive GET `/dataset-versions/{id}/profile/summary` | Exact counts over the full validated snapshot, snapshot digest and profile revision. Migrate overview and QA after verifying their current checks |
| Columns and distribution picker | Additive GET `/dataset-versions/{id}/profile/columns?limit=50&offset=0&filter=numeric&q=alcohol` | Stable snapshot ordinal and exact global and filtered totals. Bound query length and response bytes, and document search normalization |
| Expanded row and direct link | Additive GET `/dataset-versions/{id}/profile/columns/{ordinal}` | Complete name and exact finite values. Use ordinal rather than placing a potentially 131,072-character name in the URL. Disclose a bounded label preview in list rows |
| Distribution | Preserve the current histogram endpoint and evaluate an additive ordinal lookup | Request after a numeric column is selected. Preserve bin-edge semantics, data table, retry and separate loading state |
| SDK and exports | Preserve GET `/dataset-versions/{id}/profile` | Existing full synchronous response |

On narrow screens expose range and provenance through a labelled disclosure. A dataset version change cancels obsolete requests and restores focus to the heading. Query or filter changes reset pagination and announce loading, settled counts or an empty result. Preserve explicit retry on verified errors. Only show overload states when the server reports them. Keep exact results copyable and test both themes at native 200% zoom. The proposed page avoids a full-profile download and a selector containing all numeric columns.

## Server alternatives and gates

A lightweight projection can calculate exact statistics per request using the current profile authority. It reduces browser transfer and rendering, but rescanning a tall CSV for every page may make paging unusable. Benchmark this path against an exact, private reusable projection bound to dataset version, verified snapshot digest, parser revision and schema. One option stages verified profile records with a bounded ordinal index in private scratch with an explicit budget, owner and cleanup policy. A persistent index, schema change or new cache needs separate justification and approval. Prefer exact linear search over the vetted columns until controlled timings justify indexing.

Before implementation, capture desktop and mobile bandwidth, mounted nodes, latency and memory bands at 13, 256 and 16,000 columns and with pathological-length names. Require at most 50 rendered rows, zero full-profile requests during the proposed workflows and exact totals and statistics independent of page. Separate response size from page count by using disclosed label previews and a dedicated full-name contract. Test stale projections, corrupt snapshots, byte and time exhaustion, back-to-back search, clear and retry, origin safeguards, old SDK clients, schema 5, the four-query Explorer budget and keyboard focus. Measure cold profile compute separately from warm navigation. [Issue register](../ISSUES.md).
