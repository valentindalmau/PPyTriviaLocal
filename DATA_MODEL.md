# Modelo de datos

## Entidades centrales

| Entidad | Propósito |
|---|---|
| `KnowledgeItem` | Unidad canónica de conocimiento y verificación |
| `VocabularyDetails` | Datos opcionales específicos de una palabra |
| `AnswerAlias` | Variantes aceptables de una respuesta |
| `SourceReference` | Procedencia, URL, licencia y notas |
| `Tag` | Clasificación flexible muchos a muchos |
| `KnowledgeRelation` | Relación dirigida entre conocimientos |
| `Card` | Presentación estudiable y estado FSRS |
| `ReviewLog` | Evidencia inmutable de una recuperación |
| `StudySession` | Estado reanudable, orden, reloj, rondas y métricas |
| `GameAttempt` | Intento competitivo, confianza y resultado cognitivo |
| `GenerationRequest` | Petición, `GenerationSpec`, proveedor y resultado |
| `GeneratedCandidate` | Borrador revisable con procedencia y duplicados |
| `SourceCache` | Respuesta temporal de una consulta externa |
| `AppSetting` | Preferencias locales versionables |

## Reglas relevantes

- Los identificadores son UUID almacenados como texto.
- `difficulty` está restringida por la API a 1–5.
- `status=verified` exige un nivel de verificación distinto de `unverified`.
- Una tarjeta de contenido no verificado se crea inactiva.
- La respuesta normalizada y los aliases normalizados se persisten.
- Un alias normalizado es único por conocimiento.
- El estado completo de `py-fsrs` se serializa en `Card.fsrs_state`.
- Todas las fechas de negocio se tratan como UTC.
- Las eliminaciones de la API archivan; no destruyen el conocimiento.

## Estados de conocimiento

```text
draft / needs_review ──validación──> verified ──archivo──> archived
         │
         └─────────────────────────> rejected
```

Solo `verified` puede tener tarjetas activas.

## Adquisición y promoción

`GenerationRequest` conserva el texto original, especificación estructurada,
proveedor, modelo, cantidades, errores y timestamps. Sus estados son `parsed`,
`running`, `completed` y `failed`.

Cada `GeneratedCandidate` contiene una copia pequeña y editable de la pregunta,
respuesta, explicación, aliases, fuentes, licencia, entidad externa, flags de
traducción/LLM y coincidencias de duplicado. Sus estados son:

```text
needs_review ──aprobación──> approved ──> KnowledgeItem + Card activa
      │
      └────────rechazo─────> rejected
```

El candidato nunca es una tarjeta. La promoción explícita establece un nivel
de verificación válido, crea `KnowledgeItem`, copia `SourceReference` y genera
la primera tarjeta FSRS.

`SourceCache` usa una clave SHA-256 de proveedor y parámetros. Solo almacena el
JSON ya limpiado y expira según `CULTURA_SOURCE_CACHE_HOURS`.

## Evaluación

Las clasificaciones persistidas son:

- `correct`
- `correct_fragile`
- `partial`
- `incorrect`
- `skipped`

`ReviewLog` separa además duda, parcialidad y recuperación tardía. El rating
FSRS (`again`, `hard`, `good`, `easy`) es una decisión relacionada pero
distinta de la clasificación textual.

## Entrenamiento competitivo

`StudySession` persiste `status`, `item_order`, `pass_queue`, `current_index`,
`round_number`, `time_limit_ms`, `elapsed_ms`, puntaje y contadores. La sesión
es la fuente de verdad para pausar, reanudar, completar o expirar un modo.

Cada `GameAttempt` guarda la pregunta o reto, snapshots de consigna y respuesta
canónica, clasificación textual, confianza, tiempo, ronda, puntaje y detalles.
Los resultados cognitivos posibles son:

- `secure`
- `fragile`
- `late_recall`
- `confusion`
- `recognition_without_recall`
- `total_unknown`

Las preguntas de biblioteca generan además un `ReviewLog` y avanzan la tarjeta
FSRS. Los retos curados registran el intento competitivo, pero no crean
conocimiento ni alteran tarjetas.

## Búsqueda

`knowledge_items_fts` es una tabla virtual FTS5 de contenido externo,
sincronizada con triggers para título, pregunta, respuesta, explicación y
categoría. La adquisición usa FTS5 como una señal de duplicado potencial,
además de identificadores y comparaciones exactas; nunca elimina coincidencias.

### Corpus lexicográfico

Los artículos y acepciones del DLE viven en tablas propias para conservar homógrafos, orden, procedencia y progreso por acepción sin crear miles de `KnowledgeItem`. Cada dataset tiene edición, release, snapshot, conteos, checksum y estado. El progreso separado registra exposición, aciertos, fallos y reaprendizaje.
