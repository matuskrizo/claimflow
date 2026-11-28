"""Offline, rule-based stand-in for the LLM.

Why it exists:
* CI and unit tests run without an API key, network or cost.
* It is the *baseline* in evaluations. "Claude extracts 94 % of fields" means little on its own;
  "Claude 94 % vs. regex baseline 61 %" shows what the LLM actually adds - and on which document
  types plain code is already good enough.

It implements the same `LLMClient` interface, so the pipeline cannot tell the difference.
It only understands the prompt format produced by `claimflow.pipeline`.
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from datetime import date

from pydantic import BaseModel

from ..schemas import (
    ClaimClassification,
    ClaimExtraction,
    ClaimSummary,
    FieldEvidence,
    LineOfBusiness,
    Urgency,
)
from .base import LLMError, LLMResponse, T

MONTHS_SK = {
    "januára": 1, "februára": 2, "marca": 3, "apríla": 4, "mája": 5, "júna": 6,
    "júla": 7, "augusta": 8, "septembra": 9, "októbra": 10, "novembra": 11, "decembra": 12,
}  # fmt: skip

LABELS = {
    "policy_number": r"(?:Číslo poistnej zmluvy|Č\. zmluvy|Poistná zmluva č\.)\s*:?\s*(\d{6,12})",
    "claimant_name": r"(?:Poistník / oznamovateľ|Oznamovateľ|Meno a priezvisko)\s*:\s*([^\n]+)",
    "incident_location": r"(?:Miesto udalosti|Miesto)\s*:\s*([^\n]+)",
    "damage_description": r"(?:Popis udalosti|Popis škody)\s*:\s*([^\n]+)",
    "vehicle_registration": r"(?:ŠPZ vozidla|ŠPZ|EČV)\s*:?\s*([A-Z]{2}[ -]?\d{3}[ -]?[A-Z]{2})",
    "police_report_number": r"(?:Číslo policajného záznamu|ČVS)\s*:?\s*([A-Z0-9][\w/-]+)",
}


def _document(user: str) -> str:
    m = re.search(r"<document>\n?(.*?)\n?</document>", user, re.S)
    return m.group(1) if m else user


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _parse_amount(raw: str) -> float | None:
    cleaned = raw.replace(" ", "").replace(" ", "").replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract(doc: str) -> ClaimExtraction:
    data: dict[str, object] = {}
    evidence: list[FieldEvidence] = []

    def put(field: str, value: object, quote: str) -> None:
        data[field] = value
        evidence.append(FieldEvidence(field=field, quote=quote.strip()))

    for field, pattern in LABELS.items():
        m = re.search(pattern, doc)
        if m:
            put(field, m.group(1).strip(), m.group(0))

    if "policy_number" not in data:
        m = re.search(r"zmluv\w*[^\d\n]{0,25}(\d{10})", doc)
        if m:
            put("policy_number", m.group(1), m.group(0))

    m = re.search(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(20\d{2})\b", doc)
    if m:
        d, mo, y = map(int, m.groups())
        put("incident_date", date(y, mo, d), m.group(0))
    else:
        m = re.search(r"\b(\d{1,2})\.\s(" + "|".join(MONTHS_SK) + r")\s(20\d{2})", doc)
        if m:
            put("incident_date", date(int(m[3]), MONTHS_SK[m[2]], int(m[1])), m.group(0))

    m = re.search(r"(\d{1,3}(?:[ .]\d{3})*(?:,\d{2})?)\s?(?:€|EUR|eur)", doc)
    if m and (amount := _parse_amount(m.group(1))) is not None:
        put("estimated_amount", amount, m.group(0))
        data["currency"] = "EUR"

    if "claimant_name" not in data:
        m = re.search(r"S pozdravom,?\s*\n?\s*([A-ZÁ-Ž][a-zá-ž]+ [A-ZÁ-Ž][a-zá-ž]+)", doc)
        if m:
            put("claimant_name", m.group(1), m.group(0))

    m = re.search(r"Zranené osoby\s*:\s*(áno|nie)", doc, re.I)
    if m:
        put("injuries_reported", m.group(1).lower() == "áno", m.group(0))
    elif re.search(r"[Nn]ikto (?:nebol|nie je) zranený", doc):
        q = re.search(r"[Nn]ikto (?:nebol|nie je) zranený", doc)
        put("injuries_reported", False, q.group(0))

    m = re.search(r"Účasť tretej strany\s*:\s*(áno|nie)", doc, re.I)
    if m:
        put("third_party_involved", m.group(1).lower() == "áno", m.group(0))

    return ClaimExtraction(**data, evidence=evidence)


KEYWORDS: list[tuple[LineOfBusiness, tuple[str, ...]]] = [
    (LineOfBusiness.TRAVEL, ("zahranic", "dovolenk", "batozin", "let ", "letisk", "cestovn")),
    (LineOfBusiness.MOTOR, ("vozid", "auto", "pzp", "havarijn", "spz", "parkovisk", "narazil")),
    (LineOfBusiness.HEALTH, ("uraz", "zlomenin", "hospitaliz", "nemocnic", "urazov")),
    (LineOfBusiness.LIABILITY, ("susedovi", "sposobil", "zodpovednost", "cudz")),
    (LineOfBusiness.PROPERTY, ("byt", "dom", "vod", "poziar", "vlamanie", "domacnost", "strech")),
]


def classify(doc: str) -> ClaimClassification:
    folded = _fold(doc)
    scores = {lob: sum(folded.count(k) for k in kws) for lob, kws in KEYWORDS}
    lob = max(scores, key=lambda k: scores[k])
    if scores[lob] == 0:
        lob = LineOfBusiness.PROPERTY

    urgency = Urgency.NORMAL
    if re.search(r"zranene osoby\s*:\s*ano|stale tecie|neobyvateln|v nemocnici|hospitaliz", folded):
        urgency = Urgency.HIGH

    signals = []
    if "v hotovosti" in folded:
        signals.append("Klient žiada výplatu v hotovosti.")
    if re.search(r"zmluv\w* (?:som )?uzatvoril\w* (?:len )?pred \d+ d", folded):
        signals.append("Udalosť krátko po uzatvorení zmluvy.")
    if "co najskor" in folded and "vyplat" in folded:
        signals.append("Tlak na rýchlu výplatu.")

    total = sum(scores.values()) or 1
    return ClaimClassification(
        line_of_business=lob,
        urgency=urgency,
        fraud_signals=signals,
        rationale=f"Kľúčové slová v texte (skóre {scores[lob]}).",
        confidence=round(scores[lob] / total, 2),
    )


def summarize(doc: str) -> ClaimSummary:
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(doc.split()))
    return ClaimSummary(summary_sk=" ".join(sentences[:3])[:600], key_facts=[])


class HeuristicLLM:
    provider = "heuristic"

    def structured(self, *, system: str, user: str, schema: type[T], model: str) -> LLMResponse[T]:
        started = time.perf_counter()
        doc = _document(user)
        handlers: dict[type[BaseModel], object] = {
            ClaimExtraction: extract,
            ClaimClassification: classify,
            ClaimSummary: summarize,
        }
        if schema not in handlers:
            raise LLMError(f"Heuristic baseline cannot produce {schema.__name__}")
        output = handlers[schema](doc)  # type: ignore[operator]
        return LLMResponse(
            output=output,  # type: ignore[arg-type]
            model="heuristic-baseline",
            input_tokens=len(user) // 4,
            output_tokens=len(json.dumps(output.model_dump(mode="json"))) // 4,
            latency_ms=(time.perf_counter() - started) * 1000,
            cost_usd=0.0,
        )
