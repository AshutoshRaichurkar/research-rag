"""One entry point for retrieval: picks vector or hybrid search from the RETRIEVAL_MODE setting."""

from research_rag.config import get_settings
from research_rag.retrieval.hybrid import hybrid_search
from research_rag.retrieval.search import RetrievedChunk, search


def retrieve(question: str, k: int = 5) -> list[RetrievedChunk]:
    """Return the top k chunks using the configured mode (vector or hybrid)."""
    if get_settings().retrieval_mode == "hybrid":
        return hybrid_search(question, k=k)
    return search(question, k=k)
