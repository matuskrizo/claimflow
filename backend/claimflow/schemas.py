"""Typed contracts between the pipeline steps, the LLM and the API.

The LLM never returns free text that we parse ourselves: every call is constrained to one of
these Pydantic models through structured outputs, so downstream code always gets valid,
typed data (or a clear error).
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class LineOfBusiness(StrEnum):
    MOTOR = "motor"  # PZP / havarijne poistenie
    PROPERTY = "property"  # poistenie majetku, domacnosti
    LIABILITY = "liability"  # zodpovednost za skodu
    TRAVEL = "travel"  # cestovne poistenie
    HEALTH = "health"  # urazove / zdravotne poistenie


class Urgency(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class Route(StrEnum):
    FAST_TRACK = "fast_track"  # small, clear motor claims: automatic handling
    MOTOR_CLAIMS = "motor_claims"
    PROPERTY_CLAIMS = "property_claims"
    LIABILITY_CLAIMS = "liability_claims"
    TRAVEL_CLAIMS = "travel_claims"
    HEALTH_CLAIMS = "health_claims"
    SENIOR_ADJUSTER = "senior_adjuster"  # high value
    SPECIAL_INVESTIGATION = "special_investigation"  # fraud signals
    MANUAL_REVIEW = "manual_review"  # incomplete or unverifiable data


# ---------------------------------------------------------------------------
# LLM output contracts
# ---------------------------------------------------------------------------


class FieldEvidence(BaseModel):
    """A verbatim quote from the document that supports one extracted field.

    Evidence is our main anti-hallucination tool: after the LLM answers, code checks that every
    quote really appears in the source text. Fields without verified evidence go to a human.
    """

    field: str = Field(description="Name of the extracted field this quote supports.")
    quote: str = Field(description="Exact, verbatim text copied from the document.")


class ClaimExtraction(BaseModel):
    policy_number: str | None = Field(None, description="Insurance policy number.")
    claimant_name: str | None = Field(None, description="Full name of the person reporting.")
    incident_date: date | None = Field(None, description="Date of the incident (ISO 8601).")
    incident_location: str | None = Field(None, description="Town or address of the incident.")
    damage_description: str | None = Field(None, description="Short description of the damage.")
    estimated_amount: float | None = Field(None, description="Claimed or estimated damage amount.")
    currency: str | None = Field(None, description="ISO 4217 currency code, e.g. EUR.")
    vehicle_registration: str | None = Field(None, description="Licence plate, motor claims only.")
    police_report_number: str | None = Field(None, description="Police report reference, if any.")
    injuries_reported: bool | None = Field(None, description="True if any person was injured.")
    third_party_involved: bool | None = Field(None, description="True if another party caused it.")
    evidence: list[FieldEvidence] = Field(
        default_factory=list,
        description="Verbatim quotes backing each extracted (non-null) field; several entries for "
        "one field when its value combines facts from different places.",
    )


class ClaimClassification(BaseModel):
    line_of_business: LineOfBusiness
    urgency: Urgency
    fraud_signals: list[str] = Field(
        default_factory=list,
        description="Concrete red flags found in the text; empty list if none.",
    )
    rationale: str = Field(description="One or two sentences explaining the classification.")
    confidence: float = Field(ge=0.0, le=1.0, description="Self-reported confidence 0..1.")


class ClaimSummary(BaseModel):
    summary_sk: str = Field(description="2-4 sentence summary in Slovak for the claims handler.")
    key_facts: list[str] = Field(default_factory=list, description="Up to 5 short key facts.")


# ---------------------------------------------------------------------------
# Pipeline results
# ---------------------------------------------------------------------------


class FieldCheck(BaseModel):
    field: str
    value: str | None
    evidence: str | None = None
    verified: bool = False


class RoutingDecision(BaseModel):
    route: Route
    reasons: list[str]
    needs_human_review: bool
    rule: str | None = None  # name of the rule in routing_rules.toml that decided


class LLMCallRecord(BaseModel):
    step: str
    provider: str
    model: str
    prompt_version: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    ok: bool = True
    error: str | None = None


class ClaimResult(BaseModel):
    id: str
    filename: str
    created_at: datetime
    status: str  # processed | failed | reviewed
    extraction: ClaimExtraction | None = None
    field_checks: list[FieldCheck] = Field(default_factory=list)
    classification: ClaimClassification | None = None
    summary: ClaimSummary | None = None
    routing: RoutingDecision | None = None
    pii_redactions: dict[str, int] = Field(default_factory=dict)
    llm_calls: list[LLMCallRecord] = Field(default_factory=list)
    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    errors: list[str] = Field(default_factory=list)
    review: ClaimReview | None = None


class ClaimReview(BaseModel):
    """A human decision on a processed claim. Corrections become new golden-dataset cases."""

    reviewer: str = Field(min_length=1, max_length=100)
    approved_route: Route
    corrections: dict[str, str | float | bool | None] = Field(default_factory=dict, max_length=20)
    comment: str | None = Field(None, max_length=2000)


ClaimResult.model_rebuild()
