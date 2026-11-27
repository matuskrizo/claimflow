from pathlib import Path

import pytest

from claimflow.config import Settings
from claimflow.llm import HeuristicLLM
from claimflow.pipeline import ClaimPipeline
from claimflow.storage import ClaimStore

DATASET = Path(__file__).resolve().parents[1] / "evals" / "dataset"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(llm_provider="heuristic", database_path=tmp_path / "test.db")


@pytest.fixture
def pipeline(settings) -> ClaimPipeline:
    return ClaimPipeline(HeuristicLLM(), settings)


@pytest.fixture
def store(settings) -> ClaimStore:
    return ClaimStore(settings.database_path)


@pytest.fixture
def form_pdf() -> bytes:
    return (DATASET / "case_01.pdf").read_bytes()  # small motor claim, structured form
