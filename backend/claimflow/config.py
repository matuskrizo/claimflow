"""Application settings, loaded from environment variables (prefix CLAIMFLOW_) or a .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CLAIMFLOW_", env_file=(".env", "../.env"), extra="ignore"
    )

    # Which LLM backend runs the pipeline.
    #   anthropic  - real Claude models (needs ANTHROPIC_API_KEY)
    #   heuristic  - offline rule-based baseline; used in CI and as the eval baseline
    llm_provider: Literal["anthropic", "heuristic"] = "heuristic"

    # Read without prefix so the standard Anthropic variable works as-is.
    anthropic_api_key: SecretStr | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")

    # Model per pipeline step: a stronger model where accuracy matters most (extraction),
    # a cheap and fast one for short classification / summarisation calls.
    extraction_model: str = "claude-sonnet-5-5"
    classification_model: str = "claude-haiku-5-5"
    summary_model: str = "claude-haiku-5-5"
    # Current Claude models think by default and thinking counts toward max_tokens, so leave room;
    # you pay only for tokens actually generated.
    max_output_tokens: int = 16000
    llm_timeout_seconds: float = 90.0
    llm_max_retries: int = 2

    # Storage
    database_path: Path = Path("data/claimflow.db")

    # Register of (fictional) insurance policies, one PDF per policy number.
    policies_dir: Path = Path(__file__).resolve().parents[1] / "policies"

    # Evaluation reports shown on the "O aplikácii" page (backend/evals in the source tree).
    evals_dir: Path = Path(__file__).resolve().parents[1] / "evals"

    # API
    max_upload_mb: int = 10
    api_key: SecretStr | None = None  # if set, clients must send X-API-Key
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8081"]

    # Routing rules (business policy as data). Override to test a different rule set.
    rules_path: Path = Path(__file__).resolve().parent / "routing_rules.toml"


@lru_cache
def get_settings() -> Settings:
    return Settings()
