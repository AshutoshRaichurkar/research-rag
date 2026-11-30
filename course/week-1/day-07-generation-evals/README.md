# Day 7: Generation evals and your first experiment

**Goal:** measure answer quality, then run your first real experiment: which chunking strategy wins?

## What you'll study

- **Faithfulness**: is every claim backed by the context?
- **Answer relevance**: does it actually answer the question?
- **LLM-as-judge** and its weaknesses
- Scoring "I don't know" on unanswerable questions
- Running an **A/B experiment**

## Explained simply

### Faithfulness: the fact-checker
Break the answer into separate claims and check each one against the retrieved chunks.

> **Answer:** "QLoRA uses 4-bit NF4 quantization [2] and was trained on 1,000 GPUs."
>
> - Claim 1: "uses 4-bit NF4 quantization" → found in chunk [2] ✅
> - Claim 2: "trained on 1,000 GPUs" → not in any chunk ❌
>
> **Faithfulness = 1/2 = 0.5**

Low faithfulness means the model is **adding things** that aren't in your papers. That's hallucination, even when retrieval worked.

![Faithfulness checks each claim in the answer against the retrieved chunks.](fig-faithfulness.png)

*Faithfulness checks each claim in the answer against the retrieved chunks.*

### Answer relevance: did it answer what was asked?
Q: "How much memory does QLoRA save?" A: "QLoRA was published in 2023 by Dettmers et al. [2]" is faithful (true and cited) but **doesn't answer the question**.

### LLM-as-judge: a teaching assistant grading essays
Checking hundreds of claims by hand is slow, so you ask an LLM to grade, with a strict rubric. It's useful but imperfect:
- Judges favor longer answers
- A small local model is a weaker judge than a large one
- **Fix:** grade 10 answers yourself and check that the judge agrees with you on most of them

### An experiment: change one thing, measure everything
Run the full eval with fixed-size chunks, then again with section-based chunks (Day 2 stretch). Same questions, same model, same k. **Only one variable changes.** The numbers decide, not your intuition.

![What an A/B result looks like: one variable changed, every metric compared.](fig-ab-test.png)

*What an A/B result looks like: one variable changed, every metric compared.*

## Diagram

![Diagram](diagram-1.png)

<details>
<summary>Diagram source (Mermaid)</summary>

```mermaid
flowchart TB
    Q[Golden question] --> RAG["rag.answer()"]
    RAG --> A[Answer + retrieved chunks]
    A --> J1["Judge: split into claims,<br/>check each against chunks"]
    A --> J2["Judge: does it answer<br/>the question? (1–5)"]
    A --> J3{"Unanswerable<br/>question?"}
    J3 -->|yes| IDK["Did it say 'I don't know'?"]
    J1 --> F[Faithfulness]
    J2 --> R[Relevance]
    IDK --> AB[Abstention accuracy]
    F --> OUT[(results JSON + README table)]
    R --> OUT
    AB --> OUT
```

</details>

## Tools and services

| Tool | Use today |
| --- | --- |
| Ollama (llama3.1:8b) as judge | Free, local grading |
| Ragas (optional) | Ready-made faithfulness and relevance metrics. Its API changes often, so follow the docs for the version you install and configure it to use Ollama. |
| Your own judge prompt | Recommended first: about 40 lines, and you'll understand every part |

## What to implement

- [ ] `src/research_rag/evals/judge.py`: two prompts that return JSON:
  - faithfulness: `{"claims": [{"claim": "...", "supported": true}], "score": 0.5}`
  - relevance: `{"score": 1-5, "reason": "..."}`
- [ ] Parse the JSON defensively: if the judge returns broken JSON, retry once, then mark the item `judge_error` (never crash the run)
- [ ] `src/research_rag/evals/generation_eval.py`: run `rag.answer()` on every question and compute faithfulness, relevance and **abstention accuracy** (share of unanswerable questions answered "I don't know")
- [ ] `src/research_rag/evals/run.py`: one command runs retrieval + generation evals and writes one results file
- [ ] Hand-grade 10 answers and record how often the judge agreed with you
- [ ] **Experiment:** fixed vs. section chunking. Add both rows to the README table and keep the winner.

## Done when

The README table has baseline recall@5, MRR, faithfulness, relevance and abstention accuracy, and you've picked a chunking strategy using numbers.

## Week 1 checkpoint

Commit, push, and reread your `LEARNINGS.md`. You now have the core of a portfolio project that most applicants don't: a RAG system with measurements.

## As built (what we actually did)

```
golden (18) ─► rag.answer() ─► answered? ──no──► abstention (unanswerable) / false refusal (answerable)
                                   │yes (answerable)
                                   ├─► judge: claims ✅/❌ ─► Python: supported/total = faithfulness
                                   └─► judge: 1–5 ─────────► relevance
```

| Plan | What we did | Why |
| --- | --- | --- |
| Judge prompt returns JSON | Ollama `format: "json"` + Pydantic shape check + 1 retry at temperature 0.3 | Ollama guarantees valid JSON, not the right shape; a temperature-0 retry repeats the same mistake |
| Judge computes the score | Judge only says supported yes/no; **Python** computes the share | LLMs are bad at arithmetic |
| Judge handles refusals | **Code** skips the judge for refusals | Judge v2 counted "I don't know" as a supported claim |
| Relevance on every question | Only on answerable ones | A correct refusal would score relevance 1 and be punished |
| Hand-grade 10 answers | Graded the 5 answered ones on 2 metrics → **60% agreement** | The judge gave 1.0 to a garbled (q009) and a partly invented (q010) answer |
| Experiment: fixed vs section chunking | Experiment: **junk filter** on/off (`JUNK_FILTER`) | Day 6's failure analysis pointed at references, tables and title headers |
| `run.py` for both evals | Not built; `make eval-retrieval` and `make eval-generation` instead | Kept simple |

**Judge versions:** v1 took claims from the context (18 invented claims for "I don't know"); v2 puts the answer first in `<answer>` tags. Judge prompts are versioned like the RAG prompt, because changing the judge changes the scores.

**A/B result (only the junk filter changed):**

| | A: baseline | B: junk filter |
| --- | --- | --- |
| Chunks | 1,389 | 631 |
| recall@5 / MRR | **0.50 / 0.39** | 0.40 / 0.32 |
| recall@10 | 0.60 | **0.80** |
| abstention | 0.875 | **1.0** |
| false refusals | 0.50 | 0.50 |

**Decision: keep A.** What the LLM reads (top 5) didn't improve; the junk was replaced by related-work chunks, and B drops all appendices (half the corpus), a cost the golden set can't measure (eval blind spot). The filter code stays, switched off. Re-ingesting changed every chunk ID, so B needed relabelling (same passages, found again by exact phrase); A's labels were restored with `git checkout`.

**Caveats:** 10 answerable questions (1 question = 0.10); faithfulness from an 8B judge is not trustworthy.
