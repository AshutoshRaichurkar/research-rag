"""The web API: a FastAPI app around the RAG pipeline."""

from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from research_rag.api.schemas import AskRequest, AskResponse
from research_rag.config import get_settings
from research_rag.embeddings.embedder import get_model
from research_rag.embeddings.store import connect
from research_rag.generation.llm import LLMError
from research_rag.rag import answer
from research_rag.retrieval.rerank import get_reranker


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts (before `yield`) and once when it stops (after)."""
    get_model()  # load the embedding model now, not on the first question
    if get_settings().rerank:
        get_reranker()  # same for the reranker, if it's switched on
    yield


app = FastAPI(title="arXiv Paper Curator", version="0.1.0", lifespan=lifespan)


def database_ok() -> bool:
    """Can we connect to Postgres and run a trivial query?"""
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False


def ollama_ok() -> bool:
    """Is Ollama running? (/api/tags lists the installed models; any 200 reply means it's up.)"""
    try:
        response = httpx.get(f"{get_settings().ollama_base_url}/api/tags", timeout=2)
        return response.status_code == 200
    except httpx.HTTPError:
        return False


@app.get("/health")
def health() -> JSONResponse:
    """200 if the database and Ollama are both reachable, otherwise 503."""
    checks = {"database": database_ok(), "ollama": ollama_ok()}
    healthy = checks["database"] and checks["ollama"]
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "ok" if healthy else "degraded", "checks": checks},
    )


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    """Answer a question from the papers, with citations."""
    try:
        result = answer(request.question, k=request.top_k, min_year=request.min_year)
    except LLMError as error:
        raise HTTPException(status_code=503, detail=f"The LLM is unavailable: {error}") from error
    except psycopg.OperationalError as error:
        raise HTTPException(status_code=503, detail="The database is unavailable") from error

    return AskResponse(
        question=result.question,
        answer=result.text,
        answered=result.answered,
        citations=result.citations,
        prompt_version=result.prompt_version,
        latency_ms=result.latency_ms,
    )
