# Reproducibilidad del piloto P1 (SEARCH/REPLACE): guía y limitaciones

Documento para un investigador que clone el repositorio. Describe qué se puede verificar y reproducir del piloto (12 tareas, 36 generaciones,
19 aplicables, evaluación funcional oficial) y qué **no** se puede recuperar. Resultados y cronología: `docs/experiment-log.md`; incidencias:
`docs/technical-issues.md` (TI-006 a TI-008); comandos: `docs/commands.md`. Todo lo escrito aquí está acreditado por un registro o una
comprobación; lo que no, figura en «Información no recuperable».

## 1. Entorno (registrado el 2026-11-27)

| Elemento | Versión |
|---|---|
| Sistema | Windows 11 Enterprise 10.0.26200.9974 (el piloto solo se ha ejecutado en Windows) |
| Python `.venv` | 3.14.4 (instalación por usuario). Paquetes: `reproducibility/pilot-p1/requirements-venv-py3.14.4.txt` (`swebench 5.0.2`, `docker 7.2.0`, `google-genai 2.30.0`, `datasets 5.0.1`, `rank-bm25 0.2.2`, `torch 2.14.1`, `transformers 5.18.0`) |
| Python `.venv-polybench` | 3.11.9 (instalación por usuario; el intérprete base se perdió y se reinstaló, TI-006). Paquetes: `reproducibility/pilot-p1/requirements-venv-polybench-py3.11.9.txt` |
| Git | 2.52.0.windows.1 |
| Podman | 6.0.2 (cliente y API 6.0.2); máquina `podman-machine-default`: proveedor WSL, **rootless**, 4 CPU, **2048 MiB de RAM**, disco de 100 GB, runtime `crun 1.28`, kernel de la VM `6.6.114.1-microsoft-standard-WSL2` |
| WSL | 2.7.3.0 (kernel 6.6.114.1-1; WSLg 1.0.73) hasta el 2026-11-28; **desde esa fecha 3.0.5.0** (kernel 6.18.58.1-1; WSLg 1.0.79), con Podman sin cambios (6.0.2). Todas las evaluaciones anteriores se ejecutaron con 2.7.3.0; las de la ampliación posteriores a la actualización, con 3.0.5.0 |
| SDK Docker sobre Podman | `docker` 7.2.0 vía las tuberías `\\.\pipe\docker_engine` y `\\.\pipe\podman-machine-default`; `podman machine start` avisa de que el reenvío de la API Docker puede no estar disponible, y en la práctica la tubería existía y `docker.from_env().ping()` funcionó |

Los dos ficheros de dependencias son un **registro** (`pip freeze --all`) del entorno donde se ejecutó, no una resolución nueva. El `.venv`
principal no contiene PolyBench; `poly_bench_evaluation` (editable, `external/SWE-PolyBench/src`) está solo en `.venv-polybench`.
Las versiones de Podman/WSL son las **actuales**: no se registraron en cada ejecución (ver §10).

## 2. Modelo, parámetros y API

Fuente: `RUN_MANIFEST.json` y cada `generation.json` de `pilot_p1_runs/p1_run_search_replace_final/` (run `p1-real-20261113T114428Z-3dc279d3`,
2026-11-13).

- Modelo `gemini-3.5-flash-lite` (`model_version` devuelto: `gemini-3.5-flash-lite`), `thinking_level=minimal`, `max_output_tokens=4096`.
- Hasta 3 intentos de API (códigos reintentables 429 y 503) y hasta 3 de aplicabilidad; formato SEARCH/REPLACE y prompt **v2** (`pilot_p1/instructions_edit_v2.txt`,
  sha256 `801d6a59…562e0`); protocolo congelado `P1-frozen-fb589c1`.
- **No se fijan** temperatura, `top_p` ni semilla de muestreo (`pilot_p1/gemini_client.py` solo envía modelo, `max_output_tokens` y `thinking_level`): se
  usaron los valores por defecto del servicio. Como la generación con LLM no es determinista, **regenerar no reproducirá las mismas respuestas**: las
  respuestas originales se conservan (`response.txt`, con `response_sha256`).
- Clave: `google.genai.Client()` la toma del entorno (`GEMINI_API_KEY` o `GOOGLE_API_KEY`). No se guarda en ningún fichero ni se registra; hay que
  definirla en la sesión antes de generar (no se incluye ni se documenta ningún valor).

## 3. Selección de tareas, semillas, prompts y contextos

- Selección determinista (`pilot_p1/data/task_selection.json`): semilla 42, regla `sha256("42:<id>")` ascendente dentro de cada fuente, cuotas
  Verified 7 / Poly 3 / Pro 2, hash `6dbd0c9f9365690c`; población en `results/final_tasks.csv`. Verificación: `python -m pilot_p1.select_tasks --check`
  (necesita la caché local de ContextBench, offline).
- Prompts y contextos: `pilot_p1_runs/p1_run_search_replace_final/conditions/<cond>/prompt.txt` (36, con `prompt_sha256`); se construyen a partir de los
  prompts originales versionados en `logs/downstream/`.
- Comprobación ejecutada: `python -m pilot_p1.run_generation check` reconstruye, sin API ni escrituras, el manifiesto (incluye el sha256 de los 36
  prompts, modelo, parámetros y selección) y **coincide exactamente** con `manifest_core_sha256 f6751ffa…`.

## 4. Comandos exactos

Todos desde la raíz, con `.venv` salvo que se indique y `PYTHONUTF8=1` en las evaluaciones.

| Fase | Comando | Estado |
|---|---|---|
| Comprobar configuración de generación | `python -m pilot_p1.run_generation check` | **Ejecutado y verificado** |
| Generación (36) y filtro G | `python -m pilot_p1.run_generation generate --out-dir pilot_p1_runs/p1_run_<nombre>` y `… gate --out-dir …` | **Reconstruido, no ejecutado** (ver §10) |
| Evaluación funcional | drivers de `pilot_p1_runs/p1_functional_smoke/` (p. ej. `run_poly4_launcher.py`, `run_pro3_capture.py`, `run_remaining4_retry6.py`) con `PYTHONUTF8=1`, Podman operativo, imágenes locales y ≥ 3 GB libres | Ejecutados (históricos) |
| Ampliación a 50 tareas (preparada) | ver `docs/extension-pilot-p1.md` | Validada sin API |
| Reconstruir la tabla definitiva | `python -m pilot_p1.final_table --csv reproducibility/pilot-p1/definitive-results.csv --check-doc docs/experiment-log.md` | **Ejecutado y verificado** |
| Tests del piloto | `python -m unittest tests.test_p1_official_adapter tests.test_p1_final_table tests.test_p1_run_generation` y, con `.venv-polybench`, `tests.test_p1_polybench_launcher` | Superados |

**Reevaluar los parches conservados.** No hay un único comando: los drivers son históricos (cada uno con su lista `ONLY`, su carpeta de salida y su sufijo
`-rN` de `run_label`). Para reevaluar, copiar el driver del benchmark y cambiar `ONLY`, `OUT` y el sufijo; cada intento escribe en su propia
carpeta. El adaptador usa el lanzador de compatibilidad solo para PolyBench y la captura de logs solo si se le pasa
`container_log_runner=p1_official_adapter.podman_cli` (Pro). Los parches evaluados son los `diff.patch` de cada condición (su sha256 consta en
`applicability.json`). Un único driver canónico queda como mejora pendiente.

## 5. Evaluadores externos (`external/` no se versiona)

| Evaluador | Repositorio | Commit | Estado local |
|---|---|---|---|
| ContextBench | `https://github.com/EuniAI/ContextBench.git` | `1436c28a8eb95496da4ea69ad458b9f8a8eb7d61` | sin cambios |
| SWE-PolyBench | `https://github.com/amazon-science/SWE-PolyBench.git` | `9c836c5d7f3cb991934132b77d29e6941d912a07` | sin cambios |
| SWE-bench Pro | `https://github.com/scaleapi/SWE-bench_Pro-os.git` | `66f92766bba642462d4bbe5479e83f91f9211862` | 2 ficheros modificados (ver abajo) |
| SWE-bench (Verified) | paquete `swebench==5.0.2` (pip, en `.venv`) | — | — |

Instalación: `git clone <repositorio> external/<nombre>` y `git -C external/<nombre> checkout <commit>` para los tres; ContextBench se usa con
`PYTHONPATH=external/ContextBench` (`docs/commands.md`); SWE-PolyBench se usa como paquete editable en `.venv-polybench` (`import poly_bench_evaluation`
resuelve a `external/SWE-PolyBench/src`; el comando histórico de instalación no consta); SWE-bench Pro se invoca desde `src/downstream/probench_runner.py`
con `--probench-root external/SWE-bench_Pro` y usa `.venv`. Los conjuntos de datos (Hugging Face) se descargan en la ejecución sin revisión fijada.

**Modificaciones locales de SWE-bench Pro** (`git -C external/SWE-bench_Pro diff`):
1. `swe_bench_pro_eval.py`, función `write_files_local`: `open(dst, "w")` → `open(dst, "w", newline="\n")`. La reaplica automáticamente
   `ensure_local_workspace_lf` (`probench_runner.py`) en cada ejecución si falta, así que basta con el commit base; sin ella, Windows escribiría los
   ficheros del workspace con CRLF.
2. `run_scripts/instance_internetarchive__openlibrary-…/run_script.sh`: cambio local (finales de línea) **ajeno al piloto** (tarea openlibrary del
   experimento principal).

## 6. Correcciones de compatibilidad con Windows y Podman

| Evaluador | Corrección | Dónde |
|---|---|---|
| Verified | `run_with_windows_podman_compatibility` (parchea `Path.write_text` durante la llamada), `ensure_podman_image` (descarga con Podman), `recover_report_from_test_output`; `PYTHONUTF8=1` (si no, `UnicodeEncodeError` cp1252 en `test_output.txt`) | `src/downstream/evaluation.py`; TI-007 |
| PolyBench | `DockerManager.copy_file_to_container` borra el temporal con el fichero abierto → `PermissionError [WinError 32]` → `test patch apply error`; se sustituye **en proceso**, cambiando solo el momento del borrado | `p1_polybench_launcher.py`; TI-007 |
| Pro | LF en el workspace (apartado 5.1); la salida de `git apply -v` solo existe en el log del contenedor (`remove=True`): el adaptador lo lee con `podman logs` y deriva un booleano (`p1_pro_container_log`, no emitido por el evaluador), criterio conservador | `p1_official_adapter.py`; TI-006 |
| Podman | Recuperación de la máquina WSL (`wsl --terminate podman-machine-default; wsl --shutdown; podman machine start; podman info`); no mantenerla con el disco lleno (TI-008); la etiqueta local de la imagen de qutebrowser tiene exactamente 128 caracteres (recortada respecto al id de la instancia) | `docs/commands.md`; TI-008 |

## 7. Imágenes y digests

`reproducibility/pilot-p1/image-digests.md` registra las 10 imágenes del piloto distinguiendo el ID **verificado en las ejecuciones** (4 imágenes: salida de
`podman pull` en los `run.log` y, para `matplotlib-24627`, el registro de TI-008) del **obtenido ahora**. Las 6 restantes solo tienen dato actual. Las etiquetas
`:latest` son mutables.

## 8. Reconstrucción de las tablas

`python -m pilot_p1.final_table` lee `generation.json`/`applicability.json` de las 36 condiciones y los registros `c*.json` de los intentos; para cada condición
manda el **último** registro con clasificación según `ATTEMPT_ORDER` (los errores de infraestructura no cuentan; `poly_control/` y `poly_probe/` no se
leen). Con `--check-doc` compara con la tabla de `docs/experiment-log.md` (exit 1 si difiere) y con `--csv` guarda las 36 filas
(`reproducibility/pilot-p1/definitive-results.csv`). Verificado: la tabla reconstruida coincide exactamente (36 / 17 / 19 / 7 `resolved` / 12 `not_resolved` / 0).

## 9. Integridad, rutas y dependencias locales

- Evidencia versionada y anonimizada (solo el nombre de usuario de Windows en rutas): `pilot_p1_runs/p1_functional_smoke/ANONIMIZACION.md` y
  `ANONIMIZACION_SHA256.txt`; el sha256 de `diff.patch` coincide con `applicability.json` en las 19 aplicables. Las rutas absolutas guardadas en algunos registros
  (`result_file`, `container_log_file`) ya no existen tal cual.
- El código versionado no contiene rutas absolutas; el piloto depende de rutas relativas de Windows (`.venv/Scripts/python.exe`, `.venv-polybench/Scripts/python.exe`).
- Dependencias locales no versionadas: `repos/` (el filtro G aplica `git apply --check` sobre copias de los repositorios), `cache/` (índices semánticos), la caché de
  ContextBench de Hugging Face y `external/`.
- `logs/run_evaluation`, `logs/polybench`, `logs/probench`, `logs/validation` y `logs/verified-*.txt` (experimento principal; 75 ficheros, 2,2 MB) no están versionados;
  el piloto no los usa. **Los citados en la auditoría del experimento original** (`logs/polybench`, `logs/probench`, `logs/run_evaluation`: 70 ficheros) tienen copia anonimizada en
  `reproducibility/original-audit/logs-originales/` (`ANONIMIZACION_LOGS_SHA256.txt`); `logs/validation` y `logs/verified-*.txt` siguen sin versionar. Licencias y redistribución: `reproducibility/LICENCIAS-Y-REDISTRIBUCION.md`.

## 10. Información no recuperable y limitaciones que permanecen

- **Script histórico de generación:** el que lanzó las 36 generaciones (2026-11-13) no consta; `run_generation.py` es una reconstrucción cuya configuración se ha
  comprobado contra el manifiesto, pero `generate`/`gate` no se han ejecutado y su equivalencia con el procedimiento histórico no puede demostrarse.
  Tampoco constan los comandos históricos de aplicabilidad (el filtro G) ni la clave/cuenta de API usadas.
- **Parámetros de muestreo** (temperatura, `top_p`, semilla): no se fijaron ni se registraron.
- **IDs verificados en el momento de la ejecución** de 6 de las 10 imágenes (`pytest-5809`, `matplotlib-24177`, `keras-18871`, `transformers-29675`, `qutebrowser`,
  `ansible`): no se registraron.
- **Versiones de Podman/WSL/Windows durante cada ejecución:** solo se conocen las actuales (2026-11-27).
- **Comando histórico de instalación de SWE-PolyBench** y de creación de los entornos virtuales.
- La regeneración con el LLM no es determinista; la reevaluación depende de imágenes de terceros (Docker Hub, GHCR) con etiquetas mutables, de datasets de Hugging Face sin
  revisión fijada y de red.
- Solo Windows; la máquina de Podman tenía 2 GiB de RAM y hubo caídas con el disco lleno (TI-008).

## 11. Tests antiguos que fallan (no corregidos)

`python -m unittest discover -s pilot_p1/tests -t .` (con `P1_SKIP_KNOWN=1`): 415 tests, 349 superados, 42 fallos, 22 errores, 2 omitidos (2026-11-27). **Todos los
fallos proceden de `test_functional` (28), `test_orchestrator` (22) y `test_functional_states` (14), escritos para el protocolo antiguo de 72 condiciones (pares O1/E1)**,
mientras que `orchestrator.py` ejecuta el piloto real: solo E1, 36 condiciones, prompt v2 y sin etapa de normalización O1. Motivos concretos:

| Motivo | Síntoma | Ejemplos |
|---|---|---|
| Recuentos de 72 condiciones / 12 por brazo | `AssertionError: 36 != 72`, `6 != 12`, `12` esperadas | `test_72_conditions_from_the_frozen_selection`, `test_infrastructure_errors_are_retried…` |
| Indexan el brazo O1 | `IndexError: list index out of range` (10), `KeyError: 'O1'` (3), `ValueError: not enough values to unpack` | `[x for x in o.conditions if x.arm == arm][n]` |
| API retirada del orquestador | `AttributeError`: `original_style_patch`, `pair_results`, `decision_report` | tests de decisión por pares |
| Ficheros de la etapa O1 | `FileNotFoundError` de `normalization.json`/`o1.patch` del simulacro | `test_conversion_and_normalization_records` |

Además, en `tests/` (41 tests) `test_retrieval_metrics` falla al importar `contextbench` si no se define `PYTHONPATH=external/ContextBench` (`docs/commands.md`); el comando
correcto es `python -m unittest discover -s tests` desde la raíz. Los tests del piloto actual (adaptador 24, lanzador 7, tabla 5, generación 6) pasan.

## 12. Reevaluaciones de la auditoría del experimento original (2026-11-28)

Reproduce las dos reevaluaciones aisladas de `keras-team__keras-19201`/semantic y `pytest-dev__pytest-5809`/BM25 (resultados e interpretación: `docs/downstream-patch-diagnostics.md` §16; evidencia y hashes: `reproducibility/original-audit/`). Se ejecutan **desde la raíz**, con las imágenes ya presentes (no se descargan), Podman operativo y sin API de Gemini. Ninguna escribe en `results/` ni en `logs/`; las salidas van a carpetas nuevas de `pilot_p1_runs/` (ignorada por Git), que no deben existir antes.

1. **Manifiesto previo:** `python -B -X utf8 reproducibility/original-audit/scripts/manifest_originales.py` guarda el SHA-256 de los originales (logs de PolyBench y SWE-bench, `patch.diff`, `downstream_results_final.jsonl`) en las dos carpetas nuevas; el mismo script con `--verificar` comprueba que no han cambiado.
2. **Keras (PolyBench, lanzador de compatibilidad de P1, TI-007):**

   ```
   .venv-polybench\Scripts\python.exe -X utf8 p1_polybench_launcher.py --instance-id keras-team__keras-19201 --patch-path logs\downstream\keras-team__keras-19201\semantic\patch.diff --work-dir pilot_p1_runs\original_recheck_keras19201\work
   ```

   Se ejecutó con el directorio de trabajo en `pilot_p1_runs\original_recheck_keras19201\cwd` y rutas absolutas, para que `run_logs_python/` y `result.json` del evaluador no se creen en la raíz. Imagen: `ghcr.io/timesler/swe-polybench.eval.x86_64.keras-team__keras-19201` (4,14 GB). Resultado esperado: `patch_applied=false`, `generation=true`, `resolved=false`.
3. **Pytest (SWE-bench Verified, adaptador de P1 con los logs redirigidos a la carpeta nueva):** `python -B -X utf8 reproducibility/original-audit/scripts/reeval_pytest5809.py`. Usa `read_text` del `patch.diff` definitivo (el mismo tratamiento que el pipeline original) y `OfficialAdapter._run_verified`. Imagen: `swebench/sweb.eval.x86_64.pytest-dev_1776_pytest-5809` (2,73 GB). Resultado esperado: `resolved=true`, `patch_successfully_applied=true`.
4. **Comprobación:** `manifest_originales.py --verificar` (0 ficheros modificados) y `podman ps -a` sin contenedores. Espacio necesario: ≈10 MB en disco por evidencia, más la imagen si no estuviera.

**Anonimización.** La copia publicable sustituye únicamente el usuario de Windows en rutas absolutas (6 ficheros de texto); los parches, predicciones e informes oficiales no se tocan. `ANONIMIZACION_SHA256.txt` lista el hash del original y del publicado de cada fichero; `dataset.csv` (datos del benchmark) no se publica y solo consta su hash. Los scripts de `scripts/` son una **reconstrucción equivalente con rutas relativas** de los que se ejecutaron desde un directorio temporal; no forman parte del código del pipeline. De la forma publicada solo se ha ejecutado `manifest_originales.py --verificar` (resultado: 21 originales, 0 modificados) y se ha comprobado la sintaxis de ambos; `reeval_pytest5809.py` y el modo de creación no se han vuelto a ejecutar (la reevaluación real se hizo con el script temporal equivalente).

## 12b. Auditoría final de la extensión y datos por condición (2026-11-28)

`reproducibility/pilot-p1/extension-pooled-results.csv` (150 filas, una por condición; generado con `python -B -X utf8 -m pilot_p1.final_table --sample pooled --csv reproducibility/pilot-p1/extension-pooled-results.csv`) y la auditoría de solo lectura `reproducibility/pilot-p1/audit_extension_final.py` (salida: `extension-final-audit.txt`; se ejecuta desde la raíz con `.venv`: cobertura, duplicados, consistencia de estados, SHA-256 parche ↔ `applicability.json`, evidencia en disco y desgloses). Necesita `pilot_p1_runs/` (local); la tabla `final_table --sample pooled --by-round` es la fuente de las cifras de `docs/extension-pilot-p1.md` §9. Ninguno escribe en `results/`, `logs/` ni `pilot_p1_runs/` y ninguno llama a evaluadores o modelos. El script se escribió en la sesión de cierre con rutas relativas; su salida guardada es la de esa ejecución.
