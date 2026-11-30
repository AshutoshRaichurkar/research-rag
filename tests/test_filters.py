from research_rag.ingestion.filters import (
    cut_at_references,
    drop_table_chunks,
    number_share,
    strip_title_header,
)
from research_rag.ingestion.models import Chunk, Page


def make_page(number: int, text: str) -> Page:
    return Page(source="paper.pdf", page_number=number, text=text)


def make_chunk(text: str) -> Chunk:
    return Chunk(
        id="paper.pdf::0000",
        source="paper.pdf",
        page_number=1,
        chunk_index=0,
        text=text,
        token_count=10,
    )


def test_title_header_removed():
    pages = [make_page(1, "My Paper\nAda Lovelace\nada@x.org\nAbstract\nWe study X.")]
    assert strip_title_header(pages)[0].text == "Abstract\nWe study X."


def test_no_abstract_leaves_page_alone():
    pages = [make_page(1, "No heading here.")]
    assert strip_title_header(pages)[0].text == "No heading here."


def test_cut_at_references_keeps_text_before_and_drops_later_pages():
    pages = [
        make_page(1, "Intro text."),
        make_page(2, "Conclusion.\nReferences\n[1] Someone. 2020."),
        make_page(3, "Appendix A ..."),
    ]
    kept = cut_at_references(pages)
    assert len(kept) == 2
    assert kept[1].text == "Conclusion.\n"


def test_references_in_a_sentence_is_not_a_heading():
    pages = [make_page(1, "See the references below for details.")]
    assert len(cut_at_references(pages)) == 1


def test_table_chunks_dropped():
    table = make_chunk("BM25 42.9 65.2 78.4 DPR 65.2 78.4 79.4")
    prose = make_chunk("DPR outperforms BM25 by a large margin in top-5 accuracy.")
    assert number_share(table.text) > 0.35
    assert drop_table_chunks([table, prose]) == [prose]
