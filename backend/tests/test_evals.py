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
