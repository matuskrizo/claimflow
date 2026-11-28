from evals.run_evals import leaked_pii


def test_leak_check_ignores_whitespace_differences():
    # The text sent to the LLM can contain a value split by a line break; it is still a leak.
    pii = {"phone": "0905 123 456", "iban": "SK31 1200 0000 1987"}
    sent = "dakujem 0905 123\n456, ucet [IBAN_1]"

    assert leaked_pii(pii, sent) == ["phone"]


def test_evaluate_reports_progress_per_case(capsys):
    # A Claude run takes minutes; without progress output it looks frozen.
    from evals.run_evals import evaluate

    evaluate("heuristic", limit=2)

    err = capsys.readouterr().err
    assert "[1/2] case_01" in err
    assert "[2/2] case_02" in err


def test_failures_explain_route():
    # A failed case must say *why* it was routed, otherwise the report cannot be analysed.
    from evals.run_evals import evaluate

    report = evaluate("heuristic", limit=2)
    failure = next(f for f in report["failures"] if f["id"] == "case_02")

    assert failure["reasons"] == ["Missing required fields: damage_description."]


def test_failures_list_unverified_fields_with_their_quotes():
    from evals.run_evals import FIELDS, summarise

    row = {
        "id": "case_x", "template": "letter", "tags": [], "hallucinated": [],
        "fields": dict.fromkeys(FIELDS, True),
        "checks": [
            {"field": "incident_location", "value": "Nitra", "evidence": "v Nitre",
             "verified": True},
            {"field": "estimated_amount", "value": "2300.0", "evidence": "dvetisíctristo eur",
             "verified": False},
        ],
        "lob_ok": True, "urgency_ok": True, "fraud_truth": False, "fraud_pred": False,
        "route_truth": "liability_claims", "route_pred": "manual_review",
        "pii_leaks": [], "latency_ms": 1.0, "cost_usd": 0.0, "errors": [], "pred_amount": 2300.0,
        "reasons": ["Values not supported by the document: estimated_amount."],
    }  # fmt: skip

    (failure,) = summarise([row], "test")["failures"]

    assert failure["unverified"] == [
        {"field": "estimated_amount", "value": "2300.0", "quote": "dvetisíctristo eur"}
    ]
