# Evidencia publicable de la ampliación de P1 (2026-11-28)

Copia anonimizada de la evidencia de la ampliación del piloto SEARCH/REPLACE (38 tareas nuevas, 114 generaciones, 54 condiciones aplicables evaluadas) con
el mismo criterio que la muestra original (`pilot_p1_runs/p1_functional_smoke/ANONIMIZACION.md`). Resultados, denominadores e incidencias:
`docs/extension-pilot-p1.md` §9; datos por condición: `reproducibility/pilot-p1/extension-pooled-results.csv`.

| Carpeta | Origen (local, no versionado y sin modificar) | Ficheros |
|---|---|---|
| `generation/` | `pilot_p1_runs/p1_run_extension_50/`: manifiesto, `events.jsonl` y, por condición, prompt, respuesta, conversión, `diff.patch`, `applicability.json`, `generation.json` | 740 |
| `generation_logs/` | `pilot_p1_runs/p1_extension_logs/`: tablas de aplicabilidad, `driver.jsonl`, `status.json`, `summary.json` | 4 |
| `functional/` | `pilot_p1_runs/p1_extension_functional/`: `NN_eval_auto/` (un registro por intento, informes oficiales, `runner_*.txt`, logs de contenedor y parches evaluados) y `_logs/` (`driver.jsonl`, registro de imágenes, estado del lanzador, incidencias TI-012 y TI-013) | 546 |

**Qué se cambió.** Solo el nombre de usuario de Windows en rutas absolutas (forma larga y 8.3) → `<usuario>`, en **105** ficheros de texto (los `runner_*.txt`,
los registros `c*.json` y logs que contienen rutas). Parches (`*.diff`, `*.patch`), respuestas y prompts, `predictions.json`, `dataset.csv` e informes
oficiales se copian **tal cual** (el script se detiene si alguno contuviera el identificador). Las rutas guardadas en algunos registros (`result_file`,
`container_log_file`) ya no existen tal cual en otra máquina; sus ficheros están en las carpetas del intento.

**Verificación (2026-11-28).**
- `ANONIMIZACION_SHA256.txt` da el sha256 del original y del publicado de cada uno de los 1290 ficheros (`=` si no cambió): 0 discrepancias; los 105 modificados difieren
  **solo** en la sustitución y los 1185 restantes son idénticos.
- Sin apariciones del usuario, el apellido, el dominio corporativo ni la forma 8.3; sin credenciales ni tokens (patrones de claves de API, `ghp_`, `hf_`, `sk-`, `Bearer`,
  claves privadas). Todos los JSON y JSONL son válidos.
- **Cobertura:** las 54 condiciones evaluadas tienen su registro final, su carpeta de logs del evaluador (`run_evaluation`, `poly` o `pro`), su `runner_*.txt` (Poly y Pro),
  su prompt, respuesta y `diff.patch`; el sha256 de cada `diff.patch` coincide con `patch_sha256` de su `applicability.json`. Están además las 114 condiciones generadas.
- **Coherencia:** el estado, `apply_status`, `run_label` y sha256 de cada registro publicado coinciden con `extension-pooled-results.csv` (0 incoherencias), y las cifras del CSV
  (23 `resolved`, 46 `not_resolved`, 3 `evaluator_apply_failed`, 1 `apply_undetermined`; por estrategia, benchmark y ronda) coinciden con `docs/extension-pilot-p1.md` §9. La salida
  guardada de la auditoría es idéntica a la de su ejecución actual.

**Ausencias justificadas.** (1) Las 60 condiciones no aplicables (G) no se evalúan: tienen generación y filtro, no registro funcional. (2) SWE-bench Verified no genera
`runner_*.txt` (se ejecuta en proceso; su evidencia es `logs/run_evaluation/`). (3) `launch_*.txt` de `_logs/` son salidas de consola de lanzamientos concretos (incluidos los
fallidos). No se publican `external/`, `repos/` ni las imágenes.

**Contenido de terceros que permanece (no es dato del autor).** Direcciones tipo correo y cadenas que lo parecen que forman parte de repositorios públicos y del propio benchmark
(`user@example.org`, `setup@swebench.com`, autores en cabeceras de código, `git@github.com`, decoradores `@pytest…` y nombres de *locale*, p. ej. `de_DE@euro`) y la ruta de contenedor
`C:\Users\ROOT\…` de los evaluadores. No se alteran para no modificar el contenido que ve el modelo ni los hashes de prompts y parches.

**Cómo regenerar la copia.** `scripts/publicar_evidencia_extension.py <usuario_windows> [<forma_8.3>]` desde la raíz, con la evidencia local; se niega a sobrescribir.

**Adenda (posterior a la copia).** Se añadieron sin cambios a `functional/_logs/` los dos registros de la eliminación de las 7 imágenes del Nivel 2 (`ti013_nivel2_antes_de_eliminar.json` y `ti013_nivel2_rmi_salida.txt`; sha256 al final de `ANONIMIZACION_SHA256.txt`). Por eso la carpeta tiene 1292 ficheros de evidencia más el índice, el manifiesto y el script; los recuentos de 1290 y 546 son los de la copia original.
