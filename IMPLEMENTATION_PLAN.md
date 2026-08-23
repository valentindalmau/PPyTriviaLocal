# Plan de implementación — cultura-local

## Objetivo de este entregable

Construir una Fase 1 completamente local y utilizable, sin dependencia de Ollama
ni de servicios externos. El flujo vertical debe permitir importar conocimiento,
buscarlo y editarlo, generar tarjetas, estudiar tarjetas vencidas, evaluar
respuestas, actualizar su programación FSRS, consultar un dashboard y crear o
restaurar backups locales.

## Decisiones de arquitectura

- Backend modular en FastAPI, SQLAlchemy 2, Alembic y SQLite en modo WAL.
- Frontend React + TypeScript estricto, Vite, React Router y TanStack Query.
- Identificadores UUID almacenados como texto para mantener portabilidad.
- Fechas UTC serializadas en formato ISO 8601.
- Búsqueda local mediante una tabla virtual FTS5 sincronizada por triggers.
- Estado FSRS serializado en la tarjeta y fechas de vencimiento indexadas.
- Contenido no verificado queda fuera del repaso: solo las tarjetas de elementos
  `verified` pueden estar activas.
- Evaluación determinista y conservadora: aliases exactos normalizados se
  aceptan; similitudes pequeñas se reportan como frágiles o parciales, nunca se
  promueven silenciosamente a una entidad correcta.
- El backup usa la API de copia de SQLite para obtener una instantánea coherente
  incluso con WAL activo.
- El build de producción del frontend es servido por FastAPI desde un único
  proceso enlazado a `127.0.0.1`.

## Tareas verificables

### 1. Base del proyecto

- [x] Crear estructura de backend, frontend, scripts y documentación.
- [x] Definir configuración local y archivos de entorno de ejemplo.
- [x] Configurar herramientas de calidad y pruebas.

### 2. Persistencia y migraciones

- [x] Modelar conocimientos, vocabulario, aliases, fuentes, etiquetas,
      relaciones, tarjetas, sesiones, repasos y ajustes.
- [x] Crear migración inicial y tabla FTS5 con triggers.
- [x] Activar WAL, claves foráneas y timeout de SQLite.
- [x] Probar actualización desde una base vacía.

### 3. Dominio y API

- [x] Implementar normalización y evaluación de respuestas.
- [x] Integrar `py-fsrs` detrás de `FSRSReviewScheduler`.
- [x] Implementar CRUD y filtros de la biblioteca.
- [x] Implementar creación/regeneración de tarjetas.
- [x] Implementar flujo de repaso: vencidas, respuesta, corrección y rating.
- [x] Implementar dashboard y resumen por categoría.
- [x] Implementar importación del diagnóstico y JSON genérico.
- [x] Implementar exportación JSON/CSV y backups/restauración.
- [x] Implementar ajustes de retención y salud del servicio.

### 4. Interfaz local

- [x] Crear shell oscuro, accesible y adaptable.
- [x] Crear dashboard.
- [x] Crear biblioteca con búsqueda, filtros, alta y consulta.
- [x] Crear repaso escrito con evaluación, explicación, fuentes y rating.
- [x] Crear importación/exportación y backups.
- [x] Crear ajustes básicos.
- [x] Mantener las futuras fases fuera de las rutas principales hasta que tengan
      una implementación funcional.

### 5. Datos iniciales

- [x] Crear `seed/diagnostic_baseline.json` con una selección representativa y
      verificable de cultura general, Argentina, vocabulario y tecnología.
- [x] Incluir aliases, explicación, fuente y al menos una tarjeta por elemento.
- [x] Hacer la importación idempotente.

### 6. Verificación

- [x] Tests unitarios de normalización, aliases y evaluación.
- [x] Tests de FSRS y persistencia de repasos.
- [x] Tests de CRUD, importación/exportación y backup.
- [x] Tests de componentes críticos del frontend.
- [x] `ruff`, `mypy`, TypeScript y ESLint sin errores.
- [x] Tests backend y frontend aprobados.
- [x] Build de producción aprobado y servido desde FastAPI.
- [x] Smoke test de instalación/migración/seed/repaso.

### 7. Entrega

- [x] Completar README, arquitectura, modelo de datos, fuentes/licencias,
      changelog y scripts Windows/Unix.
- [x] Documentar límites: trivia competitiva, diagnóstico interactivo, rosco y
      adquisición con IA permanecen para fases posteriores.

## Criterio de finalización

La fase se considera lista cuando, desde una base vacía, los scripts crean el
entorno, aplican migraciones, importan el diagnóstico, arrancan la aplicación y
permiten completar un repaso que actualiza FSRS; además, el usuario puede
administrar la biblioteca y recuperar sus datos mediante exportación o backup.

---

## Fase 2 — Entrenamiento competitivo

### Objetivo

Convertir el conocimiento verificado de la Fase 1 en modos de recuperación
competitivos que registren tiempo, confianza y calidad de la recuperación, sin
duplicar la lógica de evaluación ni crear una segunda fuente de verdad.

### Tareas

- [x] Extender `StudySession` con estado reanudable, orden de preguntas,
      puntuación, rondas y reloj.
- [x] Persistir intentos competitivos y su clasificación cognitiva.
- [x] Implementar trivia filtrable y cronometrada.
- [x] Implementar diagnóstico pausable/reanudable con confianza.
- [x] Implementar rosco con letras configurables, pasapalabra y segunda vuelta.
- [x] Implementar retos de contraste, cronología y asociación.
- [x] Integrar cada respuesta con `ReviewLog` y FSRS.
- [x] Crear informe por categoría y vista de conocimiento seguro, frágil,
      tardío, confundido y desconocido.
- [x] Crear pantallas y navegación de todos los modos.
- [x] Agregar seed competitivo, migración, pruebas unitarias, componentes y E2E.
- [x] Actualizar documentación, changelog y scripts.

### Criterio de finalización

La fase queda lista cuando el usuario puede iniciar y completar cada modo,
detener y reanudar un diagnóstico, pasar una letra del rosco y verla en segunda
vuelta, ordenar o asociar retos, y consultar un informe persistido que distingue
recuperación segura de familiaridad frágil.

---

## Fase 3 — Adquisición controlada

### Objetivo

Convertir una petición en candidatos trazables sin permitir que una fuente o un
LLM escriban directamente en la biblioteca activa.

### Tareas

- [x] Modelar `GenerationRequest`, `GeneratedCandidate` y `SourceCache`.
- [x] Crear la migración Alembic `20260724_0003`.
- [x] Implementar `GenerationSpec` y parser local por reglas.
- [x] Implementar parsing y redacción opcionales con Ollama y JSON Schema.
- [x] Implementar prueba de conexión, modelos de chat y embeddings.
- [x] Implementar plantillas SPARQL de Wikidata.
- [x] Implementar Wikipedia y Wiktionary mediante MediaWiki Action API.
- [x] Implementar Open Trivia DB con HTML decodificado y original conservado.
- [x] Implementar fuentes manuales y accesos de validación sin scraping.
- [x] Aplicar caché, timeouts, `User-Agent` y reintentos limitados.
- [x] Detectar duplicados por identificadores, contenido exacto y FTS5.
- [x] Construir la pantalla de generación y la bandeja de revisión.
- [x] Promover únicamente por aprobación explícita y crear la tarjeta FSRS.
- [x] Probar conectores simulados, servicios, componentes y flujo E2E.
- [x] Documentar arquitectura, licencias, configuración y límites.

### Criterio de finalización

La fase queda lista cuando una petición puede interpretarse sin IA, los
conectores producen candidatos con procedencia, Ollama puede usarse pero no es
obligatorio, la biblioteca permanece intacta antes de aprobar y la aprobación
manual crea exactamente un conocimiento verificado con su tarjeta.
