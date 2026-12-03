import pytest

from research_rag.retrieval import hybrid
from research_rag.retrieval.hybrid import rrf_merge, rrf_scores
from research_rag.retrieval.search import RetrievedChunk

# The course's worked example: vector ranks A=1, C=2, B=3; keyword ranks B=1, D=2, C=4.
VECTOR = ["A", "C", "B"]
KEYWORD = ["B", "D", "E", "C"]


def test_rrf_matches_worked_example():
    assert rrf_merge([VECTOR, KEYWORD])[:4] == ["B", "C", "A", "D"]


def test_rrf_score_adds_both_lists():
    scores = rrf_scores([VECTOR, KEYWORD])
    assert scores["B"] == pytest.approx(1 / 63 + 1 / 61)
    assert scores["A"] == pytest.approx(1 / 61)


def make_chunk(chunk_id: str) -> RetrievedChunk:
    return RetrievedChunk(
        id=chunk_id, source="paper.pdf", page_number=1, text="...", similarity=0.5
    )


def test_hybrid_merges_both_searches(monkeypatch):
    def fake_vector(question, k, min_year=None):
        return [make_chunk("A"), make_chunk("C"), make_chunk("B")]

    def fake_keyword(question, k, min_year=None):
        return [make_chunk("B"), make_chunk("D")]

    monkeypatch.setattr(hybrid, "search", fake_vector)
    monkeypatch.setattr(hybrid, "keyword_search", fake_keyword)

    results = hybrid.hybrid_search("Q?", k=3)
    ids = []
    for result in results:
        ids.append(result.id)
    assert ids == ["B", "A", "C"]  # B: in both lists; A: #1 vector; C: #2 vector
    assert results[0].similarity == pytest.approx(1 / 63 + 1 / 61)
