"""Junk filters for ingestion (Day 7 experiment B).

Day 6 showed reference lists, tables and title/author headers crowding real text out of the top 5.
"""

import re

from research_rag.ingestion.models import Chunk, Page

ABSTRACT_HEADING = re.compile(r"^\s*(Abstract|ABSTRACT)\b", re.MULTILINE)
REFERENCES_HEADING = re.compile(r"^\s*(References|REFERENCES|Bibliography)\s*$", re.MULTILINE)
NUMBER_WORD = re.compile(r"[\d.,%±()\-–]+")  # "65.2", "(41.5)", "±.4", "1,000"
TABLE_NUMBER_SHARE = 0.35  # a chunk where 35%+ of the words are numbers is a table


def strip_title_header(pages: list[Page]) -> list[Page]:
    """Remove the title, author names and emails above 'Abstract' on the first page."""
    if not pages:
        return pages
    first = pages[0]
    match = ABSTRACT_HEADING.search(first.text)
    if match is None:
        return pages
    new_first = first.model_copy(update={"text": first.text[match.start() :]})
    return [new_first] + pages[1:]


def cut_at_references(pages: list[Page]) -> list[Page]:
    """Keep only the text before the 'References' heading; drop the references and appendices."""
    kept = []
    for page in pages:
        match = REFERENCES_HEADING.search(page.text)
        if match is None:
            kept.append(page)
            continue
        before = page.text[: match.start()]
        if before.strip():
            kept.append(page.model_copy(update={"text": before}))
        break  # everything after the heading is dropped
    return kept


def number_share(text: str) -> float:
    """Share of words that are numbers. Tables are mostly numbers."""
    words = text.split()
    if not words:
        return 0.0
    numbers = 0
    for word in words:
        if NUMBER_WORD.fullmatch(word):
            numbers += 1
    return numbers / len(words)


def drop_table_chunks(chunks: list[Chunk]) -> list[Chunk]:
    """Remove chunks that are mostly numbers (tables)."""
    kept = []
    for chunk in chunks:
        if number_share(chunk.text) < TABLE_NUMBER_SHARE:
            kept.append(chunk)
    return kept
