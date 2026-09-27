"""Unit tests for transliteration and text normalization utilities."""
import pytest
from bot.utils.transliteration import (
    has_cyrillic,
    normalize_diacritics,
    transliterate_cyrillic,
)


@pytest.mark.parametrize(
    "cyrillic_input,expected_latin",
    [
        ("Леброн", "lebron"),
        ("леброн джеймс", "lebron james"),
        ("Карри", "curry"),
        ("Стефен Карри", "stephen curry"),
        ("Дончич", "doncic"),
        ("Лука Дончич", "luka doncic"),
        ("Йокич", "jokic"),
        ("Никола Йокич", "nikola jokic"),
        ("Джордан", "jordan"),
        ("Майкл Джордан", "michael jordan"),
        ("Яннис", "giannis"),
        ("Адетокунбо", "antetokounmpo"),
        ("Коби", "kobe"),
        ("Брайант", "bryant"),
        ("Шакил", "shaquille"),
        ("Вембаньяма", "wembanyama"),
    ],
)
def test_popular_nba_cyrillic_names(cyrillic_input: str, expected_latin: str):
    """Verify popular NBA superstar names in Cyrillic transliterate correctly."""
    result = transliterate_cyrillic(cyrillic_input)
    assert result == expected_latin


@pytest.mark.parametrize(
    "text_with_accents,expected_normalized",
    [
        ("Dončić", "Doncic"),
        ("Jokić", "Jokic"),
        ("Bogdanović", "Bogdanovic"),
        ("Valančiūnas", "Valanciunas"),
        ("Porziņģis", "Porzingis"),
        ("Včević", "Vcevic"),
        ("Schröder", "Schroder"),
        ("Nürnberg", "Nurnberg"),
    ],
)
def test_normalize_diacritics(text_with_accents: str, expected_normalized: str):
    """Verify European diacritics and accents are stripped cleanly."""
    result = normalize_diacritics(text_with_accents)
    assert result == expected_normalized


@pytest.mark.parametrize(
    "raw_input,expected_result",
    [
        ("", ""),
        ("   ", ""),
        ("123", "123"),
        ("LeBron James", "lebron james"),
        ("Curry", "curry"),
    ],
)
def test_transliterate_edge_cases(raw_input: str, expected_result: str):
    """Verify edge cases like empty strings, numbers, or already-Latin strings."""
    result = transliterate_cyrillic(raw_input)
    assert result == expected_result


def test_has_cyrillic():
    """Verify Cyrillic detector accurately identifies alphabets."""
    assert has_cyrillic("Леброн") is True
    assert has_cyrillic("Curry") is False
    assert has_cyrillic("Luka Doncic") is False
    assert has_cyrillic("Стеф Curry") is True
    assert has_cyrillic("12345!@#") is False
    assert has_cyrillic("") is False
