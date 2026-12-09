"""The web API: a FastAPI app around the RAG pipeline."""

import json
import time
from collections.abc import Iterator
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from research_rag.api.schemas import AskRequest, AskResponse
from research_rag.config import get_settings
from research_rag.embeddings.embedder import get_model
from research_rag.embeddings.store import connect
from research_rag.generation.citations import extract_citations
from research_rag.generation.guardrails import check_input, is_answerable
from research_rag.generation.llm import LLMError, generate_stream
from research_rag.generation.prompts import NO_ANSWER, PROMPT_VERSION, build_prompt
from research_rag.rag import BLOCKED_ANSWER, answer
from research_rag.retrieval.rerank import get_reranker
from research_rag.retrieval.retrieve import retrieve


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


def sse(event: str, data: dict) -> str:
    """Format one Server-Sent Event: an 'event:' line, a 'data:' line, then a blank line."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.post("/ask/stream")
def ask_stream(request: AskRequest) -> StreamingResponse:
    """Like /ask, but streams the answer: a 'sources' event, many 'token' events, then 'done'."""
    check = check_input(request.question)
    if not check.allowed:
        raise HTTPException(status_code=400, detail=f"{BLOCKED_ANSWER} ({check.reason})")
    start = time.perf_counter()
    try:
        chunks = retrieve(request.question, k=request.top_k, min_year=request.min_year)
    except psycopg.OperationalError as error:
        raise HTTPException(status_code=503, detail="The database is unavailable") from error
    settings = get_settings()
    if settings.rerank and not is_answerable(chunks, settings.min_relevance):

        def no_answer() -> Iterator[str]:
            yield sse("done", {"answered": False, "citations": [], "reason": "no relevant chunks"})

        return StreamingResponse(no_answer(), media_type="text/event-stream")
    prompt = build_prompt(request.question, chunks)

    def events() -> Iterator[str]:
        sources = []
        for number, chunk in enumerate(chunks, start=1):
            sources.append({"number": number, "source": chunk.source, "page": chunk.page_number})
        yield sse("sources", {"sources": sources})

        pieces = []
        try:
            for piece in generate_stream(prompt):
                pieces.append(piece)
                yield sse("token", {"text": piece})
        except LLMError as error:
            yield sse("error", {"detail": str(error)})
            return

        text = "".join(pieces)
        citations = []
        for citation in extract_citations(text, chunks):
            citations.append(citation.model_dump())
        yield sse(
            "done",
            {
                "answered": NO_ANSWER.lower() not in text.lower(),
                "citations": citations,
                "prompt_version": PROMPT_VERSION,
                "latency_ms": int((time.perf_counter() - start) * 1000),
            },
        )

    return StreamingResponse(events(), media_type="text/event-stream")
