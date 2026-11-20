# Local API reference

The default base URL is `http://127.0.0.1:8000`. API routes use `/api/v1`. The running server exposes interactive docs at `/docs` and generated OpenAPI at `/openapi.json`. The current API assumes a trusted local client and serves individual records by ID.

| Method and path relative to `/api/v1` | Input | Successful response |
| --- | --- | --- |
| `GET /health` | None | 200 with status and API version |
| `POST /dataset-versions` | Multipart `name`, `operation_id` UUID, and CSV `file` | 200 with version and blob metadata |
| `GET /dataset-versions/{version_id}` | Version ID | 200 with metadata and parsing settings |
| `GET /dataset-versions/{version_id}/content` | Version ID | 200 with verified CSV bytes |
| `GET /dataset-versions/{version_id}/profile` | Version ID | 200 with row count, column count, and per-column missing counts and inferred types |
| `POST /runs` | JSON `dataset_version_id`, optional `experiment` and `parent_run_id` | 201 with the new run in `RUNNING` state. A parent must be completed and share the experiment and dataset version. |
| `GET /comparisons` | Required query parameters `left` and `right` containing run IDs | 200 with metrics, differences, reasons, comparability and permitted right-minus-left deltas |
| `GET /runs/{run_id}` | Run ID | 200 with metadata, values, artifacts, and dataset version |
| `POST /runs/{run_id}/values` | JSON `parameters` and `metrics` maps | 200 with the updated run |
| `POST /runs/{run_id}/finish` | JSON `status`, default `COMPLETED` if omitted from the body | 200 with the terminal run |
| `POST /runs/{run_id}/artifacts` | Multipart `name` and `file` | 200 with name, digest, and byte count |
| `GET /runs/{run_id}/artifacts/{name}` | Run ID and artifact name | 200 with verified binary bytes |
| `GET /storage/check` | None | 200 with `verified_blobs` and `orphan_blobs` |

Example body for `POST /runs/{run_id}/values`:

```json
{
  "parameters": {"seed": 42},
  "metrics": {"validation_accuracy": 0.95}
}
```

A run includes its ID, experiment ID and name, dataset version ID, state, UTC timestamps, parameter and metric maps, artifact summaries, and nested dataset version. The [first-run guide](first-run.md#python-sdk) shows the full tracking sequence in the SDK.

## Inputs and retries

Run responses include a nullable `parent_run_id`. Comparison returns HTTP 200 for two existing records with insufficient evidence and reports the reason in the body. See the [comparison contract](comparison-and-rerun.md). The SDK runs retraining on the client using the existing tracking endpoints.

- Uploads accept files up to 100 MiB. The HTTP request body limit is 101 MiB including multipart overhead. Artifact names accept ASCII letters, digits, underscores, dots, and hyphens, with an alphanumeric first character and a maximum length of 128.
- Retry an import with the original UUID, dataset name, and bytes. A new UUID creates a new logical version. Each run creation request makes a new attempt.
- Parameters accept JSON scalars and metrics accept finite numbers, with up to 100 entries per map per request. Repeated values and artifact uploads with the same name and bytes are allowed while a run is active. Different values or bytes with the same name cause a conflict. Terminal runs reject value and artifact writes.

## Errors

| Status | Meaning |
| --- | --- |
| 400 | Malformed body or request |
| 404 | Unknown run, version, or artifact |
| 409 | Retry conflict, immutable value conflict, or invalid run state |
| 413 | HTTP request size limit exceeded |
| 422 | Validation error, such as invalid fields or malformed CSV |
| 500 | Local storage, database, or integrity failure |

Application errors return a JSON `detail` string. Request validation can return a `detail` list with `loc`, `msg`, and `type` per error. The SDK raises `WorkspaceAPIError` for HTTP errors. Transport failures use httpx exceptions.
