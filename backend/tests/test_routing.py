from datetime import date

import pytest

from claimflow.routing import decide_route
from claimflow.schemas import (
    ClaimClassification,
    ClaimExtraction,
    FieldCheck,
    LineOfBusiness,
    Route,
    Urgency,
)


def extraction(**overrides) -> ClaimExtraction:
    base = dict(
        policy_number="4012345678",
        claimant_name="Ján Novák",
        incident_date=date(2026, 3, 12),
        damage_description="Poškodený nárazník",
        estimated_amount=1200.0,
        injuries_reported=False,
    )
    return ClaimExtraction(**{**base, **overrides})


def classification(lob=LineOfBusiness.MOTOR, fraud=()) -> ClaimClassification:
    return ClaimClassification(
        line_of_business=lob,
        urgency=Urgency.NORMAL,
        fraud_signals=list(fraud),
        rationale="test",
        confidence=0.9,
    )


OK = [FieldCheck(field="policy_number", value="4012345678", verified=True)]


def test_small_motor_claim_without_injuries_is_fast_tracked():
    d = decide_route(extraction(), classification(), OK)
    assert d.route is Route.FAST_TRACK
    assert d.needs_human_review is False


@pytest.mark.parametrize("injuries", [True, None])
def test_injuries_or_unknown_injuries_block_fast_track(injuries):
    d = decide_route(extraction(injuries_reported=injuries), classification(), OK)
    assert d.route is Route.MOTOR_CLAIMS


def test_missing_required_field_goes_to_manual_review():
    d = decide_route(extraction(policy_number=None), classification(), OK)
    assert d.route is Route.MANUAL_REVIEW
    assert "policy_number" in d.reasons[0]


def test_unverified_value_goes_to_manual_review():
    bad = [FieldCheck(field="estimated_amount", value="1200", verified=False)]
    assert decide_route(extraction(), classification(), bad).route is Route.MANUAL_REVIEW


def test_fraud_signals_win_over_fast_track():
    d = decide_route(extraction(), classification(fraud=["Cash payment requested"]), OK)
    assert d.route is Route.SPECIAL_INVESTIGATION


def test_high_value_goes_to_senior_adjuster():
    d = decide_route(
        extraction(estimated_amount=45000.0), classification(LineOfBusiness.PROPERTY), OK
    )
    assert d.route is Route.SENIOR_ADJUSTER


def test_standard_claim_goes_to_line_queue():
    d = decide_route(extraction(estimated_amount=3500.0), classification(LineOfBusiness.TRAVEL), OK)
    assert d.route is Route.TRAVEL_CLAIMS


def test_failed_processing_goes_to_manual_review():
    assert decide_route(None, None, []).route is Route.MANUAL_REVIEW
