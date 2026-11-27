# Convenience commands. Run from the repository root.
PY := backend/.venv/bin/python

.PHONY: setup test evals evals-claude dataset api mcp web up

setup:            ## create venv, install backend + frontend
	python3 -m venv backend/.venv
	$(PY) -m pip install -e "backend[dev]"
	cd frontend && npm install

test:             ## lint + unit tests (backend and frontend)
	cd backend && .venv/bin/ruff check . && .venv/bin/pytest -q
	cd frontend && npm run typecheck && npm test

evals:            ## offline evals with the heuristic baseline
	cd backend && .venv/bin/python -m evals.run_evals --provider heuristic

evals-claude:     ## evals against Claude (needs ANTHROPIC_API_KEY)
	cd backend && .venv/bin/python -m evals.run_evals --provider anthropic

dataset:          ## regenerate the golden dataset PDFs
	cd backend && .venv/bin/python -m evals.generate_dataset

api:              ## run the API on :8000 (provider from .env)
	cd backend && .venv/bin/uvicorn claimflow.api:create_app --factory --reload --port 8000

mcp:              ## run the MCP server (stdio)
	cd backend && .venv/bin/claimflow-mcp

web:              ## run the React dev server on :5173
	cd frontend && npm run dev

up:               ## everything in Docker on :8080
	docker compose up --build
