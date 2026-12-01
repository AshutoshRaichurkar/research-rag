import psycopg
import pytest

from research_rag.retrieval.keyword import keyword_search


def run_or_skip(question: str, k: int = 5):
    try:
        return keyword_search(question, k=k)
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running (run: make up)")
    except psycopg.errors.UndefinedColumn:
        pytest.skip("text_search column missing (run: make migrate)")


def test_exact_term_finds_its_paper():
    results = run_or_skip("What is HyDE?")
    assert results
    assert results[0].source == "2212.10496.pdf"


def test_results_are_best_first():
    results = run_or_skip("faithfulness answer relevance context relevance", k=5)
    for earlier, later in zip(results, results[1:], strict=False):
        assert earlier.similarity >= later.similarity


def test_only_stop_words_returns_nothing():
    assert run_or_skip("what is the") == []
