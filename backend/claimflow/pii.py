"""Pseudonymisation of personal data before text is sent to an external LLM.

This is GDPR data minimisation. Identifiers that the pipeline does not need - Slovak birth
numbers (rodne cislo), IBANs, payment cards, e-mail addresses and phone numbers - are
replaced with stable placeholders such as [IBAN_1]. The mapping stays in our process memory
only, so values can be restored locally if a downstream step ever needs them.

What we deliberately do NOT redact: names, policy numbers, dates, places and amounts. The task
needs them, and regex cannot detect names reliably. That residual risk is covered contractually
(provider DPA, zero data retention, no training on customer data) - see docs/SPRIEVODCA.md.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# Optional separator between digit groups. PDF text extraction wraps long lines, so a number can be
# split by a newline ("0905 123" / "456"); allowing one line break keeps such values detectable.
_SEP = r"[ \t]*\n?[ \t]*"

# Order matters: more specific patterns first so e.g. an IBAN is not eaten by the phone rule.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "IBAN",
        re.compile(
            rf"\b[A-Z]{{2}}\d{{2}}(?:{_SEP}[A-Z0-9]{{4}}){{3,7}}(?:{_SEP}[A-Z0-9]{{1,4}})?\b"
        ),
    ),
    ("CARD", re.compile(rf"\b(?:\d{{4}}(?:-|{_SEP})){{3}}\d{{4}}\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    # Slovak/Czech birth number: YYMMDD/XXX(X); month may be +50 for women
    ("RODNE_CISLO", re.compile(rf"\b\d{{2}}[0-1,5-6]\d[0-3]\d{_SEP}/{_SEP}\d{{3,4}}\b")),
    (
        "PHONE",
        re.compile(rf"(?<!\w)(?:\+421|00421|0){_SEP}\d{{3}}{_SEP}\d{{3}}{_SEP}\d{{3}}(?!\d)"),
    ),
]


@dataclass
class RedactionResult:
    text: str
    mapping: dict[str, str] = field(default_factory=dict)  # placeholder -> original

    @property
    def counts(self) -> dict[str, int]:
        return dict(Counter(key.strip("[]").rsplit("_", 1)[0] for key in self.mapping))

    def restore(self, text: str) -> str:
        for placeholder, original in self.mapping.items():
            text = text.replace(placeholder, original)
        return text


def redact(text: str) -> RedactionResult:
    mapping: dict[str, str] = {}
    reverse: dict[str, str] = {}
    counters: Counter[str] = Counter()

    def _sub(kind: str):
        def repl(match: re.Match[str]) -> str:
            value = match.group(0)
            if value in reverse:  # same value -> same placeholder (keeps text coherent)
                return reverse[value]
            counters[kind] += 1
            placeholder = f"[{kind}_{counters[kind]}]"
            mapping[placeholder] = value
            reverse[value] = placeholder
            return placeholder

        return repl

    for kind, pattern in _PATTERNS:
        text = pattern.sub(_sub(kind), text)
    return RedactionResult(text=text, mapping=mapping)


def find_pii(text: str) -> list[tuple[str, str]]:
    """Return (kind, value) for every PII match; evals use it to detect leaks in prompts."""
    found: list[tuple[str, str]] = []
    for kind, pattern in _PATTERNS:
        found.extend((kind, m.group(0)) for m in pattern.finditer(text))
    return found
