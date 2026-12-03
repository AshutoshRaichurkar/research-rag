"""Find the chunks that contain the question's words (keyword / full-text search)."""

from research_rag.embeddings.store import connect
from research_rag.retrieval.search import YEAR_FILTER, RetrievedChunk

# plainto_tsquery turns the question into root words joined by AND:
#   "What is HyDE and how does it retrieve documents?" -> 'hyde' & 'retriev' & 'document'
# AND is too strict for long questions (a chunk must contain EVERY word), so we swap
# AND (&) for OR (|) and let ts_rank_cd put the chunks matching the most words first.
QUERY = "replace(plainto_tsquery('english', %(question)s)::text, ' & ', ' | ')::tsquery"

KEYWORD_SQL = f"""
SELECT id, source, page_number, text,
       ts_rank_cd(text_search, {QUERY}) AS score
FROM document_chunks
WHERE text_search @@ {QUERY}
 AND {YEAR_FILTER}
ORDER BY score DESC
LIMIT %(k)s
"""


def keyword_search(question: str, k: int = 5, min_year: int | None = None) -> list[RetrievedChunk]:
    """Return the k chunks that best match the question's words, best first.

    `similarity` holds the keyword score here. It's on a different scale from vector
    similarity (usually 0.0-0.1), so never compare the two numbers directly.
    """
    with connect() as conn:
        params = {"question": question, "k": k, "min_year": min_year}
        rows = conn.execute(KEYWORD_SQL, params).fetchall()

    results = []
    for chunk_id, source, page_number, text, score in rows:
        result = RetrievedChunk(
            id=chunk_id,
            source=source,
            page_number=page_number,
            text=text,
            similarity=float(score),
        )
        results.append(result)
    return results
