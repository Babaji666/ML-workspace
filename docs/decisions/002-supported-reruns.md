# Decision 002 · Repeat a supported recipe on the client

Accepted for Stage 4 on 2026-11-21.

The server owns immutable inputs, lineage and comparison rules. Training belongs in the user's Python process. A nullable parent foreign key records each repetition as a distinct run while preserving existing run IDs. Creation validates the parent within the transaction that creates the child.

An installed, recognized Wine recipe makes the executable behavior reviewable and allows repetition after the original CSV and training process are gone. An arbitrary-script runner would need an execution environment and broader dependency restoration. This release checks the recorded interpreter and library versions and reports mismatches to the user. The legacy training-source fingerprint accepts LF and CRLF checkouts. When the recipe changes, preserve or explicitly retire older supported fingerprints and exercise the compatibility path.

The API returns observed deltas only under matching recorded evaluation conditions. Score agreement within a declared tolerance can be verified from Stage 3 records. Prediction-by-prediction or binary model equality would require different evidence. See [comparison and rerun](../comparison-and-rerun.md).
