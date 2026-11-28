"""Deterministic routing: plain business rules, no LLM.

The LLM is good at reading messy documents. Deciding *what happens next* is a business policy that
must be predictable, auditable and easy to change - so it is ordinary code with unit tests.
"""

from __future__ import annotations

from .schemas import (
    REQUIRED_FIELDS,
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


QUEUE_BY_LINE = {
    LineOfBusiness.MOTOR: Route.MOTOR_CLAIMS,
    LineOfBusiness.PROPERTY: Route.PROPERTY_CLAIMS,
    LineOfBusiness.LIABILITY: Route.LIABILITY_CLAIMS,
    LineOfBusiness.TRAVEL: Route.TRAVEL_CLAIMS,
    LineOfBusiness.HEALTH: Route.HEALTH_CLAIMS,
}


def decide_route(
    extraction: ClaimExtraction | None,
    classification: ClaimClassification | None,
    checks: list[FieldCheck],
    *,
    fast_track_limit: float = 2000.0,
    senior_threshold: float = 20000.0,
) -> RoutingDecision:
    if extraction is None or classification is None:
        return RoutingDecision(
            route=Route.MANUAL_REVIEW,
            reasons=["Automatické spracovanie zlyhalo."],
            needs_human_review=True,
        )

    missing = [f for f in REQUIRED_FIELDS if getattr(extraction, f) is None]
    unverified = [c.field for c in checks if not c.verified]
    if missing or unverified:
        reasons = []
        if missing:
            reasons.append(f"Chýbajú povinné údaje: {_labels(missing)}.")
        if unverified:
            reasons.append(f"Hodnoty nie sú podložené citáciou z dokumentu: {_labels(unverified)}.")
        return RoutingDecision(route=Route.MANUAL_REVIEW, reasons=reasons, needs_human_review=True)

    if classification.fraud_signals:
        return RoutingDecision(
            route=Route.SPECIAL_INVESTIGATION,
            reasons=["Znaky podvodu: " + " ".join(classification.fraud_signals)],
            needs_human_review=True,
        )

    amount = extraction.estimated_amount
    if amount is not None and amount >= senior_threshold:
        return RoutingDecision(
            route=Route.SENIOR_ADJUSTER,
            reasons=[f"Vysoká suma ({_eur(amount)} ≥ {_eur(senior_threshold, 0)})."],
            needs_human_review=True,
        )

    if (
        classification.line_of_business is LineOfBusiness.MOTOR
        and amount is not None
        and amount <= fast_track_limit
        and extraction.injuries_reported is False
    ):
        return RoutingDecision(
            route=Route.FAST_TRACK,
            reasons=[f"Motorová škoda bez zranení do {_eur(fast_track_limit, 0)}."],
            needs_human_review=False,
        )

    return RoutingDecision(
        route=QUEUE_BY_LINE[classification.line_of_business],
        reasons=[f"Štandardná udalosť – {LINE_LABELS[classification.line_of_business]}."],
        needs_human_review=False,
    )
