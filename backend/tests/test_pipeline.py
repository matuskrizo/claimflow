from claimflow.llm.base import LLMError
from claimflow.pipeline import ClaimPipeline
from claimflow.schemas import Route


def test_form_claim_end_to_end(pipeline, form_pdf):
    result = pipeline.process(form_pdf, "case_01.pdf")

    assert result.status == "processed"
    assert result.extraction.policy_number == "4053464097"
    assert result.extraction.estimated_amount == 850.0
    assert all(c.verified for c in result.field_checks)
    assert result.routing.route is Route.FAST_TRACK
    assert {c.step for c in result.llm_calls} == {"extract", "classify", "summarize"}
    assert all(c.prompt_version.startswith(c.step) for c in result.llm_calls)


def test_personal_data_never_reaches_the_llm(settings, form_pdf):
    sent: list[str] = []
    from claimflow.llm import HeuristicLLM

    p = ClaimPipeline(HeuristicLLM(), settings, on_llm_request=lambda step, text: sent.append(text))
    result = p.process(form_pdf, "case_01.pdf")

    outbound = "\n".join(sent)
    assert "SK96 8935 1424 9674 6912 0520" not in outbound  # IBAN
    assert "670124/5506" not in outbound  # rodne cislo
    assert "klient204@example.sk" not in outbound
    assert result.pii_redactions == {"IBAN": 1, "EMAIL": 1, "RODNE_CISLO": 1, "PHONE": 1}


def test_not_a_text_pdf_goes_to_manual_review(pipeline):
    result = pipeline.process(b"%PDF-1.4 broken", "scan.pdf")

    assert result.status == "failed"
    assert result.routing.route is Route.MANUAL_REVIEW
    assert result.errors


class FailingLLM:
    provider = "failing"

    def structured(self, **kwargs):
        raise LLMError("rate limited")


def test_llm_failure_is_recorded_and_routed_to_human(settings, form_pdf):
    result = ClaimPipeline(FailingLLM(), settings).process(form_pdf, "case_01.pdf")

    assert result.status == "failed"
    assert result.routing.route is Route.MANUAL_REVIEW
    assert len(result.llm_calls) == 3
    assert not any(c.ok for c in result.llm_calls)
    assert "Extrakcia údajov: rate limited" in result.errors
