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


def test_redacts_values_wrapped_across_lines():
    # PDF text extraction breaks long lines; a number split by a newline is still personal data.
    text = (
        "dakujem Michal Danko 0905 123\n456\n"
        "IBAN SK31 1200 0000\n1987 4263 7541, karta 4532 1188\n2290 7731, RČ 850312 /\n1234"
    )
    result = redact(text)

    assert result.counts == {"IBAN": 1, "CARD": 1, "RODNE_CISLO": 1, "PHONE": 1}
    assert find_pii(result.text) == []


def test_line_wrap_does_not_merge_phone_with_next_line_number():
    # A real phone at the end of a line must not swallow digits that start the next line.
    result = redact("tel. 0905 123 456\n2026 bolo pokojne")

    assert result.text == "tel. [PHONE_1]\n2026 bolo pokojne"
