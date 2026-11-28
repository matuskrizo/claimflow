"""Grounding check: is every extracted value backed by a verbatim quote from the document?

LLMs can produce fluent but invented values ("hallucinations"). We ask the model to cite a quote
for each field and then verify, in plain code, that
  1. every quote really occurs in the document text the model received, and
  2. the extracted value really occurs in those quotes (a value may rest on several quotes).
Fields that fail either check are marked unverified and the claim goes to a human.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from .schemas import ClaimExtraction, FieldCheck

CHECKED_FIELDS = (
    "policy_number",
    "claimant_name",
    "incident_date",
    "incident_location",
    "damage_description",
    "estimated_amount",
    "vehicle_registration",
    "police_report_number",
    "injuries_reported",
    "third_party_involved",
)

MONTHS_SK = ("januára", "februára", "marca", "apríla", "mája", "júna", "júla", "augusta",
             "septembra", "októbra", "novembra", "decembra")  # fmt: skip


def norm(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    text = text.replace(" ", " ")
    text = re.sub(r"[\"'„“”‚‘’]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def value_in_quote(value: object, quote: str) -> bool:
    q = norm(quote)
    if isinstance(value, bool):
        return bool(q)  # booleans are judgements; a supporting quote is enough
    if isinstance(value, date):
        day_month = re.search(rf"\b0?{value.day}\.\s?0?{value.month}\.", q)
        month_word = re.search(rf"\b0?{value.day}\.\s?{MONTHS_SK[value.month - 1]}", q)
        return str(value.year) in q and bool(day_month or month_word)
    if isinstance(value, float | int):
        whole = str(int(value))
        return whole in _digits(q) or f"{value:.2f}".replace(".", ",") in q
    v = norm(str(value))
    if v in q:
        return True
    # Tolerate Slovak inflection ("Nitra" / "v Nitre", "zlatých hodiniek" / "zlaté hodinky",
    # "krádež" / "ukradol"): compare word stems without diacritics; most of them must appear.
    folded_quote = _ascii(q)
    tokens = [t for t in re.findall(r"\w+", _ascii(v)) if len(t) > 2]
    if not tokens:
        return False
    hits = sum(1 for t in tokens if t[: max(4, len(t) - 3)] in folded_quote)
    return hits / len(tokens) >= 0.6


def verify(extraction: ClaimExtraction, document: str) -> list[FieldCheck]:
    doc = norm(document)
    # A value may rest on several quotes (a summary built from two places of the document).
    # Every quote must appear verbatim; the value is then checked against all of them together.
    quotes: dict[str, list[str]] = {}
    for ev in extraction.evidence:
        quotes.setdefault(ev.field, []).append(ev.quote)

    checks: list[FieldCheck] = []
    for field in CHECKED_FIELDS:
        value = getattr(extraction, field)
        if value is None:
            continue
        found = quotes.get(field, [])
        verified = (
            bool(found)
            and all(norm(q) in doc for q in found)
            and value_in_quote(value, " ".join(found))
        )
        evidence = " … ".join(found) or None
        checks.append(
            FieldCheck(field=field, value=str(value), evidence=evidence, verified=verified)
        )
    return checks
