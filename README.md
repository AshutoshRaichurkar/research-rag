# arXiv Paper Curator

![CI](https://github.com/AshutoshRaichurkar/research-rag/actions/workflows/ci.yml/badge.svg?branch=develop)

Ask questions about a collection of research papers and get answers that cite the exact paper and page.
Built as a production-shaped RAG system: local LLM, Postgres/pgvector, an evaluation suite, and a FastAPI service.

> Status: in progress. Building in public over 14 days. Daily study guides are in [`course/`](course/).

## Results

Retrieval and answer quality on a hand-labeled golden set (`evals/golden.jsonl`: 10 answerable + 8 unanswerable/adversarial questions). Llama 3.1 8B, k=5, prompt v1, judge v2. Median answer time: 3.0 s (vector), 2.9 s (hybrid), 3.1 s (hybrid + rerank).

| Config | Recall@5 | MRR | Recall@10 | Abstention | False refusals | Faithfulness* | Relevance (1–5) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline (vector only) | **0.50** | **0.39** | 0.60 | 0.875 | 0.50 | 1.0* | 4.2 |
| Junk filter (no refs/appendix/tables/title) | 0.40 | 0.32 | 0.80 | 1.0 | 0.50 | 1.0* | 4.6 |
| Hybrid (vector + keyword, RRF) | **0.70** | **0.45** | 0.80 | 1.0 | 0.30 | 1.0* | 4.7 |
| **Hybrid + rerank (cross-encoder, top 20 → 5)** ✅ kept (+ Day 11 guardrails, prompt v2: same scores) | **0.90** | **0.78** | 0.90 | 1.0 | **0.10** | 1.0* | 4.6 |

Day 11 guardrails don't change these scores, but refusals now skip the LLM: attacks are blocked in 0 ms and unanswerable questions answered "I don't know" in ~60–200 ms (was ~2.5–3 s).

\* The LLM judge agreed with hand grades only 60% of the time and never flagged a hallucination, so faithfulness is not trustworthy yet. Each answerable question is worth 0.10.

## Architecture

```
PDFs → ingestion (parse, clean, chunk) → embeddings → Postgres/pgvector
                                                          │
question → embed → retrieve top-k → (rerank) → prompt → Llama 3.1 → cited answer
```

## Stack

| Layer | Tool |
| --- | --- |
| LLM | Ollama, llama3.1:8b (local) |
| Embeddings | sentence-transformers, all-MiniLM-L6-v2 |
| Vector store | Postgres 16 + pgvector |
| API | FastAPI |
| Evals | Golden set, recall@k, MRR, Ragas |
| Infra | Docker Compose |

## Quickstart

Prerequisites: Python 3.11+, Docker Desktop (running), [Ollama](https://ollama.com).

```bash
cp .env.example .env
ollama pull llama3.1:8b
make install       # creates .venv and installs dependencies
make up            # starts Postgres + pgvector
make migrate       # applies db/init.sql (safe to re-run)
make ingest        # PDFs in data/papers/ -> chunks (PDFs are git-ignored)
make load          # embeds the chunks into Postgres
make load-papers   # paper titles and years from data/papers.csv
make check         # lint + tests
```

Ask a question:

```bash
make ask Q="What is HyDE?"
make api                       # API on http://localhost:8000 (docs at /docs)
make up-api                    # or: run the API in Docker too
curl -X POST localhost:8000/ask -H 'content-type: application/json' -d '{"question": "What is HyDE?"}'
curl -N -X POST localhost:8000/ask/stream -H 'content-type: application/json' -d '{"question": "What is HyDE?"}'
```

| Endpoint | What it does |
| --- | --- |
| `GET /health` | 200 if Postgres and Ollama are reachable, otherwise 503 |
| `POST /ask` | full answer with citations (JSON) |
| `POST /ask/stream` | the same, streamed as server-sent events: `sources`, `token`…, `done` |

## Project layout

```
src/research_rag/     the Python package (all product code)
  ingestion/          PDF parsing, cleaning, chunking
  embeddings/         embedding model + vector store writes
  retrieval/          vector, keyword and hybrid search, reranking
  generation/         prompts, LLM client, guardrails
  evals/              retrieval and answer-quality evaluation
  api/                FastAPI service
  config.py           settings from .env
tests/                pytest tests
db/init.sql           database setup (runs when the database is first created)
docker-compose.yml    Postgres + pgvector
evals/                golden dataset and eval results (data, not code)
notebooks/            experiments and learning notebooks, one folder per week and day
data/papers/          PDFs (git-ignored)
course/               the 14-day study guides
parking-lot/          deferred ideas and ready-to-use extras (e.g. the CI workflow)
```

## Roadmap

- [x] Day 0: project skeleton
- [x] Day 1: LLM and embedding fundamentals
- [x] Day 2: ingestion and chunking
- [x] Day 3: embeddings and vector store
- [x] Day 4: baseline RAG with citations
- [x] Days 5–7: evaluation suite
- [x] Days 8–9: hybrid search and reranking
- [x] Days 10–11: API, guardrails, tracing
- [ ] Days 12–14: deploy, demo (CI ✅ done early)
