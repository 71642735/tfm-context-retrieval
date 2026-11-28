# Evidencia de la auditoría del experimento original (2026-11-28)

Copia publicable de la evidencia de las dos reevaluaciones aisladas (`keras-team__keras-19201`/semantic y `pytest-dev__pytest-5809`/BM25).
Interpretación y resultados: `docs/downstream-patch-diagnostics.md` §16; procedimiento: `docs/reproducibility-pilot-p1.md` §12.

**Qué se cambió.** Solo el nombre de usuario de Windows en rutas absolutas (forma larga y corta 8.3) → `<usuario>`, en 6 ficheros de texto
(`runner_stdout.txt` y `runner_stderr.txt` de ambas ejecuciones, `resultado_recheck.json` y `run_instance.log`). Parches
(`*.diff`), `predictions.jsonl`, informes oficiales y resultados no se tocan. `dataset.csv` (datos del benchmark) no se publica.

**Verificación.** `ANONIMIZACION_SHA256.txt` da el sha256 del original y del publicado de cada fichero (`=` si es idéntico). No queda
ninguna aparición del identificador, el apellido ni el dominio corporativo en la carpeta (comprobado). Los originales están en
`pilot_p1_runs/original_recheck_*` (locales) y `manifest-originales-antes.json` fija los hashes de los originales del experimento principal.

## Logs originales citados en la auditoría (copia anonimizada)

`logs-originales/{polybench,probench,run_evaluation}/` (70 ficheros, ≈ 1,8 MB) copia, sin modificar los originales (no versionados), los logs del experimento principal que cita la auditoría
(keras-19201 de PolyBench, las 2 condiciones de Pro y las 6 de SWE-bench Verified más la ejecución del piloto de pytest-5809). `ANONIMIZACION_LOGS_SHA256.txt` da el sha256 del original y del
publicado de cada fichero. **Sustituciones:** (1) el usuario de Windows de las rutas absolutas → `<usuario>` en **5** ficheros (`run_instance.log`); (2) **1** fichero renombrado,
`…/workspace/stderr.log\uf00d` → `stderr.log_CR`: nombre con el carácter privado U+F00D (un CR), resto de una ejecución antigua de Pro con scripts de fin de línea CRLF
(`set: -\r: invalid option`) que no es portable en Windows/GitHub; el contenido no cambia y la ejecución final de esa condición usa scripts LF y completó los tests. Parches y `predictions.*` tal cual.
No quedan identificadores del autor ni credenciales. Scripts: `scripts/publicar_logs_originales.py` (usado) y `scripts/publicar_evidencia_reevaluaciones.py` (reconstrucción equivalente, no vuelta a ejecutar).
No se publican `logs/validation` ni `logs/verified-*.txt` (no los cita la auditoría). Licencias: `reproducibility/LICENCIAS-Y-REDISTRIBUCION.md`.
