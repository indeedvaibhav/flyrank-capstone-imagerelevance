# Evidence status

This file separates locally checked code behavior from model-dependent evidence. Mock tests are not evidence of real model quality.

## Checked here

- `python -m pytest -q`: 4 passed using a fake provider. Coverage includes invalid schema output, batch retry and per-attempt usage rows, cosine ranking, high-score fox/wolf mismatch refusal, review idempotency, and missing-post handling.
- Alembic autogeneration created a schema revision; `alembic upgrade head` applied it to a temporary SQLite database.
- The repository design-first commit was pushed before implementation.

## Not yet verified

- Ollama health, model availability, real vision tagging, and real embeddings.
- A corpus of 40+ downloadable images. After running `python scripts/fetch_corpus.py`, inspect all files plus `dataset/manifest.json` for image/species correctness, source attribution, and licence terms before use.
- A complete batch run, model-based fox/wolf forced mismatch demonstration, no-confident-match example, and human review request/response.
- Measured top-1 precision over the 10 labeled cases. `GET /admin/evaluation` is implemented, but no score is reported until this runs against the completed corpus and local models.

## Capture checklist

Once the above is run locally, capture unedited outputs for `/health`, batch status, `/admin/evaluation`, the fox-to-wolf refusal, and one approve/reject call. Add the actual commands, dates, outputs, and screenshots here; do not replace this status with expected results.
