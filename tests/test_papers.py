import psycopg
import pytest

from research_rag.ingestion.papers import read_papers
from research_rag.retrieval.search import search


def test_papers_csv_is_valid():
    papers = read_papers()
    assert len(papers) == 12
    sources = set()
    for paper in papers:
        assert paper.source.endswith(".pdf")
        assert 2015 <= paper.year <= 2026
        sources.add(paper.source)
    assert len(sources) == 12  # no duplicates


def test_min_year_filter_only_returns_recent_papers():
    recent = set()
    for paper in read_papers():
        if paper.year >= 2023:
            recent.add(paper.source)
    try:
        results = search("What is LoRA and how does low-rank adaptation work?", k=10, min_year=2023)
    except psycopg.OperationalError:
        pytest.skip("Postgres is not running (run: make up)")
    except psycopg.errors.UndefinedTable:
        pytest.skip("papers table missing (run: make migrate)")
    if not results:
        pytest.skip("papers table is empty (run: make load-papers)")
    for result in results:
        assert result.source in recent
