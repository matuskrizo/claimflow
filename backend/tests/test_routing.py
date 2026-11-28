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
    assert "číslo zmluvy" in d.reasons[0]


def test_unverified_value_goes_to_manual_review():
    bad = [FieldCheck(field="estimated_amount", value="1200", verified=False)]
    assert decide_route(extraction(), classification(), bad).route is Route.MANUAL_REVIEW


def test_ai_fraud_signals_block_fast_track_and_need_a_human():
    d = decide_route(extraction(), classification(fraud=["Klient žiada hotovosť."]), OK)
    assert d.route is Route.MOTOR_CLAIMS
    assert d.needs_human_review is True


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


# Reasons are shown to Slovak claims handlers, so they are Slovak and use field labels, not
# internal field names.
@pytest.mark.parametrize(
    ("extraction_kw", "cls_kw", "checks", "expected"),
    [
        ({"policy_number": None, "damage_description": None}, {}, OK,
         "Chýbajú povinné údaje: číslo zmluvy, popis škody."),
        ({}, {}, [FieldCheck(field="damage_description", value="x", verified=False)],
         "Hodnoty nie sú podložené citáciou z dokumentu: popis škody."),
        ({}, {"fraud": ["Zmluva uzatvorená pred 3 dňami."]}, OK,
         "AI upozorňuje na možné znaky podvodu, posúďte ich: Zmluva uzatvorená pred 3 dňami."),
        ({"estimated_amount": 24500.0}, {}, OK, "Vysoká suma (24 500,00 € ≥ 20 000 €)."),
        ({}, {}, OK, "Motorová škoda bez zranení do 2 000 €."),
        ({"estimated_amount": 5600.0}, {"lob": LineOfBusiness.PROPERTY}, OK,
         "Štandardná udalosť – majetok."),
    ],
)  # fmt: skip
def test_reasons_are_slovak(extraction_kw, cls_kw, checks, expected):
    d = decide_route(extraction(**extraction_kw), classification(**cls_kw), checks)
    assert d.reasons == [expected]


def test_failed_processing_reason_is_slovak():
    d = decide_route(None, None, [])
    assert d.reasons == ["Automatické spracovanie zlyhalo."]


# ---------------------------------------------------------------------------
# Rules live in claimflow/routing_rules.toml, not in code
# ---------------------------------------------------------------------------

from claimflow.rules import RuleSet, load_rules  # noqa: E402

RULES_TOML = """
required_fields = ["policy_number"]

[[rules]]
name = "Drahé"
route = "senior_adjuster"
human_review = true
  [[rules.when]]
  amount_min = 5000
  reason = "Nad {amount_min}."

[[rules]]
name = "Ostatné"
route = "by_line"
human_review = false
  [[rules.when]]
  reason = "Fronta {line}."

[queues]
motor = "motor_claims"
property = "property_claims"
liability = "liability_claims"
travel = "travel_claims"
health = "health_claims"
"""


def test_decision_names_the_rule_that_fired():
    d = decide_route(extraction(estimated_amount=45000.0), classification(), OK)
    assert d.rule == "Vysoká suma"


def test_business_can_change_rules_without_code(tmp_path):
    path = tmp_path / "rules.toml"
    path.write_text(RULES_TOML, encoding="utf-8")
    rules = load_rules(path)

    d = decide_route(extraction(estimated_amount=6000.0), classification(), OK, rules=rules)

    assert (d.route, d.rule, d.reasons) == (Route.SENIOR_ADJUSTER, "Drahé", ["Nad 5 000 €."])


def test_unknown_criterion_in_rules_file_is_rejected(tmp_path):
    path = tmp_path / "rules.toml"
    path.write_text(RULES_TOML.replace("amount_min = 5000", "amout_min = 5000"), encoding="utf-8")

    with pytest.raises(ValueError, match="amout_min"):
        load_rules(path)


def test_last_rule_must_always_apply():
    # Otherwise some claim could end up without a route.
    data = {"required_fields": [], "queues": {}, "rules": [
        {"name": "x", "route": "fast_track", "human_review": False,
         "when": [{"amount_max": 10, "reason": "r"}]},
    ]}  # fmt: skip
    with pytest.raises(ValueError, match="last rule"):
        RuleSet.model_validate(data)


# ---------------------------------------------------------------------------
# Rules based on the policy register (deterministic, not the AI's opinion)
# ---------------------------------------------------------------------------

from claimflow.policies import PolicyRegister  # noqa: E402

REGISTER = PolicyRegister.model_validate(
    {"policies": [
        {"number": "4012345678", "holder": "Ján Novák", "line_of_business": "motor",
         "valid_from": "2025-01-10"},
        {"number": "4000000005", "holder": "Ján Novák", "line_of_business": "motor",
         "valid_from": "2026-03-07"},
        {"number": "4000000099", "holder": "Ján Novák", "line_of_business": "motor",
         "valid_from": "2026-04-01"},
        {"number": "4000000777", "holder": "Ján Novák", "line_of_business": "property",
         "valid_from": "2024-05-01"},
    ]}
)  # fmt: skip


def route(policy="4012345678", fraud=(), lob=LineOfBusiness.MOTOR, **kw):
    return decide_route(
        extraction(policy_number=policy, **kw), classification(lob, fraud), OK, policies=REGISTER
    )


def test_incident_shortly_after_policy_start_goes_to_investigation():
    d = route(policy="4000000005")  # incident 12. 3. 2026, policy from 7. 3. 2026
    assert d.route is Route.SPECIAL_INVESTIGATION
    assert d.rule == "Krátko po uzatvorení zmluvy"
    assert d.reasons == ["Udalosť nastala 5 dní po začiatku poistenia (zmluva od 7. 3. 2026)."]


def test_policy_missing_in_register_goes_to_manual_review():
    d = route(policy="4099999999")
    assert (d.route, d.rule) == (Route.MANUAL_REVIEW, "Problém so zmluvou")
    assert d.reasons == ["Zmluva č. 4099999999 sa v registri zmlúv nenašla."]


def test_incident_before_policy_start_goes_to_manual_review():
    d = route(policy="4000000099")
    assert d.route is Route.MANUAL_REVIEW
    assert d.reasons == ["Udalosť nastala pred začiatkom poistenia (zmluva od 1. 4. 2026)."]


def test_policy_for_another_line_goes_to_manual_review():
    d = route(policy="4000000777")  # property policy, motor claim
    assert d.route is Route.MANUAL_REVIEW
    assert d.reasons == ["Zmluva kryje majetok, nie motorové vozidlá."]


def test_ai_suspicion_alone_goes_to_handler_queue_not_investigation():
    # Investigation needs hard evidence; the AI's opinion is a warning for the claims handler.
    d = route(fraud=["Hotovosť bez dokladov."])
    assert d.route is Route.MOTOR_CLAIMS
    assert d.needs_human_review is True
    assert d.reasons == [
        "AI upozorňuje na možné znaky podvodu, posúďte ich: Hotovosť bez dokladov."
    ]


def test_ai_suspicion_blocks_fast_track():
    d = route(fraud=["Tlak na rýchlu výplatu."], estimated_amount=800.0)
    assert d.route is not Route.FAST_TRACK


def test_without_register_policy_rules_do_not_fire():
    d = decide_route(extraction(policy_number="4099999999"), classification(), OK)
    assert d.route is Route.FAST_TRACK
