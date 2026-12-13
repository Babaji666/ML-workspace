# C2 internal retrieval contracts

C2 adds Python components for disposable qualification. The HTTP surface
remains structured intelligence, lexical search and the existing revision-bound
evidence endpoint. The dashboard retains the current capability states and
has no semantic route or runtime setting.

- **Embedding.** The backend counts full tokenized inputs, including any
  model-specific rendering, prefixes and special tokens. Indexing chunks
  title and detail independently at whitespace boundaries, to 128 tokens
  inclusive. Queries and indivisible oversized spans fail explicitly.
  Batches have at most 16 inputs. Responses bind vectors to requested
  keys, which are checked before persistence. Embeddings have 384 finite, normalized
  components, stored as little-endian FP32 with a SHA-256 integrity check.
  Cache identity hashes all eight declared backend identity fields, then
  the field and exact chunk text. Distinct citations can reuse one vector.
- **Authority.** The read-only projection uses existing Intelligence
  SQL and citation contracts. A digest of ordered projected rows can
  verify a checkpoint after restart. A continuous, same-connection
  SQLite data-version watch rejects intervening commits. Retrieval
  validates the revision before scoring and after reopening results.
  Production integration would additionally require qualified admission
  and authorization orchestration. This component has no worker launcher.
- **Sidecar.** A version-1 SQLite file is distinct from schema 5. A file
  lock holds across one writer's build. The committed checkpoint records
  backend, workspace, revision, cursor and ordered prefix digest.
  Readers use the sealed generation. A publication transaction swaps
  the active pointer, reconciles removals and prunes unreachable cache
  rows. Parent and vector rows are shared where unchanged. Incompatible
  generations fail closed. A readable corrupt cache can reset and rebuild.
  Archive a structurally unreadable disposable sidecar before replacing
  it. DELETE journaling reserves room for the original pages and per-page
  journal overhead under 512 MiB.
- **Ranking and expansion.** Metadata and authorization run before
  scoring. Exact dot-product ranking over stored FP32 vectors reports
  one best chunk per citation, with stable identifier ties and bounded
  top-K. One-hop expansion accepts five authorized roots and at most
  three verified neighbors per root, with a 20-candidate cap. Scope and
  authorization are checked again on output. Dataset and experiment
  membership are navigation. A scientific relationship requires its own
  validator and independent evidence roles require distinct citations.

BGE-small-en-v1.5 FP32 is the disposable reference. Production embedding
remains gated on enforceable filesystem isolation, native egress
prevention and bidirectional Training Studio admission.
