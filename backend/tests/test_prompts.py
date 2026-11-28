from claimflow import prompts
from claimflow.llm.heuristic import classify


def test_classification_text_for_the_handler_is_slovak():
    # fraud_signals and rationale are shown to Slovak claims handlers in the UI.
    text = prompts.load("classify").text

    assert "in Slovak" in text
    assert "in English" not in text


def test_extraction_quote_must_cover_the_whole_value():
    # A quote cut mid-sentence cannot prove a summarised damage description (case_11).
    text = prompts.load("extract").text

    assert "damage_description" in text
    assert "whole sentence" in text


def test_heuristic_fraud_signals_are_slovak():
    result = classify("Zmluvu som uzatvoril pred 3 dňami, prosím výplatu v hotovosti čo najskôr.")

    assert result.fraud_signals == [
        "Klient žiada výplatu v hotovosti.",
        "Udalosť krátko po uzatvorení zmluvy.",
        "Tlak na rýchlu výplatu.",
    ]
    assert result.rationale.startswith("Kľúčové slová")


def test_extraction_allows_one_quote_per_place_for_combined_values():
    # verification.py accepts several quotes per field; the prompt must tell the model so.
    text = prompts.load("extract").text

    assert "one evidence entry per place" in text
