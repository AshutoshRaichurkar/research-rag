# Day 9: Reranking and metadata filtering

**Goal:** add a second-stage reranker that reorders candidates more accurately, add metadata filters, and measure the quality vs. speed tradeoff.

## What you'll study

- **Bi-encoders vs. cross-encoders**
- **Two-stage retrieval**: retrieve many cheaply, rerank a few carefully
- **Latency** budgets
- **Metadata filtering** ("only papers from 2024")

## Explained simply

### Hiring: resume screen, then interview
- **Stage 1, resume screen (bi-encoder):** you skim 1,000 resumes in an hour. Fast, but shallow. That's your embedding search: question and chunk are embedded **separately** and compared as vectors.
- **Stage 2, interview (cross-encoder):** you talk to the top 20 candidates in depth. Slow, but accurate. A cross-encoder reads the question **and** the chunk **together** and scores how well that chunk answers that question.

You'd never interview all 1,000. That's why you rerank only the top 20.

| | Bi-encoder (embeddings) | Cross-encoder (reranker) |
| --- | --- | --- |
| Reads | question and chunk separately | question and chunk together |
| Speed | very fast; chunk vectors precomputed | slow; one model run per pair |
| Accuracy | good | better |
| Used for | searching thousands of chunks | reordering the top 20 |

![How many chunks each stage handles, using this project's 1,405 chunks.](fig-funnel.png)

*How many chunks each stage handles, using this project's 1,405 chunks.*

![Why the reranker is slower but more accurate: it reads the question and the chunk together.](fig-bi-vs-cross.png)

*Why the reranker is slower but more accurate: it reads the question and the chunk together.*

### Example of what reranking fixes
Question: "Does LoRA increase inference latency?"
- Embedding search ranks a chunk about **training** latency first, because it shares many words.
- The cross-encoder sees that the question is about **inference** and moves the chunk saying "no additional inference latency" to the top.

### Metadata filtering: narrowing the shelf first
"What did 2024 papers say about quantization?" There's no need to search 2021 papers at all. Filter with SQL `WHERE`, then search. Your data engineering skills apply directly here.

## Diagram

![Diagram](diagram-1.png)

<details>
<summary>Diagram source (Mermaid)</summary>

```mermaid
flowchart LR
    Q[Question] --> H["Stage 1: hybrid search<br/>top 20 candidates<br/>(~20 ms)"]
    H --> X["Stage 2: cross-encoder<br/>scores 20 (question, chunk) pairs<br/>(~200–500 ms on CPU)"]
    X --> T[Top 5 → prompt]
    F["Optional filter<br/>WHERE year >= 2024"] -.-> H
```

</details>

The timings are rough CPU estimates. Measure your own.

## Tools and services

| Tool | Use today |
| --- | --- |
| `sentence_transformers.CrossEncoder` | Run the reranker |
| `cross-encoder/ms-marco-MiniLM-L-6-v2` | Small, fast reranker model (downloads on first use) |
| `time.perf_counter()` | Measure latency |

## What to implement

- [ ] `src/research_rag/retrieval/rerank.py`:
  ```python
  from sentence_transformers import CrossEncoder

  _model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


  def rerank(query, chunks, top_n=5):
      pairs = [(query, chunk.text) for chunk in chunks]
      scores = _model.predict(pairs)

      scored = []
      for chunk, score in zip(chunks, scores):
          scored.append((score, chunk.id, chunk))  # id breaks ties
      scored.sort(reverse=True)  # highest score first

      top = []
      for score, chunk_id, chunk in scored[:top_n]:
          top.append(chunk)
      return top
  ```
- [ ] Add `RERANK=true|false` and `RERANK_CANDIDATES=20` to settings
- [ ] Record **latency per stage** (embed, search, rerank, generate) in every `Answer`
- [ ] Add `title`, `year` and `authors` columns to `document_chunks`, filled at ingestion from the PDF metadata or a small `papers.csv`
- [ ] `search(..., filters={"year_gte": 2024})` adds a parameterized `WHERE` clause (never string-concatenate user input into SQL)
- [ ] Run evals for **vector / hybrid / hybrid + rerank**. Add retrieval metrics **and** p50 latency to the README table.

## Done when

The README table shows all three configs with quality and latency, and you've chosen a default with a one-sentence justification.

## As built (what we actually did)

```
question ─► hybrid search: top 20 (fast screen) ─► cross-encoder reads 20 (question, chunk) pairs ─► best 5 ─► Llama
              ▲
   optional: WHERE source IN (SELECT source FROM papers WHERE year >= min_year)
```

| Plan | What we did | Why |
| --- | --- | --- |
| Load the CrossEncoder at import | `get_reranker()` with `@lru_cache` (lazy) | Nothing downloads or loads unless `RERANK=true`; tests and CI stay fast |
| `title`, `year`, `authors` columns on `document_chunks` | A separate `papers` table (source PK, title, year) from `data/papers.csv`, joined by `source` | Like a dimension table: 12 rows instead of copying metadata onto 1,389 chunks; no re-embedding |
| `filters={"year_gte": 2024}` | `min_year` parameter through `rag → retrieve → hybrid → search + keyword_search`, plus `--min-year` | One clear filter; always a SQL parameter (no injection) |
| Latency per stage in every Answer | Measured overall p50 per config; stage timing cell in the notebook | Kept simple |

**Results (only `RERANK` changed, hybrid search in both):**

| | Hybrid | Hybrid + rerank |
| --- | --- | --- |
| recall@1 | 0.30 | **0.70** |
| recall@5 | 0.70 | **0.90** |
| MRR | 0.45 | **0.78** |
| abstention | 1.0 | 1.0 |
| false refusals | 0.30 | **0.10** |
| relevance | 4.7 | 4.6 |
| p50 latency | 2.9 s | 3.1 s |

**Per question:** q001 #2→#1, q004 #2→#1, q005 miss→#3, q008 #5→#1, q009 #5→#2, q010 #8→#1; q007 (65.2%) still a miss.

**Decision: keep hybrid + rerank**: every retrieval metric improved a lot, for about 0.2 s per answer. Caveats: 10 answerable questions; q007 still answered with a number from the wrong table; relevance dipped slightly only because more partial answers got through instead of refusals.

**Filter check:** `make ask Q="What is HyDE?"` answers; with `--min-year 2023` it says "I don't know" (HyDE is a 2022 paper).
