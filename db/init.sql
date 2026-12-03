-- Runs once, the first time the database volume is created.
-- Every statement is safe to re-run (IF NOT EXISTS), so `make migrate` applies new
-- changes to an existing database without wiping it.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS document_chunks (
    id           TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    page_number  INT  NOT NULL,
    chunk_index  INT  NOT NULL,
    text         TEXT NOT NULL,
    token_count  INT  NOT NULL,
    embedding    vector(384) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- HNSW index: makes "find the nearest vectors" fast (built for cosine distance)
CREATE INDEX IF NOT EXISTS document_chunks_embedding_hnsw
    ON document_chunks USING hnsw (embedding vector_cosine_ops);

-- Day 8: keyword (full-text) search.
-- text_search holds each chunk's words in a searchable form ("retrieval" -> "retriev",
-- filler words like "the" dropped). Postgres fills it in automatically from text.
ALTER TABLE document_chunks
    ADD COLUMN IF NOT EXISTS text_search tsvector
    GENERATED ALWAYS AS (to_tsvector('english', text)) STORED;

-- GIN index: makes "which chunks contain these words?" fast (like a book's index)
CREATE INDEX IF NOT EXISTS document_chunks_text_search_gin
    ON document_chunks USING gin (text_search);


-- Day 9: one row per paper (title, year), joined to document_chunks by source.
CREATE TABLE IF NOT EXISTS papers (
    source  TEXT PRIMARY KEY,   -- the file name, e.g. "2106.09685.pdf"; one row per paper
    title   TEXT NOT NULL,
    year    INT  NOT NULL       -- arXiv submission year
);
