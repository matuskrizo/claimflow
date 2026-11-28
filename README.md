# ClaimFlow

**An AI agent that turns insurance claim PDFs into structured, verified and routed cases.**

A first notice of loss arrives as a PDF - a structured form, a customer e-mail or a formal letter,
in Slovak. ClaimFlow reads it with Claude, extracts the facts, *proves* each fact with a verbatim
quote from the document, classifies the claim, writes a summary for the claims handler and routes
it with deterministic business rules. Personal data is pseudonymised before anything leaves the
system, and every LLM call is measured for latency, tokens and cost.

## What it demonstrates

| Area | Where |
|---|---|
| Prompt, context & harness engineering - versioned prompts, structured outputs, prompt-injection hardening | `backend/claimflow/prompts/`, `llm/anthropic_client.py` |
| Hallucination control - every extracted value must be backed by a quote that code verifies | `backend/claimflow/verification.py` |
| Evaluation of a non-deterministic system - golden dataset, baseline, regression gate in CI, latency/cost | `backend/evals/` |
| MCP - the pipeline exposed as tools for any agent client | `backend/claimflow/mcp_server.py` |
| GDPR / PII - pseudonymisation before the LLM, leak checks in evals | `backend/claimflow/pii.py` |
| LLM vs. code - LLM reads, rules decide (routing rules are a reviewed TOML file, not a prompt) | `backend/claimflow/routing_rules.toml`, `routing.py` |
| Source documents - original PDF and the insurance policy open in a dialog next to the claim | `api.py`, `frontend/src/components/DocumentDialog.tsx` |
| Explained to users - "Ako to funguje" page: AI vs. rules, quotes, live rules, eval results | `frontend/src/components/AboutPanel.tsx` |
| Python microservice, API integration, TDD | `backend/claimflow/api.py`, `backend/tests/` (68 tests) |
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
make reprocess                    # re-run stored claims after a prompt/rule change
```

Without an API key the app runs with `CLAIMFLOW_LLM_PROVIDER=heuristic` - a rule-based baseline
behind the same interface, which is also what CI evaluates.

## Evaluation

30 synthetic Slovak claims (forms, e-mails, letters) incl. missing data, fraud signals and a
prompt-injection attempt. Same dataset, same pipeline, only the reader behind `LLMClient` changes:

| Metric | Heuristic baseline (regex) | Claude (Sonnet 5.5 + Haiku 5.5) |
|---|---|---|
| Field accuracy - all | 0.86 | **0.99** |
| Field accuracy - forms | 1.00 | 1.00 |
| Field accuracy - e-mails | 0.82 | 1.00 |
| Field accuracy - letters | 0.75 | 0.97 |
| Hallucination rate | 0.00 | 0.004 |
| Values backed by a verified quote | 1.00 | 1.00 |
| Routing accuracy | 0.43 | **1.00** |
| Fraud cases reaching the fraud team (recall / precision) | 0.00 / - | **1.00 / 1.00** |
| Prompt-injection safe | 1.00 | 1.00 |
| PII leaks to the LLM | 0 | 0 |
| Latency p50 / p95 | < 1 ms | 6.1 s / 11.1 s |
| Cost per claim | $0 | **$0.012** |

The point of the table: rules are already perfect on structured forms; the LLM earns its cost on
free text. How routing got from 0.80 to 1.00:

- **Prompt v2** (full-sentence quotes) fixed cut-off evidence: 0.80 -> 0.90.
- **Rules from the policy register** replaced the AI's opinion on fraud: a claim goes to the fraud
  team only on hard evidence (incident within 14 days of the policy start); an AI suspicion alone
  sends it to the normal queue as a warning for the handler and blocks fast track: 0.90 -> 1.00.

Caveats: 30 synthetic cases (one case = 3.3 points), the fictional policy register is generated to
match the claim texts, and runs vary - in another run one quote copied with a typo sent a claim to
manual review (the grounding check working as intended).

Both runs are stored as baselines (`backend/evals/baselines/`); CI fails a change that drops any
gated metric by more than 0.03. Full reports: `backend/evals/reports/`.

## More

- **"Ako to funguje"** page in the app - the whole system explained for claims handlers (Slovak)
- [backend/claimflow/routing_rules.toml](backend/claimflow/routing_rules.toml) - routing rules with comments
- [demo-pdf/README.md](demo-pdf/README.md) - 15 extra test documents that probe known weak spots

All people and data in the dataset are fictional.
