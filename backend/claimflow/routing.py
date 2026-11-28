"""Deterministic routing: business rules from routing_rules.toml, no LLM.

The LLM is good at reading messy documents. Deciding *what happens next* is a business policy that
must be predictable, auditable and easy to change - so the rules are a reviewed data file and this
module is a small, tested engine that applies them in order.
"""

from __future__ import annotations

from .policies import PolicyRegister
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


def _sk_date(d) -> str:
    return f"{d.day}. {d.month}. {d.year}"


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
        policies: PolicyRegister | None,
    ) -> None:
        self.missing = [f for f in required if getattr(extraction, f) is None]
        self.unverified = [c.field for c in checks if not c.verified]
        self.fraud_signals = classification.fraud_signals
        self.amount = extraction.estimated_amount
        self.line = classification.line_of_business
        self.injuries = extraction.injuries_reported
        # Policy facts. Without a register they are unknown and policy criteria never match.
        self.policies_known = policies is not None
        self.policy_number = extraction.policy_number
        self.policy = policies.get(extraction.policy_number) if policies else None
        self.days_since_start = (
            (extraction.incident_date - self.policy.valid_from).days
            if self.policy and extraction.incident_date
            else None
        )

    def matches(self, c: Condition) -> bool:
        tests = [
            c.missing_required is None or bool(self.missing) == c.missing_required,
            c.unverified is None or bool(self.unverified) == c.unverified,
            c.fraud_signals is None or bool(self.fraud_signals) == c.fraud_signals,
            c.amount_min is None or (self.amount is not None and self.amount >= c.amount_min),
            c.amount_max is None or (self.amount is not None and self.amount <= c.amount_max),
            c.line_of_business is None or self.line in c.line_of_business,
            c.injuries is None or self.injuries is c.injuries,
            c.policy_found is None
            or (self.policies_known and (self.policy is not None) == c.policy_found),
            c.policy_covers_line is None
            or (
                self.policy is not None
                and (self.policy.line_of_business == self.line) == c.policy_covers_line
            ),
            c.incident_before_policy_start is None
            or (
                self.days_since_start is not None
                and (self.days_since_start < 0) == c.incident_before_policy_start
            ),
            c.policy_age_days_max is None
            or (
                self.days_since_start is not None
                and 0 <= self.days_since_start <= c.policy_age_days_max
            ),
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
            "policy_number": self.policy_number or "–",
            "policy_start": _sk_date(self.policy.valid_from) if self.policy else "–",
            "policy_line": LINE_LABELS[self.policy.line_of_business] if self.policy else "–",
            "days_since_policy_start": "–"
            if self.days_since_start is None
            else str(self.days_since_start),
        }
        return c.reason.format_map(values)


def decide_route(
    extraction: ClaimExtraction | None,
    classification: ClaimClassification | None,
    checks: list[FieldCheck],
    *,
    rules: RuleSet | None = None,
    policies: PolicyRegister | None = None,
) -> RoutingDecision:
    if extraction is None or classification is None:
        return RoutingDecision(
            route=Route.MANUAL_REVIEW,
            reasons=["Automatické spracovanie zlyhalo."],
            needs_human_review=True,
        )

    rules = rules or default_rules()
    facts = _Facts(extraction, classification, checks, rules.required_fields, policies)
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
