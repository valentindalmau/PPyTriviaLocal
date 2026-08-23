# cultura-local

`cultura-local` es una aplicación local-first para aprender cultura general,
vocabulario español, Argentina y tecnología mediante recuperación activa y
repetición espaciada. No necesita cuenta, servidor remoto, servicios pagos ni
telemetría.

Este entregable implementa las cuatro fases completas: biblioteca con
procedencia y aliases, tarjetas, evaluación escrita determinista, sesiones de
repaso FSRS, entrenamiento competitivo, analítica cognitiva,
adquisición controlada, adaptación por debilidades, control de vigencia,
deduplicación, importación/exportación y backups locales.

## Qué incluye

- SQLite con WAL, claves foráneas, migraciones Alembic y búsqueda FTS5.
- CRUD REST de conocimientos y regeneración de tarjetas.
- Contenido verificado separado de borradores: un borrador nunca entra
  automáticamente al ciclo de repaso.
- Respuestas canónicas, aliases, comparación Unicode y coincidencias sin tildes
  registradas como frágiles.
- Repetición espaciada real con `py-fsrs` y botones Otra vez, Difícil, Bien y
  Fácil.
- Trivia escrita y cronometrada con filtros de categoría y dificultad.
- Diagnóstico pausable y reanudable con confianza, duda y reconocimiento.
- Rosco con alfabeto español completo, pasapalabra y segunda vuelta.
- Desafíos rotativos de cronología, asociación y contraste.
- Clasificación persistida de conocimiento seguro, frágil, tardío, confundido,
  reconocido sin recuperación y desconocido.
- Cada respuesta competitiva actualiza el mismo historial FSRS de la Fase 1.
- `GenerationSpec` estructurado a partir de lenguaje natural mediante reglas
  locales u Ollama opcional.
- Conectores reales para Wikidata SPARQL, Wikipedia, Wiktionary y Open Trivia
  DB, con timeout, caché SQLite, `User-Agent` y reintentos acotados.
- Bandeja de revisión con edición, procedencia, licencias y posibles duplicados.
- Panel adaptativo con retención estimada, categorías débiles, olvidos,
  vencimientos y prioridades de reformulación.
- Deduplicación multicapa por identificadores, respuesta/categoría, texto,
  FTS5 y embeddings Ollama opcionales, siempre con decisión humana.
- Fusión conservadora, conservación de ambos, descarte o creación automática
  de una tarjeta de contraste.
- Contenido volátil bloqueado al vencer su fecha de validez configurable.
- Edición de biblioteca con aliases, fuentes, relaciones, regeneración,
  archivado, revalidación e historial de memoria.
- Fuentes manuales con accesos rápidos a RAE, DPD, CORPES y fuentes argentinas.
- Dashboard con vencidas, acierto bruto/seguro, tiempo y categorías.
- Diagnóstico inicial curado de 20 elementos con fuentes.
- Academia competitiva con vocabulario equilibrado por letra, trivia abierta
  curada y bloques de estudio de listas canónicas.
- Exportación JSON y CSV; importación JSON idempotente.
- Backup y restauración coherentes de SQLite.
- Frontend React adaptable, oscuro y sin recursos web externos.
- Build único servido por FastAPI en `http://127.0.0.1:8000`.

La adquisición interactiva nunca activa conocimiento: sus resultados empiezan
como candidatos y solo una aprobación humana crea la tarjeta FSRS. El corpus
empaquetado es la excepción explícita: se construye offline, pasa filtros y
auditorías reproducibles, y se instala por decisión del usuario.

## Requisitos

- Python 3.12 o superior.
- Node.js 20 o superior.
- npm.
- Windows 10/11, Linux o macOS.

La conexión a Internet solo es necesaria durante la instalación y cuando el
usuario decide consultar una fuente externa. Todo el estudio, la biblioteca,
la revisión ya almacenada y Ollama local funcionan sin nube.

## Instalación en Windows

Abrí PowerShell en la carpeta del proyecto:

```powershell
.\scripts\setup.ps1
```

El script crea `.venv`, instala Python y npm, y ejecuta las migraciones.

Si PowerShell bloquea scripts locales, se puede habilitar solo para la sesión:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup.ps1
```

## Instalación en Linux o macOS

```bash
chmod +x scripts/*.sh
./scripts/setup.sh
```

En distribuciones Debian/Ubuntu puede ser necesario instalar previamente
`python3-venv`, Node.js y npm.

## Ejecución

### Desarrollo

Windows:

```powershell
.\scripts\dev.ps1
```

Linux/macOS:

```bash
./scripts/dev.sh
```

El backend queda en `http://127.0.0.1:8000`, la documentación OpenAPI en
`http://127.0.0.1:8000/docs` y Vite en `http://127.0.0.1:5173`.

### Aplicación compilada

Windows:

```powershell
.\scripts\build.ps1
.\scripts\start.ps1
```

Linux/macOS:

```bash
./scripts/build.sh
./scripts/start.sh
```

Abrí `http://127.0.0.1:8000`. Frontend y API se sirven desde un único proceso.
El servidor escucha solo en loopback.

## Primer uso

1. Abrí **Datos y backups**.
2. Elegí **Instalar academia competitiva**. La operación es idempotente.
3. Volvé al dashboard y abrí **Repaso**.
4. Escribí la respuesta antes de verla.
5. Revisá corrección, explicación y fuente.
6. Elegí el rating FSRS que refleje la dificultad real.

También se puede crear conocimiento manual desde **Biblioteca**. Si no se marca
como validado, queda en `needs_review` y su tarjeta permanece inactiva.

## Academia competitiva

`seed/competitive_knowledge.json` contiene 3.650 conocimientos y prioriza
jugabilidad real sobre volumen:

- 1.851 términos de Wikcionario repartidos entre las 27 letras y cruzados con
  frecuencia de uso de `wordfreq`;
- 1.771 preguntas factuales derivadas de declaraciones de Wikidata, cada una con
  su identificador Q y su propiedad P de origen;
- 113 preguntas abiertas de Open Trivia DB corregidas y aprobadas una por una;
- 39 bloques rotativos de provincias y capitales, autores y obras, arte,
  ciencia, mitología, símbolos químicos y cronologías.

### Qué rechaza el filtro del rosco

Una definición solo entra si el jugador puede resolverla. Se descartan:

- las que **filtran la raíz de la respuesta** («partidario del zar» → *zarista*,
  «herida provocada por un puñal» → *puñalada*);
- las que **dependen de un antecedente ausente** («lana o vellón de este
  animal», sin decir cuál);
- las que **remiten a otra entrada** en vez de definir («grafía alternativa
  de…», «variante de…»);
- las **acepciones secundarias** sacadas de contexto y las formas flexionadas.

Además se conserva **una sola palabra por familia derivativa**: `enseñar`,
`enseñanza` y `enseñado` ocupando tres casilleros es desperdicio. El cupo por
letra es adaptativo y hay un tope de diversidad de prefijo, así que la X no se
llena de palabras que empiezan con `ex-` ni la K de anglicismos sueltos. Una
letra pobre entrega menos palabras en vez de rellenarse con ruido: por eso la W
tiene 31 y el resto 70.

### Cómo se calibra la dificultad

El vocabulario usa la frecuencia de uso. La trivia usa la cantidad de enlaces
interlingüísticos del sujeto en Wikidata como indicador de notoriedad, y cada
plantilla fija su propio piso: preguntar la capital de una isla chica es trivia
legítima, preguntar el año de nacimiento de un físico que nadie ubica, no.

Los scripts `fetch_open_trivia.py`, `curate_open_trivia.py`,
`fetch_wikidata_entities.py`, `build_wikidata_trivia.py`,
`build_competitive_corpus.py`, `build_study_challenges.py` y
`audit_competitive_corpus.py` descubren, seleccionan, reconstruyen y validan el
material. La tabla periódica se practica como asociaciones por bloques, no con
cientos de preguntas del tipo «elemento número X».

Reconstruir el corpus desde cero:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_wikidata_entities.py
.\.venv\Scripts\python.exe scripts\build_wikidata_trivia.py --min-sitelinks 20
.\.venv\Scripts\python.exe scripts\build_competitive_corpus.py
.\.venv\Scripts\python.exe -m scripts.audit_competitive_corpus
```

Como la importación es aditiva, después de reconstruir conviene quitar de la
base los ítems empaquetados que ya no están en el corpus. El script simula por
defecto y solo borra con `--apply`:

```powershell
.\.venv\Scripts\python.exe -m scripts.prune_stale_corpus_items
.\.venv\Scripts\python.exe -m scripts.prune_stale_corpus_items --apply
```

## Entrenamiento competitivo

Abrí **Entrenar** para elegir un modo:

- **Trivia** presenta recuperación escrita sin opciones y puede usar un reloj.
- **Diagnóstico** registra confianza y se puede pausar o reanudar sin perder la
  posición.
- **Rosco** usa por defecto las 27 letras del alfabeto español; `Pasapalabra`
  mueve la pista a una segunda vuelta.
- **Desafíos** incluye contrastes conceptuales, cronologías ordenables mediante
  arrastre o botones y asociaciones.
- **Analítica** resume seguridad, fragilidad, desconocimiento y confusiones
  frecuentes.

Los filtros permiten combinar categorías, dificultad y contenido nuevo o ya
repasado. Al terminar se muestra un informe por categoría, y los intentos sobre
conocimiento real actualizan FSRS.

## Adquisición de contenido

Abrí **Generar** y seguí el flujo visible:

1. Escribí la petición en lenguaje natural.
2. Interpretala mediante reglas locales o el modelo de chat configurado.
3. Revisá cantidad, dificultad, categorías y consulta.
4. Elegí Wikidata, Wikipedia, Wiktionary, Open Trivia DB u Ollama.
5. Creá candidatos y abrí **Revisión**.
6. Comprobá pregunta, respuesta, fuente, licencia y duplicados.
7. Editá, rechazá o aprobá cada candidato.

Wikidata conserva la relación SPARQL y puede sugerir `single_source`.
Wikipedia, Wiktionary, Open Trivia DB, traducciones y contenido de Ollama
siempre requieren revisión. Open Trivia DB conserva el original inglés y
decodifica entidades HTML. La caché de fuentes dura 24 horas por defecto.

La fuente manual permite guardar URL, título, afirmación breve y notas. Los
enlaces a RAE son exclusivamente accesos de consulta: la aplicación no scrapea
ni copia el DLE.

## Datos, importación y exportación

Por defecto:

- Base: `data/cultura_local.db`.
- Backups: `data/backups/cultura-local-<timestamp>.db`.
- Diagnóstico: `seed/diagnostic_baseline.json`.
- Academia competitiva: `seed/competitive_knowledge.json`.

El JSON completo incluye conocimientos y estado de memoria (tarjetas, repasos,
sesiones, intentos, relaciones, decisiones de duplicados y ajustes). También
hay CSV separados para conocimientos e historial de repasos. Para una
restauración exacta de toda la base se recomienda el snapshot SQLite.

## Adaptación y calidad

Abrí **Calidad adaptativa** después de acumular historial. La pantalla:

- prioriza categorías con baja recuperación segura;
- detecta conocimientos con errores reiterados y tarjetas muy vencidas;
- separa contenido volátil vencido del entrenamiento;
- muestra retención estimada, vocabulario dominado y olvidos;
- permite resolver posibles duplicados sin acciones automáticas destructivas;
- puede enriquecer la similitud con embeddings locales si Ollama está
  configurado.

La adaptación cambia prioridades y propone mantenimiento; nunca declara un dato
verdadero, fusiona contenido ni reactiva información vencida sin una acción
explícita del usuario.

El JSON exportado por la pantalla **Datos y backups** puede reimportarse. La
deduplicación conservadora omite únicamente la misma pregunta, respuesta
normalizada y categoría; nunca borra ni fusiona datos existentes.

El CSV de conocimientos es para inspección. El JSON es el formato de
portabilidad completo de esta fase.

## Backup y restauración

**Crear backup** usa la API de backup de SQLite, por lo que obtiene una
instantánea consistente incluso con WAL activo. Para restaurar, la interfaz
pide confirmación y reemplaza la base actual con el archivo elegido.

Es recomendable crear un backup antes de una importación grande o una
restauración. Los backups son archivos SQLite normales y se pueden copiar a
otra unidad manualmente.

## Ajustes

- **Retención deseada**: 90% por defecto. Un valor mayor implica más repasos.
- **Ignorar tildes**: la coincidencia sin tilde puede aceptarse, pero se registra
  como acierto frágil y se sugiere `hard`.

## Ollama

Ollama sigue siendo opcional. La aplicación comprueba
`http://127.0.0.1:11434`, lista los modelos locales y permite elegir en
**Ajustes** un modelo de chat y uno de embeddings. No descarga modelos ni envía
prompts a servicios remotos.

El modelo de chat debe soportar salidas estructuradas; se envía el JSON Schema
de Pydantic con temperatura cero. Elegí un modelo cuyo tamaño sea razonable
para tu memoria disponible. El modelo de embeddings queda configurado para la
similitud semántica de fases posteriores y nunca sustituye una verificación
factual.

Sin Ollama siguen disponibles el parser local, todas las fuentes, la carga
manual, la revisión, el estudio y los backups.

## Calidad y pruebas

Windows:

```powershell
.\scripts\test.ps1
```

Linux/macOS:

```bash
./scripts/test.sh
```

Esto ejecuta Ruff, mypy estricto, pytest, ESLint, Vitest y el build de
producción. Actualmente cubre 46 pruebas backend y 8 pruebas de componentes.
Entre ellas hay pruebas que auditan el corpus empaquetado: que ninguna
definición filtre su respuesta, que no haya familias derivativas repetidas y que
las respuestas largas tengan alias. El E2E se ejecuta por separado:

```powershell
cd frontend
npm.cmd run e2e
```

En Windows usa Microsoft Edge instalado. En otras plataformas instalá el
navegador de Playwright y ajustá el canal si fuera necesario.

El flujo E2E contiene 4 pruebas: memoria/backup, trivia competitiva,
pasapalabra con segunda vuelta y adquisición con aprobación manual.

### Aviso de `npm audit`

El registro npm reporta actualmente una alerta alta para el modo RSC/Actions de
React Router. Esta aplicación es una SPA estática con `BrowserRouter`: no usa
RSC, SSR, actions ni handlers de servidor de React Router, por lo que esa ruta
vulnerable no está expuesta. La dependencia está fijada en `7.18.1` para evitar
los avisos anteriores aplicables a versiones 7.x más antiguas y debe
actualizarse cuando exista una corrección publicada compatible.

## Variables de entorno

Copiá `.env.example` a `.env` para cambiar rutas o parámetros:

```text
CULTURA_DATABASE_URL=sqlite:///./data/cultura_local.db
CULTURA_HOST=127.0.0.1
CULTURA_PORT=8000
CULTURA_DESIRED_RETENTION=0.90
CULTURA_OLLAMA_URL=http://127.0.0.1:11434
CULTURA_OLLAMA_TIMEOUT_SECONDS=45
CULTURA_SOURCE_TIMEOUT_SECONDS=20
CULTURA_SOURCE_CACHE_HOURS=24
CULTURA_HTTP_USER_AGENT=cultura-local/1.1.0 (local learning app)
```

Los scripts fuerzan el host de loopback como medida de seguridad.

## Solución de problemas

**`npm.ps1` está bloqueado en Windows**

Los scripts usan `npm.cmd`. Si ejecutás npm a mano, usá también `npm.cmd`.

**La base informa que falta una tabla**

Ejecutá:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

**El puerto 8000 o 5173 está ocupado**

Cerrá el proceso previo. En desarrollo, Vite puede elegir otro puerto, pero el
proxy espera el backend en 8000.

**El frontend compilado no aparece**

Ejecutá `scripts/build.ps1` o `scripts/build.sh` antes del script `start`.

**Wikimedia o Wikidata responde HTTP 403 o 429**

El servicio público puede limitar una red según su política de robots o carga.
La solicitud queda como fallida, no se crean candidatos parciales y se puede
reintentar más tarde. La aplicación no evade esos límites.

**Ollama figura como no disponible**

Comprobá que Ollama esté iniciado en `127.0.0.1:11434`, abrí **Ajustes**, pulsá
**Probar conexión** y seleccioná un modelo de chat.

**Una respuesta válida no se acepta**

El corpus ya trae alias generados (apellido con y sin partícula, topónimos sin
el prefijo, años sueltos, números en cifra) y el evaluador tolera más erratas
cuanto más larga es la respuesta. Si aun así falta una variante, agregala con
`POST /api/items/{id}/aliases` desde la documentación OpenAPI. La edición visual
avanzada de aliases se completa en una fase posterior; la creación manual ya
permite cargarlos separados por comas.

**Wikimedia responde HTTP 403 apenas se consulta**

La política de bots de Wikimedia rechaza cualquier `User-Agent` que no incluya
una forma de contacto. El valor por defecto ya cumple; si lo cambiaste, dejá una
URL o un correo en `CULTURA_HTTP_USER_AGENT`.

## Documentación

- [Arquitectura](ARCHITECTURE.md)
- [Modelo de datos](DATA_MODEL.md)
- [Plan de implementación](IMPLEMENTATION_PLAN.md)
- [Fuentes y licencias](SOURCES_AND_LICENSES.md)
- [Cambios](CHANGELOG.md)

## Diccionario DLE

El módulo `Diccionario` usa datasets inmutables y un modelo lexicográfico separado (`DictionaryDataset`, `DictionaryEntry` y `DictionarySense`). El conector DLE se identifica como no oficial, mantiene caché cruda local y no redistribuye el corpus. La importación JSON local está disponible mediante `POST /api/dictionary/imports`; la cobertura se informa como incompleta hasta validar el inventario esperado.

La API de estudio/práctica usa `POST /api/dictionary/study/sessions` y `POST /api/dictionary/practice/sessions`; las sesiones pueden pausarse, reanudarse y consultarse mediante `/api/dictionary/sessions/{id}/...`. La implementación no afirma disponer de los 93.111 artículos hasta que se importe un manifiesto verificable de la edición 23.0.
