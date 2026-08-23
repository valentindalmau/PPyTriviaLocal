# Arquitectura

## Principios

`cultura-local` es una aplicación de un solo usuario. La arquitectura prioriza
recuperación de datos, ejecución offline y trazabilidad sobre distribución o
escalado horizontal.

```text
React + TanStack Query
          │ REST /api
          ▼
FastAPI ─ servicios de dominio
          │
          ├─ evaluación determinista
          ├─ FSRS
          ├─ entrenamiento competitivo
          ├─ clasificación cognitiva
          ├─ adquisición y deduplicación
          ├─ Ollama opcional
          ├─ importación/exportación
          └─ backups
          │
          ▼
SQLAlchemy ─ SQLite (WAL + FTS5)
```

## Backend

- `backend/app/api`: rutas HTTP y validación de entrada/salida.
- `backend/app/services`: reglas de negocio reutilizables.
- `backend/app/models.py`: persistencia SQLAlchemy.
- `backend/app/schemas.py`: contratos Pydantic.
- `backend/migrations`: evolución Alembic.

La API usa sesiones SQLAlchemy breves por solicitud. SQLite activa claves
foráneas, WAL, `busy_timeout` y acceso desde varios hilos del servidor local.

## Frontend

- `frontend/src/app`: shell, navegación y rutas.
- `frontend/src/features`: páginas por caso de uso.
- `frontend/src/api`: cliente HTTP pequeño y tipado.
- `frontend/src/components`: estados transversales.

TanStack Query mantiene el estado remoto; el formulario y la tarjeta actual
usan estado React local. No existe un segundo almacén global.

## Flujo de conocimiento

1. El usuario crea o importa un `KnowledgeItem`.
2. El servicio normaliza su respuesta y crea una tarjeta FSRS.
3. La tarjeta solo queda activa si el elemento es `verified`.
4. El repaso evalúa primero la respuesta de manera determinista.
5. El usuario conserva la decisión final mediante el rating FSRS.
6. Se guardan `ReviewLog`, estado FSRS y próximo vencimiento en una transacción.

## Flujo competitivo

1. El usuario crea una sesión de trivia, diagnóstico, rosco o desafío.
2. El servicio selecciona contenido `verified` o un reto curado y persiste su
   orden; la sesión puede reconstruirse sin estado del navegador.
3. La misma evaluación determinista clasifica la respuesta escrita.
4. Tiempo, confianza, duda y reconocimiento producen un `CognitiveOutcome`.
5. Se persiste un `GameAttempt`; si la pregunta proviene de la biblioteca,
   también se crea `ReviewLog` y se actualiza FSRS en la misma transacción.
6. El informe y la analítica se calculan desde intentos persistidos.

`StudySession` conserva índice, ronda, cola de pasapalabra, reloj, puntaje y
estado (`active`, `paused`, `completed` o `expired`). Por eso un diagnóstico se
puede pausar y reanudar incluso después de recargar la aplicación.

## Flujo de adquisición

```text
Petición → GenerationSpec → conector/LLM → CandidateDraft
         → procedencia + duplicados → GeneratedCandidate(needs_review)
         → edición y aprobación humana → KnowledgeItem(verified) + Card
```

`ContentSource` separa los conectores reales. Wikidata usa plantillas SPARQL;
Wikipedia y Wiktionary usan MediaWiki Action API; Open Trivia DB conserva el
original y decodifica HTML. Las respuestas se cachean en `SourceCache`.
`OllamaLLMProvider` usa `/api/tags` y `/api/chat` con JSON Schema, pero nunca
crea URLs.

La deduplicación previa compara identificador externo, entidad canónica,
respuesta/categoría, prompt y FTS5. Solo informa candidatos; no fusiona ni
elimina automáticamente. Aprobar promueve el candidato y crea su tarjeta en una
transacción.

## Límites y extensibilidad

Los modos competitivos reutilizan `KnowledgeItem`, `SourceReference`, `Card`,
`StudySession` y `ReviewLog`; no existe otra base de verdad. Los desafíos
curados se cargan desde `seed/competitive_baseline.json`.

La similitud por embeddings, fusión asistida y recomendaciones adaptativas
quedan para la Fase 4. El modelo de embeddings puede seleccionarse, pero no se
usa como sustituto de verificación.

## Seguridad local

- El servidor se enlaza a `127.0.0.1`.
- No hay cookies, cuentas ni telemetría.
- No hay recursos web externos en el frontend.
- Las fuentes externas se consultan solo por una acción explícita.
- Los candidatos no crean tarjetas hasta su aprobación.
- RAE se abre como referencia manual y nunca se scrapea.
- Las rutas de backup aceptan identificadores con formato estricto.
- Restaurar exige la palabra de confirmación `RESTAURAR`.
- Los borradores no ingresan al repaso.
