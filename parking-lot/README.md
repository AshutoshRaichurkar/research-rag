# Parking lot

Ideas and work we've deliberately put aside for later, so nothing gets forgotten.
When you pick one up, move it out of this list (and into a commit).

| Item | Why it's parked | When to pick it up | How |
| --- | --- | --- | --- |
| **CD: deploy automatically after CI passes** | Nothing to deploy until the API (Day 10) and AWS (Day 12) exist | Day 12 | Add a deploy job that runs only when CI is green. |
| **Chunk with the embedding model's own tokenizer** | 3 of 1,405 chunks (0.2%) go over MiniLM's 254-token limit and get truncated | Day 7 | Count tokens with the embedding model's tokenizer (or try `CHUNK_SIZE=180`) and compare retrieval metrics. |
| **Sentence-aware chunking** | Chunks start and end mid-sentence | Day 7 | Cut at sentence or section boundaries; compare against fixed-size chunks with evals. |
| **Junk filter: smarter version** | Tried on Day 7 (`JUNK_FILTER=true`): recall@5 0.50 → 0.40, so it's **off**. Cutting at "References" also drops appendices, which the golden set can't measure | After Day 8–9 | Remove only the reference list (keep appendices), or drop chunks by a reference-likeness score; add appendix questions to the golden set first. |
| **Stronger judge model** | Llama 3.1 8B as judge agreed with hand grades 60% of the time and gave 1.0 faithfulness to wrong answers | When faithfulness numbers matter (Day 13 demo) | Use a bigger model (e.g. Llama 70B or a hosted model) as judge; re-check agreement on the same hand-graded answers. |
| **More golden questions (30+), incl. appendix questions** | 10 answerable questions: 1 question = 0.10, so small changes are noise | Before Day 8 comparisons | Add questions per paper, including some answered only in appendices. |
| **Exact numbers in questions** | q007 ("65.2%") is still a miss with hybrid search, and Llama answered with a number from the wrong table | Day 9 (reranking) or later | Check whether reranking helps; consider keeping numbers as keywords and adding more number questions to the golden set. |
| **Re-check q009 labels** | Keyword search ranked HyDE ::0007/::0008 high; they may answer q009 on their own but aren't labelled | Before the next comparison | Check with `find_chunks` and add only if they answer alone. |
| **Langfuse (tracing UI)** | Day 11 traces go to a local JSONL file | When a dashboard helps (Day 14 demo) | Sign up, add keys to `.env`, send each `Trace` step as a Langfuse span. |
| **Guard streamed output** | PII masking and citation cleaning only run on `/ask`; `/ask/stream` sends words as they're written | Before real users | Hold back a few tokens at a time and clean them, or clean the `done` event and let the client replace the text. |
| **Remove footnotes from page text** | Footnotes bleed into body text | Only if evals show it hurts | Detect footnote lines at the bottom of a page. |

## CI: done (moved out of the parking lot)

`.github/workflows/ci.yml` runs lint and tests on every PR and on merges to `develop`/`main` (database tests skip in CI).

Local equivalents:

- `make lint`: style check without changing anything
- `make format`: fix import order and formatting automatically
- `make check`: lint + tests, the same as CI would run
- ruff skips `notebooks/` and `course/`, and its version is pinned in `pyproject.toml`
