import json
from pathlib import Path

import pytest

from claimflow import mcp_server
from claimflow.llm import HeuristicLLM
from claimflow.pipeline import ClaimPipeline

DATASET = Path(__file__).resolve().parents[1] / "evals" / "dataset"


@pytest.fixture(autouse=True)
def isolated_state(settings, store):
    mcp_server._state.clear()
    mcp_server._state["pipeline"] = ClaimPipeline(HeuristicLLM(), settings)
    mcp_server._state["store"] = store
    yield
    mcp_server._state.clear()


async def test_tools_are_listed():
    names = {t.name for t in await mcp_server.mcp.list_tools()}
    assert names == {"process_claim", "get_claim", "list_claims", "get_metrics"}


def _payload(result) -> dict | list:
    """Tool results may come back as (content, structured) or as a result object."""
    if isinstance(result, tuple):
        content, structured = result
        if structured is not None:
            return structured.get("result", structured)
        return json.loads(content[0].text)
    if getattr(result, "structured_content", None) is not None:
        data = result.structured_content
        return data.get("result", data)
    return json.loads(result.content[0].text)


async def test_process_then_get_claim():
    processed = _payload(
        await mcp_server.mcp.call_tool("process_claim", {"pdf_path": str(DATASET / "case_01.pdf")})
    )
    assert processed["routing"]["route"] == "fast_track"

    fetched = _payload(await mcp_server.mcp.call_tool("get_claim", {"claim_id": processed["id"]}))
    assert fetched["id"] == processed["id"]

    listed = _payload(await mcp_server.mcp.call_tool("list_claims", {"route": "fast_track"}))
    assert len(listed) == 1
