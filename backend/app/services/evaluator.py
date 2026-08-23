from dataclasses import dataclass

from backend.app.models import EvaluationClassification, ReviewRating
from backend.app.services.normalization import levenshtein_distance, normalize_answer


def tolerance_for(length: int) -> int:
    """Erratas admitidas según el largo de la respuesta.

    Una tolerancia fija de un carácter castiga las respuestas largas: escribir
    `Bartholdi` con una letra de más en `Frédéric Auguste Bartholdi` no es no
    saber la respuesta. Las respuestas cortas se mantienen estrictas porque ahí
    un carácter ya cambia la palabra.
    """
    if length <= 6:
        return 0
    if length <= 11:
        return 1
    if length <= 17:
        return 2
    return 3


@dataclass(frozen=True)
class Evaluation:
    classification: EvaluationClassification
    normalized_answer: str
    matched_value: str | None
    distance: int | None
    reason: str
    suggested_rating: ReviewRating


class RuleBasedAnswerEvaluator:
    def evaluate(
        self,
        user_answer: str,
        canonical_answer: str,
        aliases: list[str],
        *,
        allow_without_accents: bool = True,
        doubtful: bool = False,
    ) -> Evaluation:
        normalized = normalize_answer(user_answer)
        if not normalized:
            return Evaluation(
                EvaluationClassification.skipped,
                "",
                None,
                None,
                "No se ingresó una respuesta.",
                ReviewRating.again,
            )

        accepted = [canonical_answer, *aliases]
        normalized_accepted = [(value, normalize_answer(value)) for value in accepted]
        for original, candidate in normalized_accepted:
            if normalized == candidate:
                classification = (
                    EvaluationClassification.correct_fragile
                    if doubtful
                    else EvaluationClassification.correct
                )
                return Evaluation(
                    classification,
                    normalized,
                    original,
                    0,
                    "Coincide con la respuesta canónica o un alias.",
                    ReviewRating.hard if doubtful else ReviewRating.good,
                )

        if allow_without_accents:
            accentless = normalize_answer(user_answer, remove_accents=True)
            for original, _ in normalized_accepted:
                if accentless == normalize_answer(original, remove_accents=True):
                    return Evaluation(
                        EvaluationClassification.correct_fragile,
                        normalized,
                        original,
                        0,
                        "Coincide al ignorar tildes; se registra como acierto frágil.",
                        ReviewRating.hard,
                    )

        best_value: str | None = None
        best_distance = 5
        for original, candidate in normalized_accepted:
            distance = levenshtein_distance(normalized, candidate, limit=4)
            if distance < best_distance:
                best_distance = distance
                best_value = original

        length = max(len(normalized), len(normalize_answer(best_value or "")))
        allowed = tolerance_for(length)
        if allowed and best_distance <= allowed:
            return Evaluation(
                EvaluationClassification.correct_fragile,
                normalized,
                best_value,
                best_distance,
                "Hay una diferencia ortográfica mínima; confirmá la entidad antes de calificar.",
                ReviewRating.hard,
            )
        if best_distance <= allowed + 1 and length >= 8:
            return Evaluation(
                EvaluationClassification.partial,
                normalized,
                best_value,
                best_distance,
                "La respuesta es cercana pero no se acepta automáticamente.",
                ReviewRating.hard,
            )
        return Evaluation(
            EvaluationClassification.incorrect,
            normalized,
            best_value,
            best_distance if best_value else None,
            "No coincide con la respuesta canónica ni con sus aliases.",
            ReviewRating.again,
        )

