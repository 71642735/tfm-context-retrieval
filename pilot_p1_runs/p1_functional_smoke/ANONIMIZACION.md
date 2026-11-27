# Anonimización de la copia publicada de la evidencia del piloto P1

Esta carpeta y `../p1_run_search_replace_final/` (703 ficheros, ≈6 MB) son la **copia destinada a publicación** de la evidencia del
piloto SEARCH/REPLACE (12 tareas, 36 generaciones). Los originales se conservan en una copia local fuera del repositorio.

**Qué se ha cambiado (2026-11-27).** Solo se ha sustituido el nombre de usuario de Windows que aparecía en rutas absolutas
(`C:\Users\<usuario>\…`, `/mnt/c/Users/<usuario>/…` y su forma corta de 8.3) por `<usuario>`, en 82 ficheros de texto
(31 `.log`, 36 `.txt` y 15 `.json`). El resto del contenido, incluida la estructura de las rutas, no se ha modificado.

**Qué no se ha tocado.** Parches y diffs (`diff.patch`, `patch.diff`, `tfm_patch.diff`, `gold.patch`: 63 ficheros sin cambios),
respuestas del modelo, prompts, informes oficiales y resultados.

**Verificación.**
- Ningún parche contiene el identificador (la anonimización se detiene si lo contuviera).
- Cada JSON modificado sigue siendo válido y es igual a su original tras aplicar la misma sustitución; campos como `patch_sha256`,
  `task_id`, `classified`, `apply_status`, `resolved`, `patch_applied` y `generation` no cambian.
- El sha256 de `diff.patch` coincide con `patch_sha256` de `applicability.json` en las 19 condiciones aplicables.
- `ANONIMIZACION_SHA256.txt` lista, para cada fichero, el sha256 del original y el de la copia publicada (`=` si no se modificó): quien
  disponga de los originales puede comprobar que los 621 ficheros sin cambios son idénticos y que los 82 modificados solo difieren en
  esa sustitución.

**Consecuencia.** Las rutas absolutas guardadas en algunos registros (por ejemplo `result_file` o `container_log_file`) ya no
existen tal cual en otra máquina; los ficheros a los que apuntan están en las carpetas de cada intento (`logs/…`).
