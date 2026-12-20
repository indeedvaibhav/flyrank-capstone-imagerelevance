# Build log

## Design gate — 2026-12-20

- Read the supplied capstone brief and scoped a small corpus with five labels and ten labeled post queries.
- Committed the design and required skeleton to the public repository before implementation (`f1fdf58`).
- The user selected local Ollama. The implementation uses Ollama's local `/api/chat` JSON-schema response and `/api/embed` endpoints; no provider keys are used.

## Implementation — 2026-12-20

- Added FastAPI endpoints, SQLAlchemy tables, Alembic migration, corpus manifest ingestion, local inference adapter, background batch processing, semantic ranking, mismatch guard, review API, and labeled evaluation endpoint.
- First test iteration exposed a weak-caption fixture and an invalid duplicate image path in the test seed. Updated test data so schema checks and uniqueness constraints are exercised with valid inputs.
- Added a subject mismatch check before thresholds, so a high vector score cannot make a wolf image a fox match. Added plural animal names after noticing the eval includes “foxes.”
- Corrected evaluation so a rejected-only candidate list cannot count as a successful top-1 result.
- Added retry-attempt usage records and per-call zero-dollar accounting for local inference. Vision input units use file bytes; embedding input units use character count, both documented as proxies rather than provider tokens.
- Automated tests currently pass with a deterministic fake provider. This is useful for service behavior, but does not verify Ollama model output.
- Migration generation and upgrade ran against a temporary SQLite database.

## Still open

- Ollama is not confirmed installed/reachable in this environment; model downloads and inference are not verified.
- The 40+ Commons corpus has not yet been fetched or manually reviewed. The fetch script fails closed below 40 records and writes per-image attribution/licence metadata.
- The 10-query top-1 precision result and real fox-versus-wolf model behavior have not been measured. No accuracy claim is made.
- A complete live batch and screenshots/API output still need capture after local Ollama and the corpus are ready.
