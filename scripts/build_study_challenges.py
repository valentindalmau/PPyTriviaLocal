from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT = PROJECT_ROOT / "seed" / "competitive_baseline.json"


def association(
    key: str,
    title: str,
    category: str,
    pairs: list[tuple[str, str]],
    *,
    difficulty: int = 3,
) -> dict[str, Any]:
    left = [
        {"id": f"l{index}", "label": value[0]}
        for index, value in enumerate(pairs)
    ]
    right = [
        {"id": f"r{index}", "label": value[1]}
        for index, value in enumerate(reversed(pairs))
    ]
    target_by_label = {item["label"]: item["id"] for item in right}
    solution = {
        f"l{index}": target_by_label[value[1]]
        for index, value in enumerate(pairs)
    }
    return {
        "key": key,
        "mode": "association",
        "title": title,
        "prompt": "Asociá cada elemento con su pareja correcta.",
        "category": category,
        "difficulty": difficulty,
        "payload": {"left": left, "right": right},
        "solution": solution,
        "explanation": (
            "Bloque de estudio estructurado: conviene recuperar el conjunto "
            "completo, no memorizar preguntas aisladas."
        ),
    }


def chronology(
    key: str,
    title: str,
    category: str,
    events: list[tuple[str, str]],
    *,
    difficulty: int = 3,
) -> dict[str, Any]:
    ordered = sorted(events, key=lambda event: int(event[0]))
    options = [
        {"id": f"e{index}", "label": label}
        for index, (_, label) in enumerate(reversed(ordered))
    ]
    ids_by_label = {item["label"]: item["id"] for item in options}
    return {
        "key": key,
        "mode": "chronology",
        "title": title,
        "prompt": "Ordená estos acontecimientos del más antiguo al más reciente.",
        "category": category,
        "difficulty": difficulty,
        "payload": {"items": options},
        "solution": [ids_by_label[label] for _, label in ordered],
        "explanation": " → ".join(f"{year}: {label}" for year, label in ordered),
    }


def contrast(
    key: str,
    title: str,
    category: str,
    pairs: list[tuple[str, str]],
    *,
    difficulty: int = 3,
) -> dict[str, Any]:
    challenge = association(
        key,
        title,
        category,
        pairs,
        difficulty=difficulty,
    )
    challenge["mode"] = "contrast"
    challenge["prompt"] = "Elegí el concepto correcto para cada definición."
    challenge["explanation"] = (
        "Contraste deliberado de términos cercanos para evitar confusiones."
    )
    return challenge


def chunks(values: list[tuple[str, str]], size: int) -> list[list[tuple[str, str]]]:
    return [values[index : index + size] for index in range(0, len(values), size)]


PROVINCES = [
    ("Buenos Aires", "La Plata"),
    ("Catamarca", "San Fernando del Valle de Catamarca"),
    ("Chaco", "Resistencia"),
    ("Chubut", "Rawson"),
    ("Córdoba", "Córdoba"),
    ("Corrientes", "Corrientes"),
    ("Entre Ríos", "Paraná"),
    ("Formosa", "Formosa"),
    ("Jujuy", "San Salvador de Jujuy"),
    ("La Pampa", "Santa Rosa"),
    ("La Rioja", "La Rioja"),
    ("Mendoza", "Mendoza"),
    ("Misiones", "Posadas"),
    ("Neuquén", "Neuquén"),
    ("Río Negro", "Viedma"),
    ("Salta", "Salta"),
    ("San Juan", "San Juan"),
    ("San Luis", "San Luis"),
    ("Santa Cruz", "Río Gallegos"),
    ("Santa Fe", "Santa Fe"),
    ("Santiago del Estero", "Santiago del Estero"),
    ("Tierra del Fuego", "Ushuaia"),
    ("Tucumán", "San Miguel de Tucumán"),
    ("Ciudad Autónoma de Buenos Aires", "Buenos Aires"),
]

SOUTH_AMERICA = [
    ("Argentina", "Buenos Aires"),
    ("Bolivia", "Sucre (capital constitucional)"),
    ("Brasil", "Brasilia"),
    ("Chile", "Santiago"),
    ("Colombia", "Bogotá"),
    ("Ecuador", "Quito"),
    ("Guyana", "Georgetown"),
    ("Paraguay", "Asunción"),
    ("Perú", "Lima"),
    ("Surinam", "Paramaribo"),
    ("Uruguay", "Montevideo"),
    ("Venezuela", "Caracas"),
]

AUTHORS = [
    ("Miguel de Cervantes", "Don Quijote de la Mancha"),
    ("Jorge Luis Borges", "Ficciones"),
    ("Julio Cortázar", "Rayuela"),
    ("Gabriel García Márquez", "Cien años de soledad"),
    ("Mario Vargas Llosa", "La ciudad y los perros"),
    ("Isabel Allende", "La casa de los espíritus"),
    ("Juan Rulfo", "Pedro Páramo"),
    ("Federico García Lorca", "La casa de Bernarda Alba"),
    ("William Shakespeare", "Hamlet"),
    ("Dante Alighieri", "Divina comedia"),
    ("Homero", "Odisea"),
    ("Virgilio", "Eneida"),
    ("Jane Austen", "Orgullo y prejuicio"),
    ("George Orwell", "1984"),
    ("Franz Kafka", "La metamorfosis"),
    ("Fiódor Dostoievski", "Crimen y castigo"),
    ("León Tolstói", "Guerra y paz"),
    ("Victor Hugo", "Los miserables"),
    ("James Joyce", "Ulises"),
    ("Umberto Eco", "El nombre de la rosa"),
    ("Mary Shelley", "Frankenstein"),
    ("Oscar Wilde", "El retrato de Dorian Gray"),
    ("Antoine de Saint-Exupéry", "El principito"),
    ("Albert Camus", "El extranjero"),
]

ART = [
    ("Leonardo da Vinci", "La Gioconda"),
    ("Miguel Ángel", "La creación de Adán"),
    ("Rafael Sanzio", "La escuela de Atenas"),
    ("Sandro Botticelli", "El nacimiento de Venus"),
    ("Diego Velázquez", "Las meninas"),
    ("Francisco de Goya", "El 3 de mayo en Madrid"),
    ("Rembrandt", "La ronda de noche"),
    ("Johannes Vermeer", "La joven de la perla"),
    ("Claude Monet", "Impresión, sol naciente"),
    ("Vincent van Gogh", "La noche estrellada"),
    ("Edvard Munch", "El grito"),
    ("Pablo Picasso", "Guernica"),
    ("Salvador Dalí", "La persistencia de la memoria"),
    ("Frida Kahlo", "Las dos Fridas"),
    ("René Magritte", "La traición de las imágenes"),
    ("Gustav Klimt", "El beso"),
    ("Eugène Delacroix", "La libertad guiando al pueblo"),
    ("Grant Wood", "American Gothic"),
]

SCIENCE = [
    ("Isaac Newton", "ley de gravitación universal"),
    ("Charles Darwin", "selección natural"),
    ("Gregor Mendel", "leyes de la herencia"),
    ("Louis Pasteur", "pasteurización"),
    ("Dmitri Mendeléyev", "tabla periódica"),
    ("Alexander Fleming", "penicilina"),
    ("Marie Curie", "radio y polonio"),
    ("Albert Einstein", "relatividad"),
    ("Nicolás Copérnico", "modelo heliocéntrico"),
    ("Johannes Kepler", "leyes del movimiento planetario"),
    ("Robert Hooke", "término célula"),
    ("Antoine Lavoisier", "conservación de la masa"),
]

MYTHOLOGY = [
    ("Zeus", "cielo y trueno"),
    ("Hera", "matrimonio"),
    ("Poseidón", "mar"),
    ("Deméter", "agricultura"),
    ("Atenea", "sabiduría"),
    ("Apolo", "música y profecía"),
    ("Artemisa", "caza"),
    ("Ares", "guerra"),
    ("Afrodita", "amor"),
    ("Hefesto", "forja"),
    ("Hermes", "mensajeros y viajeros"),
    ("Dioniso", "vino y teatro"),
]

ELEMENTS = [
    ("Hidrógeno", "H"),
    ("Carbono", "C"),
    ("Nitrógeno", "N"),
    ("Oxígeno", "O"),
    ("Sodio", "Na"),
    ("Magnesio", "Mg"),
    ("Aluminio", "Al"),
    ("Silicio", "Si"),
    ("Fósforo", "P"),
    ("Azufre", "S"),
    ("Cloro", "Cl"),
    ("Potasio", "K"),
    ("Calcio", "Ca"),
    ("Hierro", "Fe"),
    ("Cobre", "Cu"),
    ("Plata", "Ag"),
    ("Estaño", "Sn"),
    ("Oro", "Au"),
    ("Mercurio", "Hg"),
    ("Plomo", "Pb"),
    ("Tungsteno", "W"),
    ("Uranio", "U"),
    ("Bromo", "Br"),
    ("Yodo", "I"),
]

CONTRASTS = [
    (
        "venal_venial",
        "Venal frente a venial",
        "vocabulario",
        [("Que se deja sobornar", "venal"), ("Leve o perdonable", "venial")],
    ),
    (
        "aptitud_actitud",
        "Aptitud frente a actitud",
        "vocabulario",
        [
            ("Capacidad para realizar una tarea", "aptitud"),
            ("Disposición de ánimo manifestada", "actitud"),
        ],
    ),
    (
        "absorber_absolver",
        "Absorber frente a absolver",
        "vocabulario",
        [
            ("Atraer o retener una sustancia", "absorber"),
            ("Declarar libre de responsabilidad", "absolver"),
        ],
    ),
    (
        "espiar_expiar",
        "Espiar frente a expiar",
        "vocabulario",
        [
            ("Observar ocultamente", "espiar"),
            ("Borrar una culpa mediante una pena", "expiar"),
        ],
    ),
    (
        "infringir_infligir",
        "Infringir frente a infligir",
        "vocabulario",
        [
            ("Quebrantar una norma", "infringir"),
            ("Causar un daño o imponer un castigo", "infligir"),
        ],
    ),
    (
        "asequible_accesible",
        "Asequible frente a accesible",
        "vocabulario",
        [
            ("Que puede conseguirse o pagarse", "asequible"),
            ("De fácil acceso o trato", "accesible"),
        ],
    ),
    (
        "adicion_adiccion",
        "Adición frente a adicción",
        "vocabulario",
        [
            ("Acción de agregar o sumar", "adición"),
            ("Dependencia de una sustancia o actividad", "adicción"),
        ],
    ),
    (
        "casual_causal",
        "Casual frente a causal",
        "vocabulario",
        [
            ("Que sucede por azar", "casual"),
            ("Relacionado con la causa", "causal"),
        ],
    ),
    (
        "perjuicio_prejuicio",
        "Perjuicio frente a prejuicio",
        "vocabulario",
        [
            ("Daño material o moral", "perjuicio"),
            ("Juicio previo sin conocimiento suficiente", "prejuicio"),
        ],
    ),
    (
        "atomicidad_idempotencia",
        "Atomicidad frente a idempotencia",
        "tecnologia",
        [
            ("Se completa entera o se revierte", "atomicidad"),
            ("Repetirla no agrega nuevos efectos", "idempotencia"),
        ],
    ),
]


def build() -> list[dict[str, Any]]:
    challenges: list[dict[str, Any]] = [
        {
            "key": "chronology_europe",
            "mode": "chronology",
            "title": "Europa: del mundo antiguo al contemporáneo",
            "prompt": "Ordená estos acontecimientos del más antiguo al más reciente.",
            "category": "cultura_general",
            "difficulty": 3,
            "payload": {
                "items": [
                    {"id": "milan", "label": "Edicto de Milán"},
                    {"id": "magna_carta", "label": "Carta Magna"},
                    {"id": "tordesillas", "label": "Tratado de Tordesillas"},
                    {"id": "westfalia", "label": "Paz de Westfalia"},
                    {"id": "waterloo", "label": "Batalla de Waterloo"},
                ]
            },
            "solution": [
                "milan",
                "magna_carta",
                "tordesillas",
                "westfalia",
                "waterloo",
            ],
            "explanation": "313 → 1215 → 1494 → 1648 → 1815.",
        }
    ]
    datasets = [
        ("provincias", "Provincias y capitales argentinas", "argentina", PROVINCES, 6, 2),
        ("sudamerica", "Países y capitales de Sudamérica", "geografia", SOUTH_AMERICA, 6, 2),
        ("autores", "Autores y obras canónicas", "literatura", AUTHORS, 6, 3),
        ("arte", "Artistas y obras canónicas", "arte", ART, 6, 3),
        ("ciencia", "Científicos y aportes", "ciencia", SCIENCE, 6, 3),
        ("mitologia", "Dioses griegos y ámbitos", "mitologia", MYTHOLOGY, 6, 3),
        ("elementos", "Elementos y símbolos", "ciencia", ELEMENTS, 6, 2),
    ]
    for prefix, title, category, values, size, difficulty in datasets:
        for index, block in enumerate(chunks(values, size), start=1):
            challenges.append(
                association(
                    f"association_{prefix}_{index}",
                    f"{title} · bloque {index}",
                    category,
                    block,
                    difficulty=difficulty,
                )
            )
    chronology_sets = [
        (
            "argentina_independencia",
            "Independencia argentina",
            "argentina",
            [
                ("1810", "Revolución de Mayo"),
                ("1812", "Creación de la bandera"),
                ("1813", "Asamblea del Año XIII"),
                ("1816", "Declaración de la Independencia"),
                ("1820", "Batalla de Cepeda"),
            ],
        ),
        (
            "argentina_organizacion",
            "Organización nacional argentina",
            "argentina",
            [
                ("1852", "Batalla de Caseros"),
                ("1853", "Constitución Nacional"),
                ("1862", "Presidencia de Bartolomé Mitre"),
                ("1880", "Federalización de Buenos Aires"),
                ("1884", "Ley 1420"),
            ],
        ),
        (
            "mundo_antiguo",
            "Mundo antiguo",
            "historia",
            [
                ("-0753", "Fundación tradicional de Roma"),
                ("-0490", "Batalla de Maratón"),
                ("-0336", "Ascenso de Alejandro Magno"),
                ("-0027", "Inicio del Imperio romano"),
                ("0079", "Erupción del Vesubio que sepultó Pompeya"),
            ],
        ),
        (
            "mundo_medieval",
            "Edad Media",
            "historia",
            [
                ("0476", "Caída del Imperio romano de Occidente"),
                ("0800", "Coronación imperial de Carlomagno"),
                ("1066", "Conquista normanda de Inglaterra"),
                ("1215", "Carta Magna"),
                ("1453", "Caída de Constantinopla"),
            ],
        ),
        (
            "mundo_moderno",
            "Edad Moderna",
            "historia",
            [
                ("1492", "Llegada de Colón a América"),
                ("1517", "Inicio de la Reforma protestante"),
                ("1648", "Paz de Westfalia"),
                ("1776", "Independencia de Estados Unidos"),
                ("1789", "Revolución francesa"),
            ],
        ),
        (
            "mundo_contemporaneo",
            "Mundo contemporáneo",
            "historia",
            [
                ("1815", "Batalla de Waterloo"),
                ("1914", "Inicio de la Primera Guerra Mundial"),
                ("1929", "Crac de Wall Street"),
                ("1945", "Fin de la Segunda Guerra Mundial"),
                ("1989", "Caída del Muro de Berlín"),
            ],
        ),
        (
            "ciencia_moderna",
            "Hitos de la ciencia moderna",
            "ciencia",
            [
                ("1543", "Publicación de De revolutionibus de Copérnico"),
                ("1687", "Publicación de los Principia de Newton"),
                ("1859", "Publicación de El origen de las especies"),
                ("1869", "Tabla periódica de Mendeléyev"),
                ("1905", "Artículos del annus mirabilis de Einstein"),
            ],
        ),
    ]
    challenges.extend(
        chronology(key, title, category, events)
        for key, title, category, events in chronology_sets
    )
    challenges.extend(
        contrast(
            f"contrast_{key}",
            title,
            category,
            pairs,
            difficulty=4,
        )
        for key, title, category, pairs in CONTRASTS
    )
    return challenges


def main() -> None:
    challenges = build()
    OUTPUT.write_text(
        json.dumps(
            {
                "format": "cultura-local-competitive",
                "version": 2,
                "description": (
                    "Bloques de estudio de listas, asociaciones y "
                    "cronologías canónicas."
                ),
                "challenges": challenges,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Retos: {len(challenges)}")
    print(f"Archivo: {OUTPUT}")


if __name__ == "__main__":
    main()
