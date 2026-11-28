"""Versioned prompts.

Prompts live in files, not in code, so that every change is visible in code review and triggers the
evaluation workflow in CI. Each loaded prompt carries `<name>.<version>#<sha8>`; that id is stored
with every LLM call, so any result can be traced back to the exact prompt text that produced it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

_DIR = Path(__file__).parent

# Bump a version by adding e.g. extract.v2.md and changing it here.
ACTIVE_VERSIONS = {"extract": "v2", "classify": "v2", "summarize": "v1"}


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str

    @property
    def id(self) -> str:
        digest = hashlib.sha256(self.text.encode()).hexdigest()[:8]
        return f"{self.name}.{self.version}#{digest}"


@cache
def load(name: str) -> Prompt:
    version = ACTIVE_VERSIONS[name]
    text = (_DIR / f"{name}.{version}.md").read_text(encoding="utf-8").strip()
    return Prompt(name=name, version=version, text=text)
