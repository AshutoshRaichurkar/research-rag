import pytest

from research_rag.config import get_settings
from research_rag.retrieval import rerank as rerank_module
from research_rag.retrieval import retrieve as retrieve_module
from research_rag.retrieval.rerank import rerank
from research_rag.retrieval.search import RetrievedChunk


def make_chunk(chunk_id: str, text: str) -> RetrievedChunk:
    return RetrievedChunk(id=chunk_id, source="paper.pdf", page_number=1, text=text, similarity=0.5)


class FakeReranker:
    """Stands in for the real cross-encoder: scores a pair by how often 'inference' appears."""

    def predict(self, pairs):
        scores = []
        for _question, text in pairs:
            scores.append(text.count("inference"))
        return scores


@pytest.fixture
def fake_reranker(monkeypatch):
    def fake_get_reranker():
        return FakeReranker()

    monkeypatch.setattr(rerank_module, "get_reranker", fake_get_reranker)


@pytest.fixture
def clean_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


CHUNKS = [
    make_chunk("training", "LoRA training latency on GPUs"),
    make_chunk("inference", "no additional inference latency, inference is unchanged"),
    make_chunk("other", "a table of numbers"),
]


def test_rerank_moves_best_match_to_the_top(fake_reranker):
    results = rerank("Does LoRA add inference latency?", CHUNKS, top_n=2)
    assert results[0].id == "inference"
    assert len(results) == 2


def test_rerank_score_replaces_similarity(fake_reranker):
    results = rerank("Q?", CHUNKS, top_n=1)
    assert results[0].similarity == 2.0


def test_rerank_keeps_original_order_on_ties(fake_reranker):
    tied = [make_chunk("first", "x"), make_chunk("second", "y")]
    ids = []
    for result in rerank("Q?", tied, top_n=2):
        ids.append(result.id)
    assert ids == ["first", "second"]


def test_rerank_empty_list(fake_reranker):
    assert rerank("Q?", [], top_n=5) == []


def test_retrieve_fetches_more_candidates_when_rerank_is_on(
    monkeypatch, fake_reranker, clean_settings
):
    monkeypatch.setenv("RETRIEVAL_MODE", "hybrid")
    monkeypatch.setenv("RERANK", "true")
    monkeypatch.setenv("RERANK_CANDIDATES", "20")
    asked_for = []

    def fake_hybrid(question, k, min_year=None):
        asked_for.append(k)
        return CHUNKS

    monkeypatch.setattr(retrieve_module, "hybrid_search", fake_hybrid)
    results = retrieve_module.retrieve("Does LoRA add inference latency?", k=1)
    assert asked_for == [20]  # fetched 20 candidates...
    assert results[0].id == "inference"  # ...and the reranker picked the best one
