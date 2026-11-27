from claimflow.pii import find_pii, redact


def test_redacts_birth_number_iban_email_and_phone():
    text = (
        "Rodné číslo: 850312/1234, IBAN: SK31 1200 0000 1987 4263 7541, "
        "e-mail jan.novak@example.sk, tel. +421 905 123 456."
    )
    result = redact(text)

    assert "850312/1234" not in result.text
    assert "SK31 1200 0000 1987 4263 7541" not in result.text
    assert "jan.novak@example.sk" not in result.text
    assert "905 123 456" not in result.text
    assert result.counts == {"IBAN": 1, "EMAIL": 1, "RODNE_CISLO": 1, "PHONE": 1}
    assert find_pii(result.text) == []


def test_same_value_gets_same_placeholder_and_restore_roundtrip():
    text = "Volajte 0905123456 alebo znova 0905123456."
    result = redact(text)

    assert result.text.count("[PHONE_1]") == 2
    assert result.restore(result.text) == text


def test_keeps_task_relevant_data():
    text = "Zmluva č. 4012345678, škoda 1 250,00 EUR dňa 12.03.2026 v Nitre, ŠPZ NR123AB."
    result = redact(text)

    assert result.text == text
    assert result.mapping == {}


def test_womens_birth_number_month_plus_50():
    assert redact("RČ 905512/4321").counts == {"RODNE_CISLO": 1}
