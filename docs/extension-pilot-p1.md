# Ampliación del piloto P1 (SEARCH/REPLACE) a las 50 tareas del experimento original

**Estado (2026-11-28): preparada y validada sin API; sin generaciones nuevas ni evaluaciones funcionales.** La muestra original de 12 tareas y 36 generaciones
(run `p1_run_search_replace_final`, evaluación en `p1_functional_smoke/`) **permanece cerrada y se informa por separado**. Esta ampliación es una muestra
exploratoria **distinta**: las 38 tareas restantes de las 50 del experimento original (114 condiciones = tarea × {bm25, hybrid, semantic}), con el mismo
modelo, parámetros, prompt v2 y contextos de recuperación a K=10 (los prompts originales de `logs/downstream/` y las métricas de
`results/final_retrieval_results.csv`, ya existentes para las 50 tareas; los 150 prompts v2 se construyen con 10 fragmentos cada uno).

## 1. Selección reproducible y rondas anidadas

Misma regla que el piloto (semilla 42; dentro de cada fuente, orden por `sha256("42:<id>")`; se toman las primeras *n* de cada cuota). Como el orden es el mismo,
cada ronda contiene a la anterior y la primera contiene a las 12 originales (verificado en `tests/test_p1_extension.py`).

| Ronda | Cuotas Verified / Poly / Pro | Hash de la selección | Tareas nuevas respecto a la anterior | Condiciones nuevas |
|---|---|---|---|---|
| 12 (original, cerrada) | 7 / 3 / 2 | `6dbd0c9f9365690c` | — | 36 (ya generadas) |
| 20 | 12 / 5 / 3 | `f26b2f78935c9658` | 8 | 24 |
| 30 | 17 / 7 / 6 | `85df31f3b0c7ff78` | 10 | 30 |
| 50 | 29 / 12 / 9 | `d4bc70c4adb5fed1` | 20 | 60 |
| **Total ampliación** | | hash de las 38 nuevas en orden: `297a9294d6c79ad5` | **38** | **114** |

Datos: `pilot_p1/data/extension_selection.json` (rondas, tareas nuevas con fuente y repositorio, orden de generación/evaluación, hash y la huella esperada del
manifiesto de la ampliación `expected_manifest_core_sha256 = 0ab9cd81…d9f`). Comprobación: `python -m pilot_p1.select_tasks --extension-check`
(la selección original sigue verificándose con `--check`). `pilot_p1/data/task_selection.json` no se ha modificado.

**Orden predeterminado de generación y evaluación** (independiente de los resultados): ronda 20, 30, 50; dentro de cada ronda por fuente (Verified, Poly, Pro); dentro de
cada fuente las tareas se agrupan por repositorio para reutilizar capas de imagen (los grupos van en el orden de su primera tarea según el orden hash y, dentro del
grupo, por orden hash). Es el orden de `generation_order` y de `python -m pilot_p1.image_plan`.

## 2. Protocolo de evaluación, regla de parada y separación de resultados

- **Generación y filtro G de las 114 condiciones** antes de evaluar (no necesitan imágenes ni dependen de resultados funcionales): `python -m pilot_p1.run_generation
  generate --sample extension --out-dir pilot_p1_runs/p1_run_extension_50` (solo con autorización; requiere `GEMINI_API_KEY` o `GOOGLE_API_KEY` en el entorno). El lanzador
  se niega si la configuración no reproduce la huella esperada y nunca escribe en el run original.
- **Evaluación funcional por rondas anidadas 20 → 30 → 50**, en el orden predeterminado, solo de las condiciones aplicables según G (una tarea sin condiciones aplicables
  no necesita imagen; es una consecuencia del filtro G, no una selección por resultados). **No se detiene ni se omite, sustituye o reordena ninguna tarea en función de los
  resultados obtenidos.**
- **Errores de infraestructura**: se registran y se reintentan como en el piloto (cada intento en su carpeta, nunca contabilizados como fallo del modelo); si una condición sigue sin
  poder evaluarse, se registra «no evaluable por infraestructura» y se continúa con la siguiente.
- **Regla de parada temporal:** el trabajo experimental termina el **1 de diciembre de 2026**. A esa fecha se detiene la evaluación funcional donde esté: se informan las rondas
  completas y, de la ronda en curso, el **prefijo** del orden predeterminado ya evaluado; el resto se declara «no evaluado por tiempo». Los resultados de rondas incompletas no se usan para
  decidir nada.
- **Separación:** generación en `pilot_p1_runs/p1_run_extension_50/`; evaluaciones en `pilot_p1_runs/p1_extension_functional/NN_<etiqueta>/` (carpetas de intento numeradas; el orden
  de los nombres es el cronológico). Los artefactos originales no se tocan. `python -m pilot_p1.final_table --sample extension [--by-round]` da la tabla de la ampliación;
  `--sample pooled --by-round` muestra original, ampliación y agrupado en secciones etiquetadas (el agrupado no sustituye a las tablas separadas). La salida de la muestra original
  (`python -m pilot_p1.final_table`) y `reproducibility/pilot-p1/definitive-results.csv` no cambian (comprobado byte a byte).

## 3. Gestión secuencial de imágenes (máximo simultáneo mínimo)

Presupuesto actual medido: `C:` 7,1 GB libres, disco virtual de Podman de 48,9 GB con 1,4 GB libres por dentro; con el margen de 3 GB caben unos 5,5 GB. Las imágenes del piloto ocupan 41,7 GB
y están **protegidas** (no se eliminan salvo autorización expresa). Procedimiento por tarea, en el orden de `image_plan`:

1. Comprobaciones previas: Podman operativo y ≥ 3 GB libres en `C:` (si no, parar y pedir autorización para liberar espacio).
2. Si la tarea no tiene condiciones aplicables, no se descarga nada.
3. Se descarga **solo** la imagen de esa tarea (Verified y Poly con el flujo del adaptador/evaluador; Pro con el dataset), se evalúan sus condiciones aplicables y se registra cada intento.
4. Si la imagen no es del piloto y la siguiente tarea no es del mismo repositorio, se elimina con `podman rmi` (sin `-f`); si lo es, se conserva hasta terminar el grupo (comparten capas).
   El espacio liberado se reutiliza dentro del disco virtual (no vuelve a `C:`, pero evita que crezca).
5. Pico simultáneo esperado = la mayor imagen o grupo de un repositorio (≈ 2,6 GB de media, hasta ≈ 7 GB en matplotlib), en vez de ≈ 13 / 31 / 70 GB acumulados (rondas 20 / 30 / 50).

Limitaciones: las imágenes de Pro se forman con el dataset en la ejecución; PolyBench recurre a construir la imagen en local si no existe en GHCR; los tamaños de las nuevas no se conocen hasta
descargarlas; para un pico mayor que el presupuesto hay que liberar espacio (p. ej. compactar el disco virtual). Estado de las 38 imágenes (`python -m pilot_p1.image_plan --local`, solo lectura):
6 de 8 por descargar en la ronda 20, 8 de 10 en la 30 y 18 de 20 en la 50 (en total 6 de las 38 ya están en Podman: keras-19201, openlibrary-e1e5…, sympy-17655, ansible-39bd…, requests-5414 y scikit-learn-14087).

## 4. Validaciones realizadas sin API (2026-11-28)

| Validación | Resultado |
|---|---|
| Selección anidada, cuotas, hashes, recálculo del fichero de la ampliación | Correcto (`tests/test_p1_extension.py`; `--extension-check`) |
| `run_generation check --sample extension` | Reproduce la huella esperada del manifiesto de 114 condiciones |
| `run_generation check` (original) | Sigue reproduciendo `manifest_core_sha256 f6751ffa…` |
| **Reproducción de conversión y filtro G** sobre las 36 respuestas conservadas, en `pilot_p1_runs/p1_run_validation_replay` (cliente de reproducción, 0 llamadas a la API; `python -m pilot_p1.replay_validation`) | **Idéntica en las 36 condiciones**: `prompt.txt`, `response.txt`, `format_metrics.json`, `conversion.json` y `diff.patch` coinciden byte a byte; `applicability.json` coincide byte a byte en 17 y en 19 solo difiere la duración medida del filtro G (`attempts[].duration_s`); los 19 aplicables y los 17 no aplicables coinciden. Informe: `reproducibility/pilot-p1/replay-validation-report.json` |
| Tabla original, CSV versionado y tests previos | Sin cambios (63 tests de piloto, adaptador, tabla, lanzador, ampliación y estadística superados; lanzador de PolyBench 7) |

Esto valida la conversión SEARCH/REPLACE → diff y el filtro G con el código actual frente a los resultados históricos. **No valida** `generate` (la llamada real a la API; no determinista) ni la deriva del
modelo (`gemini-3.5-flash-lite` no tiene versión fijada y las nuevas generaciones serían 2 semanas posteriores).

## 5. Cambios de código (compatibles con el piloto original)

`pilot_p1/select_tasks.py` (rondas, orden, verificación; `select`, `EXPECTED_HASH` y `--check` intactos), `pilot_p1/run_generation.py` (`--sample original|extension`, `expected-core`, `--max-new`),
`pilot_p1/final_table.py` (`--sample`, `--by-round`, orden de intentos `NN_*`; salida original idéntica), nuevos `pilot_p1/replay_validation.py`, `pilot_p1/image_plan.py` y
`pilot_p1/data/extension_selection.json`, y `tests/test_p1_extension.py` (19 tests).

## 6. Pendiente de autorización antes de generar

1. Clave de la API en el entorno y aceptación del gasto (≈ 0,8 M tokens de entrada y 0,05 M de salida para las 114 generaciones; precio del modelo no registrado en el repositorio).
2. Opcional: control de deriva del modelo (regenerar 3 condiciones originales en un run de prueba) y humo de `generate` con 1–3 condiciones (`--max-new 3`).
3. Decidir si la evidencia de la ampliación se versionará (hoy `pilot_p1_runs/p1_run_extension_*` y `p1_extension_functional/` quedan ignorados por `.gitignore`).

## 7. Ejecución autónoma de las 114 generaciones (autorizada el 2026-11-28)

`python -B -X utf8 -m pilot_p1.run_extension` (en una terminal con `GEMINI_API_KEY` o `GOOGLE_API_KEY` definida; la clave no se muestra ni se guarda). Es **reanudable**: si se interrumpe, se lanza el
mismo comando y continúa sin regenerar nada. Fases: comprobaciones previas (clave, huella del manifiesto, disco) → **prueba con las 3 primeras condiciones** (si son técnicamente válidas se conservan como parte de
las 114 y sigue sola) → el resto en bloques de 5 con vigilancia tras cada bloque → conversión y filtro G → tablas de aplicabilidad de la ampliación y del conjunto de 50 tareas
(`pilot_p1_runs/p1_extension_logs/applicability_tables.md`; registro en `driver.jsonl`, `status.json` y `summary.json`, fuera del run).

- **Se detiene solo ante:** clave ausente o rechazada (401/403); `model_version` distinto del del piloto original (`gemini-3.5-flash-lite` en las 36); consumo anómalo (tokens acumulados > 1,83 M, el doble de la
  estimación; entrada mayor de lo que permite la longitud del prompt; salida > 4096; razonamiento > 1000 tokens, que en el piloto fue 0); 5 condiciones consecutivas sin generar por error de API; error técnico inesperado.
- **No repite generaciones** por obtener parches no aplicables. Una llamada interrumpida sin respuesta guardada se reintenta (decisión registrada) y el bloqueo de un proceso muerto se limpia (registrado).
- **Versión del modelo:** `summary.json` compara las versiones devueltas por la API con las del piloto original (`model_version_matches_pilot`).
- Tests: `tests/test_p1_extension_driver.py` (10, con orquestador falso; sin API).

**Estado inicial (2026-11-28, superado por la incidencia siguiente): no iniciada.** Al lanzarla en la terminal del usuario terminó de inmediato por configuración (`config_error`): no hay clave de API en el proceso, ni en las variables de usuario o de
máquina, ni en la sesión de la terminal, y no existe `.env`. No se ha hecho ninguna llamada a la API ni se ha generado ninguna condición. Para iniciarla: definir la clave en la terminal
(p. ej. `$env:GEMINI_API_KEY = '<clave>'`, sin pegarla en el chat ni en ficheros) y ejecutar el comando anterior.

### Incidencia de las tres primeras condiciones (2026-11-28) y correcciones

Al lanzarla con la clave, la prueba generó las 3 primeras condiciones (`django__django-10880`) y el lanzador se detuvo (23:40 UTC), porque su criterio de validez exigía `STOP` y respuesta no vacía:

| Condición | `finish_reason` | Tokens de salida | Resultado |
|---|---|---|---|
| bm25 | `MAX_TOKENS` | 4.092 | texto libre de 14,5 KB («Let's search… wait…») sin bloques de edición |
| hybrid | `MAX_TOKENS` | 4.092 | sin partes de texto (`text_was_none`) → `empty_response` |
| semantic | `STOP` | 12 | sin partes de texto → `empty_response` |

El SDK avisó de partes `function_call`. Razonamiento: 0 tokens (como en el piloto). **Diagnóstico:** no es el lanzador (mismo `gemini_client.py`, con fecha anterior a la generación original; mismos modelo, `max_output_tokens`, `thinking_level`, sin `tools`/`tool_config`/temperatura;
mismo prompt v2 y hash del manifiesto; misma `model_version` `gemini-3.5-flash-lite`) ni la configuración: es comportamiento del modelo. `response.text` es `None` cuando no hay partes de texto y el cliente descartaba el resto. En el piloto original: 36 de 36 con `STOP`, salida media de 464 tokens y una única respuesta vacía (0 tokens).
No se distingue entre variabilidad propia de la tarea (su contexto no incluye el fichero relevante) y un cambio del servicio tras 15 días con el mismo nombre de versión.

**Limitación de la evidencia:** para estas 3 condiciones **no se registraron las partes** (nombre y argumentos de las `function_call`) y no pueden recuperarse sin repetir la llamada, que no se ha autorizado; solo constan `finish_reason`, tokens, `text_was_none` y el texto de bm25.

**Correcciones (no cambian la petición ni los parámetros experimentales):**
1. `GeminiClient` registra un resumen de las partes (`ClientResponse.parts` → `response_parts` en `generation.json`: tipo de cada parte, tamaño del texto y, para `function_call`, nombre y argumentos recortados; más `finish_message`). Las condiciones anteriores no lo tienen.
2. La prueba de las 3 primeras condiciones valida solo lo **técnico** (la API respondió, `model_version` igual a la del piloto, tokens de entrada registrados, prompt igual al del manifiesto). Una respuesta vacía, con `function_call` o `MAX_TOKENS` es un resultado legítimo (`model_output_error`, como en el piloto) y se conserva.
3. Umbral de control: se detiene si, a partir de 10 condiciones generadas, más del 40 % son vacías o no terminan en `STOP` (en el piloto fue 1/36 = 2,8 %). Es una medida de control de consumo y de posible deriva del modelo, **no un criterio de exclusión**: todas las condiciones se conservan y se informan.
4. Las 3 generaciones realizadas se **conservan como resultados experimentales válidos, sin regenerarlas**, con la clasificación del protocolo original; la reanudación continúa con las 111 restantes.

Tests: `tests/test_p1_extension_driver.py` (14, incluidos el registro de partes y el umbral) y `tests/test_p1_extension.py`.

**Estado final de la generación (2026-11-28): completada** (114 condiciones, filtro G aplicado a las 114, `model_version` idéntica a la del piloto en todas). Cifras, contraste con los artefactos y precauciones: `docs/experiment-log.md`; anomalías de salida: TI-009. Siguiente fase: evaluación funcional por rondas de las 54 aplicables, con el protocolo de este documento.

## 8. Evaluación funcional autónoma de las 54 condiciones aplicables (2026-11-28)

Lanzador: `python -B -X utf8 -m pilot_p1.run_extension_eval [--dry-run] [--max-tasks N] [--remove-downloaded]` (reanudable; no llama a Gemini). Pendientes (de `applicability_tables.md`, comprobado con los artefactos): **7 condiciones en la ronda 20 (4 tareas), 12 en la 30 (6 tareas) y 35 en la 50 (15 tareas)**; 25 de las 38 tareas tienen aplicables (las otras 13 no necesitan imagen).
Reutiliza el adaptador oficial validado (Verified; PolyBench con el lanzador de compatibilidad; Pro con captura del log), el orden de rondas y tareas agrupadas por repositorio, guarda cada intento (también los fallidos por infraestructura, `__intentoNN_fallido.json`) y el progreso tras cada evaluación,
no repite resultados con clasificación y marca `apply_undetermined` como **indeterminado** (no es un fallo funcional concluyente). Termina el 2026-12-01 a las 23:59 (hora local). Salidas en `pilot_p1_runs/p1_extension_functional/` (`NN_eval_auto/` y `_logs/`).
- **Control de espacio:** ≥ 3 GB libres en `C:` para evaluar; para descargar una imagen que no está en Podman, ≥ 3 GB nuevos disponibles = hueco libre dentro del disco virtual de Podman (`ext4.vhdx` menos lo usado por dentro) + lo que `C:` tiene sobre el margen de 3 GB. Se detiene con Podman caído, espacio insuficiente o 3 errores de infraestructura seguidos.
- **Imágenes:** por defecto no se elimina ninguna. `--remove-downloaded` (autorizado) elimina solo las descargadas por el lanzador, con `podman rmi` sin `-f` (sin `prune`, volúmenes ni otros recursos), tras registrar su id y digests en `_logs/image_registry.json` (conservado entre reanudaciones), cuando todas las condiciones de las tareas del grupo de repositorio están clasificadas y guardadas; nunca las presentes en el primer lanzamiento (`launcher_state.json`).
- **Primera tarea real (validación):** `psf__requests-2931` (Verified, ronda 20), condición `c01-2f48e580-bm25-E1`: `not_resolved` con aplicación acreditada, 64,7 s; descargó una imagen (≈ 1,24 GB de `C:`). Evidencias: `pilot_p1_runs/p1_extension_functional/01_eval_auto/c01-2f48e580-bm25-E1.json` y su carpeta `logs/` (informe oficial). **Tras ella quedan 53 evaluaciones pendientes en 24 tareas: 6 en la ronda 20, 12 en la 30 y 35 en la 50** (acumuladas 6, 18 y 53; con la ya hecha, 7 / 19 / 54).
- **Reintentos, parada y reanudación:** un error de infraestructura se reintenta de inmediato (pausa de 20 s; nuevo `run_label` `-xNN`); 3 fallos seguidos, Podman caído, espacio insuficiente o un error inesperado detienen el lanzador sin perder nada (el motivo queda en `_logs/driver.jsonl` y `progress.json`); la fecha límite lo detiene con `deadline`. Al relanzar el mismo comando se reintenta solo lo que quedó sin clasificar. La autorización de `--remove-downloaded` (2026-11-28) cubre exclusivamente lo descrito arriba.
- **Tests:** `tests/test_p1_extension_eval.py` (16, con adaptador, Podman y disco falsos): superados (2026-11-28).

**Incidencia del primer lanzamiento nocturno (2026-11-28, 00:28 UTC).** Tras completar `astropy__astropy-13398` (`c03-c0ecedb8-bm25-E1`: `not_resolved`, aplicación acreditada, 108 s; registro guardado en `02_eval_auto/`), `podman images` falló (`podman no responde`) y el lanzador se detuvo con `error`: la máquina de Podman había dejado de responder (`Cannot connect to Podman`; **causa no demostrada**: según el usuario, Podman 6.0.2 avisaba de incompatibilidad con WSL 2.7.3.0, por lo que se actualizó a **WSL 3.0.5.0** (kernel 6.18.58.1-1; Podman sigue en 6.0.2) y se reiniciaron WSL y Podman; después `podman images` y `docker.from_env().ping()` responden. No se ha comprobado que esa fuera la causa y otras siguen siendo posibles, como en TI-008). El resultado no se perdió, pero la imagen de Astropy no llegó a registrarse en `image_registry.json`. **Correcciones:** las consultas de solo lectura a Podman (`podman info`, `podman images`) se reintentan con espera (10/30/60 s y 15/45 s) antes de darlas por caídas; un fallo persistente antes de una tarea detiene el lanzador con salida 3 (no 1); un fallo tras evaluar una tarea no pierde el resultado y la imagen se registra al reanudar (`reconcile_registry`: referencia determinista de Verified/Poly, no protegida y sin registro; nunca una imagen presente al primer lanzamiento). La recuperación de la máquina de Podman sigue siendo manual (`wsl --terminate podman-machine-default; wsl --shutdown; podman machine start`). Tests: 21 en `tests/test_p1_extension_eval.py`.

**Correcciones tras TI-010 (2026-11-28).** El error de infraestructura de un runner de Poly/Pro incluye ahora la última línea de su stderr; la salida de cada runner se guarda por intento (`runner_<condición>__xNN.txt`, sin sobrescribir); y el lanzador hace **una** comprobación al inicio de que un contenedor arranca por el SDK de Docker (`start_check_ok`; si falla, se detiene con salida 3). Verificación real tras el arreglo: comprobación inicial correcta, imagen de Astropy eliminada (rc 0; registrada con id y digests), y la tarea `keras-team__keras-19201` evaluada (3 condiciones). Tests: 25 en `tests/test_p1_extension_eval.py`. Quedan **49 evaluaciones pendientes**: 2 en la ronda 20, 12 en la 30 y 35 en la 50.

## 9. Cierre de la extensión: resultados finales y auditoría (2026-11-28)

**Estado: las 73 condiciones previstas (aplicables según el filtro G) han sido evaluadas y auditadas; no queda ninguna pendiente.** Fuente de las cifras: `python -B -X utf8 -m pilot_p1.final_table --sample pooled --by-round` y la auditoría de solo lectura `reproducibility/pilot-p1/audit_extension_final.py` (salida en `extension-final-audit.txt`; una fila por condición en `extension-pooled-results.csv`). No se modificó ningún código, parche ni resultado, y no hubo llamadas a modelos en el cierre.

### 9.1 Denominadores (se citan siempre con el denominador)

| Denominador | Original | Ampliación | Total | Qué es |
|---|---|---|---|---|
| **Generadas** | 36 | 114 | **150** | 50 tareas × 3 estrategias, una generación por condición |
| **Aplicables según G** (evaluadas) | 19 | 54 | **73** | superan el filtro local `git apply --check` y pasan al evaluador oficial |
| **Con estado de aplicación concluyente** | 19 | 53 | **72** | `resolved` + `not_resolved` + `evaluator_apply_failed`; excluye `apply_undetermined` |
| **Aplicadas oficialmente** | 19 | 50 | **69** | `resolved` + `not_resolved` (el evaluador oficial aplicó el parche) |

Resultado de las 73: **23 `resolved`, 46 `not_resolved`, 3 `evaluator_apply_failed`, 1 `apply_undetermined`**; `apply_status`: 69 `applied`, 3 `not_applied`, 1 `unknown`. La tabla de `final_table` agrupa en «No concluyentes» (4) las 3 rechazadas por el evaluador y la 1 indeterminada; **no son lo mismo** y se distinguen aquí.

### 9.2 Resultados por segmento (recuentos)

| Segmento | Generadas | Aplicables G | `resolved` | `not_resolved` | `evaluator_apply_failed` | `apply_undetermined` |
|---|---|---|---|---|---|---|
| **Total** | 150 | 73 | 23 | 46 | 3 | 1 |
| Muestra original (12 tareas) | 36 | 19 | 7 | 12 | 0 | 0 |
| Ampliación (38 tareas) | 114 | 54 | 16 | 34 | 3 | 1 |
| BM25 | 50 | 28 | 10 | 17 | 1 | 0 |
| Hybrid | 50 | 23 | 5 | 16 | 1 | 1 |
| Semantic | 50 | 22 | 8 | 13 | 1 | 0 |
| Verified | 87 | 35 | 18 | 17 | 0 | 0 |
| Poly | 36 | 22 | 5 | 14 | 3 | 0 |
| Pro | 27 | 16 | 0 | 15 | 0 | 1 |
| Ronda 20 (8 tareas nuevas) | 24 | 7 | 0 | 4 | 3 | 0 |
| Ronda 30 (10 tareas nuevas) | 30 | 12 | 4 | 7 | 0 | 1 |
| Ronda 50 (20 tareas nuevas) | 60 | 35 | 12 | 23 | 0 | 0 |

Ampliación por estrategia (aplicables): BM25 21 (7 `resolved`), Hybrid 17 (3), Semantic 16 (6). Los desgloses por benchmark × estrategia y las tablas acumuladas por ronda (12 originales + nuevas) están en la salida de `final_table --sample pooled --by-round`; las rondas de esta tabla cuentan **solo las tareas nuevas** de cada ronda.

### 9.3 Tasas de resolución (`resolved` / denominador)

| Segmento | `resolved` | / generadas | / aplicables G (evaluadas) | / concluyentes | / aplicadas oficialmente |
|---|---|---|---|---|---|
| **Total** | 23 | 15,3 % (150) | 31,5 % (73) | 31,9 % (72) | 33,3 % (69) |
| Original | 7 | 19,4 % (36) | 36,8 % (19) | 36,8 % (19) | 36,8 % (19) |
| Ampliación | 16 | 14,0 % (114) | 29,6 % (54) | 30,2 % (53) | 32,0 % (50) |
| BM25 | 10 | 20,0 % (50) | 35,7 % (28) | 35,7 % (28) | 37,0 % (27) |
| Hybrid | 5 | 10,0 % (50) | 21,7 % (23) | 22,7 % (22) | 23,8 % (21) |
| Semantic | 8 | 16,0 % (50) | 36,4 % (22) | 36,4 % (22) | 38,1 % (21) |
| Verified | 18 | 20,7 % (87) | 51,4 % (35) | 51,4 % (35) | 51,4 % (35) |
| Poly | 5 | 13,9 % (36) | 22,7 % (22) | 22,7 % (22) | 26,3 % (19) |
| Pro | 0 | 0,0 % (27) | 0,0 % (16) | 0,0 % (15) | 0,0 % (15) |
| Ronda 20 | 0 | 0,0 % (24) | 0,0 % (7) | 0,0 % (7) | 0,0 % (4) |
| Ronda 30 | 4 | 13,3 % (30) | 33,3 % (12) | 36,4 % (11) | 36,4 % (11) |
| Ronda 50 | 12 | 20,0 % (60) | 34,3 % (35) | 34,3 % (35) | 34,3 % (35) |

Aplicabilidad (G) sobre las generadas: BM25 28/50, Hybrid 23/50, Semantic 22/50; Verified 35/87, Poly 22/36, Pro 16/27.

### 9.4 Auditoría final (solo lectura)

- **Cobertura:** 73 aplicables, 73 con registro clasificado, 0 pendientes, 73 `cond_id` y 73 `run_label` distintos; ninguna condición de la ampliación tiene más de un registro clasificado.
- **Consistencia:** 0 inconsistencias entre el registro final, `outcome_reported`, `apply_status` y la evidencia de aplicación (el SHA-256 de la evidencia coincide con `applicability.json` en las 72 con evidencia de aplicación).
- **Trazabilidad:** para las 73, el SHA-256 del parche en disco coincide con `applicability.json` y existe `generation.json`.
- **Evidencias:** ninguna ausente en las 54 de la ampliación (carpeta de logs del intento y, en Poly y Pro, `runner_*.txt`). Fuente de la evidencia de aplicación: 35 informes de SWE-bench, 22 de SWE-PolyBench, 15 del log de contenedor de Pro y 1 vacía (la indeterminada).

### 9.5 Incidencias técnicas

- **9 intentos fallidos de infraestructura, en 5 condiciones; las 5 acabaron clasificadas** (ninguna condición terminó en error de infraestructura; cada intento conserva su fichero `__intentoNN_fallido.json` y su `runner_*.txt`):

  | Condición | Intentos | Causa |
  |---|---|---|
  | `c05-66b5a685` (keras-19201, Poly, ronda 20) | 3 | los contenedores no arrancaban tras actualizar WSL (controlador `pids` de cgroups), TI-010 |
  | `c06` (yt-dlp-5933, ronda 20), `c13` (AutoGPT-4652) y `c14` (langchain-4579), Poly, ronda 30 las dos últimas | 1 cada una | `requests.exceptions.ConnectionError` (`RemoteDisconnected`) en el runner, que descarga la imagen por el SDK de Docker; el reintento inmediato funcionó (causa de red/API no demostrada) |
  | `c15-f0faed4d` (OpenLibrary-910b0857, Pro, ronda 30) | 3 | la imagen no se descargaba; causa real descubierta con la precarga por la CLI: rango subuid/subgid insuficiente, TI-012 |
- **`evaluator_apply_failed` ×3** (las 3 condiciones de `keras-19201`, Poly, ronda 20): el evaluador oficial rechazó el parche. **Hipótesis respaldada, no demostrada como causa:** conflicto con el test patch (el parche del modelo repite en `distribution_lib_test.py` el cambio del test patch, que PolyBench aplica antes); coincide con la misma condición del experimento original (`docs/downstream-patch-diagnostics.md` §16.5). No se conserva la salida literal del evaluador.
- **`apply_undetermined` ×1** (`c15-f0faed4d-hybrid-E1`, Pro): **se mantiene como indeterminada**; el log de contenedor no acredita la aplicación del parche ni quedó la salida de los tests. No se reclasifica como fallo funcional, queda fuera de las 72 concluyentes y no cuenta en ningún numerador de resolución.
- **Espacio y almacenamiento:** `C:` se agotó durante la descarga de `langchain-5609` (imagen de 10,4 GB) y la VM quedó en solo lectura; se recuperó con la limpieza de Windows y el reinicio de WSL (TI-013). Se eliminaron las 9 imágenes de Verified (22,7 GB estimados dentro de la VM, referencias y digests guardados) y, al cierre, la imagen sobrante de `langchain-5609`: **el lanzador solo había quitado una de sus dos etiquetas** (`polybench_python_…`) porque la imagen se descargó en un lanzamiento anterior; se eliminó por el propio lanzador (`--remove-downloaded`, `rc=0`, id `d8bdb57e94db`, registrado en `image_registry.json`: 28 entradas, 28 eliminadas, 0 pendientes). Se conservaron las imágenes del Nivel 2 y `hello` hasta el cierre (el Nivel 2 se eliminó después, ver TI-013; queda `hello`); no se compactó el disco virtual ni se cambió el margen de 3 GB.

### 9.6 Cambios de configuración del entorno durante la evaluación

El resultado de cada condición clasificada se obtuvo con la configuración vigente en ese momento y **ninguna condición clasificada se repitió**:
1. WSL 2.7.3.0 → **3.0.5.0** (kernel 6.6.114.1 → 6.18.58.1) el 2026-11-28; Podman 6.0.2 sin cambios.
2. **`pids_limit = 0`** en la VM (TI-010): los contenedores de evaluación no tienen límite de procesos.
3. **`/etc/subuid` y `/etc/subgid`** de `user`: `524288:1000000` → `524288:4294443007` (TI-012); copias y reversión documentadas.
4. **Lanzador** (solo `pilot_p1/run_extension_eval.py` y sus tests): precarga por la CLI de Podman de las imágenes de Poly y Pro, con 3 intentos y salida real guardada, comprobación de espacio y registro para la eliminación segura; comprobación inicial de arranque de contenedores; captura del stderr de los runners. No se cambiaron evaluadores oficiales, parches, prompts ni criterios.

### 9.7 Limitaciones metodológicas

- **Aplicabilidad local ≠ aplicación oficial ≠ resolución:** el filtro G es local; 3 de las 73 aplicables fueron rechazadas por el evaluador y 1 quedó indeterminada. Las tasas dependen del denominador (§9.3).
- **Una generación por condición**, un modelo ligero (Gemini 3.5 Flash-Lite), 10 chunks, sin exploración autónoma ni bucle de retroalimentación; el mismo identificador de modelo no garantiza un servicio idéntico en el tiempo.
- **Sin atribución causal al formato:** el aumento de aplicabilidad frente al experimento original (6,0 % → 48,7 %) y las diferencias entre estrategias, benchmarks y rondas son **descriptivos** en este apartado (los contrastes pareados exploratorios posteriores —McNemar exacto, bootstrap y Holm— y el diagnóstico de las causas son análisis **posteriores y exploratorios, no prerregistrados y ajenos al diseño experimental original**; están en `docs/experiment-log.md` y `docs/downstream-patch-diagnostics.md` §17); el número de condiciones evaluadas varía por estrategia (28/23/22) y por benchmark, y Pro (16) y Poly (22) tienen muestras pequeñas.
- **Rondas anidadas:** las filas por ronda cuentan solo las tareas nuevas de cada ronda; las tablas acumuladas están en `final_table --by-round`.
- **Entorno:** `:latest` es mutable (el digest registrado es la referencia); el entorno cambió durante la ejecución (§9.6); Pro depende de que el log de contenedor acredite la aplicación (15 de 16).
- **Reproducibilidad:** `pilot_p1_runs/` no está versionado (la evidencia local se conserva sin modificar). La copia anonimizada (generación y evaluación funcional de la ampliación: 1290 ficheros, 12 MB, con sha256 de originales y publicados) está en `reproducibility/pilot-p1-extension/` (`ANONIMIZACION.md`); el CSV y la auditoría, en `reproducibility/pilot-p1/`.

### 9.8 Pendiente para cerrar el trabajo experimental

Hacer commit (la evidencia anonimizada ya está preparada en `reproducibility/pilot-p1-extension/`) y fusionar la rama `pilot-p1-functional-closure`, e incorporar a la memoria las tablas, los pies de figura con las definiciones de denominador (§9.1) y las limitaciones (§9.7). No quedan evaluaciones ni generaciones pendientes.
