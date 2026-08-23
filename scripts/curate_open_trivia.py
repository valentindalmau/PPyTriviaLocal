# ruff: noqa: E501
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT = PROJECT_ROOT / ".tmp" / "open_trivia_es.json"
OUTPUT = PROJECT_ROOT / "seed" / "curated_open_trivia.json"

# original en inglés ||| pregunta abierta corregida ||| respuesta canónica
CURATED_TEXT = """
Who painted the painting "Nighthawks"?|||¿Quién pintó la obra Nighthawks, también conocida en español como Noctámbulos?|||Edward Hopper
Paul Gauguin moved to which country in 1895?|||¿A qué isla de la Polinesia regresó Paul Gauguin en 1895?|||Tahití
Who painted "The Scream"?|||¿Quién pintó El grito?|||Edvard Munch
Who painted the epic mural Guernica?|||¿Quién pintó Guernica?|||Pablo Picasso
What nationality was the famous artist Van Gogh?|||¿De qué nacionalidad era Vincent van Gogh?|||neerlandés
What French sculptor designed the Statue of Liberty?|||¿Qué escultor francés diseñó la Estatua de la Libertad?|||Frédéric Auguste Bartholdi
Who painted "The Starry Night"?|||¿Quién pintó La noche estrellada?|||Vincent van Gogh
When was Salvador Dali's painting, "The Persistence of Memory," completed?|||¿En qué año terminó Salvador Dalí La persistencia de la memoria?|||1931
What was the first successful and commercially viable photographic technique?|||¿Cómo se llamó el primer procedimiento fotográfico comercialmente viable?|||daguerrotipo
Who painted the Sistine Chapel?|||¿Quién pintó la bóveda de la Capilla Sixtina?|||Miguel Ángel
Which artist painted the late 15th century mural 'The Last Supper'?|||¿Qué artista pintó La última cena a fines del siglo XV?|||Leonardo da Vinci
What is a fundamental element of the Gothic style of architecture?|||¿Qué tipo de arco es un elemento característico de la arquitectura gótica?|||arco apuntado
Which artist is famous for cutting off his ear?|||¿Qué pintor es célebre por haberse mutilado una oreja?|||Vincent van Gogh
The painting "The Starry Night" by Vincent van Gogh was part of which art movement?|||¿A qué movimiento artístico se adscribe La noche estrellada de Van Gogh?|||posimpresionismo
What does CPR, the emergency procedure to assist someone who has suffered cardiac arrest, stand for?|||¿Qué significan en español las siglas RCP, aplicadas a una emergencia cardíaca?|||reanimación cardiopulmonar
How many types of quarks are there in the standard model of physics?|||¿Cuántos sabores de quarks reconoce el modelo estándar de la física de partículas?|||seis
What is the standard SI unit for mass?|||¿Cuál es la unidad básica de masa del Sistema Internacional?|||kilogramo
What is the common name of the chemical compound "dihydrogen monoxide"?|||¿Cuál es el nombre común del monóxido de dihidrógeno?|||agua
The word "science" stems from the word "scire" meaning what?|||¿Qué significa el verbo latino scire, del que procede la palabra ciencia?|||saber
What common name is given to the medial condition, tibial stress syndrome (MTSS)?|||¿Con qué nombre común se conoce el síndrome de estrés tibial medial?|||periostitis tibial
What is the unit of electrical inductance?|||¿Cuál es la unidad de inductancia eléctrica en el Sistema Internacional?|||henrio
At what temperature does water boil?|||¿A qué temperatura hierve el agua al nivel del mar, medida en grados Fahrenheit?|||212 °F
What causes Lyme disease?|||¿Qué tipo de agente infeccioso causa la enfermedad de Lyme?|||una bacteria
The French mathematician Évariste Galois is primarily known for his work in which?|||¿Por qué teoría matemática es conocido principalmente Évariste Galois?|||teoría de Galois
How many sides does a Möbius strip have?|||¿Cuántas caras tiene una banda de Möbius?|||una
In the complex plane, multiplying a given function by i rotates it anti-clockwise by how many degrees?|||En el plano complejo, ¿cuántos grados gira un número al multiplicarlo por i?|||90 grados
What is the derivative of Acceleration with respect to time?|||¿Cómo se llama la derivada de la aceleración respecto del tiempo?|||sobreaceleración
How many zeros are there in a googol?|||¿Cuántos ceros tiene un gúgol?|||cien
What type of angle is greater than 90°?|||¿Cómo se llama un ángulo mayor de 90 grados y menor de 180?|||obtuso
What is the smallest number that can be expressed as the sum of two positive cubes in two different ways?|||¿Cuál es el menor número expresable como suma de dos cubos positivos de dos maneras distintas?|||1729
Who proved Fermat's Last Theorem?|||¿Quién demostró el último teorema de Fermat?|||Andrew Wiles
The notion of a "set that contains all sets which do not contain themselves" is a paradoxical idea attributed to which English philosopher?|||¿A qué filósofo y matemático británico se atribuye la paradoja del conjunto de todos los conjuntos que no se contienen a sí mismos?|||Bertrand Russell
How many books are in Euclid's Elements of Geometry?|||¿En cuántos libros se divide tradicionalmente Elementos de Euclides?|||trece
Integration is the reverse of what mathematical operation?|||¿De qué operación matemática es inversa la integración?|||derivación
What is the scientific name of the Budgerigar?|||¿Cuál es el nombre científico del periquito australiano?|||Melopsittacus undulatus
What type of creature is a Bonobo?|||¿Qué clase de primate es el bonobo?|||un simio
What are rhino's horn made of?|||¿De qué proteína están hechos principalmente los cuernos de los rinocerontes?|||queratina
What is the fastest animal?|||¿Cuál es el animal más veloz cuando se considera su picado aéreo?|||halcón peregrino
What color/colour is a polar bear's skin?|||¿De qué color es la piel del oso polar bajo el pelaje?|||negra
To which biological phylum do all mammals, birds and reptiles belong?|||¿A qué filo biológico pertenecen los mamíferos, las aves y los reptiles?|||cordados
What is the scientific name of the Common Chimpanzee?|||¿Cuál es el nombre científico del chimpancé común?|||Pan troglodytes
When was the Declaration of Independence approved by the Second Continental Congress?|||¿En qué fecha aprobó el Segundo Congreso Continental la Declaración de Independencia de Estados Unidos?|||4 de julio de 1776
What Latin phrase roughly translates to "seize the day"?|||¿Qué locución latina se traduce aproximadamente como «aprovecha el día»?|||carpe diem
Which famed architect, who died in 2019 aged 102, designed the glass pyramid at the Louvre museum in Paris?|||¿Qué arquitecto diseñó la pirámide de vidrio del Museo del Louvre?|||I. M. Pei
What do the letters of the fast food chain KFC stand for?|||¿Qué significan las siglas KFC?|||Kentucky Fried Chicken
A doctor with a PhD is a doctor of what?|||¿De qué expresión latina procede el título académico PhD?|||Philosophiae Doctor
What is the romanized Arabic word for "moon"?|||¿Cómo se romaniza habitualmente la palabra árabe que significa luna?|||qamar
Astraphobia is the irrational fear of what?|||¿A qué fenómeno se teme irracionalmente cuando se padece astrafobia?|||truenos y relámpagos
What is the shape of the toy invented by Hungarian professor Ernő Rubik?|||¿Qué forma geométrica tiene el rompecabezas inventado por Ernő Rubik?|||cubo
Who founded the Khan Academy?|||¿Quién fundó Khan Academy?|||Sal Khan
What was the final score of the Germany vs. Brazil 2014 FIFA World Cup match?|||¿Cuál fue el resultado de la semifinal del Mundial de fútbol de 2014 entre Alemania y Brasil?|||7 a 1
In Formula 1, the Virtual Safety Car was introduced following the fatal crash of which driver?|||¿Tras el accidente fatal de qué piloto se introdujo el coche de seguridad virtual en la Fórmula 1?|||Jules Bianchi
Who is often called "the Maestro" in the men's tennis circuit?|||¿A qué tenista se apoda habitualmente «el Maestro»?|||Roger Federer
Which NBA player won Most Valuable Player for the 1999-2000 season?|||¿Qué jugador fue elegido MVP de la NBA en la temporada 1999-2000?|||Shaquille O'Neal
Which player "kung-fu kicked" a Crystal Palace fan in January 1995?|||¿Qué futbolista fue sancionado en 1995 por lanzar una patada a un aficionado del Crystal Palace?|||Eric Cantona
How many times did Martina Navratilova win the Wimbledon Singles Championship?|||¿Cuántas veces ganó Martina Navrátilová el torneo individual de Wimbledon?|||nueve
Which year did Jenson Button won his first ever Formula One World Drivers' Championship?|||¿En qué año ganó Jenson Button el campeonato mundial de Fórmula 1?|||2009
Which two teams played in Super Bowl XLII?|||¿Qué dos equipos disputaron el Super Bowl XLII?|||New York Giants y New England Patriots
Which city is the biggest in Canada?|||¿Cuál es la ciudad más poblada de Canadá?|||Toronto
How many stars are featured on New Zealand's flag?|||¿Cuántas estrellas aparecen en la bandera de Nueva Zelanda?|||cuatro
What is the largest city and commercial capital of Sri Lanka?|||¿Cuál es la ciudad más poblada y capital comercial de Sri Lanka?|||Colombo
What is the Capital of the United States?|||¿Cuál es la capital de Estados Unidos?|||Washington D. C.
How many federal states does Germany have?|||¿Cuántos estados federados tiene Alemania?|||dieciséis
Which two modern-day countries used to be known as the region of Rhodesia between the 1890s and 1980?|||¿Qué dos países actuales formaban la región histórica conocida como Rodesia?|||Zambia y Zimbabue
What is the name of rocky region that spans most of eastern Canada?|||¿Cómo se llama la gran región rocosa que ocupa buena parte del este de Canadá?|||Escudo Canadiense
What is the fifth largest country by area?|||¿Cuál es el quinto país más extenso del mundo?|||Brasil
What is the capital of Suriname?|||¿Cuál es la capital de Surinam?|||Paramaribo
What year did World War II end?|||¿En qué año terminó la Segunda Guerra Mundial?|||1945
What day did the Battle of Gettysburg begin?|||¿En qué fecha comenzó la batalla de Gettysburg?|||1 de julio de 1863
What war did George Orwell famously volunteer for and nearly died in?|||¿En qué guerra combatió como voluntario George Orwell?|||Guerra Civil Española
In what year was the famous 45 foot tall Hollywood sign first erected?|||¿En qué año se levantó por primera vez el letrero de Hollywood?|||1923
In which year was Constantinople conquered by the Turks?|||¿En qué año conquistaron Constantinopla los otomanos?|||1453
During the Spanish Civil War (1936), Francisco Franco fought for which political faction?|||¿En qué bando combatió Francisco Franco durante la Guerra Civil Española?|||bando sublevado
In which year did the Tokyo Subway Sarin Attack occur?|||¿En qué año ocurrió el atentado con gas sarín en el metro de Tokio?|||1995
A collection of Sanskrit hymns and verses known as the Vedas are sacred texts in what religion?|||¿De qué religión son textos sagrados los Vedas?|||hinduismo
Who was the first mammal successfully launched into Earth's orbit?|||¿Cuál fue el primer mamífero puesto en órbita terrestre?|||la perra Laika
Who famously coined the phrase "I think, therefore I am"?|||¿Qué filósofo formuló «Pienso, luego existo»?|||René Descartes
What is the name given to the series of confrontations between the UK and Iceland over North Atlantic fishing rights?|||¿Cómo se llamó la serie de disputas pesqueras entre Islandia y el Reino Unido?|||Guerras del Bacalao
Who was the Prime Minister of the United Kingdom for most of World War II?|||¿Quién fue primer ministro británico durante la mayor parte de la Segunda Guerra Mundial?|||Winston Churchill
What year did Gerald Ford Become President?|||¿En qué año asumió Gerald Ford la presidencia de Estados Unidos?|||1974
Which major bank's collapse was notable as one of the causes of the Financal Crisis of 2008?|||¿La quiebra de qué banco fue un episodio central de la crisis financiera de 2008?|||Lehman Brothers
Which former US president used "Let's Make America Great Again" as his campaign slogan before Donald Trump's campaign?|||¿Qué presidente estadounidense había usado «Let's Make America Great Again» como lema antes que Donald Trump?|||Ronald Reagan
The Watergate Scandal occured in what year?|||¿En qué año comenzó el escándalo Watergate con el allanamiento de la sede demócrata?|||1972
Which city is the seat of government of the Netherlands?|||¿Qué ciudad es la sede del Gobierno de los Países Bajos?|||La Haya
What candidate won the 2012 US Presidential Election?|||¿Quién ganó las elecciones presidenciales estadounidenses de 2012?|||Barack Obama
In United States history, how many vice presidents did Franklin D. Roosevelt have during his time in office as president?|||¿Cuántos vicepresidentes distintos tuvo Franklin D. Roosevelt durante sus presidencias?|||tres
Who was the 45th President of the United States?|||¿Quién fue el 45.º presidente de Estados Unidos?|||Donald Trump
Who succeeded Joseph Stalin as General Secretary of the Communist Party of the Soviet Union?|||¿Quién consolidó la sucesión de Stalin como primer secretario del Partido Comunista soviético?|||Nikita Jrushchov
Who was South Africa's first Black President?|||¿Quién fue el primer presidente negro de Sudáfrica?|||Nelson Mandela
Which former US president was nicknamed "Teddy" after he refused to shoot a defenseless black bear?|||¿Qué presidente estadounidense dio origen al nombre teddy bear tras negarse a disparar a un oso?|||Theodore Roosevelt
Who wrote the "A Song of Ice And Fire" fantasy novel series?|||¿Quién escribió la saga Canción de hielo y fuego?|||George R. R. Martin
American illustrator and writer Maurice Sendak is most well-known for writing which children's book?|||¿Qué célebre libro infantil escribió e ilustró Maurice Sendak?|||Donde viven los monstruos
Which poet wrote "The Ballad of Reading Gaol" whilst imprisoned for being gay?|||¿Quién escribió La balada de la cárcel de Reading?|||Oscar Wilde
In the novel 1984, written by George Orwell, what is the name of the totalitarian regime that controls Oceania?|||¿Cómo se llama la ideología oficial del régimen de Oceanía en la novela 1984?|||Ingsoc
Who is the god of war in Polynesian mythology?|||¿Quién es el dios de la guerra en la mitología polinesia?|||'Oro
What mytological creatures have women's faces and vultures' bodies?|||¿Qué criaturas mitológicas tienen rostro de mujer y cuerpo de ave rapaz?|||arpías
Hera is god of...|||¿De qué ámbito es diosa Hera en la mitología griega?|||matrimonio
In Greek mythology, who is the god of wine?|||¿Quién es el dios del vino en la mitología griega?|||Dioniso
Which Norse God has a horse named Sleipnir?|||¿Qué dios nórdico monta al caballo Sleipnir?|||Odín
Who did Hippomenes defeat in a footrace?|||¿A quién venció Hipómenes en una carrera gracias a las manzanas de oro?|||Atalanta
Who is the Egyptian god of reproduction and lettuce?|||¿Qué dios egipcio estaba asociado con la fertilidad y la lechuga?|||Min
In Norse Mythology, what is the name of the symbol commonly referred to as the "Tree of Life"?|||¿Cómo se llama el árbol del mundo de la mitología nórdica?|||Yggdrasil
In Greek Mythology, who was the daughter of King Minos?|||¿Qué hija del rey Minos ayudó a Teseo a salir del laberinto?|||Ariadna
Who is the father of Icarus, who flew too close to the sun?|||¿Quién era el padre de Ícaro?|||Dédalo
In African mythology, Anansi is a trickster and storyteller who takes the shape of which animal?|||¿Qué forma animal adopta Anansi en las tradiciones de África occidental?|||araña
When Gmail first launched, how much storage did it provide for your email?|||¿Cuánto almacenamiento ofrecía Gmail cuando se lanzó?|||1 GB
What is the codename of the eighth generation Intel Core micro-architecture launched in October 2017?|||¿Cuál fue el nombre en clave de una microarquitectura Intel Core de octava generación lanzada en 2017?|||Coffee Lake
What does the acronym CDN stand for in terms of networking?|||¿Qué significan las siglas CDN en redes informáticas?|||Content Delivery Network
What is the commonly used keyboard shortcut for the 'Copy' function on Windows OS?|||¿Cuál es el atajo de teclado habitual para copiar en Windows?|||Ctrl+C
Approximately how many Apple I personal computers were created?|||¿Aproximadamente cuántas computadoras Apple I se fabricaron?|||doscientas
What is known as "the brain" of the Computer?|||¿Qué componente se conoce coloquialmente como el cerebro de la computadora?|||unidad central de procesamiento
What type of sound chip does the Super Nintendo Entertainment System (SNES) have?|||¿Qué técnica de muestreo utiliza el chip de sonido de la Super Nintendo?|||ADPCM
Who is the original author of the realtime physics engine called PhysX?|||¿Qué empresa desarrolló originalmente el motor de física PhysX?|||NovodeX
""".strip()


def main() -> None:
    source = json.loads(INPUT.read_text(encoding="utf-8"))
    by_original = {item["question_en"]: item for item in source["items"]}
    corrections: dict[str, tuple[str, str]] = {}
    for line in CURATED_TEXT.splitlines():
        original, question_es, answer_es = line.split("|||")
        corrections[original] = (question_es, answer_es)
    selected = []
    missing = []
    for original, (question_es, answer_es) in corrections.items():
        item = by_original.get(original)
        if item is None:
            missing.append(original)
            continue
        selected.append(
            {
                **item,
                "question_es": question_es,
                "answer_es": answer_es,
                "editorial_review": "manual",
            }
        )
    if missing:
        raise RuntimeError(f"Faltan {len(missing)} originales: {missing[:5]}")
    OUTPUT.write_text(
        json.dumps(
            {
                "source": "https://opentdb.com/",
                "license": "CC BY-SA 4.0",
                "editorial_policy": "Lista blanca revisada manualmente.",
                "items": selected,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Seleccionadas: {len(selected)}")
    print(f"Archivo: {OUTPUT}")


if __name__ == "__main__":
    main()
