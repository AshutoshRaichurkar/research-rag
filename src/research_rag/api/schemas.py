"""The API's request and response shapes. FastAPI checks every request against these."""

from pydantic import BaseModel, Field

from research_rag.generation.citations import Citation


class AskRequest(BaseModel):
    """What a client sends to POST /ask."""

    question: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)  # how many chunks to give the LLM
    min_year: int | None = Field(default=None, ge=1900, le=2100)  # optional filter


class AskResponse(BaseModel):
    """What POST /ask sends back."""

    question: str
    answer: str
    answered: bool  # False when the system said "I don't know"
    citations: list[Citation]
    prompt_version: str
    latency_ms: int
