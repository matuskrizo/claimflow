"""Routing rules loaded from a TOML file (default: claimflow/routing_rules.toml).

The file is data, not code: business can read and change it, and a typo fails loudly at startup
(unknown keys are rejected) instead of silently routing claims somewhere else.
"""

from __future__ import annotations

import tomllib
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from .schemas import LineOfBusiness, Route

DEFAULT_RULES = Path(__file__).with_name("routing_rules.toml")

CRITERIA = (
    "missing_required", "unverified", "fraud_signals", "amount_min", "amount_max",
    "line_of_business", "injuries", "policy_found", "policy_covers_line",
    "incident_before_policy_start", "policy_age_days_max",
)  # fmt: skip


class Condition(BaseModel):
    """All criteria that are set must hold at once. No criteria = always true."""

    model_config = ConfigDict(extra="forbid")

    reason: str
    missing_required: bool | None = None
    unverified: bool | None = None
    fraud_signals: bool | None = None
    amount_min: float | None = None
    amount_max: float | None = None
    line_of_business: list[LineOfBusiness] | None = None
    injuries: bool | None = None
    # From the policy register (deterministic facts, never the AI's opinion):
    policy_found: bool | None = None
    policy_covers_line: bool | None = None
    incident_before_policy_start: bool | None = None
    policy_age_days_max: int | None = None  # incident at most N days after the policy started

    @property
    def always(self) -> bool:
        return all(getattr(self, c) is None for c in CRITERIA)


class Rule(BaseModel):
    """Applies when at least one of its conditions holds."""

    model_config = ConfigDict(extra="forbid")

    name: str
    route: Route | Literal["by_line"]
    human_review: bool
    when: list[Condition]


class RuleSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required_fields: list[str]
    rules: list[Rule]
    queues: dict[LineOfBusiness, Route]

    @model_validator(mode="after")
    def _every_claim_gets_a_route(self) -> RuleSet:
        if not self.rules or not any(c.always for c in self.rules[-1].when):
            raise ValueError("the last rule must always apply (a condition without criteria)")
        if any(r.route == "by_line" for r in self.rules) and set(self.queues) != set(
            LineOfBusiness
        ):
            raise ValueError("[queues] must define a queue for every line of business")
        return self


def load_rules(path: Path | str = DEFAULT_RULES) -> RuleSet:
    path = Path(path)
    try:
        return RuleSet.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))
    except (tomllib.TOMLDecodeError, ValidationError) as exc:
        raise ValueError(f"Invalid routing rules in {path}: {exc}") from exc


@cache
def default_rules() -> RuleSet:
    return load_rules(DEFAULT_RULES)
