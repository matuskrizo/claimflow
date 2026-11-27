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
            reasons=["Automatic processing failed."],
            needs_human_review=True,
        )

    missing = [f for f in REQUIRED_FIELDS if getattr(extraction, f) is None]
    unverified = [c.field for c in checks if not c.verified]
    if missing or unverified:
        reasons = []
        if missing:
            reasons.append(f"Missing required fields: {', '.join(missing)}.")
        if unverified:
            reasons.append(f"Values not supported by the document: {', '.join(unverified)}.")
        return RoutingDecision(route=Route.MANUAL_REVIEW, reasons=reasons, needs_human_review=True)

    if classification.fraud_signals:
        return RoutingDecision(
            route=Route.SPECIAL_INVESTIGATION,
            reasons=["Fraud signals: " + "; ".join(classification.fraud_signals)],
            needs_human_review=True,
        )

    amount = extraction.estimated_amount
    if amount is not None and amount >= senior_threshold:
        return RoutingDecision(
            route=Route.SENIOR_ADJUSTER,
            reasons=[f"High value claim ({amount:,.2f} >= {senior_threshold:,.0f})."],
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
            reasons=[f"Motor claim without injuries up to {fast_track_limit:,.0f} EUR."],
            needs_human_review=False,
        )

    return RoutingDecision(
        route=QUEUE_BY_LINE[classification.line_of_business],
        reasons=[f"Standard {classification.line_of_business.value} claim."],
        needs_human_review=False,
    )
