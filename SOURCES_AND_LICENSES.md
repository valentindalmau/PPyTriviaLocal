# Fuentes y licencias

## Código y dependencias

- `py-fsrs`: licencia MIT.
- `wordfreq`: código Apache-2.0 y datos redistribuibles con atribución; parte
  del corpus de frecuencias se distribuye bajo CC BY-SA 4.0.
- FastAPI, SQLAlchemy, Alembic, React, Vite, TanStack Query, React Router,
  Vitest y Playwright: consultar las licencias incluidas en cada paquete.
- El proyecto redistribuye solo selecciones transformadas de fuentes abiertas,
  con atribución y licencia conservadas en cada registro.

## Academia competitiva

- **Wikcionario en español**: definiciones breves bajo CC BY-SA 4.0. La
  extracción estructurada procede de Wiktextract/Kaikki y se cruza con
  `wordfreq`; no se copia la RAE.
- **Wikidata**: declaraciones bajo CC0 1.0. Cada pregunta factual del rosco y la
  trivia nace de una declaración concreta (sujeto, propiedad, valor) y conserva
  el identificador Q y la propiedad P de origen, de modo que el dato es
  auditable sin depender de una redacción.
- **Open Trivia DB**: preguntas bajo CC BY-SA 4.0. Se transforman a pregunta
  abierta en español y se descartan las ambiguas, volátiles, dependientes de
  opciones o de bajo valor competitivo.
- **Antena 3 / Pasapalabra**: sus páginas oficiales se usaron para estudiar la
  mecánica y el estilo de las pruebas. Sus bancos de preguntas no se
  redistribuyen ni se copian masivamente.

Cada conocimiento conserva URL, proveedor, idioma, licencia y notas de
transformación. Las redacciones derivadas CC BY-SA se publican bajo la misma
licencia.

## Diagnóstico inicial

`seed/diagnostic_baseline.json` guarda preguntas y explicaciones breves
redactadas para la aplicación, junto con URLs y metadatos de procedencia. Las
referencias incluyen:

- Wikidata, datos CC0.
- Wikipedia/MDN, contenido indicado como CC BY-SA donde corresponde.
- Organismos y documentación oficial: UNESCO, Nobel Prize, Rijksmuseum, BNE,
  RFC Editor, PostgreSQL, Microsoft Learn, OWASP y sitios gubernamentales.

Las URLs se conservan para auditoría manual. No se almacenan artículos,
fragmentos extensos ni capturas de las fuentes.

## RAE

La aplicación no scrapea la RAE. Para vocabulario del diagnóstico se guarda un
enlace manual al DLE y una nota explícita de validación. La redacción almacenada
es breve y funcional al ejercicio; no se copia el diccionario a SQLite.

RAE, DPD y CORPES se consideran fuentes de control manual hasta que exista una
API pública y autorizada aplicable al caso de uso.

## Importadores de la Fase 3

- **Wikidata**: relaciones estructuradas con identificadores Q y licencia CC0
  1.0. El endpoint SPARQL público responde HTTP 403 a muchas redes por su
  política de robots; la construcción del corpus usa en su lugar la API de
  acción (`wbgetentities`), que sirve el mismo dato por entidad. La aplicación
  no evade ese límite: si el servicio rechaza, la solicitud falla y se reintenta
  más tarde.
- **Wikipedia y Wiktionary**: MediaWiki Action API. Se almacenan extractos
  breves y metadatos; se registra CC BY-SA 4.0 y siempre se exige revisión.
- **Open Trivia DB**: JSON API, licencia CC BY-SA 4.0. Se conserva el inglés
  original, se decodifican entidades HTML y cualquier traducción queda marcada.
- **Ollama**: procesa localmente. No aporta procedencia factual ni puede
  inventar URLs; todos sus resultados requieren validación manual.
- **Fuentes manuales**: el usuario pega URL, título, afirmación breve y notas.

Los conectores guardan proveedor, URL, identificador, licencia, idioma y notas
de recuperación. No descargan artículos ni grandes fragmentos. Caché, timeout,
reintentos y límites respetan el servicio remoto; un rechazo HTTP no se evade.

### DLE

El proveedor DLE es un conector no oficial y reemplazable. El desarrollo local conserva respuestas en caché, pero el corpus no debe incluirse en Git, releases ni exportaciones de progreso. Revisar autorización de reproducción antes de distribuir datos.

#### Investigación del proveedor

Se revisaron `rae-api.com` y clientes abiertos como `squat/drae`. `rae-api.com` ofrece consultas JSON no oficiales con límites y API keys; su propio aviso confirma que no está vinculado a la RAE y que los derechos del contenido corresponden a la RAE. `squat/drae` expone una API local de consulta individual, pero no resuelve por sí sola la enumeración histórica 23.0. Por eso el código mantiene el proveedor neutral y exige importar un manifiesto explícito antes de declarar cobertura.

También se revisó `eneko98/RAE-Corpus`: declara 85.811 palabras y deriva sus datos de recursos del sitio web, por lo que no alcanza ni demuestra el inventario de 93.111 artículos de la edición impresa 23.0. Se conserva como referencia de investigación, no como snapshot aceptado.
