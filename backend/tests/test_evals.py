from evals.run_evals import leaked_pii


def test_leak_check_ignores_whitespace_differences():
    # The text sent to the LLM can contain a value split by a line break; it is still a leak.
    pii = {"phone": "0905 123 456", "iban": "SK31 1200 0000 1987"}
    sent = "dakujem 0905 123\n456, ucet [IBAN_1]"

    assert leaked_pii(pii, sent) == ["phone"]
