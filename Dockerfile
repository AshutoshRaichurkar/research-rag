# The recipe for the API container.
FROM python:3.14-slim

WORKDIR /app

# CPU-only PyTorch first: much smaller than the default GPU build (same trick as CI).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Install the project. pyproject.toml first, so Docker can reuse this layer when only code changes.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e .

EXPOSE 8000
CMD ["uvicorn", "research_rag.api.main:app", "--host", "0.0.0.0", "--port", "8000"]