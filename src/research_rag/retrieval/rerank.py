"""Rerank: re-read the top candidates with a cross-encoder and keep the best few.

A cross-encoder reads the question and a chunk TOGETHER and scores how well that chunk
answers that question. More accurate than comparing two separate vectors, but slower,
so we only use it on the ~20 candidates that search already found.
"""

from functools import lru_cache

from sentence_transformers import CrossEncoder

from research_rag.config import get_settings
from research_rag.retrieval.search import RetrievedChunk


@lru_cache
def get_reranker() -> CrossEncoder:
    """Load the reranker model the first time it's needed (downloads once), then reuse it."""
    return CrossEncoder(get_settings().rerank_model)


def rerank(question: str, chunks: list[RetrievedChunk], top_n: int = 5) -> list[RetrievedChunk]:
    """Score every (question, chunk) pair and return the top_n chunks, best first.

    `similarity` holds the reranker score here (any number; higher = better match).
    """
    if not chunks:
        return []

    pairs = []
    for chunk in chunks:
        pairs.append((question, chunk.text))
    scores = get_reranker().predict(pairs)

    ranked = []
    for index, score in enumerate(scores):
        ranked.append((float(score), -index))  # -index: on a tie, keep the earlier chunk first
    ranked.sort(reverse=True)  # highest score first

    top = []
    for score, negative_index in ranked[:top_n]:
        chunk = chunks[-negative_index]
        top.append(chunk.model_copy(update={"similarity": score}))
    return top
