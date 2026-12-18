# Modificaciones locales de código externo

Los repositorios de `external/` no se versionan y se usan en los commits indicados en `docs/commands.md` (sección D). En la copia local usada para el
experimento, **solo `external/SWE-bench_Pro` (commit `66f92766bba642462d4bbe5479e83f91f9211862`) tiene cambios sin commit**; `external/ContextBench` y
`external/SWE-PolyBench` están sin modificaciones. Este documento reúne lo que consta sobre esos cambios y separa lo comprobado de lo que no puede determinarse.

## 1. `swe_bench_pro_eval.py`: escritura del workspace con finales de línea LF

**Cambio** (función `write_files_local`; comprobado con `git diff` en `external/SWE-bench_Pro`):

```diff
-        with open(dst, "w") as f:
+        with open(dst, "w", newline="\n") as f:
             f.write(content)
```

**Finalidad (documentada).** En Windows, `open(dst, "w")` escribe en modo texto y convierte LF en CRLF antes de montar el workspace en el contenedor Linux.
`docs/technical-issues.md` (apartado «Compatibilidad local de SWE-bench Pro V1 en Windows/Podman», punto 2) registra que un `run_script.sh` cuyo original tenía 0
caracteres CR llegó al workspace con 57, incompatible con Bash, y que la escritura con `newline="\n"` conservó los finales LF. En ese mismo caso el adaptador
mantuvo la condición como `infrastructure_error` y se reutilizó el parche generado originalmente, sin nueva llamada al LLM (Pass@1 preservado).

**Cómo se aplica.** No es una edición manual que haya que recordar: `ensure_local_workspace_lf` (`src/downstream/probench_runner.py`) comprueba el evaluador
en cada ejecución y, si falta, sustituye la línea original por la adaptada (es idempotente y falla si no encuentra la línea esperada). Para reproducirla basta
clonar SWE-bench Pro en el commit indicado y lanzar cualquier evaluación de Pro a través de ese runner, o aplicar el `diff` anterior a mano.

**Cuándo se introdujo.**
- En el código versionado: commit `03530d8` (2026-10-16, «Add source-aware downstream evaluation»), que añade `probench_runner.py` con `ensure_local_workspace_lf`.
- En la copia local: la fecha de modificación de `swe_bench_pro_eval.py` es 2026-10-16 14:30:35, coherente con una primera aplicación ese día.
- **No puede determinarse** con las evidencias versionadas la hora exacta de la primera aplicación ni si la hizo el runner o una edición manual previa.

**Ejecuciones: código que la contempla frente a evidencia de aplicación efectiva.**
- *Código que la contempla (no es evidencia de aplicación):* toda evaluación de SWE-bench Pro lanzada a través de `probench_runner.py` pasa por `ensure_local_workspace_lf`
  (`src/downstream/evaluation.py` para el procedimiento original; `p1_official_adapter.py` con `--probench-root` para P1 y su ampliación).
- *Evidencia de que el evaluador ya estaba adaptado al ejecutarse:* 29 salidas del runner conservadas contienen `[probench] LF workspace compatibility already applied`
  (15 en `pilot_p1_runs/p1_extension_functional`, con copia en `reproducibility/pilot-p1-extension/functional/`, y 14 en `pilot_p1_runs/p1_functional_smoke`).
  Es decir, en esas ejecuciones consta que la línea modificada estaba presente, y no que la aplicara esa misma ejecución.
- *Sin evidencia directa:* no se ha encontrado ninguna salida del runner que registre la aplicación inicial (`applied LF workspace compatibility adaptation`) ni salidas
  del runner de las 27 condiciones de Pro del procedimiento original, por lo que para estas **solo puede afirmarse que el código la contemplaba**; que se aplicó
  efectivamente depende de que la edición local fuese anterior, lo que no puede comprobarse con la evidencia versionada.
- **No puede determinarse condición por condición** cuáles se evaluaron antes o después de la primera aplicación. El registro bruto
  `results/downstream_results.jsonl` conserva tres registros `infrastructure_error` con el mensaje «SWE-bench Pro runner exited with code 1» (tarea
  `openlibrary-e1e5…`, estrategia híbrida); el registro no guarda la causa y no se atribuye aquí a este cambio.

**Efecto sobre los resultados.** El único efecto documentado es el de la finalidad anterior sobre el primer caso de integración, que tras la corrección
produjo un resultado oficial válido (`not_resolved`). No se comparó ninguna condición con y sin el cambio, por lo que **no se puede cuantificar ni
afirmar** su influencia en el resto de resultados de Pro. En Linux, el comportamiento de la línea modificada es el del evaluador original.

## 2. `run_scripts/instance_internetarchive__openlibrary-e1e5…/run_script.sh`: cambio local de finales de línea

- El fichero local difiere del commit solo en el carácter CR al final de línea (el `diff` ignorando CR al final de línea no muestra diferencias de contenido).
- Corresponde a la tarea openlibrary `e1e5…` del experimento principal. `docs/reproducibility-pilot-p1.md` (sección 5) lo considera ajeno al piloto P1.
- Su fecha de modificación es 2026-10-16 09:18:51, anterior a la de `swe_bench_pro_eval.py`.
- **No puede determinarse** quién lo modificó, con qué finalidad ni mediante qué operación (edición manual o conversión automática), y **no se demuestra ningún efecto** sobre los resultados.

## 3. Cómo se conservaron

Los cambios locales figuran en la copia de seguridad previa a la limpieza (`external-state/`: parche y copias de los dos ficheros), fuera del repositorio.
