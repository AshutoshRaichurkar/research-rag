.PHONY: install up down reset logs ingest test lint format check

install:
	python3 -m venv .venv && .venv/bin/pip install -U pip && .venv/bin/pip install -e ".[dev]"

up:
	docker compose up -d

down:
	docker compose down

migrate:  ## apply init.sql to the running database (safe to re-run, keeps the data)
	docker compose exec -T db psql -U rag -d research_rag < db/init.sql

reset:  ## wipe the database and re-run init.sql
	docker compose down -v && docker compose up -d

logs:
	docker compose logs -f

ingest:  ## load, clean and chunk every PDF in data/papers
	.venv/bin/python -m research_rag.ingestion.run

test:
	.venv/bin/pytest -q

lint:  ## check style without changing anything (this is what CI runs)
	.venv/bin/ruff check . && .venv/bin/ruff format --check .

format:  ## fix import order and formatting automatically
	.venv/bin/ruff check . --fix && .venv/bin/ruff format .

check: lint test  ## run everything CI runs, before you push

load:  ## embed every chunk and store it in Postgres
	.venv/bin/python -m research_rag.embeddings.load

ask:  ## ask a question: make ask Q="your question"
	.venv/bin/python -m research_rag.rag "$(Q)"

eval-retrieval:
	.venv/bin/python -m research_rag.evals.retrieval_eval

eval-generation:
	.venv/bin/python -m research_rag.evals.generation_eval

load-papers:  ## load paper titles and years from data/papers.csv
	.venv/bin/python -m research_rag.ingestion.papers

api:  ## run the API locally on http://localhost:8000 (reloads on code changes)
	.venv/bin/uvicorn research_rag.api.main:app --reload --port 8000

up-api:  ## build and start the API container too (stop `make api` first: same port)
	docker compose --profile api up -d --build

logs-api:  ## follow the API container's logs
	docker compose logs -f api
