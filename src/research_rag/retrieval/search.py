"""Find the chunks whose meaning is closest to a question."""

from pydantic import BaseModel

from research_rag.embeddings.embedder import embed_texts
from research_rag.embeddings.store import connect


class RetrievedChunk(BaseModel):
    """One search result: a chunk plus how similar it is to the question."""

    id: str
    source: str
    page_number: int
    text: str
    similarity: float  # 1 = same meaning, 0 = unrelated


# Optional filter: only papers from min_year onwards. When min_year is None, it matches everything.
# The value is always passed as a parameter, never pasted into the SQL string (no SQL injection).
YEAR_FILTER = (
    "(%(min_year)s::int IS NULL"
    " OR source IN (SELECT source FROM papers WHERE year >= %(min_year)s))"
)


SEARCH_SQL = f"""
SELECT id, source, page_number, text,
       1 - (embedding <=> %(question)s) AS similarity
FROM document_chunks
WHERE {YEAR_FILTER}
ORDER BY embedding <=> %(question)s
LIMIT %(k)s
"""


def search(question: str, k: int = 5, min_year: int | None = None) -> list[RetrievedChunk]:
    """Embed the question and return the k chunks closest in meaning, best first."""
    question_vector = embed_texts([question])[0]

    with connect() as conn:
        params = {"question": question_vector, "k": k, "min_year": min_year}
        rows = conn.execute(SEARCH_SQL, params).fetchall()

    results = []
    for chunk_id, source, page_number, text, similarity in rows:
        result = RetrievedChunk(
            id=chunk_id,
            source=source,
            page_number=page_number,
            text=text,
            similarity=float(similarity),
        )
        results.append(result)
    return results
