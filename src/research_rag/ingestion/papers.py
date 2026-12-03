"""Paper metadata (title, year): read data/papers.csv and load it into the papers table."""

import csv
from pathlib import Path

from pydantic import BaseModel

from research_rag.embeddings.store import connect
from research_rag.paths import DATA_DIR

PAPERS_CSV = DATA_DIR / "papers.csv"

UPSERT_PAPER_SQL = """
INSERT INTO papers (source, title, year)
VALUES (%(source)s, %(title)s, %(year)s)
ON CONFLICT (source) DO UPDATE SET title = EXCLUDED.title, year = EXCLUDED.year
"""


class Paper(BaseModel):
    source: str  # file name, matches document_chunks.source
    title: str
    year: int


def read_papers(path: Path = PAPERS_CSV) -> list[Paper]:
    """Read one Paper per CSV row."""
    papers = []
    with open(path, newline="") as file:
        for row in csv.DictReader(file):
            papers.append(Paper.model_validate(row))
    return papers


def load_papers(path: Path = PAPERS_CSV) -> int:
    """Upsert every paper into the papers table. Safe to re-run."""
    rows = []
    for paper in read_papers(path):
        rows.append(paper.model_dump())
    with connect() as conn:
        with conn.cursor() as cursor:
            cursor.executemany(UPSERT_PAPER_SQL, rows)
        conn.commit()
    return len(rows)


if __name__ == "__main__":
    print(f"Loaded {load_papers()} papers into the papers table")
