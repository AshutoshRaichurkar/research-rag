"""One entry point for retrieval, controlled by .env:

RETRIEVAL_MODE=vector|hybrid  which search finds the candidates
RERANK=true|false             whether a cross-encoder re-sorts them
"""

from research_rag.config import get_settings
from research_rag.retrieval.hybrid import hybrid_search
from research_rag.retrieval.rerank import rerank
from research_rag.retrieval.search import RetrievedChunk, search


def retrieve(question: str, k: int = 5, min_year: int | None = None) -> list[RetrievedChunk]:
    """Return the top k chunks using the configured search (and reranker, if on)."""
    settings = get_settings()

    # With reranking, fetch more candidates first (e.g. 20), then let the reranker pick k.
    fetch = settings.rerank_candidates if settings.rerank else k
    if settings.retrieval_mode == "hybrid":
        candidates = hybrid_search(question, k=fetch, min_year=min_year)
    else:
        candidates = search(question, k=fetch, min_year=min_year)

    if settings.rerank:
        return rerank(question, candidates, top_n=k)
    return candidates
