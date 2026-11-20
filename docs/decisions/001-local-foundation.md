# Initial local foundation

Status: accepted for Stage 2.

## One package with clear modules

The first slice uses a single Python package. Separate modules expose real boundaries without requiring several package builds. FastAPI owns all normal writes. SDK and CLI clients use HTTP. The `init` command is the bootstrap exception and creates the workspace before the API starts.

## SQLite and explicit migrations

Stage 2 uses the Python sqlite3 module and parameterized SQL, with a transactional SQL migration and SQLite's user_version marker. The schema is small, so its operations remain easy to inspect. SQLAlchemy and Alembic remain options when PostgreSQL compatibility becomes active work. This replaces the earlier provisional ORM choice. PostgreSQL compatibility is unverified.

SQLite foreign keys enforce relationships. Write operations take an immediate transaction before checking status or retry keys so concurrent requests cannot pass the same check and create conflicting history. Published dataset version rows have database triggers preventing updates and deletes.

## Exact-byte storage

The importer copies and hashes the same byte stream. It flushes the temporary file, then publishes it using a hard link that fails if the destination exists. This prevents partial files being published or existing content being overwritten. Concurrent copies of identical content converge on the same digest. Existing content is verified before reuse.

The filesystem and database do not share a transaction. Bytes are published first, then metadata is committed. Failure can leave an unreferenced file, which is safer than committing a dataset record whose content was never saved. An integrity endpoint detects missing, corrupt, and unreferenced blobs. It performs no deletion.

The current implementation covers application failures, retries, and restart persistence. It does not claim universal power-loss durability across filesystems or protection against a local user editing managed files.

## Explicit first-slice contracts

Dataset imports use caller-controlled UUID operation IDs for retry safety. Dataset content and logical version identity remain distinct. Parameters and metrics have immutable single values per name during this slice. The public API validates scalar parameters, finite metrics, names, and terminal run states.

Later metric-history and evaluation work must extend the schema through migrations, preserving existing records. A dashboard or AI explanation must use the same application rules.
