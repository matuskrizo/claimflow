# Convenience commands. Run from the repository root.
PY := backend/.venv/bin/python

.PHONY: setup test evals evals-claude dataset api mcp web up reprocess test-auth seed

setup:            ## create venv, install backend + frontend
	python3 -m venv backend/.venv
	$(PY) -m pip install -e "backend[dev]"
	cd frontend && npm install

test:             ## lint + unit tests (backend and frontend)
	cd backend && .venv/bin/ruff check . && .venv/bin/pytest -q
	cd frontend && npm run typecheck && npm test

evals:            ## offline evals (heuristic); ARGS=--update-baseline to save baseline
	cd backend && .venv/bin/python -m evals.run_evals --provider heuristic $(ARGS)

evals-claude:     ## evals against Claude (needs ANTHROPIC_API_KEY)
	cd backend && .venv/bin/python -m evals.run_evals --provider anthropic $(ARGS)

dataset:          ## regenerate the golden dataset PDFs
	cd backend && .venv/bin/python -m evals.generate_dataset

api:              ## run the API on :8000 (provider from .env)
	cd backend && .venv/bin/uvicorn claimflow.api:create_app --factory --reload --port 8000

mcp:              ## run the MCP server (stdio)
	cd backend && .venv/bin/claimflow-mcp

web:              ## run the React dev server on :5173
	cd frontend && npm run dev

up:               ## everything in Docker on :8081
	docker compose up --build

reprocess:        ## re-run stored claims (Docker) with the current prompts and rules
	docker compose exec backend claimflow-reprocess

test-auth:        ## check password protection + upload limit of the frontend image
	docker compose build frontend && frontend/scripts/test-basic-auth.sh claimflow-frontend

seed:             ## upload demo claims to a running app: make seed URL=https://...
	./infra/azure/seed-demo.sh $(URL)
