from backend.app.services.normalization import levenshtein_distance, normalize_answer


def test_normalization_handles_unicode_spacing_and_punctuation() -> None:
    assert normalize_answer("  ¡ADÍS,   Abeba! ") == "adís abeba"
    assert normalize_answer("Mendeléyev", remove_accents=True) == "mendeleyev"


def test_levenshtein_has_a_safe_limit() -> None:
    assert levenshtein_distance("tashkent", "taskent") == 1
    assert levenshtein_distance("volga", "danubio", limit=2) == 3

