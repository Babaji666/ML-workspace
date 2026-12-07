# Architecture

The supported setup runs one API process per workspace on the user's machine. The API owns normal writes. The `mlw init` command bootstraps the workspace directly.

```mermaid
flowchart LR
    BROWSER["Browser dashboard"] --> API
    CLI["mlw CLI"] --> API["FastAPI on localhost"]
    TRAIN["User training process"] --> SDK["Python SDK"]
    SDK --> API
    API -->|browser rerun| WORKER["Installed local Wine recipe"]
    WORKER --> SDK
    API --> READ["Workspace explorer"]
    READ --> DB
    API --> SERVICE["Workspace service"]
    SERVICE --> DB[("SQLite metadata")]
    SERVICE --> STORE["Filesystem blob store"]
```

| Component | Responsibility |
| --- | --- |
| [CLI](../src/ml_workspace/cli.py) and [SDK](../src/ml_workspace/sdk.py) | Start the application, submit requests, and return results. |
| [API](../src/ml_workspace/api.py) | Validate requests, translate errors, and serve metadata and verified file downloads. |
| [Browser dashboard](../frontend/src/main.tsx) | Navigate runs, snapshot quality, comparisons and help through the same API as the SDK. Run and comparison links carry IDs in the URL fragment. FastAPI serves the compiled frontend, fonts and notices from the installed package. |
| [Workspace explorer](../src/ml_workspace/discovery.py) | Read counts and stable pages, load one run's evidence and verify parent-to-child reproduction reports. A page's count and rows share a SQLite read transaction. |
| [Local rerun worker](../src/ml_workspace/local_runner.py) | Run the supported recipe in the installed Python environment and write through the SDK. The server can continue serving the UI while the worker fits. |
| [Workspace service](../src/ml_workspace/service.py) | Apply dataset import, run lifecycle, value logging, and artifact rules. |
| [Database](../src/ml_workspace/database.py) | Open SQLite connections with foreign keys enabled and apply ordered migrations. |
| [Storage](../src/ml_workspace/storage.py) and [profiling](../src/ml_workspace/profile.py) | Preserve exact bytes, verify file digests, and scan CSV columns. |
| [Wine example](../examples/classification/train.py) | Train two local classifiers on the saved dataset and record results and artifacts. |

## Data and request flow

1. Import copies CSV bytes to a temporary file while computing SHA-256. Storage enforces the upload limit during the copy, flushes and closes the temporary file, and validates its CSV contents. After validation succeeds, a hard link publishes the exact bytes at their SHA-256 address, or storage verifies the existing file at that address. SQLite then commits the dataset version. The staging file is removed when the operation returns or raises an exception.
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
- SQLite and the filesystem commit separately. CSV validation errors occur before publication. A metadata failure after publication can still leave an unreferenced blob, which the storage integrity check reports. A published blob may also be waiting for an active import to commit. The read-only scanner collects all missing and damaged references before reporting them alongside unreferenced blobs and temporary uploads. The [operations guide](operations.md) covers scan cost and recovery.
- The API treats pickle files and archived code as opaque artifacts. Model loading requires trust in the producer.
- The [comparison rules](../src/ml_workspace/comparison.py) run inside the API. The [Wine rerun](../src/ml_workspace/reproduce.py) runs inside the SDK client. A nullable parent reference links a new attempt to its source run. See the [decision record](decisions/002-supported-reruns.md).
- Charts, PNG exports and human-readable lineage are local browser views. The versioned training-history artifact and streaming per-column histogram have separate data contracts. [Scientific views decision](decisions/004-optional-scientific-views.md)
- Opening the explorer loads one run's evidence and automatically profiles the latest snapshot up to 1 MiB. A full profile streams the CSV with one accumulator per column. The table of all runs reads metadata in pages and never scans a CSV or model per row.
- The local server accepts loopback hostnames and checks the browser origin on writes. The worker connects to the configured local port. The [dashboard decision](decisions/003-local-dashboard.md) explains the deployment and trust boundary.

See the [foundation decision record](decisions/001-local-foundation.md) for the rationale behind SQLite, one Python package, and storage by content digest.

## Local inference adapters

The Playground reads ordered feature metadata, output capabilities and class identities from a verified run. A small local service owns HTTP admission, UTF-8 parsing, limits, identity checks and ephemeral receipts. It hands a validated vector to a statically registered adapter. Each adapter declares its evidence filename, verifies its provenance, describes its fields and output kind, and supplies its numerical evaluator. Source bytes and numerical exports are data. Adapter selection uses trusted repository code and explicit registration.

The Wine tree adapter owns the 13-feature, three-class and binary32 traversal constraints. The service treats classification as an output discriminant with a predicted class and class-labelled probabilities. A later regression branch can declare a scalar output with units when available. Other task types can add their own discriminant, capability metadata and frontend renderer. A later input type can declare its own validated representation and receipt canonicalization version. The shared receipt still identifies the exact submitted inputs, model and evaluator.

| Future adapter | Evidence and qualification work |
| --- | --- |
| Additional datasets | Export verified feature identities, ordering, dtypes and supported ranges from the fitted pipeline. Bind the artifact to the run, snapshot and partition. Admit each recipe only after independent output and boundary tests. |
| Random Forest | Export bounded trees and explicit aggregation semantics, including class alignment, traversal precision and tie rules. Test accumulation order, workload limits and parity. |
| XGBoost | Define a reviewed representation and validate supported objectives, base scores, missing-value handling, traversal and margin-to-output transformation. Decide separately whether an optional runtime is worthwhile. |
| Regression | Declare a regression output and its feature preprocessing, exact scalar prediction and applicable units. Qualify arithmetic and error tolerances against the fitted predictor before enabling a renderer. |
| Neural networks | Select a reviewed, non-executable weight or graph representation with explicit shapes, resource bounds and supported operators. Qualify the chosen runtime and preprocessing separately. |

The only runtime registration in this checkpoint is the qualified Wine decision tree. Synthetic adapters in tests demonstrate interface behavior with different feature counts and class identities. See [numerical inference evidence](decisions/007-numerical-inference-evidence.md) and [the local API contract](api.md#model-playground-unreleased-stage-74c).


### Adapter extension contracts for future stages

The Playground transport accepts one ordered vector of finite named numbers. The Wine adapter owns feature and class order, the permitted recipe/environment, tree state and validation. Shared admission, local request policy, error mapping and the ephemeral receipt envelope can serve a second adapter. The current `PreparedModel` requires classes and training ranges, the output type is classification, and dispatch matches a registered evidence filename. The existing validation sample contract is also classification-specific. These are the points a second task would need to extend.

| Contract | Proposed evolution |
| --- | --- |
| Model and adapter identity | Keep the run/export digest as a stable model reference and the evaluator revision as a separate computational identity. Select trust-reviewed adapters using an unambiguous tuple of format version and family with a bounded manifest read, or a distinct registered filename while registrations remain few. Reject ambiguous declarations. Resolve no executable or dependency from uploaded metadata. |
| Dynamic input schema | Declare stable field IDs, order, type, requiredness and any units or descriptive bounds. Classification and regression can share finite numerical scalars. A categorical field requires explicit allowed identities and canonical encoding. Missing-value semantics require a declared representation and a new adapter qualification. |
| Task-specific output | Keep a versioned discriminant. Classification exposes explicit class identities, selected class and optional probability values. Regression declares finite scalar(s), target identity and units where available. Each future tensor task describes shapes, dtype, limits and enough meaning for a dedicated renderer. Unsupported discriminants give a readable unavailable state. |
| Optional capabilities | Expose capabilities only after the adapter verifies the corresponding evidence. Training ranges and recorded sample loading are optional. Keep the existing validation-row API for compatible classification evidence. Define task-specific evidence and sample views as new tasks qualify. |
| Provenance and receipts | Keep immutable source, dataset, split, model and evaluation digests linked independently. Reuse the model reference and evaluator revision across tasks. Introduce a new canonicalization version when input types change. Tensor receipts need declared dtype, shape, canonical byte order and exact content identity. Keep the v1 binary64 identity stable. Computation receipts remain ephemeral. |
| Resource budgets | The current HTTP route admits two requests and accepts 8 KiB of JSON. Future ensemble and tensor adapters require a reviewed cost and size budget before registration. A tensor transport needs bounded shape and byte checks ahead of allocation, operator constraints and independent numerical qualification. |

Another scalar tabular dataset with classification can use the existing transport shape. Random Forest needs bounded ensemble traversal and class-aware aggregation. XGBoost needs a reviewed objective, base score and missing-value contract. Regression needs a task-specific output/evidence branch. Neural networks need shape-aware inputs and reviewed operators or a restricted runtime. The synthetic form and output fixtures assess these interface boundaries. They do not qualify models. Stage 7.4d adds no adapter or contract version.
