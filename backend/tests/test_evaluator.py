import pytest
from backend.app.models import EvaluationClassification, ReviewRating
from backend.app.services.evaluator import RuleBasedAnswerEvaluator, tolerance_for


@pytest.fixture
def evaluator() -> RuleBasedAnswerEvaluator:
    return RuleBasedAnswerEvaluator()


def test_accepts_exact_alias(evaluator: RuleBasedAnswerEvaluator) -> None:
    result = evaluator.evaluate(
        "Dostoyevski",
        "Fiódor Dostoievski",
        ["Dostoievski", "Dostoyevski"],
    )
    assert result.classification == EvaluationClassification.correct
    assert result.matched_value == "Dostoyevski"


def test_accentless_match_is_fragile(evaluator: RuleBasedAnswerEvaluator) -> None:
    result = evaluator.evaluate("Adis Abeba", "Adís Abeba", [])
    assert result.classification == EvaluationClassification.correct_fragile
    assert result.suggested_rating == ReviewRating.hard


def test_small_typo_is_not_silently_exact(evaluator: RuleBasedAnswerEvaluator) -> None:
    result = evaluator.evaluate("Liublana", "Liubliana", [])
    assert result.classification == EvaluationClassification.correct_fragile
    assert "confirmá" in result.reason


def test_wrong_entity_is_incorrect(evaluator: RuleBasedAnswerEvaluator) -> None:
    result = evaluator.evaluate("Bratislava", "Liubliana", [])
    assert result.classification == EvaluationClassification.incorrect
    assert result.suggested_rating == ReviewRating.again


def test_empty_answer_is_skipped(evaluator: RuleBasedAnswerEvaluator) -> None:
    assert evaluator.evaluate("", "Volga", []).classification == EvaluationClassification.skipped


def test_long_answers_tolerate_more_typing_noise(
    evaluator: RuleBasedAnswerEvaluator,
) -> None:
    """Una errata en un nombre largo es tipeo, no desconocimiento."""
    result = evaluator.evaluate(
        "reanimacion cardiopulmunar", "reanimación cardiopulmonar", []
    )
    assert result.classification == EvaluationClassification.correct_fragile
    assert result.suggested_rating == ReviewRating.hard


def test_short_answers_stay_strict(evaluator: RuleBasedAnswerEvaluator) -> None:
    """Con palabras cortas, un carácter ya es otra palabra."""
    result = evaluator.evaluate("pato", "gato", [])
    assert result.classification == EvaluationClassification.incorrect


def test_tolerance_grows_with_length() -> None:
    assert tolerance_for(5) == 0
    assert tolerance_for(10) == 1
    assert tolerance_for(15) == 2
    assert tolerance_for(30) == 3

