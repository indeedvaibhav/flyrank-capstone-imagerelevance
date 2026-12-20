# Image Relevance & Auto-Tagging Engine — Design

## Problem and scope
Build a small API that describes a licensed image library, semantically ranks those images against article text, and refuses unsafe pairings. The key demonstration is that a red-fox article surfaces the fox and that a wolf candidate is rejected with an explicit mismatch reason. Scope is 40–50 images in five animal labels (fox, wolf, dog, bear, deer), 10 or more hand-labeled article queries, one vision model, and one embedding model. No UI or public hosting is in scope.

## Data model
- `ImageAsset`: stable ID, local path, source/license/attribution, processing state, and timestamps.
- `ImageMetadata`: image ID, validated subject/category/attributes/caption/confidence, review-needed flag, model/version, and error state.
- `Embedding`: owner type/ID, vector, model/version, token/cost estimate; one shared embedding model for captions and posts.
- `Post`: ID, title/body, and stored post embedding.
- `MatchSuggestion`: post/image IDs, cosine score, guard decision/reason, status, and timestamps.
- `Review`: suggestion ID, approve/reject decision, reviewer note, and idempotency key.
- `AIUsage`: call ID, operation, model, input/output token estimate, estimated cost, success/failure, and timestamp. Every AI call writes a row, including failed/retried calls.

## API surface
- `POST /admin/images/ingest` — register image paths from the committed corpus manifest.
- `POST /admin/jobs/images` — enqueue or resume the batch tag-and-embed job; idempotent by image/model version.
- `GET /admin/jobs/{id}` — progress, retries, errors, and accumulated usage/cost.
- `GET /images` and `GET /images/{id}` — browse image records and validated metadata.
- `POST /posts` — validate and persist article, then embed its text.
- `GET /posts/{id}/images?limit=5` — rank candidates and return either guarded suggestions or `no_confident_match` with reasons.
- `POST /posts/{post_id}/images/{image_id}/review` — idempotent approve/reject with a note.
- `POST /admin/match-check` — exercise the guard on a forced candidate, including the wolf-on-fox rejection.
- `GET /admin/evaluation` — run/report top-1 precision against the committed labeled set.
- `GET /health` — readiness and configured model mode without exposing secrets.

## Layer sketch
`HTTP (FastAPI + Pydantic)` → `services (ingest, tag, embed, rank, guard, review, eval)` → `repositories / SQLAlchemy + Alembic` → SQLite for the reproducible small corpus and JSON vectors; exact cosine scan is acceptable at this scale. A durable job table and worker execute batches outside requests, with retries, progress, terminal alerts, and AI usage rows. Provider adapters isolate Gemini Flash calls; responses are parsed and schema-validated before persistence. Keys remain in `.env` only. A free local Ollama adapter is an alternative if the user has it installed.

## Guard and evaluation plan
Tune `MIN_SIMILARITY` and `MIN_CONFIDENCE` on at least 10 labeled posts, not by intuition. A suggestion must clear both thresholds and pass the subject/category compatibility rule. Fox/wolf are distinct subjects despite shared `animal` category: exact incompatible subject evidence rejects with a readable explanation. Unknown or contradictory output is review-needed/rejected, never silently accepted. Report top-1 precision and false-accepts, with fox/wolf as a named acceptance case.

## Dataset and licensing
Commit a small corpus or deterministic download script plus manifest. Use only image sources whose current license permits the intended use; record the source page and license per image. Target 40+ images across the five labels, including confusing near-neighbors. No fabricated photos or uncredited assets. Keep each image small and the corpus comfortably below GitHub’s size limits.

## Explicit non-goals
No production CDN, user accounts, broad image search product, large vector database, multi-model benchmark, image generation, or frontend. No claim of production accuracy; the measured eval set is small and its limits will be stated.

## Gate sequence
1. Commit this design and repo skeleton publicly before implementation.
2. Gather/licence the corpus and test provider access; schema-validate one image.
3. Build resumable batch tagging/embedding, retries, progress, and per-call cost records.
4. Add ranking and the mismatch guard; make fox rank first and wolf refuse.
5. Add review endpoints, 10+ labeled eval cases, top-1 precision, and paste real outputs into `EVIDENCE.md`.
