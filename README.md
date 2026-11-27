# ClaimFlow

**An AI agent that turns insurance claim PDFs into structured, verified and routed cases.**

A first notice of loss arrives as a PDF - a structured form, a customer e-mail or a formal letter,
in Slovak. ClaimFlow reads it with Claude, extracts the facts, *proves* each fact with a verbatim
quote from the document, classifies the claim, writes a summary for the claims handler and routes
it with deterministic business rules. Personal data is pseudonymised before anything leaves the
system, and every LLM call is measured for latency, tokens and cost.

![Claim detail](docs/screenshots/claim-detail.png)

## What it demonstrates

| Area | Where |
|---|---|
| Prompt, context & harness engineering - versioned prompts, structured outputs, prompt-injection hardening | `backend/claimflow/prompts/`, `llm/anthropic_client.py` |
| Hallucination control - every extracted value must be backed by a quote that code verifies | `backend/claimflow/verification.py` |
| Evaluation of a non-deterministic system - golden dataset, baseline, regression gate in CI, latency/cost | `backend/evals/` |
| MCP - the pipeline exposed as tools for any agent client | `backend/claimflow/mcp_server.py` |
| GDPR / PII - pseudonymisation before the LLM, leak checks in evals | `backend/claimflow/pii.py` |
| LLM vs. code - LLM reads, rules decide (routing is plain, tested Python) | `backend/claimflow/routing.py` |
| Python microservice, API integration, TDD | `backend/claimflow/api.py`, `backend/tests/` (36 tests) |
| Cloud - Docker, Azure Container Apps (Bicep), GitHub Actions | `infra/azure/`, `.github/workflows/` |
| Frontend for end users - React + TypeScript + TanStack Query, accessible | `frontend/` |

## Architecture

```mermaid
flowchart LR
    PDF[Claim PDF] --> T[Text extraction]
    T --> R[PII pseudonymisation]
    R --> E["Extraction<br/>(Claude Sonnet)"]
    E --> V["Grounding check<br/>(code)"]
    R --> C["Classification<br/>(Claude Haiku)"]
    R --> S["Summary<br/>(Claude Haiku)"]
    E --> C
    V --> RT["Routing rules<br/>(code)"]
    C --> RT
    RT --> DB[(Claims + telemetry)]
    S --> DB
    DB --> API[FastAPI] --> UI[React UI]
    DB --> MCP[MCP server] --> AG[AI agents]
```

## Quick start

```bash
make setup                        # venv + npm install
make test                         # lint + backend & frontend tests
make evals                        # offline evals (heuristic baseline, no API key)

cp .env.example .env              # add ANTHROPIC_API_KEY
make evals-claude                 # evals against Claude
make api                          # API on :8000
make web                          # UI on :5173
# or everything in Docker:
make up                           # UI on :8081
```

Without an API key the app runs with `CLAIMFLOW_LLM_PROVIDER=heuristic` - a rule-based baseline
behind the same interface, which is also what CI evaluates.

## Evaluation

30 synthetic Slovak claims (forms, e-mails, letters) incl. missing data, fraud signals and a
prompt-injection attempt. Baseline (regex/keywords) results:

| Metric | Heuristic baseline | Claude |
|---|---|---|
| Field accuracy - forms | 1.00 | run `make evals-claude` |
| Field accuracy - e-mails | 0.82 | |
| Field accuracy - letters | 0.75 | |
| Routing accuracy | 0.43 | |
| PII leaks to the LLM | 0 | |

The point of the table: rules are already perfect on structured forms; the LLM earns its cost on
free text. Full report: `backend/evals/reports/`.

## Documentation (Slovak)

- [docs/ANALYZA.md](docs/ANALYZA.md) - analysis of the target role and how this project maps to it
- [docs/SPRIEVODCA.md](docs/SPRIEVODCA.md) - detailed guide: every design decision explained
- [docs/POHOVOR.md](docs/POHOVOR.md) - interview preparation: questions and answers
- [docs/BEZPECNOST.md](docs/BEZPECNOST.md) - security audit: findings, severity and fixes
- [demo-pdf/README.md](demo-pdf/README.md) - 15 extra test documents that probe known weak spots

All people and data in the dataset are fictional.
