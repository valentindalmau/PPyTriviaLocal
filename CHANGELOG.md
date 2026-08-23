# Changelog

## 1.3.0 — 2026-07-25

### Corregido

- Los conectores de Wikipedia y Wiktionary respondían HTTP 403 de fábrica: la
  política de bots de Wikimedia exige un `User-Agent` con forma de contacto y el
  valor por defecto no la incluía. Afectaba a todo el flujo «Generar».
- El evaluador solo perdonaba una errata, sin importar el largo de la respuesta,
  así que `Frédéric Auguste Bartholdi` era prácticamente intipeable. Ahora la
  tolerancia crece con el largo y las palabras cortas siguen siendo estrictas.

### Cambiado

- Corpus reconstruido con filtros de jugabilidad: 3.650 conocimientos (1.851 de
  rosco y 1.799 de trivia) frente a 2.225.
- El rosco descarta definiciones que filtran la raíz de la respuesta (eran 347),
  que dependen de un antecedente ausente (eran 74) y que remiten a otra entrada.
  Se conserva una sola palabra por familia derivativa (había 123 grupos
  repetidos).
- Cupo por letra adaptativo con tope de diversidad de prefijo: la X deja de ser
  monocultivo de `ex-` y la K de anglicismos sueltos. Una letra pobre entrega
  menos palabras en vez de rellenarse con ruido.
- La trivia pasa de 113 a 1.799 preguntas. Las nuevas derivan de declaraciones
  únicas de Wikidata y conservan identificador Q y propiedad P de origen.
- Dificultad de trivia calibrada por notoriedad del sujeto en vez de constante:
  antes las 113 preguntas eran todas dificultad 3.
- Alias generados automáticamente (apellido con y sin partícula, topónimos sin
  prefijo, años sueltos, números en cifra). El corpus anterior no tenía ninguno.

### Añadido

- `scripts/rosco_filters.py` y `scripts/answer_aliases.py` con las reglas de
  calidad, cubiertas por pruebas propias.
- `scripts/fetch_wikidata_entities.py` y `scripts/build_wikidata_trivia.py`: la
  exploración usa la API de acción de MediaWiki porque el endpoint SPARQL de
  Wikidata rechaza estas redes por política de robots.
- `scripts/prune_stale_corpus_items.py` para quitar de la base los ítems
  empaquetados que ya no están en el corpus. Simula por defecto, borra con
  `--apply` y siempre hace backup antes.
- La auditoría y la suite de pruebas verifican filtración de raíz, anáforas,
  familias repetidas, variación de dificultad y cobertura de alias. De 24 a 46
  pruebas backend.

## 1.2.0 — 2026-07-25

### Cambiado

- Retirado por completo el corpus anterior de 8.000 registros y su instalador.
- Nueva academia competitiva con 2.225 conocimientos activos: 2.112 términos
  de Rosco y 113 preguntas canónicas revisadas manualmente.
- Trivia CC BY-SA convertida a pregunta abierta y curada localmente; se
  excluyen rarezas de franquicia, hechos volátiles, opciones implícitas y
  memorización mecánica.
- Rosco predeterminado de 27 letras, incluida la Ñ.
- 39 retos rotativos para estudiar listas completas: provincias/capitales,
  autores/obras, arte, ciencia, mitología, símbolos y cronologías.
- Reinicio seguro de conocimiento e historial con backup SQLite previo.

## 1.1.0 — 2026-07-25

### Añadido

- Corpus local de 8.000 conocimientos trazables, 400 veces el diagnóstico
  inicial, sin generación factual mediante LLM.
- Datos oficiales de Georef/Datos Argentina, NobelPrize.org, Art Institute of
  Chicago, RFC Editor y PubChem/NIH.
- Generador reproducible con reintentos, normalización Unicode,
  deduplicación, límites editoriales y reporte por fuente/categoría.
- Instalador idempotente desde la pantalla Datos y script de instalación con
  backup SQLite previo.
- Importación por lotes con caché de firmas y tags para sostener miles de
  tarjetas sin sacrificar integridad.
- Auditoría de rendimiento y deduplicación bloqueada por tokens para evitar
  comparaciones cuadráticas con bibliotecas grandes.
- 29 pruebas backend, incluidas validación integral de las 8.000 entradas e
  importación idempotente.

## 1.0.0 — 2026-07-25

### Añadido

- Fase 4 completa con métricas de retención, categorías débiles, olvidos,
  dificultad, evolución semanal y recomendaciones priorizadas.
- Bloqueo de contenido volátil vencido en dashboard, repaso y entrenamiento
  competitivo, con vigencia configurable y revalidación manual.
- Deduplicación multicapa con decisiones persistentes: fusionar, conservar,
  descartar o crear contraste.
- Relaciones editables, historial por conocimiento, aliases, fuentes,
  regeneración, archivado y filtros ampliados en Biblioteca.
- Embeddings Ollama opcionales con caché local por hash y modelo.
- Exportación JSON v2 con estado de memoria y CSV del historial de repasos.
- Migración `20260725_0004` para resoluciones de duplicados y embeddings.
- 27 pruebas backend y 9 pruebas de componentes, además de build, lint y
  validación E2E.

### Seguridad del conocimiento

- Las sugerencias adaptativas no modifican hechos automáticamente.
- El contenido cambiante vencido deja de aparecer como vigente.
- Las fusiones preservan aliases, fuentes e historial y archivan el secundario.

## 0.3.0 — 2026-07-24

### Añadido

- `GenerationSpec` con parser local y parser estructurado opcional mediante
  Ollama.
- Conectores `WikidataSource`, `MediaWikiSource`, `WiktionarySource`,
  `OpenTriviaDBSource` y fuente manual.
- Ollama con prueba de conexión, listado de modelos, JSON Schema, traducción y
  modelos configurables de chat/embeddings.
- Caché SQLite de fuentes, timeout, `User-Agent`, reintentos acotados y errores
  persistidos.
- Solicitudes y candidatos persistentes mediante la migración
  `20260724_0003`.
- Deduplicación conservadora por identificador externo, entidad, respuesta,
  categoría, prompt y FTS5.
- Bandeja para editar, aprobar o rechazar con fuente y licencia visibles.
- Promoción transaccional a conocimiento verificado y tarjeta FSRS.
- Accesos manuales a DLE, DPD, CORPES y fuentes argentinas sin scraping.
- 24 pruebas backend, 8 pruebas de componentes y 4 flujos Playwright E2E.

### Seguridad del conocimiento

- Ninguna fuente o salida de Ollama entra directamente al mazo.
- Traducciones, contenido comunitario y texto de LLM requieren revisión.
- Las URLs solo provienen de conectores o del formulario manual.
- Los duplicados se informan; nunca se borran ni fusionan automáticamente.

## 0.2.0 — 2026-07-24

### Añadido

- Motor único para trivia, diagnóstico, rosco, cronologías, asociaciones y
  contrastes.
- Sesiones persistentes con reloj, puntaje, rondas, pausa/reanudación y
  pasapalabra.
- Registro de confianza, duda, reconocimiento sin recuperación y tiempo de
  respuesta.
- Clasificación cognitiva de conocimiento seguro, frágil, tardío, confundido y
  desconocido.
- Integración transaccional de respuestas competitivas con `ReviewLog` y FSRS.
- Informes por sesión y analítica histórica por categoría y confusiones.
- Seed local de seis desafíos competitivos.
- Migración Alembic `20260724_0002` y servidor E2E actualizado por migraciones.
- Pantallas adaptables para todos los modos, incluida cronología con arrastre.
- 18 pruebas backend, 6 pruebas de componentes y 3 flujos Playwright E2E.

### Conservado

- Funcionamiento totalmente local, sin IA, scraping, cuentas ni telemetría.
- Solo el conocimiento verificado participa en el entrenamiento.
- Los retos curados no se convierten automáticamente en conocimiento activo.

## 0.1.0 — 2026-07-24

### Añadido

- Estructura FastAPI + React local-first.
- SQLite WAL, migración inicial, claves foráneas y FTS5.
- Modelo de conocimientos, vocabulario, aliases, fuentes, tags, relaciones,
  tarjetas, repasos, sesiones y ajustes.
- CRUD de biblioteca y creación/regeneración de tarjetas.
- Evaluador Unicode determinista con aliases, tildes y distancia ortográfica.
- Integración `py-fsrs` con cuatro ratings y estado JSON persistente.
- Dashboard, biblioteca, repaso, datos/backups y ajustes.
- Diagnóstico inicial de 20 elementos verificados y con procedencia.
- Importación JSON idempotente, exportación JSON/CSV y backup/restauración.
- Scripts de setup, desarrollo, build, inicio y calidad para Windows y Unix.
- 13 pruebas backend, 3 pruebas de componentes y un flujo Playwright E2E.
- Documentación de arquitectura, datos, fuentes, instalación y límites.

### Seguridad y privacidad

- Escucha en `127.0.0.1`.
- Sin autenticación, telemetría ni recursos web externos.
- Borradores excluidos del ciclo de repaso.
- Restauración con confirmación y validación estricta del nombre de backup.

## [Unreleased]

- Añadido almacenamiento versionado de datasets DLE, artículos, acepciones y progreso independiente.
- Añadidos proveedor JSON, adaptador HTTP respetuoso y endpoints iniciales de corpus, búsqueda y estadísticas.
