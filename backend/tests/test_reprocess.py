from claimflow.reprocess import reprocess_all
from claimflow.schemas import ClaimReview


def test_reprocess_reruns_current_prompts_and_keeps_identity_and_review(pipeline, store, form_pdf):
    old = pipeline.process(form_pdf, "case_01.pdf")
    old.classification.rationale = "Old English rationale."  # as written by an older prompt
    old.review = ClaimReview(reviewer="adjuster.1", approved_route="motor_claims")
    old.status = "reviewed"
    store.save(old)
    store.save_document(old.id, form_pdf)

    done = reprocess_all(pipeline, store)

    new = store.get(old.id)
    assert done == [old.id]
    assert new.created_at == old.created_at
    assert new.classification.rationale.startswith("Kľúčové slová")
    assert new.review == old.review and new.status == "reviewed"


def test_reprocess_skips_claims_without_original(pipeline, store, form_pdf):
    store.save(pipeline.process(form_pdf, "no-original.pdf"))
    assert reprocess_all(pipeline, store) == []
