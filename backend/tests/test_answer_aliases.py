"""El generador de alias decide qué respuestas alternativas se aceptan.

Un alias de más acepta una respuesta equivocada; uno de menos convierte un
acierto en error. Estos casos son los que aparecían de verdad en el corpus.
"""

import sys

from backend.app.settings import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from answer_aliases import AnswerKind, generate_aliases


def test_person_accepts_surname_with_and_without_particle() -> None:
    aliases = generate_aliases("Vincent van Gogh", kind=AnswerKind.person)
    assert "van Gogh" in aliases
    assert "Gogh" in aliases


def test_person_drops_given_names_of_long_names() -> None:
    assert generate_aliases(
        "Frédéric Auguste Bartholdi", kind=AnswerKind.person
    ) == ["Bartholdi"]


def test_person_ignores_initials_as_surname() -> None:
    assert generate_aliases("I. M. Pei", kind=AnswerKind.person) == ["Pei"]


def test_non_person_never_gets_a_surname_alias() -> None:
    """`Guerra Civil Española` no puede aceptarse como `Española`."""
    assert generate_aliases("Guerra Civil Española", kind=AnswerKind.other) == []
    assert generate_aliases("Kentucky Fried Chicken", kind=AnswerKind.other) == []


def test_enumerated_answers_never_accept_a_single_term() -> None:
    """Aceptar `Zimbabue` por `Zambia y Zimbabue` es aceptar media respuesta."""
    assert generate_aliases("Zambia y Zimbabue", kind=AnswerKind.place) == []
    assert (
        generate_aliases(
            "New York Giants y New England Patriots", kind=AnswerKind.other
        )
        == []
    )


def test_place_drops_the_geographic_prefix() -> None:
    assert "Volga" in generate_aliases("Río Volga", kind=AnswerKind.place)
    assert "Everest" in generate_aliases("Monte Everest", kind=AnswerKind.place)


def test_place_keeps_articles_that_belong_to_the_name() -> None:
    assert generate_aliases("El Salvador", kind=AnswerKind.place) == []


def test_dates_accept_the_year_alone() -> None:
    aliases = generate_aliases("4 de julio de 1776", kind=AnswerKind.date)
    assert "1776" in aliases
    assert "4/7/1776" in aliases


def test_number_words_accept_digits() -> None:
    assert generate_aliases("seis", kind=AnswerKind.number) == ["6"]


def test_alias_never_repeats_the_canonical_answer() -> None:
    for value, kind in (
        ("agua", AnswerKind.other),
        ("Umberto Eco", AnswerKind.person),
        ("Río Volga", AnswerKind.place),
    ):
        assert value not in generate_aliases(value, kind=kind)
