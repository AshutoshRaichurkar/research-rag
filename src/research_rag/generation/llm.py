"""Call the local LLM (Llama 3.1 via Ollama) and return its answer."""

import json
import time
from collections.abc import Iterator

import httpx

from research_rag.config import get_settings

# Tokens the model can read at once (prompt + answer). Ollama's default is smaller.
CONTEXT_WINDOW = 8192


class LLMError(RuntimeError):
    """Raised when the LLM can't produce an answer."""


def generate(
    prompt: str, temperature: float = 0, retries: int = 1, json_format: bool = False
) -> str:
    """Send a prompt to Ollama and return the answer text. Retries on network errors."""
    settings = get_settings()
    url = f"{settings.ollama_base_url}/api/generate"
    body = {
        "model": settings.llm_model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temperature, "num_ctx": CONTEXT_WINDOW},
    }
    if json_format:
        body["format"] = "json"  # Ollama guarantees the reply parses as JSON

    for attempt in range(retries + 1):
        try:
            response = httpx.post(url, json=body, timeout=120)
            response.raise_for_status()
            return response.json()["response"].strip()
        except (httpx.TransportError, httpx.HTTPStatusError) as error:
            if attempt == retries:
                raise LLMError(f"Ollama failed after {retries + 1} attempts: {error}") from error
            time.sleep(1)  # wait a moment, then try again


def generate_stream(prompt: str, temperature: float = 0) -> Iterator[str]:
    """Like generate(), but yields the answer piece by piece as Llama writes it."""
    settings = get_settings()
    url = f"{settings.ollama_base_url}/api/generate"
    body = {
        "model": settings.llm_model,
        "prompt": prompt,
        "stream": True,  # Ollama sends one small JSON line per piece of text
        "options": {"temperature": temperature, "num_ctx": CONTEXT_WINDOW},
    }
    try:
        with httpx.stream("POST", url, json=body, timeout=120) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                data = json.loads(line)  # e.g. {"response": " is", "done": false}
                if data.get("response"):
                    yield data["response"]
                if data.get("done"):
                    break
    except (httpx.TransportError, httpx.HTTPStatusError) as error:
        raise LLMError(f"Ollama streaming failed: {error}") from error
