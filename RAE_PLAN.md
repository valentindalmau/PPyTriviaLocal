# Plan de implementación — estudio integral de los 93.111 artículos del DLE

## 1. Objetivo

Agregar a `cultura-local` un módulo de diccionario que permita estudiar y practicar los
93.111 artículos o lemas de una versión concreta de la 23.ª edición del *Diccionario de la
lengua española* (DLE), junto con todas las acepciones pertenecientes a esos artículos.

El alcance se refiere a artículos lexicográficos, no a todas las formas flexionadas o
conjugadas del español. Los homógrafos que el diccionario presenta como artículos distintos
se conservarán como entradas distintas, aunque la respuesta textual coincida.

El módulo tendrá tres experiencias:

1. **Estudio:** muestra el lema y todas sus acepciones.
2. **Práctica simple:** muestra todas las acepciones y pide escribir el lema.
3. **Práctica Pasapalabra:** muestra una acepción al azar y pide escribir el lema; permite
   posponer la pregunta para una vuelta posterior.

El sistema repetirá artículos y acepciones mediante cobertura explícita y repetición
espaciada hasta que todas las unidades hayan sido respondidas correctamente según los
criterios de dominio definidos en este documento.

## 2. Alcance exacto y definición de completitud

### 2.1 Unidad del corpus

La unidad principal será el **artículo lexicográfico** de una edición congelada. Cada artículo
podrá contener:

- lema mostrado por el DLE;
- número de homógrafo, cuando exista;
- variantes incluidas en el encabezado;
- categoría o categorías gramaticales;
- etimología, si la fuente la devuelve;
- acepciones numeradas;
- subacepciones;
- marcas geográficas, técnicas, cronológicas y de uso;
- ejemplos, notas y referencias cruzadas;
- formas complejas y locuciones asociadas al artículo.

Las conjugaciones y flexiones no crearán artículos de aprendizaje independientes salvo que
la edición elegida las trate como lemas propios.

### 2.2 Versión congelada

La cifra de 93.111 corresponde a la 23.ª edición publicada en 2014. El DLE electrónico recibe
actualizaciones posteriores, por lo que una API actual podría no devolver exactamente ese
inventario. Antes de importar se fijará un identificador de dataset, por ejemplo:

```text
provider: dle-unofficial
edition: 23
release: 23.0-2014
expected_articles: 93111
snapshot_date: <fecha de adquisición>
```

No se declarará completa una importación que mezcle silenciosamente artículos de diferentes
actualizaciones. Si la API no permite recuperar la 23.0 histórica, se ofrecerán dos opciones
técnicas claramente diferenciadas:

- **Objetivo estricto:** conseguir un inventario de lemas de la 23.0 y consultar cada lema,
  conservando solo los artículos pertenecientes a ese inventario.
- **Objetivo actualizado:** congelar la versión electrónica disponible en la fecha de
  importación, mostrando su conteo real en vez de llamarla “93.111 artículos”.

La implementación buscará primero cumplir el objetivo estricto.

### 2.3 Qué significa “aprender todas”

Un artículo se considerará dominado solamente cuando:

- haya sido mostrado al menos una vez en Estudio;
- haya sido acertado dos veces en Práctica simple, en días distintos;
- todas sus acepciones activas hayan aparecido individualmente en Pasapalabra;
- cada acepción haya sido acertada al menos una vez en Pasapalabra;
- no tenga fallos pendientes de reaprendizaje;
- su estado de repetición espaciada alcance la retención configurada.

El corpus estará completado únicamente cuando los 93.111 artículos y todas sus acepciones
cumplan estas condiciones. Los umbrales serán configurables, pero reducirlos invalidará el
sello de completitud con los criterios predeterminados.

## 3. Estrategia de adquisición mediante API no oficial

### 3.1 Investigación inicial obligatoria

Se investigará el tráfico de red público del buscador del DLE y los proyectos de código
abierto que ya consuman sus respuestas para identificar:

- endpoint de búsqueda exacta;
- endpoint de sugerencias o autocompletado;
- posibilidad de paginar o enumerar lemas;
- formato de identificadores de artículo y homógrafo;
- formato HTML, JSON o híbrido de las definiciones;
- comportamiento ante variantes, tildes, locuciones y redirecciones;
- versión del DLE que sirve el endpoint;
- límites, códigos de error, bloqueos y cambios de esquema conocidos.

La preferencia será una API JSON no documentada utilizada por la propia web. Si solo existe
una respuesta HTML, se encapsulará su análisis detrás del mismo contrato de proveedor para
que pueda reemplazarse sin afectar el dominio.

No se incorporará una dependencia que exija credenciales copiadas de terceros, eluda un
control de acceso, resuelva captchas o evada deliberadamente un bloqueo. Los rechazos del
servidor se respetarán y quedarán registrados.

### 3.2 Prueba de concepto

Antes de una descarga masiva se construirá una prueba con aproximadamente 100 artículos que
cubra:

- una palabra con una sola acepción;
- una palabra con muchas acepciones;
- homógrafos numerados;
- lema con tilde y con `ñ`;
- variante ortográfica;
- palabra con marcas americanas o regionales;
- locuciones y formas complejas;
- referencias a otros artículos;
- artículo con subacepciones;
- respuesta inexistente y redirección.

La prueba deberá demostrar que el parser conserva el orden y no fusiona homógrafos ni
acepciones.

### 3.3 Obtención del manifiesto de 93.111 artículos

Consultar definiciones requiere primero disponer de un inventario exhaustivo. Se intentarán,
en este orden:

1. Enumeración o paginación proporcionada por la API no oficial.
2. Enumeración controlada mediante el endpoint de sugerencias, subdividiendo prefijos hasta
   que cada respuesta deje de estar truncada.
3. Uso de un listado externo verificable de lemas de la 23.0 exclusivamente como manifiesto;
   las acepciones seguirán obteniéndose de la API.
4. Comparación de varios inventarios y resolución explícita de diferencias.

El manifiesto guardará para cada artículo:

- clave estable local;
- lema consultable;
- lema mostrado;
- número de homógrafo;
- identificador remoto, si existe;
- estado de adquisición;
- checksum de la respuesta;
- número de intentos y último error.

No se dará por terminado el manifiesto por alcanzar casualmente la cifra 93.111. También se
auditarán duplicados, huecos alfabéticos, distribución por letra y homógrafos.

### 3.4 Cliente robusto y respetuoso

Crear `DLEUnofficialProvider` detrás de una interfaz neutral `DictionaryProvider`.

El cliente tendrá:

- `User-Agent` identificable y configurable;
- una única descarga concurrente por defecto;
- intervalo configurable entre peticiones;
- timeout;
- reintentos con espera exponencial y jitter para errores transitorios;
- respeto de `Retry-After`;
- caché de cada respuesta cruda;
- checkpoints persistentes;
- reanudación después de cierres o cortes de red;
- pausa y cancelación segura;
- circuit breaker ante una sucesión de errores 403, 429 o cambios de formato;
- registro de métricas sin imprimir contenido sensible.

Una respuesta obtenida correctamente nunca se volverá a solicitar salvo que el usuario pida
verificación o actualización. La descarga completa podrá durar días si eso es necesario para
no sobrecargar el servicio.

### 3.5 Adaptación ante cambios

Se separarán cuatro capas:

```text
HTTP → caché cruda → parser versionado → modelo lexicográfico normalizado
```

Así, un cambio en la respuesta permitirá volver a ejecutar únicamente el parser sobre la
caché ya descargada. Cada parser tendrá fixtures anonimizados y un identificador de versión.

Se implementará además `JsonDictionaryProvider` para poder importar en el futuro una entrega
oficial, un backup o un corpus alternativo sin modificar los modos de aprendizaje.

### 3.6 Consideraciones de uso

El origen se mostrará como “DLE mediante conector no oficial”, nunca como una API oficial de
la RAE. El repositorio no incluirá el corpus descargado ni lo publicará como parte de una
release. Los backups y exportaciones advertirán que contienen material de la fuente.

Antes de distribuir la aplicación o el corpus a terceros deberá revisarse la autorización de
reproducción correspondiente. Esta advertencia no bloqueará el desarrollo local solicitado,
pero sí evitará presentar el conector como oficial o redistribuir automáticamente los datos.

## 4. Modelo de datos

El modelo existente `VocabularyDetails` contiene una definición principal y significados
secundarios en JSON. No permite medir cada acepción individualmente, por lo que se añadirá una
migración específica.

### 4.1 `DictionaryDataset`

- `id`
- `provider`
- `edition`
- `release`
- `snapshot_date`
- `expected_entry_count`
- `actual_entry_count`
- `actual_sense_count`
- `source_metadata`
- `parser_version`
- `license_notes`
- `status`: `importing`, `validating`, `ready`, `failed`, `superseded`
- `content_hash`
- timestamps

### 4.2 `DictionaryEntry`

- `id`
- `dataset_id`
- `external_id`
- `lemma`
- `normalized_lemma`
- `display_headword`
- `homograph_number`
- `part_of_speech`
- `etymology`
- `variants`
- `source_url`
- `source_order`
- `raw_cache_key`
- `content_hash`
- `active`

Restricciones únicas por dataset evitarán insertar dos veces el mismo artículo remoto.

### 4.3 `DictionarySense`

- `id`
- `entry_id`
- `external_id`
- `sense_number`
- `parent_sense_id`
- `definition`
- `display_definition`
- `part_of_speech`
- `usage_labels`
- `geographic_labels`
- `domain_labels`
- `examples`
- `cross_references`
- `source_order`
- `is_complex_form`
- `complex_form`
- `content_hash`
- `active`

`definition` conservará el original. `display_definition` permitirá ocultar apariciones del
lema durante la práctica sin alterar la fuente.

### 4.4 Estado de aprendizaje

`DictionaryEntryProgress` guardará:

- exposiciones de estudio;
- aciertos y fallos de Simple;
- racha correcta;
- fechas de estudio y práctica;
- estado FSRS para la tarjeta de artículo;
- estado de dominio.

`DictionarySenseProgress` guardará:

- veces presentada;
- aciertos y fallos;
- racha correcta;
- última respuesta;
- próxima fecha;
- estado FSRS por acepción;
- fallo pendiente.

Las sesiones reutilizarán `StudySession` y los intentos reutilizarán `GameAttempt`, agregando
referencias opcionales a `dictionary_entry_id` y `dictionary_sense_id`. Los intentos
conservarán snapshots para que el historial sea legible incluso después de cambiar de versión.

### 4.5 Búsqueda e índices

- índice por dataset y lema normalizado;
- índice por artículo y orden de acepción;
- índice por próxima fecha de práctica;
- índice por estado de dominio;
- FTS5 separado para lemas y definiciones;
- índices parciales para errores pendientes y artículos activos.

No se crearán 93.111 `KnowledgeItem` genéricos salvo que una integración posterior lo exija;
el corpus lexicográfico tendrá tablas propias para no degradar la biblioteca existente.

## 5. Pipeline de importación

1. Crear el dataset en estado `importing`.
2. Construir o cargar el manifiesto esperado.
3. Consultar cada artículo pendiente mediante el proveedor.
4. Guardar primero la respuesta cruda y su checksum.
5. Parsear artículo, homógrafos, acepciones y formas complejas.
6. Validar el resultado antes de insertarlo.
7. Insertar en lotes pequeños y confirmar checkpoints.
8. Registrar respuestas vacías, ambiguas o incompatibles para revisión.
9. Reintentar solamente errores transitorios.
10. Ejecutar la auditoría integral.
11. Activar el dataset en una transacción final.

La importación será idempotente. Reiniciarla no duplicará entradas ni perderá las respuestas
crudas ya obtenidas.

### 5.1 Auditoría de cobertura

El informe final incluirá:

- artículos esperados, obtenidos, parseados y fallidos;
- acepciones totales;
- artículos sin acepciones;
- homógrafos;
- redirecciones;
- duplicados por identificador y por encabezado;
- respuestas cuyo esquema no se reconoce;
- distribución alfabética;
- muestras aleatorias comparadas con la web pública;
- checksum global del dataset.

El estado `ready` estricto requerirá 93.111 artículos válidos. Si la fuente no permite
alcanzarlos, el dataset quedará como `validating` o `incomplete` y la interfaz mostrará la
cobertura real.

## 6. API interna de la aplicación

### 6.1 Corpus e importación

- `GET /api/dictionary/datasets`
- `POST /api/dictionary/imports`
- `GET /api/dictionary/imports/{id}`
- `POST /api/dictionary/imports/{id}/pause`
- `POST /api/dictionary/imports/{id}/resume`
- `POST /api/dictionary/imports/{id}/cancel`
- `GET /api/dictionary/imports/{id}/errors`
- `GET /api/dictionary/stats`
- `GET /api/dictionary/entries`
- `GET /api/dictionary/entries/{id}`
- `GET /api/dictionary/search?q=...`

### 6.2 Estudio y práctica

- `POST /api/dictionary/study/sessions`
- `GET /api/dictionary/study/sessions/{id}`
- `POST /api/dictionary/study/sessions/{id}/seen`
- `POST /api/dictionary/practice/sessions`
- `GET /api/dictionary/practice/sessions/{id}`
- `POST /api/dictionary/practice/sessions/{id}/answer`
- `POST /api/dictionary/practice/sessions/{id}/pass`
- `POST /api/dictionary/sessions/{id}/pause`
- `POST /api/dictionary/sessions/{id}/resume`
- `GET /api/dictionary/sessions/{id}/report`

### 6.3 Progreso

- `GET /api/dictionary/progress`
- `GET /api/dictionary/progress/by-letter`
- `GET /api/dictionary/progress/difficult`
- `GET /api/dictionary/progress/pending-senses`
- `POST /api/dictionary/progress/rebuild`

## 7. Motor de repetición y dominio

El proyecto ya usa FSRS. Se reutilizará para determinar cuándo volver a preguntar, pero se
añadirá una regla de cobertura porque FSRS por sí solo no garantiza que todas las acepciones
hayan aparecido.

### 7.1 Estados

```text
no visto → estudiando → en práctica → consolidando → dominado
                                      ↘ reaprendiendo
```

### 7.2 Prioridad de la cola diaria

1. Errores pendientes de la sesión actual.
2. Unidades vencidas según FSRS.
3. Acepciones nunca practicadas de artículos ya estudiados.
4. Artículos parcialmente cubiertos.
5. Artículos nuevos.
6. Repaso de artículos dominados.

### 7.3 Tratamiento de errores

Cuando el usuario falle:

1. se mostrará la respuesta y el artículo completo;
2. la unidad pasará a `reaprendiendo`;
3. reaparecerá tras 3–7 preguntas diferentes;
4. si vuelve a fallar, reaparecerá al final de la sesión;
5. también quedará programada para el día siguiente;
6. la racha necesaria se reiniciará.

No se considerará dominio un acierto inmediato después de haber visto la respuesta.

### 7.4 Configuración diaria

- cantidad de artículos nuevos;
- máximo de repasos;
- retención objetivo, inicialmente 0,90;
- orden alfabético, aleatorio o adaptativo;
- filtro por letra, categoría o marca geográfica;
- intensidad de reaprendizaje;
- exigencia ortográfica.

## 8. Modo de estudio

Cada pantalla mostrará:

- lema y homógrafo;
- categoría gramatical;
- todas las acepciones en su orden original;
- subacepciones y formas complejas;
- marcas geográficas, técnicas y de uso;
- etimología y ejemplos disponibles;
- fuente, edición y fecha del snapshot;
- progreso del artículo.

Acciones:

- `Ya lo estudié`;
- `Marcar difícil`;
- `Practicar ahora`;
- `Anterior` y `Siguiente`;
- `Pausar`;
- `Reportar problema de importación`.

La lectura contará como exposición, no como respuesta correcta.

## 9. Práctica simple

La pantalla ocultará el lema y mostrará todas las acepciones del artículo. También ocultará
o transformará referencias que revelen literalmente la respuesta, dejando disponible el
original después de contestar.

La evaluación:

- normalizará Unicode, mayúsculas y espacios;
- aceptará las variantes de encabezado registradas;
- conservará los homógrafos como unidades distintas;
- exigirá tildes para un acierto pleno;
- podrá marcar una respuesta sin tilde como `correcta frágil`, que no completa el dominio;
- explicará la diferencia ortográfica encontrada.

Tras responder se mostrarán lema, artículo completo, resultado, progreso y próxima repetición.

## 10. Práctica Pasapalabra

La pantalla mostrará una sola acepción y solicitará el lema. La selección será aleatoria
dentro de la cola priorizada: primero garantizará cobertura y luego aplicará FSRS.

El botón `Pasapalabra` moverá la acepción al final de la vuelta sin contarla como correcta.
Las preguntas pospuestas aparecerán nuevamente hasta ser respondidas o hasta que el usuario
pause la sesión.

Opcionalmente podrá mostrarse:

- `Empieza con…`;
- `Contiene…` para letras difíciles;
- categoría gramatical;
- marcas necesarias para desambiguar.

### 10.1 Definiciones ambiguas

Una acepción aislada puede admitir más de un lema razonable. Se construirá un índice de
definiciones normalizadas para detectar coincidencias y se aceptarán:

- el lema objetivo;
- sus variantes registradas;
- otros lemas vinculados explícitamente por la fuente como equivalentes;
- respuestas incorporadas tras resolver manualmente una incidencia.

Las preguntas irresolublemente ambiguas se marcarán y no bloquearán injustamente el 100 %
hasta ser revisadas.

## 11. Panel de progreso

Mostrará:

- artículos totales y acepciones totales;
- cobertura real de la importación;
- artículos estudiados, en práctica y dominados;
- acepciones nunca vistas, acertadas y pendientes;
- errores en reaprendizaje;
- progreso por letra y categoría;
- retención estimada;
- actividad y racha diaria;
- ritmo de artículos nuevos;
- proyección de finalización;
- versión exacta del corpus.

Solo mostrará `Corpus completado` cuando todas las unidades activas cumplan el criterio de
dominio predeterminado.

## 12. Interfaz y navegación

Se añadirá una sección principal `Diccionario` con estas rutas:

- Resumen.
- Estudiar.
- Práctica simple.
- Pasapalabra.
- Buscar.
- Progreso.
- Corpus e importación.

Las sesiones serán reanudables y su estado residirá en el backend. Una vez descargado el
corpus, estudio y práctica funcionarán completamente sin conexión.

## 13. Rendimiento y almacenamiento

El diseño debe soportar más de 93.111 artículos y varios cientos de miles de acepciones.

- parsing en streaming;
- inserciones por lotes;
- paginación obligatoria;
- FTS5 separado del contenido general;
- prefetch de pocas preguntas;
- estadísticas incrementales;
- ninguna carga completa del corpus en React;
- caché comprimible de respuestas crudas;
- tareas de reconstrucción y `VACUUM` explícitas, nunca durante una sesión.

Objetivos iniciales:

- búsqueda local por lema menor a 150 ms;
- siguiente pregunta menor a 100 ms;
- reanudación menor a 300 ms;
- importación recuperable después de una interrupción;
- uso estable de memoria durante la carga completa.

## 14. Actualizaciones y conservación del progreso

Cada importación será un dataset inmutable. Si posteriormente se incorpora otra versión:

1. descargarla en paralelo sin alterar la activa;
2. relacionar artículos mediante identificador remoto y lema/homógrafo;
3. relacionar acepciones mediante identificador o hash estructural;
4. conservar progreso para contenidos idénticos;
5. marcar acepciones modificadas para nuevo estudio;
6. archivar eliminadas sin borrar el historial;
7. activar la versión solo después de validar.

El usuario podrá seguir estudiando específicamente la 23.0 aunque exista una versión más
nueva.

## 15. Pruebas

### 15.1 Backend

- parser de artículos simples y complejos;
- homógrafos y variantes;
- acepciones, subacepciones y locuciones;
- fixtures por versión del formato remoto;
- caché e idempotencia;
- pausa y reanudación de descarga;
- backoff ante 429 y parada ante bloqueos persistentes;
- manifiesto y cobertura exacta;
- actualización sin pérdida de progreso;
- selección de todas las acepciones antes de repetir innecesariamente;
- reaprendizaje después de errores;
- reglas de dominio;
- tildes, Unicode y respuestas variantes;
- ambigüedad;
- sesiones pausadas y reanudadas;
- rendimiento con corpus sintético de tamaño superior al objetivo.

### 15.2 Frontend

- estudio de artículos largos;
- Simple correcto, frágil e incorrecto;
- Pasapalabra y vueltas posteriores;
- reanudación tras recargar;
- progreso global;
- importación larga, pausada y fallida;
- navegación por teclado y accesibilidad;
- diseño adaptable con definiciones extensas.

### 15.3 E2E de aceptación

1. Importar un corpus pequeño con homógrafos y varias acepciones.
2. Estudiar todos sus artículos.
3. Fallar una palabra y comprobar su reinserción.
4. Pasar una acepción y verla en la vuelta siguiente.
5. Acertar individualmente todas las acepciones.
6. Acertar dos veces el modo Simple en fechas simuladas distintas.
7. Pausar y reanudar.
8. alcanzar el 100 % verificable.
9. Importar una revisión y conservar el progreso no afectado.

## 16. Documentación y seguridad de datos

Actualizar:

- `README.md`;
- `ARCHITECTURE.md`;
- `DATA_MODEL.md`;
- `SOURCES_AND_LICENSES.md`;
- `CHANGELOG.md`;
- documentación de backups y restauración.

Se documentarán expresamente:

- carácter no oficial del conector;
- versión cubierta;
- checksum y conteo del snapshot;
- definición de dominio;
- procedimiento para reparar el parser;
- ubicación y tamaño de la caché;
- cómo excluir corpus y caché de Git y de releases;
- cómo exportar únicamente el progreso sin exportar definiciones.

Antes de una importación masiva se creará un backup. Cancelar una importación no eliminará
el dataset activo ni las respuestas crudas ya válidas.

## 17. Orden de implementación

### Etapa A — Descubrimiento

1. Identificar y documentar la API no oficial.
2. Crear fixtures de 100 artículos representativos.
3. Validar que todas las acepciones pueden extraerse.
4. Determinar cómo obtener el manifiesto exacto de la 23.0.

### Etapa B — Persistencia e importación

5. Crear modelos y migración.
6. Implementar `DictionaryProvider` y `JsonDictionaryProvider`.
7. Implementar `DLEUnofficialProvider`.
8. Añadir caché cruda, checkpoints, pausa y reanudación.
9. Construir manifiesto, parser y auditoría.
10. Ejecutar primero una importación de prueba, luego una parcial y finalmente la completa.

### Etapa C — Aprendizaje

11. Implementar estados por artículo y acepción.
12. Integrar cobertura con FSRS.
13. Implementar sesiones y API de Estudio.
14. Implementar Práctica simple.
15. Implementar Pasapalabra y su cola de vueltas.
16. Implementar informes y progreso global.

### Etapa D — Calidad y entrega

17. Añadir pruebas unitarias, de integración, rendimiento y E2E.
18. Validar manualmente muestras de todas las letras.
19. Verificar los 93.111 artículos y el total de acepciones.
20. Completar documentación, backup y recuperación.

## 18. Criterios de finalización

El trabajo se considerará terminado cuando:

- exista un snapshot versionado con 93.111 artículos válidos de la edición objetivo, o se
  muestre de forma explícita y verificable por qué la fuente no permite completarlo;
- cada artículo conserve todas las acepciones recuperadas y su procedencia;
- la auditoría no tenga identificadores duplicados ni fallos sin clasificar;
- Estudio muestre lema y acepciones completas;
- Simple pregunte el lema mostrando todas las acepciones;
- Pasapalabra pregunte el lema mostrando una sola acepción y permita posponer;
- los errores reaparezcan hasta ser corregidos;
- cada acepción tenga progreso independiente;
- las sesiones puedan pausarse, cerrarse y reanudarse;
- el 100 % solo se alcance tras cubrir y acertar todas las unidades;
- todo el aprendizaje funcione offline después de la adquisición;
- las pruebas, chequeos de tipos, lint y build del proyecto finalicen correctamente.

## 19. Riesgos principales y mitigaciones

| Riesgo | Mitigación |
|---|---|
| La API cambia de formato | Caché cruda, parser versionado y fixtures. |
| La API no enumera todos los lemas | Manifiesto externo verificable y enumeración por prefijos. |
| La API sirve una actualización distinta de la 23.0 | Dataset versionado y comparación contra inventario 2014. |
| Bloqueo o límite de peticiones | Ritmo bajo, `Retry-After`, checkpoints y parada segura. |
| Artículos o acepciones ambiguos | Cola de revisión e informe de cobertura; nunca descartarlos silenciosamente. |
| Definiciones que revelan el lema | `display_definition` derivada y original intacto. |
| Respuesta válida distinta del objetivo | Índice de equivalencias e incidencias corregibles. |
| Volumen excesivo para las tablas actuales | Esquema lexicográfico e FTS separados. |
| Pérdida de progreso al actualizar | Datasets inmutables y migración por identificadores/hashes. |
| Redistribución problemática | Corpus fuera de Git/releases y exportación separada del progreso. |

Este plan prioriza una adquisición reanudable y auditable: el objetivo no es únicamente reunir
93.111 filas, sino poder demostrar que corresponden a los artículos de la versión elegida,
que se conservaron todas sus acepciones y que el progreso del usuario cubre cada una de ellas.
