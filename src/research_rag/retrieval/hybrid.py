"""Hybrid search: ask both librarians, then merge their lists with Reciprocal Rank Fusion (RRF)."""

from research_rag.retrieval.keyword import keyword_search
from research_rag.retrieval.search import RetrievedChunk, search

RRF_K = 60  # standard constant: stops the #1 spot from dominating
CANDIDATES = 20  # how many results to take from EACH search before merging


def rrf_scores(ranked_lists: list[list[str]], k_const: int = RRF_K) -> dict[str, float]:
    """Give every chunk 1 / (k_const + rank) points per list it appears in, and add them up."""
    scores = {}
    for ranked_ids in ranked_lists:
        for rank, chunk_id in enumerate(ranked_ids, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (k_const + rank)
    return scores


def rrf_merge(ranked_lists: list[list[str]], k_const: int = RRF_K) -> list[str]:
    """Merge several ranked lists of chunk IDs into one, highest RRF score first."""
    scores = rrf_scores(ranked_lists, k_const)
    return sorted(scores, key=scores.get, reverse=True)


def hybrid_search(
    question: str, k: int = 5, candidates: int = CANDIDATES, min_year: int | None = None
) -> list[RetrievedChunk]:
    """Vector search + keyword search, merged with RRF. Returns the top k chunks.

    `similarity` holds the RRF score here (about 0.01-0.04), a third scale again.
    """
    vector_results = search(question, k=candidates, min_year=min_year)
    keyword_results = keyword_search(question, k=candidates, min_year=min_year)

    chunks_by_id = {}
    vector_ids = []
    for result in vector_results:
        chunks_by_id[result.id] = result
        vector_ids.append(result.id)
    keyword_ids = []
    for result in keyword_results:
        chunks_by_id.setdefault(result.id, result)
        keyword_ids.append(result.id)

    scores = rrf_scores([vector_ids, keyword_ids])
    merged = []
    for chunk_id in rrf_merge([vector_ids, keyword_ids])[:k]:
        chunk = chunks_by_id[chunk_id].model_copy(update={"similarity": scores[chunk_id]})
        merged.append(chunk)
    return merged
