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
