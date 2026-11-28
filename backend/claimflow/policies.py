"""Register of insurance policies (backend/policies/register.json).

Routing rules use it for facts the AI must not guess: does the policy exist, which line of
business it covers and since when. In production this would be a call to the policy system.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from .schemas import LineOfBusiness


class Policy(BaseModel):
    model_config = ConfigDict(extra="ignore")

    number: str
    holder: str
    line_of_business: LineOfBusiness
    valid_from: date


class PolicyRegister(BaseModel):
    policies: list[Policy]

    def get(self, number: str | None) -> Policy | None:
        if not number:
            return None
        digits = "".join(ch for ch in number if ch.isdigit())
        return next((p for p in self.policies if p.number == digits), None)


def load_register(path: Path) -> PolicyRegister | None:
    """None when no register is deployed: policy rules then stay silent instead of flagging all."""
    if not path.is_file():
        return None
    return PolicyRegister(policies=json.loads(path.read_text(encoding="utf-8")))
