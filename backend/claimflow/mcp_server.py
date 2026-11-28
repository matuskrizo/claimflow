"""MCP server: exposes the claim pipeline as tools for AI agents.

Any MCP client (Claude Desktop, Claude Code, an internal agent platform) can then call
`process_claim`, look claims up or read metrics - without custom integration code.

Run:  claimflow-mcp            (stdio transport, for local agent clients)
"""

from __future__ import annotations

import base64
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from .config import get_settings
from .llm import build_llm
from .pipeline import ClaimPipeline
from .storage import ClaimStore

mcp = MCPServer(
    name="claimflow",
    instructions=(
        "Tools for insurance claim intake. Use process_claim to turn a claim PDF into structured "
        "data with a routing decision; use get_claim / list_claims to inspect results. Routing is "
        "decided by business rules, not by you - report it, do not override it."
    ),
)

_state: dict[str, object] = {}


def _pipeline() -> ClaimPipeline:
    if "pipeline" not in _state:
        settings = get_settings()
        _state["pipeline"] = ClaimPipeline(build_llm(settings), settings)
    return _state["pipeline"]  # type: ignore[return-value]


def _store() -> ClaimStore:
    if "store" not in _state:
        _state["store"] = ClaimStore(get_settings().database_path)
    return _state["store"]  # type: ignore[return-value]


@mcp.tool()
def process_claim(pdf_path: str | None = None, pdf_base64: str | None = None) -> dict:
    """Process an insurance claim PDF (Slovak first notice of loss).

    Provide either a local file path or the PDF content as base64. Returns extracted fields with
    verification status, classification, a Slovak summary and the routing decision.
    """
    if bool(pdf_path) == bool(pdf_base64):
        raise ValueError("Provide exactly one of pdf_path or pdf_base64.")
    if pdf_path:
        path = Path(pdf_path).expanduser()
        data, name = path.read_bytes(), path.name
    else:
        data, name = base64.b64decode(pdf_base64 or ""), "upload.pdf"
    result = _pipeline().process(data, name)
    _store().save(result)
    _store().save_document(result.id, data)
    return result.model_dump(mode="json", exclude={"llm_calls"})


@mcp.tool()
def get_claim(claim_id: str) -> dict:
    """Return the full stored result of a processed claim, including LLM call telemetry."""
    claim = _store().get(claim_id)
    if claim is None:
        raise ValueError(f"Claim {claim_id} not found.")
    return claim.model_dump(mode="json")


@mcp.tool()
def list_claims(limit: int = 20, route: str | None = None) -> list[dict]:
    """List recently processed claims, optionally filtered by route (e.g. manual_review)."""
    items = _store().list(limit=200)
    if route:
        items = [c for c in items if c["route"] == route]
    return items[:limit]


@mcp.tool()
def get_metrics() -> dict:
    """Operational metrics: volume by route, human-review rate, latency and cost per step."""
    return _store().metrics()


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
