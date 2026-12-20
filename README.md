# Image Relevance & Auto-Tagging Engine

**Status: design gate.** This repository will contain a small AI image tagging and article matching service with an explicit refusal guard. It will not call a model until a free Gemini or local Ollama path is configured.

## Architecture

```text
Licensed image manifest ──> durable batch job ──> vision adapter ──> schema-checked tags
                                                        └──> image embeddings
Article text ────────────────────────────────────────────────> post embedding
Stored vectors ──> cosine ranking ──> mismatch guard ──> suggestion OR explained refusal
                                                               └──> review API
AI usage rows record each provider attempt and estimated cost.
```

See `DESIGN.md` for scope and gates. Exact run and seed commands will be added after the first implementation phase; this design-only skeleton is not runnable yet.

## Required files

`DESIGN.md`, `capstone.yaml`, `EVIDENCE.md`, `BUILDLOG.md`, and `.env.example` are included from the design gate. No model keys or image assets are included yet.
