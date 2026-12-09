"""Answer a question from the papers: search → prompt → LLM → citations."""

import argparse
import time

from pydantic import BaseModel

from research_rag.config import get_settings
from research_rag.generation.citations import Citation, extract_citations
from research_rag.generation.guardrails import (
    check_input,
    is_answerable,
    redact_pii,
    remove_fake_citations,
)
from research_rag.generation.llm import generate
from research_rag.generation.prompts import NO_ANSWER, PROMPT_VERSION, build_prompt
from research_rag.retrieval.retrieve import retrieve
from research_rag.retrieval.search import RetrievedChunk
from research_rag.tracing import Trace

BLOCKED_ANSWER = "I can only answer questions about the research papers."


class Answer(BaseModel):
    """Everything about one answered question, so it can be shown, logged or evaluated."""

    question: str
    text: str
    citations: list[Citation]
    chunks: list[RetrievedChunk]
    answered: bool  # False when the model said it doesn't know
    prompt_version: str
    latency_ms: int
    blocked_reason: str | None = None  # set when a guardrail stopped the question
    trace_id: str | None = None  # look this up in data/traces/traces.jsonl


def answer(question: str, k: int = 5, min_year: int | None = None) -> Answer:
    """Run the full RAG pipeline for one question."""
    start = time.perf_counter()
    trace = Trace(question)  # ← trace

    check = check_input(question)
    trace.step("input_check", allowed=check.allowed, reason=check.reason)  # ← trace
    if not check.allowed:
        trace.save()  # ← trace
        return Answer(
            question=question,
            text=BLOCKED_ANSWER,
            citations=[],
            chunks=[],
            answered=False,
            prompt_version=PROMPT_VERSION,
            latency_ms=int((time.perf_counter() - start) * 1000),
            blocked_reason=check.reason,
            trace_id=trace.trace_id,
        )

    chunks = retrieve(question, k=k, min_year=min_year)
    top_chunks = []
    for chunk in chunks:
        top_chunks.append({"id": chunk.id, "score": round(chunk.similarity, 3)})
    trace.step("retrieve", top_chunks=top_chunks, min_year=min_year)  # ← trace

    settings = get_settings()
    if settings.rerank and not is_answerable(chunks, settings.min_relevance):
        top_score = top_chunks[0]["score"] if top_chunks else None
        trace.step("relevance_check", passed=False, top_score=top_score)  # ← trace
        trace.save()  # ← trace
        return Answer(
            question=question,
            text=NO_ANSWER,
            citations=[],
            chunks=chunks,
            answered=False,
            prompt_version=PROMPT_VERSION,
            latency_ms=int((time.perf_counter() - start) * 1000),
            blocked_reason="no relevant chunks",
            trace_id=trace.trace_id,
        )
    trace.step("relevance_check", passed=True)  # ← trace

    prompt = build_prompt(question, chunks)
    text = generate(prompt)
    trace.step("generate", prompt_version=PROMPT_VERSION, raw_answer=text)  # ← trace

    text = remove_fake_citations(text, len(chunks))
    text = redact_pii(text)
    citations = extract_citations(text, chunks)
    answered = NO_ANSWER.lower() not in text.lower()
    citation_numbers = []
    for citation in citations:
        citation_numbers.append(citation.number)
    trace.step("output_check", citations=citation_numbers, answered=answered)  # ← trace
    trace.save()  # ← trace

    latency_ms = int((time.perf_counter() - start) * 1000)
    return Answer(
        question=question,
        text=text,
        citations=citations,
        chunks=chunks,
        answered=answered,
        prompt_version=PROMPT_VERSION,
        latency_ms=latency_ms,
        trace_id=trace.trace_id,
    )


def main() -> None:
    """Command line: python -m research_rag.rag "your question" """
    parser = argparse.ArgumentParser(description="Ask the papers a question.")
    parser.add_argument("question", help="the question to answer")
    parser.add_argument("-k", type=int, default=5, help="how many chunks to retrieve")
    parser.add_argument("--min-year", type=int, help="only search papers from this year onwards")
    args = parser.parse_args()

    result = answer(args.question, k=args.k, min_year=args.min_year)

    print(result.text)
    print()
    if result.citations:
        print("Sources:")
        for citation in result.citations:
            print(f"  [{citation.number}] {citation.source}, page {citation.page_number}")
    print(f"\n({result.latency_ms} ms · prompt {result.prompt_version})")


if __name__ == "__main__":
    main()
