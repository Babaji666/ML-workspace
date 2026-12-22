# Local API reference

The default base URL is `http://127.0.0.1:8000`. The browser dashboard opens at `/`. API routes use `/api/v1`. The running server exposes interactive docs at `/docs` and generated OpenAPI at `/openapi.json`. The API assumes a trusted local client.

| Method and path relative to `/api/v1` | Input | Successful response |
| --- | --- | --- |
| `GET /health` | None | 200 with status and API version |
| `GET /overview` | None | 200 with workspace totals and run counts by state |
| `GET /experiments` | Search and pagination | 200 with experiment IDs, names and run counts |
| `GET /dataset-versions` | Search and pagination | 200 with saved versions, dataset names, sizes, digests and associated run counts |
| `GET /runs` | Search, pagination, status, experiment ID, dataset version ID, parent run ID and sort order | 200 with run summaries and a filtered total |
| `GET /runs/{run_id}/detail` | Run ID | 200 with the full run, available manifest, split counts, evidence status and rerun relationships |
| `POST /runs/{run_id}/rerun` | Existing run ID, empty body, optional UUID query parameter `operation_id` | 201 with child and parent IDs, absolute metric errors, tolerance and match result |
| `POST /dataset-versions` | Multipart `name`, `operation_id` UUID, and CSV `file` | 200 with version and blob metadata |
| `GET /dataset-versions/{version_id}` | Version ID | 200 with metadata and parsing settings |
| `GET /dataset-versions/{version_id}/content` | Version ID | 200 with verified CSV bytes |
| `GET /dataset-versions/{version_id}/profile` | Version ID | 200 with row and column counts, missing cells, inferred types, constant-value flags, non-finite counts, finite numeric ranges and a snapshot summary |
| `GET /dataset-versions/{version_id}/histogram` | Required `column`, optional integer `bins` from 2 to 64 (default 12) | 200 with numeric `edges`, per-bin `counts`, and `finite`, `missing`, `non_finite` totals. Unknown and mixed-text columns return 422. An all-blank or entirely non-finite column returns empty bins. |
| `POST /runs` | JSON `dataset_version_id`, optional `experiment` and `parent_run_id` | 201 with the new run in `RUNNING` state. A parent must be completed and share the experiment and dataset version. |
| `GET /comparisons` | Required query parameters `left` and `right` containing run IDs | 200 with metrics, differences, reasons, comparability and permitted right-minus-left deltas |
| `GET /runs/{run_id}` | Run ID | 200 with metadata, values, artifacts, and dataset version |
| `POST /runs/{run_id}/values` | JSON `parameters` and `metrics` maps | 200 with the updated run |
| `POST /runs/{run_id}/logs` | JSON `event_id` (UUID), `level` (default `INFO`) and `message` | 200 with the durable event. An exact retry reuses it. A conflicting event ID or a new event on a terminal run returns 409. |
| `GET /runs/{run_id}/logs` | Optional `after` (exclusive sequence cursor, default 0) and `limit` (default 50, maximum 100) | 200 with chronological `items`, `next_after`, and `has_more`. Older runs return an empty page. |
| `POST /runs/{run_id}/finish` | JSON `status`, default `COMPLETED`, and optional `error_message` for `FAILED` | 200 with the terminal run |
| `GET /runs/{run_id}/detail?artifact_view=compact` | Run ID, optional artifact view | Compact dashboard metadata, exact artifact count and server-selected named references |
| `GET /runs/{run_id}/artifacts` | Run ID, `limit` (default 50, max 100), `offset` (default 0) | Registered metadata page in artifact-name order with exact total |
| `POST /runs/{run_id}/artifacts` | Multipart `name` and `file` | 200 with name, digest, and byte count |
| `GET /runs/{run_id}/artifacts/{name}` | Run ID and artifact name | 200 with verified binary bytes |
| `GET /storage/check` | None | 200 for healthy or warnings, 409 for integrity faults, 500 for an incomplete scan |

Use `Client.tracked_run` to preserve training exceptions and their terminal status together. [Run log guide](run-logs.md)

Read distributions with `client.dataset_histogram(version_id, column, bins=12)`. The final bin includes the maximum value. The optional training history is an ordinary verified run artifact. Its producer contract and limits are in the [chart guide](scientific-charts.md#record-history-from-another-training-script).

The following body records a seed and a validation score with `POST /runs/{run_id}/values`.

```json
{
  "parameters": {"seed": 42},
  "metrics": {"validation_accuracy": 0.95}
}
```

A run includes its ID, experiment ID and name, dataset version ID, state, UTC timestamps, parameter and metric maps, artifact summaries, and nested dataset version. The [first-run guide](first-run.md#python-sdk) shows the full tracking sequence in the SDK.

## Inputs and retries

Run responses include a nullable `parent_run_id`. Comparison returns HTTP 200 for two existing records with insufficient evidence and reports the reason in the body. See the [comparison contract](comparison-and-rerun.md). The SDK runs retraining on the client using the existing tracking endpoints.

- All three list endpoints return `items`, `total`, `limit` and `offset`. The default page size is 25, the maximum is 100, and offsets start at zero. The optional `q` parameter accepts up to 200 characters. Search treats SQL wildcard characters as literal text.
- Run search covers run ID, experiment name, dataset name and the logged `model` parameter. Combine it with `status`, `experiment_id`, `dataset_version_id` or `parent_run_id`. Set `sort` to `newest` (default) or `oldest`. Experiment search covers name and ID. Snapshot search covers dataset name, source filename, version ID and digest.
- Run detail returns nullable `manifest`, `split_counts`, `evidence_issue`, `reproduction` and `reproduction_issue` fields. It includes `local_runner_available`, the latest 25 `child_runs` and the full `child_count`. Page through further attempts with the run list. A verified reproduction result checks the saved report against the parent, child and actual score differences.
- A browser rerun waits for the installed local worker. A successful fit can return `matched: false`. Inspect the returned report. With an operation UUID, the server binds the child to that UUID in the same transaction that creates the child. A replay returns the original completed report, refuses an unfinished attempt with 409, or reports a failed attempt with 422. Use a new UUID for a deliberate new fit. Requests without a UUID retain their original behavior.

- Uploads accept files up to 100 MiB. The HTTP request body limit is 101 MiB including multipart overhead. Artifact names accept ASCII letters, digits, underscores, dots, and hyphens, with an alphanumeric first character and a maximum length of 128.
- Retry an import with the original UUID, dataset name, and bytes. A new UUID creates a new logical version. Each run creation request makes a new attempt.
- Parameters accept JSON scalars and metrics accept finite numbers, with up to 100 entries per map per request. Repeated values and artifact uploads with the same name and bytes are allowed while a run is active. Different values or bytes with the same name cause a conflict. Terminal runs reject value and artifact writes.

## Errors

| Status | Meaning |
| --- | --- |
| 400 | Malformed body or request |
| 403 | Disallowed hostname on the local server or cross-origin browser write |
| 404 | Unknown run, version, or artifact |
| 409 | Retry conflict, immutable value conflict, invalid run state, another browser rerun in progress, or a completed storage scan with missing or damaged references |
| 413 | HTTP request size limit exceeded |
| 422 | Validation error, such as invalid fields, malformed CSV or unmet recipe prerequisites |
| 500 | Local storage, database, or integrity failure |
| 503 | Local rerun worker unavailable |
| 504 | Local rerun exceeded its time limit |

A completed storage scan with HTTP 409 returns the report below. Other application errors return a JSON `detail` string. Request validation can return a `detail` list with `loc`, `msg`, and `type` per error. The SDK raises `WorkspaceAPIError` for HTTP errors. Transport failures use httpx exceptions.


### Run discovery and verified evidence

Run list and detail responses add `display_label`, `parent_label`, `metric_units` and `reproduction_summary`. Use the full run ID for lookup. Labels are derived from immutable creation metadata, are searchable and may coincide. List and detail retain raw numeric metrics. Known classification recipe source digests declare the storage scale of validation accuracy (fraction) and macro-F1 (unitless). Detail also checks the recorded evaluation files. Missing unit metadata means use the raw value.

Originals have a null summary. A child summary contains `outcome` (reproduced, differs or not_checked), `verified_at` (last successful check, or null) and `reason`. Successful checks include the absolute tolerance. Completion attempts a best-effort check. Reading completed child detail rechecks the report against its parent. Failed checks invalidate the cached outcome. Each workspace server holds at most 512 checked outcomes, evicting the least recently checked. Verification runs serially. List requests read the summaries without waiting for artifact verification. Eviction and process restart discard cached timestamps and outcomes. An unchecked completed run can be verified again from detail.

`GET /workspace` returns an opaque browser preference scope and a nullable default metric. A different database path or filesystem identity gets a separate scope. `GET /metric-keys` returns distinct recorded names in the standard paginated envelope, accepting q, experiment_id, limit (maximum 100) and offset. Opening the chooser loads the catalog. Returning a small page bounds response size, though discovering distinct names can still examine many SQLite metadata rows.

### Storage integrity report

Every completed scan returns the same fields. `status` is `healthy`, `warnings` or `faults`. `verified_blobs` counts referenced files whose SHA-256 matched. `counts` contains integer totals named `missing`, `damaged`, `unreferenced` and `temporary`. The four lists are always present and sorted. Empty categories have zero counts and empty lists.

| Field | Entries |
| --- | --- |
| `missing_blobs`, `damaged_blobs` | Objects containing the expected `digest` and diagnostic `message`, sorted by digest |
| `orphan_blobs` | Published fingerprints absent from the metadata snapshot |
| `temporary_files` | Workspace-relative paths such as `blobs/upload-example` |

HTTP 200 covers both healthy scans and scans with warnings alone. Any missing or damaged reference produces HTTP 409 with the complete report, including concurrent warnings. A scan that cannot finish returns HTTP 500 with a `detail` message. Previously a missing or damaged reference returned HTTP 500 at the first finding, and successful responses contained only `verified_blobs` and `orphan_blobs`. Clients that enforce an exact response shape must update.

The Python SDK returns the report for HTTP 200 and raises `ml_workspace.sdk.StorageIntegrityError` with the complete report on `.report` for a confirmed fault. Other scan failures use the normal request error path.

### Recorded validation predictions (unreleased Stage 7.2)

`GET /api/v1/runs/{run_id}/predictions` reads a completed run on demand. The response has `available`, `summary`, `items`, `total`, `offset` and `limit`. The default page has 10 items and the maximum is 100. A nonnegative offset beyond the filtered result returns an empty page. Rows retain their recorded validation order. Combine optional integer `actual` and `predicted` class filters with `outcome=all|correct|incorrect`. The total counts the matching rows. The summary always describes the full validation partition.

The summary provides ordered labels, a matrix indexed by actual class first and predicted class second, row count, fractional accuracy, macro-F1 and per-class precision, recall, F1 and support. Undefined per-class ratios are JSON null. An absent class contributes zero to the saved macro average as defined by the v1 contract. The service reconciles both aggregate metrics before returning any page or detail.

`GET /api/v1/runs/{run_id}/predictions/{row_index}` uses a zero-based snapshot index. The response contains observed and predicted labels, ordered class labels, recorded probabilities (nullable), exact feature strings from the CSV, and the same citation as the page item. Preserve `mlw:run:<run-id>:sha256:<prediction-artifact-digest>:validation:<index>` when citing a row. The user can retrieve the same endpoint later and verify the returned reference.

A historical run without the artifact or an unfinished run returns HTTP 200 with `available: false` and a reason on the collection endpoint. A detail outside available validation evidence returns 404, including training and held-out rows. Invalid filters, malformed contracts, inconsistent metrics and evidence beyond the supported bounds return 422. Missing or damaged registered bytes produce a storage error (500). [Evidence contract](decisions/005-validation-predictions.md)

### Paired validation predictions (unreleased Stage 7.3)

Use `GET /api/v1/comparisons/predictions?left=L&right=R` for an ordered pair of distinct runs. The existing aggregate endpoint remains independently usable. Page defaults are `limit=10`, `offset=0`, `label_match=different`, and `outcome=all`. Label match accepts `same`, `different`, or `all`. Correctness accepts `both_correct`, `left_only_correct`, `right_only_correct`, `both_incorrect`, or `all`. Both filters apply together. The summary counts all validation rows, while total and items describe the filter. Each item includes both verified single-run row references.

Read `GET /api/v1/comparisons/predictions/{row_index}?left=L&right=R` for class-keyed pairs of recorded probabilities and one copy of the shared snapshot features. Null means the producer omitted probabilities. Each artifact's own ordered labels identify its vector entries. Comparing the class-keyed maps preserves identity. Reading the detail repeats pair eligibility, metric reconciliation and membership verification.

For both routes, HTTP 200 carries `state` and the ordered run IDs. An incompatible comparison returns the aggregate service's reasons. An unavailable comparison identifies which side lacks a prediction attachment. Available results can legitimately have zero disagreements. An invalid prediction or query returns 422, unknown runs and rows outside a verified validation partition return 404, and damaged registered bytes return 500. Rows, counts and citations are withheld on errors. The aggregate service retains its existing incomplete-protocol verdicts.

The accuracy check compares (right-only correct minus left-only correct) divided by all validation rows against the raw recorded right-minus-left accuracy. Relative tolerance is zero. Absolute tolerance is `2e-12 + 2 * math.ulp(1.0)`, accounting for each independently reconciled score's 1e-12 allowance and floating-point subtraction. Display rounding plays no part.

### Model Playground (unreleased Stage 7.4c)

`GET /api/v1/runs/{run_id}/playground` returns `state: "available"` with run ID, family, model reference and digest, evaluator revision, ordered features and their training ranges, class identities, range partition and capabilities. The capabilities fields are `output_kind` and `validation_samples`. The original Wine tree and Studio tree declare `classification`. Studio Ridge declares `regression` with an empty class list. Studio metadata also supplies `studio` with target, validation indices, fitted model digest, evaluation digest and snapshot digest. A known unavailable run returns HTTP 200 with `state: "unavailable"`, run ID and one reason: `run_incomplete`, `family_unqualified`, `export_not_recorded` or `recipe_unsupported`. The last reason includes a coherent export whose recorded training profile is outside qualification.

`POST /api/v1/runs/{run_id}/playground/predict` requires `expected_model_digest`, `expected_evaluator_revision` and `features`. The features object maps exact verified names to JSON numbers. Send finite decimal tokens as numbers and preserve the minus in negative zero. UTF-8 JSON requests have a streaming limit of 8,192 bytes and five seconds to finish upload. Two playground requests may hold admission concurrently per process, including metadata and work that continues after a disconnect. A third receives HTTP 429 with `Retry-After: 1`.

Success returns `kind: "computed_playground_prediction"`, `persisted: false`, training-range warnings and the server receipt. The receipt includes version, run ID, stable model reference, model digest, evaluator revision, ordered inputs and their SHA-256, and the output discriminant. Classification includes the predicted class and class-labelled probabilities. Regression includes `predicted_value` without class probabilities. The input digest hashes the compact UTF-8 JSON array of Python binary64 hex strings in verified feature order. The digest distinguishes `-0` from `0` and identifies submitted binary64 inputs before conversion for inference.

Errors cover malformed JSON (400), host or origin rejection (`local_request_required`, 403), unknown run (404), upload deadline (408), stale model identity or unavailable inference (409), oversized body (413), unsupported representation (415), input contract or numerical-domain failure (422), busy (429), and invalid evidence or storage failure (500). New route errors include a stable `code`, safe `detail` and, where applicable, `field` or `reason`. All successful playground data and route-generated errors carry `Cache-Control: no-store`. Use the recorded validation endpoints with a verified sample. No held-out row lookup exists in the playground.

Studio samples use `GET /api/v1/studio/jobs/{operation}/evaluation?row_index=…&expected_digest=…` with the zero-based validation index and evaluation SHA-256. The optional inspection returns ordered numerical inputs. A stale evaluation returns 409. Check the optional `numerical_export_digest` against the verified Playground model digest. See [Studio numerical inference](decisions/studio-numerical-inference.md).

### Artifact metadata and content

Both full run representations retain their artifact list. The optional compact detail omits that list and adds an exact artifact_count and an artifact_references mapping keyed by name. The server selects the small fixed set of names needed for run evidence, saved model presence and chart history. Clients cannot expand that set. Scientific evidence fields and verification outcomes retain their existing semantics.

The registered artifact page returns items containing name, digest and size_bytes, together with total, limit and offset. Count and page share a SQLite read snapshot. A valid offset past the end returns an empty items array and the exact total. An unknown run returns HTTP 404. Invalid bounds return HTTP 422. The individual content route binds the artifact to its run and verifies the stored SHA-256 before transfer.

The approved S7-023 generic cross-origin write rejection returns HTTP 403
with the exact object `{"detail":"Cross-origin write refused.","code":"cross_origin_write"}`.
The SDK reads the detail and the dashboard also accepts an optional code.
Clients comparing the entire object with the older single-field response
must update that expectation. Playground retains its route-specific rejection.

### Local access

The CLI binds to IPv4 loopback and ignores forwarded identity headers. Use
the loopback address or localhost with the port printed by the launcher.
Unsupported authorities receive HTTP 403. A dashboard document request can
receive a standalone HTML explanation. API responses remain JSON.

Browser writes require the same origin when Origin is present. If it is
absent, a supplied Referer is checked against the same origin. A direct SDK
request can omit both headers. Playground applies its route-specific rejection
contract. These checks are local access controls. Deployments that expose a
local listener through a proxy need independent authentication and authorization.

Uvicorn can reject malformed HTTP/1.1, including missing or duplicate Host,
with HTTP 400 before dispatch. ML Workspace error bodies and headers apply
only to rejections generated by the application.

### Contract schemas

S7-024 uses explicit OpenAPI response models as documentation for the
status, discovery, lifecycle, prediction and Playground routes. Existing
handlers still construct their own responses. The SDK response annotations
describe ordinary dictionaries. The Playground input declaration describes
its existing bounded streaming JSON reader. Download declarations describe
verified attachment bytes and range responses.

Run Detail documents both full and compact responses. Paired prediction pages
and row inspections document available, incompatible and unavailable responses.
The OpenAPI declarations do not validate or reserialize runtime responses.


### Model Registry

- `GET /api/v1/models` accepts `q`, `run_id`, `experiment_id`,
  `dataset_version_id`, `limit` (default 25, maximum 50) and `offset`.
  The result counts completed-run fitted registrations. It reads SQL metadata
  only. Registry entries with the same digest on different runs retain
  distinct provenance.
- `GET /api/v1/models/{run_id}/{name}` reports the registered binary,
  its provenance and independently assessed prediction, inference and
  explanation capabilities. The supported numerical export is a separate
  artifact with its own digest and evaluator revision.
- `GET /api/v1/models/{run_id}/{name}/decision-path/{row_index}` exposes the
  qualified adapter's ordered traversal for a verified validation row.
  It reports the source value and effective binary32 comparison value,
  binary64 threshold, selected child, leaf and class-associated probabilities.
  The two inspection routes share Playground admission and its HTTP 429
  retry behavior.

The initial fitted-artifact recognition rule covers the historical
`model.pkl` registration. Recognition is independent of adapters and
verification. Training Studio can publish fitted artifacts through ordinary
tracked runs and use the completed run's artifact registration for discovery.
Future registered formats and numerical adapters use separate contracts.


### Training Studio

The installed Windows ML runtime admits one Studio job with no queue.
`GET /api/v1/studio/recipes` declares recipe controls and runtime availability.
`GET /api/v1/studio/datasets/{version_id}/columns` returns the ordered CSV header.
`POST /api/v1/studio/jobs` accepts a UUID operation ID, dataset version,
experiment, recipe, target, ordered features, seed and recipe parameters.
Retry the same body and ID after losing a response. A conflicting operation
or a saturated Studio receives 409.

`GET /api/v1/studio/jobs/{operation}` reports observed phases and completed
epochs. `POST /api/v1/studio/jobs/{operation}/cancel` is idempotent. If
completion wins the race, the recorded result remains complete. After
completion, `GET /api/v1/studio/jobs/{operation}/evaluation` serves the
digest-bound Studio evidence with original class names, exact partitions and
ordered validation predictions. Studio results use their versioned row view.
Historical prediction and rerun contracts retain their established scope.

Studio ownership is committed with a server-only log event and configuration
in the same schema-5 transaction as the run. Restart recovery only sweeps
unfinished Studio-owned runs. Verified artifacts, metrics and completed
status publish together. The fitted artifact is opaque during inspection.

### Laboratory offline readiness

A development runtime configured for offline qualification advertises
`offline_verification_required` from `GET /api/v1/lab/models`.
`POST /api/v1/lab/offline/verify` returns a short-lived readiness token.
Send it as `X-MLW-Offline` on `POST /api/v1/lab/experiments`.
HTTP 409 reports incomplete verification, active execution or a pending
recovery. Readiness can be replaced by a later verification in another tab.
In-flight network invalidation emits a bounded NDJSON state frame and,
after confirmed runtime exit, publishes the verified experiment evidence
with state `network_interrupted`. Saved experiment and history access
remains independent of generation readiness.

## Workspace Intelligence

| Endpoint | Purpose |
| --- | --- |
| `POST /api/v1/intelligence/query` | Ask a supported question about local records |
| `POST /api/v1/intelligence/search` | Search eligible metadata using literal keywords and BM25 |
| `POST /api/v1/intelligence/packet` | Retrieve versioned, model-free evidence with claim-level support and citations |
| `GET /api/v1/intelligence/evidence/{citation}` | Revalidate a citation against the current source |
| `GET /api/v1/intelligence/capabilities` | Discover availability of retrieval modes |
| `GET /api/v1/intelligence/index/status` | Read index freshness, pause or recovery status |

Send JSON such as `{"q":"Which runs failed?"}` to query, or
`{"q":"rainfall","kind":"experiment","limit":10}` to search. The SDK exposes
`ask`, `search_evidence` and `inspect_evidence`. Requests allow up to 8 KiB and
512 question characters. Search accepts up to 24 words and matches all of
them. Both operations support bounded pagination and return `state`,
`message`, `items` and `more`. Unsupported questions, incompatible runs and
insufficient evidence have distinct response states. The local workspace
and existing request-origin policy govern access.

List numbers in the UI are presentation labels. Use the full citation token
for lookup. It binds the workspace identity, record identity and projected
revision. A changed revision returns 409. A token for another workspace or a
missing record returns 404. An artifact digest in a metadata result identifies
the recorded registration. Operations that depend on artifact contents use
the existing scientific verification services.

The index is a process-local, disposable SQLite database with a separate
version. Schema 5 remains authoritative. The sidecar uses SQLite-managed
temporary storage, bounded database pages and a five-second query budget.
Search reconciles changes and deletions transactionally. Identical indexed text
shares postings while each original citation is retained. Before returning hits,
the service compares them with current source records. An interrupted update,
version change during search or corrupt index returns an unavailable state.
Retrying can rebuild the cache from the workspace. Closing the process
discards the cache. Search pauses during Training Studio activity, and
structured retrieval remains available when SQLite lacks FTS5.

Eligible content is scoped metadata. Laboratory prompts and outputs, raw rows,
fitted binaries, arbitrary source, configuration payloads and log bodies stay
outside the index. Generated answers and semantic retrieval are deferred.

### Evidence packets

Send `{"version":1,"request":{"fact":"Which runs failed?","mode":"auto"}}`
for deterministic questions. Use `"mode":"lexical"` for evidence search or
`"mode":"structured"` to restrict retrieval to structured evidence. Supply
lexical search text in the `discovery` field. Requests
support exact entity identities, metadata filters and bounded pagination.
Unknown modes and untrusted evidence-role definitions are rejected.

The response contains `packet` and an optional `trace`. The packet keeps
authoritative claims and verified relationships separate from lexical
discovery. Scientific observations, negative explanations and refusals
carry their own decisions and evidence references. An unresolved identity,
missing evidence, a paused index and a changed workspace each have explicit
outcomes. Open applicable citations through the existing evidence endpoint.

For a structured-only pooling question with verified compatible evaluations
and no authoritative pooled evaluation, the structured route is
`unavailable` and the packet returns `decision: "abstain"` with
`reasons: ["unavailable"]`. The cited `compatible-recorded-evaluations`
observation remains supported, and `pooled-score-unavailable` withholds the
requested score. A verified protocol conflict can still return
`incompatible`. Raw packet clients will observe the change from
`incompatible` to `unavailable` for the compatible pooling case. The
version-1 response shape is unchanged.

Setting `"trace":true` reruns the request and returns a bounded, versioned
receipt as text. Receipts omit raw question text and excerpts, but do
include source identifiers and retrieval metadata. Export stays local.

## S8-001 recorded Studio classification comparison

The existing comparison GET routes compare completed revision 1 Studio
decision-tree, logistic, and SGD classification records. Runs may use
different supported recipes. Both records must bind the Studio claim,
dataset version and digest, features, target, split seed, ordered partitions,
exact classes, model artifact identity, and recorded metrics. SGD must also
pass its saved history checks. Readers verify snapshot and evaluation bytes.
Model artifacts are bound through their registered digest.

Paired list and row GET requests accept the optional query parameter
`include_class_labels=true`. A successful Studio response with this parameter
includes `class_labels`, a map from the integer values in row and probability
fields to their original class strings. Canonical integers in the safe
JavaScript range keep their numeric values. Other class sets use the recorded
class order to assign integer codes, with the exact strings in the map.
Requests without the parameter keep the original response shape and receive
the existing unavailable result when a pair requires that map.

A missing prediction field permits metrics only if the saved protocol and
denominator checks pass. Binary records must admit feasible accuracy and
macro-F1 counts. Multiclass records must pass accuracy granularity and
necessary macro-F1 bounds, with precise macro-F1 reconciliation available
when validated rows exist. Missing evaluation metadata or invalid rows
withhold comparisons. Physical blob corruption remains a storage integrity
error. Differences describe the recorded validation data in candidate minus
baseline order.

## Stabilization Batch 1 evidence presentation

Run detail can include an optional failure_log object on a failed run when
an ERROR message was recorded. It contains the exact recorded message and
recorded_at timestamp. The Logs endpoint retains ordered history. Details
interpret Studio registrations under the Studio contract and route users to
the existing job evaluation for verified content. Registration is distinct
from verification. Legacy manifest, split and training source checks retain
their original scope. Studio comparison differences may include existing
left/right values for recorded settings. Omitted evidence supplies no
configuration equality claim.

### Studio exploratory clustering v1

Use GET /api/v1/studio/recipes?task=clustering and POST /api/v1/studio/jobs
with recipe `kmeans`, ordered numeric features, seed and integer
`parameters.n_clusters` (2-20, default 3). Omit target or send null. Select
20-10,000 rows with at least k distinct feature vectors and more rows than k.
Exclude labels and identifiers manually. Existing Studio feature, CSV,
worker time, memory and artifact ceilings apply.

All observations fit StandardScaler then Lloyd K-Means (k-means++, ten
starts, tolerance 0.0001, at most 300 iterations). No holdout is used.
Evaluation array position is the zero-based snapshot data row. The UI uses
one-based data rows. The first two features provide plot coordinates in
original units. Centroids use original units, state.centers standardized
units. Requested and realized k must agree for publication. Reaching the
iteration cap does not establish convergence. Inertia sums squared distances.
Euclidean silhouette uses all rows through 1,000, otherwise null with no
metric entry. Neither measure estimates generalization.

Compare the same verified snapshot and feature order using the existing
comparisons endpoint. Seeds and k may differ. adjusted_rand_index compares
partitions independently of cluster numbering. Metric deltas are B minus A.
Playground returns output_kind clustering, zero-based cluster and standardized
Euclidean distance. Exact ties select the first nearest centroid. The exported
numerical state is bound to run, evaluation, model and dataset digests and
must reproduce assignments. No pickle deserialization or class probabilities.
