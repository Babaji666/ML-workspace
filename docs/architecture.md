# Architecture

The supported setup runs one API process per workspace on the user's machine. The API owns normal writes. The `mlw init` command bootstraps the workspace directly.

```mermaid
flowchart LR
    CLI["mlw CLI"] --> API["FastAPI on localhost"]
    TRAIN["User training process"] --> SDK["Python SDK"]
    SDK --> API
    API --> SERVICE["Workspace service"]
    SERVICE --> DB[("SQLite metadata")]
    SERVICE --> STORE["Filesystem blob store"]
```

| Component | Responsibility |
| --- | --- |
| [CLI](../src/ml_workspace/cli.py) and [SDK](../src/ml_workspace/sdk.py) | Start the application, submit requests, and return results. |
| [API](../src/ml_workspace/api.py) | Validate requests, translate errors, and serve metadata and verified file downloads. |
| [Workspace service](../src/ml_workspace/service.py) | Apply dataset import, run lifecycle, value logging, and artifact rules. |
| [Database](../src/ml_workspace/database.py) | Open SQLite connections with foreign keys enabled and apply ordered migrations. |
| [Storage](../src/ml_workspace/storage.py) and [profiling](../src/ml_workspace/profile.py) | Preserve exact bytes, verify file digests, and scan CSV columns. |
| [Wine example](../examples/classification/train.py) | Train two local classifiers on the saved dataset and record results and artifacts. |

## Data and request flow

1. Import copies CSV bytes to a temporary file while computing SHA-256. Storage flushes and publishes the file with a hard link. CSV validation then reads the stored bytes, and SQLite commits the dataset version.
2. A dataset can have several immutable versions. Different versions and artifacts can share a blob when their bytes match. The digest identifies the blob.
3. An experiment groups runs. A run links to one dataset version and records its status, parameter values, metrics, and artifacts. Each artifact name is unique within its run.
4. The example reads the verified dataset through the SDK, trains in its own Python process, and uploads the results. It captures exact split rows, preprocessing and model settings, training code, the fitted pipeline, and package versions.
5. A run moves from `RUNNING` to `COMPLETED` or `FAILED`. Terminal runs reject new values and artifacts. Repeating the same finish request is safe.

```mermaid
erDiagram
    DATASETS ||--o{ DATASET_VERSIONS : has
    BLOBS ||--o{ DATASET_VERSIONS : stores
    DATASET_VERSIONS ||--o{ RUNS : feeds
    EXPERIMENTS ||--o{ RUNS : groups
    RUNS ||--o{ PARAMETERS : records
    RUNS ||--o{ METRICS : records
    RUNS ||--o{ ARTIFACTS : produces
    BLOBS ||--o{ ARTIFACTS : stores
```

## Operational boundaries

- The app assumes a trusted single user, loopback access, and a local filesystem with hard-link support. The API has no application authentication or rate limiting.
- SQLite and the filesystem commit separately. A rejected import or metadata failure can leave an unreferenced blob. The [operations guide](operations.md) covers integrity checks and recovery.
- The API treats pickle files and archived code as opaque artifacts. Model loading requires trust in the producer.
- The [comparison rules](../src/ml_workspace/comparison.py) run inside the API. The [Wine rerun](../src/ml_workspace/reproduce.py) runs inside the SDK client. A nullable parent reference links a new attempt to its source run. See the [decision record](decisions/002-supported-reruns.md).

See the [foundation decision record](decisions/001-local-foundation.md) for the rationale behind SQLite, one Python package, and storage by content digest.
