"""Deterministic routing: business rules from routing_rules.toml, no LLM.

The LLM is good at reading messy documents. Deciding *what happens next* is a business policy that
must be predictable, auditable and easy to change - so the rules are a reviewed data file and this
module is a small, tested engine that applies them in order.
"""

from __future__ import annotations

from .rules import Condition, RuleSet, default_rules
from .schemas import (
    ClaimClassification,
    ClaimExtraction,
    FieldCheck,
    LineOfBusiness,
    Route,
    RoutingDecision,
)

# Reasons are read by Slovak claims handlers: Slovak text and field labels, not field names.
FIELD_LABELS = {
    "policy_number": "číslo zmluvy",
    "claimant_name": "oznamovateľ",
    "incident_date": "dátum udalosti",
    "incident_location": "miesto",
    "damage_description": "popis škody",
    "estimated_amount": "odhad škody",
    "vehicle_registration": "ŠPZ",
    "police_report_number": "policajný záznam",
    "injuries_reported": "zranenia",
    "third_party_involved": "tretia strana",
}

LINE_LABELS = {
    LineOfBusiness.MOTOR: "motorové vozidlá",
    LineOfBusiness.PROPERTY: "majetok",
    LineOfBusiness.LIABILITY: "zodpovednosť",
    LineOfBusiness.TRAVEL: "cestovné poistenie",
    LineOfBusiness.HEALTH: "úrazy a zdravie",
}


def _labels(fields: list[str]) -> str:
    return ", ".join(FIELD_LABELS.get(f, f) for f in fields)


def _eur(amount: float, decimals: int = 2) -> str:
    """Slovak money format: 24 500,00 €."""
    return f"{amount:,.{decimals}f}".replace(",", " ").replace(".", ",") + " €"


class _Facts:
    """What the rules can look at, computed once per claim."""

    def __init__(
        self,
        extraction: ClaimExtraction,
        classification: ClaimClassification,
        checks: list[FieldCheck],
        required: list[str],
    ) -> None:
        self.missing = [f for f in required if getattr(extraction, f) is None]
        self.unverified = [c.field for c in checks if not c.verified]
        self.fraud_signals = classification.fraud_signals
        self.amount = extraction.estimated_amount
        self.line = classification.line_of_business
        self.injuries = extraction.injuries_reported

    def matches(self, c: Condition) -> bool:
        tests = [
            c.missing_required is None or bool(self.missing) == c.missing_required,
            c.unverified is None or bool(self.unverified) == c.unverified,
            c.fraud_signals is None or bool(self.fraud_signals) == c.fraud_signals,
            c.amount_min is None or (self.amount is not None and self.amount >= c.amount_min),
            c.amount_max is None or (self.amount is not None and self.amount <= c.amount_max),
            c.line_of_business is None or self.line in c.line_of_business,
            c.injuries is None or self.injuries is c.injuries,
        ]
        return all(tests)

    def reason(self, c: Condition) -> str:
        values = {
            "missing": _labels(self.missing),
            "unverified": _labels(self.unverified),
            "fraud_signals": " ".join(self.fraud_signals),
            "amount": "–" if self.amount is None else _eur(self.amount),
            "line": LINE_LABELS[self.line],
            "amount_min": "" if c.amount_min is None else _eur(c.amount_min, 0),
            "amount_max": "" if c.amount_max is None else _eur(c.amount_max, 0),
        }
        return c.reason.format_map(values)


def decide_route(
    extraction: ClaimExtraction | None,
    classification: ClaimClassification | None,
    checks: list[FieldCheck],
    *,
    rules: RuleSet | None = None,
) -> RoutingDecision:
    if extraction is None or classification is None:
        return RoutingDecision(
            route=Route.MANUAL_REVIEW,
            reasons=["Automatické spracovanie zlyhalo."],
            needs_human_review=True,
        )

    rules = rules or default_rules()
    facts = _Facts(extraction, classification, checks, rules.required_fields)
    for rule in rules.rules:
        matched = [c for c in rule.when if facts.matches(c)]
        if matched:
            route = rules.queues[facts.line] if rule.route == "by_line" else rule.route
            return RoutingDecision(
                route=route,
                reasons=[facts.reason(c) for c in matched],
                needs_human_review=rule.human_review,
                rule=rule.name,
            )
    raise AssertionError("unreachable: RuleSet guarantees the last rule always applies")
