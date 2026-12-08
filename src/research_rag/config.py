"""Central settings, loaded from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from research_rag.paths import ENV_FILE, PAPERS_DIR


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "postgresql://rag:rag@localhost:5432/research_rag"

    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "llama3.1:8b"

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    chunk_size: int = 200  # all-MiniLM-L6-v2 reads at most 256 of its tokens
    chunk_overlap: int = 40

    retrieval_mode: Literal["vector", "hybrid"] = "hybrid"  # Day 8 winner; RETRIEVAL_MODE in .env
    rerank: bool = True  # Day 9 winner; RERANK=false turns it off
    rerank_candidates: int = 20  # how many candidates the reranker reads
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    junk_filter: bool = False  # Day 7 experiment B: set JUNK_FILTER=true in .env

    papers_dir: Path = PAPERS_DIR
    min_relevance: float = 0.0  # Day 11: below this reranker score, refuse without calling Llama


@lru_cache
def get_settings() -> Settings:
    return Settings()
