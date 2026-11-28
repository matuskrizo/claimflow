from datetime import date

from claimflow.schemas import ClaimExtraction, FieldEvidence
from claimflow.verification import value_in_quote, verify

DOC = (
    "Číslo poistnej zmluvy: 4012345678\n"
    "Dňa 5. februára 2026 som v Žiline narazil do stĺpa. "
    "Oprava bude stáť približne 2 300 €. Nikto nebol zranený."
)


def ex(**kw) -> ClaimExtraction:
    return ClaimExtraction(**kw)


def test_verified_when_quote_in_document_and_value_in_quote():
    e = ex(
        policy_number="4012345678",
        incident_date=date(2026, 2, 5),
        estimated_amount=2300.0,
        injuries_reported=False,
        evidence=[
            FieldEvidence(field="policy_number", quote="Číslo poistnej zmluvy: 4012345678"),
            FieldEvidence(field="incident_date", quote="Dňa 5. februára 2026"),
            FieldEvidence(field="estimated_amount", quote="približne 2 300 €"),
            FieldEvidence(field="injuries_reported", quote="Nikto nebol zranený."),
        ],
    )
    checks = {c.field: c.verified for c in verify(e, DOC)}
    assert checks == {
        "policy_number": True,
        "incident_date": True,
        "estimated_amount": True,
        "injuries_reported": True,
    }


def test_hallucinated_quote_is_rejected():
    e = ex(
        policy_number="4012345678",
        evidence=[FieldEvidence(field="policy_number", quote="Zmluva 4012345678 platí od 2020")],
    )
    assert verify(e, DOC)[0].verified is False


def test_value_not_in_quote_is_rejected():
    e = ex(
        policy_number="9999999999",
        evidence=[FieldEvidence(field="policy_number", quote="Číslo poistnej zmluvy: 4012345678")],
    )
    assert verify(e, DOC)[0].verified is False


def test_missing_evidence_is_unverified():
    assert verify(ex(claimant_name="Ján Novák"), DOC)[0].verified is False


def test_value_matching_is_tolerant_to_inflection():
    assert value_in_quote("Žilina", "v Žiline narazil")
    assert value_in_quote(date(2026, 3, 12), "dňa 12.03.2026")
    assert value_in_quote(1250.5, "1 250,50 EUR")
    assert not value_in_quote(date(2026, 3, 12), "dňa 13.03.2026")


# A summary such as damage_description can combine facts from several places in the document
# (e.g. the fall from the anamnesis and the fracture from the diagnosis of a medical report).
MEDICAL = (
    "Anamnéza: Pacient udáva, že dňa 27.09.2026 spadol z rebríka pri čistení odkvapu.\n"
    "Diagnóza: S52.5 Zlomenina distálnej časti vretennej kosti vľavo."
)
SUMMARY = "Pád z rebríka pri čistení odkvapu, zlomenina distálnej časti vretennej kosti vľavo"


def test_value_spanning_several_quotes_is_verified_against_all_of_them():
    e = ex(
        damage_description=SUMMARY,
        evidence=[
            FieldEvidence(field="damage_description", quote="spadol z rebríka pri čistení odkvapu"),
            FieldEvidence(
                field="damage_description",
                quote="Zlomenina distálnej časti vretennej kosti vľavo",
            ),
        ],
    )
    (check,) = verify(e, MEDICAL)

    assert check.verified
    assert "spadol z rebríka" in check.evidence and "Zlomenina" in check.evidence


def test_every_quote_must_be_in_the_document():
    # Several quotes do not weaken the check: one invented quote fails the whole field.
    e = ex(
        damage_description=SUMMARY,
        evidence=[
            FieldEvidence(field="damage_description", quote="spadol z rebríka pri čistení odkvapu"),
            FieldEvidence(field="damage_description", quote="zlomenina vretennej kosti vľavo"),
        ],
    )
    (check,) = verify(e, MEDICAL)

    assert not check.verified


# Slovak inflection and nominalisation: the summary says "Krádež ... zlatých hodiniek", the
# document "ukradol ... zlaté hodinky". Same facts, different word forms and diacritics.
def test_summary_matches_quote_despite_slovak_inflection():
    quote = "Dňa 30. 10. 2026 mi z bytu v Komárne niekto ukradol šperky a zlaté hodinky."
    assert value_in_quote("Krádež šperkov a zlatých hodiniek z bytu", quote)


def test_unrelated_summary_still_fails():
    quote = "Dňa 30. 10. 2026 mi z bytu v Komárne niekto ukradol šperky a zlaté hodinky."
    assert not value_in_quote("Požiar kuchyne a poškodenie stropu", quote)
