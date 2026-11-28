# Incidencias técnicas

Registro de problemas técnicos encontrados durante el desarrollo experimental,
su causa, impacto y la solución o decisión adoptada.

El objetivo de este documento es conservar información potencialmente útil
para la redacción posterior de la memoria del TFM y para garantizar la
trazabilidad de las decisiones técnicas tomadas durante el desarrollo.

No todas las incidencias registradas tendrán que incluirse finalmente en la
memoria.

---

## TI-001 — ContextBench no disponible como módulo de Python

**Fecha:** 7 de octubre de 2026

**Fase:** Generalización del pipeline a múltiples tareas y repositorios.

### Problema

Al ejecutar el pipeline BM25 generalizado mediante:

`python -m src.retrieval.bm25`

se produjo el siguiente error:

`ModuleNotFoundError: No module named 'contextbench'`

### Causa

El módulo de evaluación utiliza funciones del código oficial de ContextBench:

- `contextbench.core.fileio.line_to_byte`
- `contextbench.extractors.extract_def_set_in_spans`

El código oficial de ContextBench se encuentra clonado en
`external/ContextBench`, pero dicha ubicación no estaba disponible en la ruta
de búsqueda de módulos de Python durante esta ejecución.

### Impacto

El problema impide ejecutar las métricas de evaluación que dependen de estas
funciones de ContextBench.

No afecta directamente a la implementación de BM25 ni al proceso de
recuperación de contexto.

### Solución adoptada

Se añadió `external/ContextBench` a la ruta de búsqueda de módulos de Python
mediante la variable de entorno `PYTHONPATH`.

Tras aplicar esta configuración, el módulo oficial `contextbench` pudo
importarse correctamente y el pipeline BM25 generalizado se ejecutó de forma
completa.

La ejecución reprodujo los resultados obtenidos previamente en la tarea
piloto, confirmando que el problema estaba limitado a la resolución de módulos
de Python.

---

## TI-002 — Incompatibilidad del modelo semántico inicialmente seleccionado

**Fecha:** octubre de 2026

**Fase:** Implementación de la recuperación semántica.

### Problema

Inicialmente se valoró utilizar el modelo
`Salesforce/SFR-Embedding-Code-400M_R` para implementar la estrategia de
recuperación semántica.

Durante su integración aparecieron problemas de compatibilidad con el entorno
experimental utilizado.

Se intentó utilizar una versión anterior de `transformers`, pero una de sus
dependencias, `tokenizers`, no disponía de una distribución compatible con
Python 3.14 para el entorno utilizado.

Como consecuencia, el proceso intentó realizar una compilación nativa que
requería herramientas adicionales de compilación en Windows.

### Impacto

Continuar con este modelo habría requerido modificar el entorno experimental
o instalar herramientas adicionales únicamente para satisfacer sus
dependencias.

Esto habría incrementado la complejidad técnica sin aportar directamente
información relevante para la pregunta de investigación del TFM.

### Decisión adoptada

Se decidió no modificar de forma significativa el entorno de desarrollo ni
instalar herramientas adicionales únicamente para hacer funcionar este
modelo.

Dado que el objetivo del TFM es comparar estrategias de recuperación y no
comparar diferentes modelos de embeddings, se seleccionó
`microsoft/unixcoder-base` (UniXcoder) como modelo para implementar la
recuperación semántica.

### Justificación

Esta decisión permite mantener el foco del experimento en la comparación entre
recuperación léxica, semántica e híbrida, evitando introducir complejidad
técnica que no responde directamente a la pregunta de investigación.

---

## TI-003 — Avisos de Hugging Face durante el acceso a modelos y datasets

**Fecha:** octubre de 2026

**Fase:** Preparación y ejecución del entorno experimental.

### Problema

Durante el acceso a recursos de Hugging Face aparecieron avisos relacionados
con la realización de solicitudes sin autenticación y con determinadas
características del entorno Windows, como el uso de enlaces simbólicos.

### Impacto

Los avisos no impidieron la descarga ni la utilización de los modelos y
datasets necesarios para el experimento.

No se observó un impacto sobre los resultados obtenidos.

### Decisión adoptada

No se realizaron cambios adicionales en el entorno al comprobarse que estos
avisos no impedían el funcionamiento del pipeline experimental.

### Relevancia para la memoria

Incidencia menor. Se conserva como registro técnico, pero previsiblemente no
será necesario incluirla en la memoria final.

## TI-004 — Acoplamiento inicial del pipeline al repositorio piloto

**Fecha:** 7 de octubre de 2026

**Fase:** Generalización del pipeline a múltiples tareas y repositorios.

### Problema

La primera versión del pipeline experimental fue desarrollada y validada
utilizando una única incidencia de Astropy.

Como consecuencia, algunos parámetros estaban definidos directamente en los
scripts, entre ellos el repositorio, su ruta local y la tarea de ContextBench.

Esta configuración era suficiente para validar el primer piloto, pero no
permitía ejecutar de forma automática tareas pertenecientes a distintos
repositorios.

### Impacto

El pipeline requería modificaciones manuales para cambiar de repositorio o
tarea, lo que dificultaba su utilización sobre el conjunto de tareas previsto
para el experimento.

Además, realizar manualmente la preparación de cada repositorio incrementaría
el riesgo de errores al trabajar con diferentes `base_commit`.

### Solución adoptada

Se inició la generalización del pipeline separando las responsabilidades de
carga de tareas y preparación de repositorios.

Se creó un módulo para obtener dinámicamente la información de las tareas de
ContextBench y otro para preparar el repositorio correspondiente en el
`base_commit` especificado.

La solución permite reutilizar repositorios ya clonados y cambiar
automáticamente al estado del repositorio requerido por cada tarea.

### Justificación

La generalización permite ejecutar posteriormente el mismo procedimiento sobre
múltiples tareas y repositorios sin modificar manualmente la configuración para
cada incidencia, mejorando la reproducibilidad del experimento.

## TI-005 — Fallo de checkout de AutoGPT por rutas largas en Windows

**Problema:**  
El clonado de `Significant-Gravitas/AutoGPT` finalizó la descarga de los
objetos, pero Git no pudo completar el checkout.

**Error principal:**

`fatal: cannot create directory ... Filename too long`

**Causa:**  
El repositorio contiene rutas cuya longitud supera la configuración
admitida por defecto por Git en Windows.

**Impacto:**  
El pipeline no podía preparar el repositorio de AutoGPT y, por tanto,
no podía ejecutar las estrategias de recuperación sobre esta tarea.

**Solución adoptada:**  
Se habilitó el soporte de rutas largas de Git para el repositorio de
trabajo mediante:

`git config core.longpaths true`

Posteriormente se eliminó el clon incompleto y se repitió la preparación
del repositorio.

**Estado:**  
Pendiente de validar mediante una nueva ejecución sobre AutoGPT.

**Solución adoptada:**  
Inicialmente se habilitó `core.longpaths=true` únicamente en la
configuración local del repositorio del TFM. Esta configuración no se
aplicaba al checkout realizado durante el clonado de un nuevo repositorio.

Se habilitó posteriormente el soporte de rutas largas a nivel global:

`git config --global core.longpaths true`

Tras eliminar el clon incompleto y repetir la ejecución, AutoGPT se clonó
correctamente y se realizó checkout del `base_commit` requerido por
ContextBench.

**Estado:**  
Resuelto y validado mediante la ejecución de BM25 sobre
`Significant-Gravitas__AutoGPT-4652`.

### Descarga de imágenes SWE-bench mediante Podman

Durante la primera ejecución del harness de SWE-bench con Podman, la imagen de evaluación no se encontraba disponible localmente. SWE-bench intentó descargarla mediante el Docker SDK utilizando la API compatible con Docker expuesta por Podman, pero la conexión se cerró durante la operación `images.pull`, produciendo `RemoteDisconnected`.

Se comprobó de forma aislada que la misma imagen podía descargarse correctamente mediante el CLI de Podman:

`podman pull docker.io/swebench/sweb.eval.x86_64.pytest-dev_1776_pytest-5809:latest`

La descarga finalizó correctamente. Por tanto, el problema no estaba en la disponibilidad de la imagen ni en el acceso al registro, sino en la operación de descarga realizada a través de la capa de compatibilidad Docker SDK → Podman.

Como solución se precargan directamente con Podman las imágenes de evaluación necesarias antes de ejecutar el harness de SWE-bench.

### Incompatibilidades entre SWE-bench 5.0.2 y Podman en Windows

Tras precargar correctamente la imagen mediante `podman pull`, la evaluación superó la fase de descarga de la imagen. Durante las primeras ejecuciones se identificaron varias incompatibilidades entre SWE-bench 5.0.2, Windows y Podman.

En primer lugar, la función `cleanup_container()` de SWE-bench utiliza llamadas directas al ejecutable `docker` para detener y eliminar contenedores. Este comportamiento no es compatible con el entorno utilizado, donde Docker no está disponible y se utiliza Podman como motor de contenedores.

La limpieza se adaptó para realizar estas operaciones mediante el Docker SDK, aprovechando la API compatible con Docker expuesta por Podman.

Posteriormente se detectó que el script `eval.sh` generado por SWE-bench podía escribirse con finales de línea incompatibles con el entorno Linux del contenedor. Esto provocaba errores durante la ejecución del script. Se aseguró la escritura del script con finales de línea LF.

También se produjo un problema de codificación al escribir en Windows la salida de los tests, debido a que la codificación predeterminada del entorno era `cp1252` y la salida contenía caracteres Unicode. La ejecución se realizó posteriormente en modo UTF-8.

Finalmente, en una ejecución los tests finalizaron correctamente pero la conexión con la API compatible con Docker de Podman se cerró antes de que SWE-bench pudiera completar el grading. Para conservar la separación entre ejecución y evaluación, se utilizó la funcionalidad `rewrite_reports=True` del propio harness para regenerar el informe a partir del `test_output.txt` producido por la ejecución.

La capa reutilizable de evaluación downstream automatiza esta recuperación. Si la ejecución normal de `run_instance()` no devuelve un informe, se comprueba si existe un `test_output.txt` completo mediante el marcador `>>>>> Test Exit Code:` generado por SWE-bench. Cuando la salida es completa, se ejecuta únicamente el grader oficial mediante `rewrite_reports=True`, evitando repetir los tests. Si la salida no existe o está incompleta, el caso se mantiene como `infrastructure_error` y no se contabiliza como un fallo de resolución del modelo.

Con estas adaptaciones, el harness produjo finalmente para la instancia piloto `pytest-dev__pytest-5809`:

- `patch_successfully_applied=True`
- `resolved=True`
- `infra_failure=False`

El test `FAIL_TO_PASS` pasó correctamente y los tres tests `PASS_TO_PASS` continuaron pasando.

Estas incidencias se consideran problemas de compatibilidad de infraestructura entre SWE-bench 5.0.2, Windows y Podman, y no fallos del patch generado ni de la lógica experimental.

Como medida preventiva para la ejecución automatizada, el evaluador comprueba ahora si la imagen indicada por `TestSpec.image` está disponible localmente mediante `podman image exists`. Si no está disponible, se descarga explícitamente mediante `podman pull` antes de iniciar SWE-bench. De este modo se evita depender de la descarga de imágenes a través de Docker SDK, que había mostrado problemas de compatibilidad con Podman en Windows.

**Estado:** resuelto y automatizado en la capa reutilizable de evaluación downstream.

### Múltiples fuentes de benchmark en ContextBench

Durante la validación de la evaluación downstream se detectó que no todas las tareas de la muestra final de ContextBench podían cargarse mediante el dataset de SWE-bench utilizado inicialmente por el evaluador.

La inspección de los metadatos de ContextBench mostró que las tareas proceden de distintas fuentes. Por ejemplo:

- `pytest-dev__pytest-5809` → `source: Verified`
- `langchain-ai__langchain-5609` → `source: Poly`
- `Significant-Gravitas__AutoGPT-4652` → `source: Poly`
- una instancia de `ansible/ansible` → `source: Pro`

Esto demuestra que el supuesto inicial de que todas las tareas de ContextBench podían evaluarse utilizando una única fuente de SWE-bench era incorrecto.

El problema afecta únicamente a la fase de evaluación downstream; la evaluación de recuperación ya realizada no depende de este mecanismo.

Como comprobación adicional, se contrastaron las 50 tareas de la muestra final con el cargador de SWE-bench utilizado inicialmente. Solo 29 de las 50 tareas pudieron localizarse, mientras que 21 no fueron encontradas.

Posteriormente se comprobó que la distribución de fuentes de la muestra era:

- `Verified`: 29 tareas
- `Poly`: 12 tareas
- `Pro`: 9 tareas

La coincidencia entre las 29 tareas localizables y las 29 tareas de tipo `Verified` permitió identificar que el evaluador inicial solo estaba cubriendo correctamente esa fuente.

**Evidencias:**

- `docs/screenshots/42-swebench-coverage-final-sample.png`
- `docs/screenshots/43-contextbench-multiple-sources.png`

**Estado:** pendiente de adaptar el evaluador para soportar correctamente las distintas fuentes sin modificar la muestra final congelada.

#### SWE-PolyBench: instancia no localizada por `instance_id`

Durante la primera evaluación efectiva mediante el adaptador oficial de SWE-PolyBench, la condición semántica de `keras-team__keras-19201` produjo un patch aplicable y alcanzó correctamente la rama de evaluación Poly.

El adaptador intentó localizar inicialmente la instancia mediante el identificador sintético de ContextBench:

`SWE-PolyBench__python__maintenance__bugfix__3f3ff585`

Sin embargo, el dataset oficial `AmazonScience/SWE-PolyBench` utiliza como `instance_id` el identificador original:

`keras-team__keras-19201`

Se corrigió el adaptador para utilizar `original_inst_id` de ContextBench al invocar SWE-PolyBench.

Durante el primer intento posterior, la imagen preconstruida de la instancia se descargó y etiquetó correctamente mediante Podman, pero se produjo una desconexión temporal de la API compatible con Docker al intentar inspeccionarla. Se comprobó posteriormente que Podman estaba operativo, que la imagen estaba disponible localmente y que el Docker SDK podía acceder a ella correctamente (`WORKDIR=/testbed`).

Al repetir únicamente la evaluación, se reutilizó exactamente el patch previamente generado para preservar Pass@1. SWE-PolyBench reutilizó la imagen local y completó correctamente la evaluación, obteniendo un resultado definitivo `not_resolved` (`resolved=False`).

No fue necesario regenerar el patch ni modificar el protocolo experimental.

**Estado:** resuelto.

**Evidencia:** `docs/screenshots/45-polybench-instance-id-mismatch.png` y `docs/screenshots/46-polybench-first-official-result.png`

### Compatibilidad local de SWE-bench Pro V1 en Windows/Podman

Durante la integración del evaluador oficial de SWE-bench Pro V1 se detectaron dos problemas de infraestructura al ejecutar la evaluación local mediante Docker SDK sobre Podman.

1. **Resolución de rutas relativas del evaluador.**
   El evaluador oficial utilizaba rutas relativas para acceder a `dockerfiles/base_dockerfile/...`. Al ejecutarlo desde el directorio raíz del TFM no encontraba estos recursos, aunque existían dentro del repositorio oficial. Se solucionó ejecutando el evaluador con el repositorio de SWE-bench Pro como directorio de trabajo (`cwd`) y utilizando rutas absolutas para los argumentos proporcionados por el adaptador.

2. **Finales de línea CRLF en los scripts del workspace.**
   Los scripts `run_script.sh` llegaban al workspace montado en el contenedor con finales de línea CRLF, incompatibles con Bash/Linux. Se comprobó que el script fuente contenía 0 caracteres CR, mientras que el fichero materializado en el workspace contenía 57. La causa era la escritura en modo texto realizada por `write_files_local()` en Windows. Se validó la solución escribiendo estos ficheros con `newline="\n"`, preservando finales de línea LF.

En ambos casos el adaptador mantuvo la condición como `infrastructure_error`, evitando contabilizar los fallos de infraestructura como fallos del modelo. Tras corregirlos se reutilizó exactamente el patch generado originalmente para preservar Pass@1, sin realizar una nueva llamada al LLM.

La evaluación posterior finalizó correctamente mediante el evaluador oficial de SWE-bench Pro V1 y produjo un resultado experimental válido: `not_resolved`.

**Evidencia:** `docs/screenshots/48-probench-first-official-result.png`

## TI-006 — Acreditación de la aplicación efectiva del parche en PolyBench y Pro (piloto P1, 3B.2)

**Estado (2026-11-27):** Verified acredita la aplicación; Poly: el adaptador lee `patch_applied`/`generation` y, con el lanzador de compatibilidad (TI-007), las 4 condiciones acreditan aplicación (4 de 4); Pro: captura del log del contenedor aplicada a las 4 condiciones (aplicación acreditada en 4 de 4, ver «Extensión a las 4 condiciones de Pro»). Entorno de Poly recuperado.

### Problema
El criterio E2 (`pilot_p1/functional.py`) exige una observación estructurada de la aplicación del parche por el evaluador oficial. El adaptador (`p1_official_adapter.py`) la obtiene en Verified (`patch_successfully_applied` del informe SWE-bench) y, tras esta decisión, en Poly (`patch_applied` + `generation`). El `git apply --check` local es solo aplicabilidad y no se acepta como aplicación efectiva.

### Impacto
Inicialmente, los 8 parches de Poly (4) y Pro (4) quedaban con `apply_status=unknown` → `apply_undetermined` (resultado comunicado en `outcome_reported`). Con la solución de Poly, los 4 de Poly pueden acreditar aplicación o rechazo efectivo; **los 4 de Pro siguen sin aplicación acreditada**. Los 11 de Verified no están afectados.

### Hechos verificados (lectura de código y de logs del experimento principal; no se ejecutó ninguna evaluación)
- **Poly:** el informe `<instance_id>_result.json`, que `polybench_runner.py` ya lee, incluye `patch_applied` y `generation`. En `external/SWE-PolyBench/.../run_evaluation.py`, `patch_applied=True` solo se escribe tras aplicar con éxito el parche del modelo en el contenedor; `False` con `generation=True` es un rechazo del parche del modelo, y `False` con `generation=False` (parche vacío o fallo del test patch) no lo es. El marcador que imprime el runner incluye `result_file`, pero solo expone `resolved`.
- **Pro:** el `entryscript.sh` ejecuta `git apply -v /workspace/patch.diff` dentro del contenedor, sin `set -e`; el contenedor se lanza `detach` con `remove=True` y solo se recogen los ficheros de `/workspace` (`stdout.log` son las pruebas, no la salida de `git apply`); el código de salida del entryscript es el de `parser.py`. Ni `eval_results.json` (solo `{id: bool}`) ni los logs guardados registran si el parche se aplicó; un parche rechazado deja ejecutar las pruebas sin parchear y sale `not_resolved`.
- **Entorno:** `.venv-polybench/pyvenv.cfg` apunta a `...\Python311\python.exe`, que no existe (solo hay `Python314`); el intérprete de ese entorno no arranca.

### Soluciones investigadas (no verificadas en ejecución)

*[Histórico superado: Pro se resolvió con la captura del log del contenedor y Poly con el lanzador de compatibilidad (TI-007); ver «Extensión a las 4 condiciones de Pro y tests».]*
- **Poly (implementada, solo en el adaptador):** se lee `result_file` del marcador y se emite `operation=evaluator_report_field`, `result_field=patch_applied`; `patch_applied=False` con `generation=True` = rechazo efectivo; con `generation=False` = `unknown`. Se exige que el informe esté en `<work>/results/<id>_result.json` de esa condición (`run_label` único), con el mismo `instance_id` y `resolved` que el marcador y escrito durante la llamada (si no, error de infraestructura). Evidencia oficial y fiable según el código; pruebas con mocks (`tests/test_p1_official_adapter.py`).
- **Pro (sin solución fiable):** no hay observación oficial de aplicación. Única opción: inferir «`resolved=True` ⇒ aplicado», que no es evidencia estructurada de la operación, exigiría ampliar el conjunto cerrado `APPLY_OPERATIONS` (decisión explícita) y no sirve para `not_resolved`. Capturar la salida del contenedor requeriría modificar el evaluador, fuera de alcance.

### Limitaciones pendientes
- Pro: la aplicación de sus 4 parches está acreditada mediante el log del contenedor (observación derivada, no emitida directamente por el evaluador; ver más abajo). La inferencia «`resolved=True` ⇒ aplicado» queda descartada: los 4 son `not_resolved`.
- Poly: resuelto: aplicación acreditada en las 4 condiciones tras el lanzador de compatibilidad (TI-007).

### Incidencia del entorno `.venv-polybench` y su solución (hecho verificado)
`.venv-polybench/pyvenv.cfg` apuntaba a `...\Programs\Python\Python311\python.exe` (3.11.9), que ya no existía (solo `Python314`), por lo que el intérprete del entorno no arrancaba. Solución (autorizada): reinstalar Python 3.11.9 por usuario en su ruta original con el instalador oficial de python.org (firma Authenticode válida, Python Software Foundation), sin PATH, sin lanzador `py`, sin tocar las dependencias ni los demás entornos:

```powershell
Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe' -OutFile $env:TEMP\py311-installer\python-3.11.9-amd64.exe
Get-AuthenticodeSignature $env:TEMP\py311-installer\python-3.11.9-amd64.exe   # Status: Valid
Start-Process $env:TEMP\py311-installer\python-3.11.9-amd64.exe -Wait -ArgumentList '/quiet','InstallAllUsers=0','PrependPath=0','Include_launcher=0','Include_test=0','Include_doc=0','Shortcuts=0','AssociateFiles=0',"TargetDir=$env:LOCALAPPDATA\Programs\Python\Python311"
```

Comprobación: `.venv-polybench\Scripts\python.exe --version` → 3.11.9; `import poly_bench_evaluation` y `from poly_bench_evaluation.run_evaluation import evaluate_predictions` funcionan (el paquete se resuelve a `external/SWE-PolyBench/src`); `.venv` (3.14.4) intacto. No se ejecutó ninguna evaluación. El instalador descargado se eliminó de `%TEMP%`.

### Estado actual y prototipo de captura para Pro (2026-11-27)

*[Parcialmente superado: «0 de 4 acreditados» en Poly se resolvió con el lanzador (TI-007).]*
**Hechos verificados.** *Poly:* ejecutado en las 4 condiciones: `patch_applied=False` y `generation=False` en todas (fallo del test patch del evaluador, TI-007) → `apply_undetermined`, 0 de 4 acreditados. *Pro:* los 4 parches son `not_resolved`; el evaluador (`swe_bench_pro_eval.py`) ejecuta `git apply -v` en el `entryscript` y su salida solo existe en el log del contenedor (`detach`, `remove=True`); las pruebas escriben en ficheros de `/workspace`, no en ese log.
**Prototipo (solo en el adaptador, sin tocar el evaluador).** Con `container_log_runner=p1_official_adapter.podman_cli` (opt-in; sin él, Pro sigue sin evidencia), un hilo sondea `podman ps/inspect/logs` mientras corre el runner, identifica el contenedor por el montaje de `/workspace` (su ruta contiene el `run_label` único de la condición) y conserva el log completo en `<work>/container_log.txt` (con `container_id` e `inspect`). `parse_git_apply_log` acredita aplicación solo si TODAS las secciones `diff --git` del parche constan como `Applied patch <fichero> cleanly.` y no hay ninguna línea `error:`; rechazo solo si hay un error de `git apply` y ninguna sección aplicada (`git apply` es atómico); en cualquier otro caso (log vacío, incompleto o ambiguo) `unknown` → `apply_undetermined`. Se exige además que el fichero montado `workspace/patch.diff` sea idéntico byte a byte al parche original (`container_patch_identical_to_original`).
**Resultado (c11 hybrid, ansible):** intento `c11hybrid_capture1/` (`-rc1`): log capturado y `applied=True`, pero la comprobación de identidad usaba `tfm_patch.diff`, copia del evaluador reescrita con CRLF (sha distinto) → se conservó `apply_undetermined` (comportamiento conservador correcto; error de diseño mío, corregido para usar `workspace/patch.diff`). Intento `c11hybrid_capture2/` (`-rc2`): identidad `True` (sha256 `8b4e4a77…` = original), log con `Checking patch lib/ansible/modules/network/icx/icx_linkagg.py...` y `Applied patch lib/ansible/modules/network/icx/icx_linkagg.py cleanly.`, sin líneas `error:` → `apply_status=applied`, `not_resolved`, evidencia suficiente. 22,5 s.
**Limitaciones / decisión pendiente.** (1) `functional.py` solo admite `git_apply` con `exit_code`; el log no da código de salida, por lo que la observación se registra como `operation=evaluator_report_field` con `result_field` booleano derivado de la salida de `git apply -v` del propio evaluador (la operación admisible más cercana; formalizarla exigiría ampliar `APPLY_OPERATIONS`, no hecho). (2) Depende de que Podman conserve el log mientras existe el contenedor; si no se captura, queda `unknown`. (3) Validado solo en 1 de 4 condiciones y sin tests propios; no se ha ejecutado en c10 ni en las otras de c11.

### Extensión a las 4 condiciones de Pro y tests (2026-11-27)
**Naturaleza de la evidencia (importante).** `p1_pro_container_log` es la fuente explícita. El campo `result_field` de `operation=evaluator_report_field` es un **booleano derivado por el adaptador del log del contenedor** (salida de `git apply -v` del `entryscript` oficial), **no un campo emitido directamente por el evaluador**; se usa esa operación porque `functional.py` solo admite `git_apply` con `exit_code` y no se ha modificado. La derivación es conservadora: aplicado solo si las secciones esperadas y las aplicadas coinciden por fichero y multiplicidad (`Counter`), sin ninguna línea `error:` y con el `workspace/patch.diff` montado idéntico byte a byte al original; rechazo solo con error de `git apply` y ninguna sección aplicada; todo lo demás (log vacío, parcial, ambiguo, otro parche, sin captura) queda `unknown` → `apply_undetermined`.
**Tests** (`tests/test_p1_official_adapter.py`, con mocks; 21 en total, 11 previos + 10 nuevos): interpretación del log (aplicado, rechazado, vacío, parcial, ruido); coincidencia por fichero y multiplicidad (secciones repetidas, mismo número con ficheros distintos, aplicaciones sobrantes, renombrados); línea `error:` con todo aplicado → ambiguo; contenedor identificado solo por el `run_label` (se ignora y no se lee el log de otras condiciones); extremo a extremo con fuente explícita y booleano derivado; rechazo; parche montado distinto (CRLF o ilegible) → `unknown`; fallos de captura (Podman ausente, sin contenedor, sin log) → `unknown` sin error; sin captura, Pro sigue sin evidencia.
**Resultados reales** (`pro3_capture/`, `-rc3`; más `c11hybrid_capture2/`): las 4 condiciones de Pro con `apply_status=applied`, `not_resolved`, evidencia suficiente, parche montado idéntico al original, 1 sección esperada y 1 aplicada, 0 líneas `error:`: c10 bm25 (qutebrowser `qutebrowser/config/qtargs.py`, 54,6 s), c11 bm25 (22,4 s), c11 semantic (19,2 s) y c11 hybrid (22,5 s; ansible `lib/ansible/modules/network/icx/icx_linkagg.py`). Logs completos en `<carpeta>/logs/pro/<run_label>/container_log.txt`.
**Limitaciones.** Depende de que Podman conserve el log mientras existe el contenedor (si no, `unknown`); las pruebas escriben en ficheros y no en ese log, por lo que los errores de pruebas no se confunden con los de `git apply`; formalizar la operación exigiría ampliar `APPLY_OPERATIONS` (no hecho).

## TI-007 — Incidencias de la primera evaluación funcional real del piloto (3B.2, 2026-11-26)

**Estado (2026-11-27):** Verified resuelto; PolyBench resuelto en el piloto (causa: error de Windows en `copy_file_to_container`; lanzador de compatibilidad integrado y 4 condiciones reevaluadas, ver «Reevaluación»); Pro resuelto con la captura del log del contenedor (TI-006).

### Hechos verificados
- **Verified (pytest-5809), 1.er intento:** error de infraestructura. `swebench.run_instance` falló con `UnicodeEncodeError` (cp1252, `│`) al escribir `test_output.txt`; las pruebas habían corrido (525 s). **Solución:** ejecutar con `PYTHONUTF8=1` (sin tocar código ni entorno). 2.º intento: `resolved` oficial, `patch_successfully_applied=True` → clasificado `resolved`/`applied` (evidencia oficial), 39 s (imagen ya en caché).
- **Poly (keras-18871), 1.er intento:** runner con código 1 durante la descarga de la imagen; sin stderr (el adaptador no lo conserva), causa no determinada. 2.º intento (con `PYTHONUTF8=1` y stderr capturado): el runner termina bien y el informe oficial trae `patch_applied=False`, `generation=False`; el log del evaluador dice `test patch apply error`, es decir, **falló la aplicación del test patch del propio evaluador, no la del parche del modelo**. El adaptador lo interpreta bien: `apply_status=unknown`, clasificación `apply_undetermined` (no `evaluator_apply_failed`); el `not_resolved` comunicado no es informativo sobre el parche. 28 s.
- **Mismo síntoma en el experimento principal:** `logs/polybench/keras-team__keras-19201/semantic/results/*_result.json` también tiene `patch_applied=false`, `generation=false` (leído, no modificado).
- **Pro (ansible), 1.er y único intento:** `not_resolved` oficial, `apply_undetermined` (40 s).
- **Aislamiento:** instantánea de `logs/`, `results/`, `src/`, `external/SWE-bench_Pro` y `external/SWE-PolyBench` antes/después de cada ejecución sin diferencias; HEAD y estado de `repos/` (pytest, keras, ansible) intactos.

### Pendiente / hipótesis (no verificadas)

*[Histórico superado: causa identificada y resuelta; ver «Causa identificada» y «Reevaluación de las 4 condiciones de Poly».]*
- Causa del `test patch apply error` en Poly (posible incompatibilidad Windows/Podman o de finales de línea; no investigada). Hasta resolverla, los resultados Poly de keras serían `apply_undetermined` y no informativos; no se ha comprobado con otra tarea Poly.
- La causa del fallo del 1.er intento de Poly (posiblemente la codificación o la descarga de la imagen) no está confirmada.
- Para ejecuciones futuras: lanzar con `PYTHONUTF8=1`.

### Investigación del `test patch apply error` de Poly (2026-11-26; solo lectura de logs y ficheros; sin ejecutar nada)

*[Histórico superado: sus hipótesis (CRLF, estado de `/testbed`) quedaron descartadas por la sonda del 2026-11-27.]*
**Hechos verificados:**
- El test patch del dataset (`dataset.csv` de la condición) es de 934 bytes, un solo fichero (`keras/saving/saving_api_test.py`), solo LF (0 CRLF); el fichero en el commit base `10252a9e…` tampoco tiene CRLF. `git apply --check` del test patch sobre ese fichero, extraído del commit base del repositorio local (copia temporal), **se aplica sin errores**, con y sin `--ignore-whitespace`. Descartados, por tanto, finales de línea y parche mal formado.
- En `docker_utils.apply_patch_to_container`, el test patch se copia con `put_archive` y se aplica con `git apply -v --ignore-whitespace --reject` y, si falla, con `patch --batch --fuzz=5 -p1 -f`; `run_evaluation` captura cualquier excepción y escribe solo `test patch apply error` (nivel DEBUG), sin la salida de `git apply`/`patch`. En el stderr guardado no aparece `Failed to copy file to container`, así que la copia al contenedor funcionó y el fallo está en la aplicación dentro del contenedor (workdir de la imagen: `/testbed`).
- La salida de esos comandos no se registra, de modo que **no se puede determinar la causa solo con los logs**.

**Hipótesis (no verificadas):** el estado de `/testbed` en la imagen (`polybench_python_keras-team__keras-18871`) difiere del commit base, o ya incluye los cambios de test.
**Siguiente paso posible (no ejecutado, requiere autorización):** una comprobación de solo lectura en la imagen, sin evaluación: `git -C /testbed rev-parse HEAD`, `git status --short` y `git apply --check` del test patch (con `podman run --rm --entrypoint ""`).
**Limitación:** sin esa comprobación no hay solución sencilla identificada; los resultados Poly de keras deben tratarse como `apply_undetermined` y no informativos. No se ha comprobado si afecta a otras tareas Poly (transformers-29675).

### Comprobación de solo lectura en la imagen de Poly (2026-11-26) — investigación cerrada

*[Histórico superado: la investigación se reabrió y la causa se identificó el 2026-11-27 («Causa identificada»).]*
Contenedor temporal (`podman run --rm --entrypoint ""`, test patch montado en solo lectura) sobre `polybench_python_keras-team__keras-18871`. **Hechos verificados:** `/testbed` está en `HEAD` = `10252a9e…` (el commit base; «Add a `force_download` arg to `get_file`»), estado limpio salvo un `Dockerfile` sin seguimiento; `git apply -v --ignore-whitespace --check` del test patch y `patch --dry-run --batch --fuzz=5 -p1 -f` **tienen éxito** (rc 0); `git` y `patch` existen; el usuario es `root`. Es decir, el contenido del test patch y el estado de la imagen **no** explican el fallo (hipótesis anterior descartada).
**Conclusión:** la causa debe estar en la mecánica del propio evaluador sobre Podman (copia con `put_archive`, `exec_run` o su código de salida a través de la API compatible con Docker), no observable con los logs actuales (no se registra la salida de `git apply`/`patch`). No hay solución inmediata y sencilla sin modificar el evaluador o abrir otra línea de investigación; **la limitación se mantiene**: los resultados Poly de keras son `apply_undetermined` y no informativos. Investigación cerrada. (El experimento principal presenta el mismo síntoma en `keras-19201`; no se ha investigado.)

### Causa identificada del `test patch apply error` de Poly (sonda diagnóstica, 2026-11-27)
**Causa (hecho verificado con la sonda `pilot_p1_runs/p1_functional_smoke/poly_probe/probe.py`, SDK de Docker sobre Podman, imagen local `polybench_python_keras-team__keras-18871`, contenedor temporal `p1probe_*` eliminado al terminar):** error del evaluador específico de Windows en `DockerManager.copy_file_to_container` (`external/SWE-PolyBench/src/poly_bench_evaluation/docker_utils.py`, líneas 180-217). El `finally` ejecuta `Path(tmp_file.name).unlink(missing_ok=True)` **dentro** del bloque `with tempfile.NamedTemporaryFile(..., delete=False)`, con el fichero aún abierto; en Windows eso lanza `PermissionError: [WinError 32] The process cannot access the file because it is being used by another process`. La excepción sale de `copy_file_to_container` **después** de un `put_archive` correcto (`resultado: True`, 10 240 bytes, destino `/testbed`) y **antes** de cualquier `exec_run`; `run_evaluation` la captura con `except Exception` y solo escribe `test patch apply error`, con `patch_applied=False` y `generation=False`. Por eso el stderr no mostraba `Failed to copy file to container` (la excepción está en el `finally`, no en el `except`), `git apply`/`patch` nunca se ejecutaban y el test patch se aplicaba bien a mano.
**Evidencia exacta:** `workdir=/testbed`; `put_archive -> True`; `EXCEPCION_copy_file_to_container: PermissionError [WinError 32] ...temp_<ts>_<tid>_patch_test.diff`. Continuando la sonda con el fichero ya copiado: `exec_run` devuelve códigos de salida enteros correctos (`sh -c 'exit 0'` -> 0, `exit 3` -> 3, `exit_code` nunca `None`; `exec_inspect` no necesario); `git apply -v --ignore-whitespace --reject` -> `exit_code 0`, `Applied patch keras/saving/saving_api_test.py cleanly.`; `git status --short` -> ` M keras/saving/saving_api_test.py` (`git diff --stat`: 4 inserciones, 2 borrados); `HEAD` `10252a9e…`. Hipótesis anteriores descartadas: codificación/CRLF, estado de `/testbed`, `exec_run`/código de salida sobre Podman.
**Alcance:** explica los 4 resultados de Poly del piloto (`keras-18871`, `transformers-29675`) y el mismo síntoma de `keras-19201` en el experimento principal; los resultados de PolyBench obtenidos en Windows con este evaluador no son informativos (no se ha revisado el experimento principal).
**[Implementada y validada: ver «Lanzador de compatibilidad…» y «Reevaluación…»] Solución mínima propuesta (histórico):** un lanzador específico del piloto (`runpy` sobre `polybench_runner.py`, sin editar el evaluador ni el runner del experimento principal) que sustituya en proceso `DockerManager.copy_file_to_container` por la misma lógica con el borrado del temporal **después** de cerrar el fichero (equivalente al comportamiento en Linux), con precedente en `run_with_windows_podman_compatibility` (Verified) y `ensure_local_workspace_lf` (Pro). Validación previa: control positivo con el parche de referencia del dataset (debería dar `resolved` y `patch_applied=True`) y después reevaluar las 4 condiciones de Poly. **Limitaciones:** modifica el entorno de ejecución del evaluador (no su lógica); hay que documentarlo; las pruebas de keras/transformers pueden tardar más que los ~25 s actuales.

### Lanzador de compatibilidad de PolyBench y control positivo (2026-11-27)
**Intervención exacta (solo piloto; nada del evaluador, del runner, de las dependencias ni del experimento principal se ha modificado).** `p1_polybench_launcher.py` (raíz): (1) importa `poly_bench_evaluation.docker_utils` y sustituye **en proceso** `DockerManager.copy_file_to_container` por `fixed_copy_file_to_container`: misma lógica que el original (mismo `assert`, mismo nombre temporal `temp_<ms>_<hilo>_<fichero>`, misma escritura en modo texto —en Windows `\n`→`\r\n`—, mismo `put_archive` del mismo tar, misma captura de excepciones y mismo mensaje `Failed to copy file to container: ...`) con **un único cambio**: el `unlink` del temporal pasa del `finally` interno (fichero aún abierto) a un `finally` externo, **tras cerrar** el fichero; (2) ejecuta sin modificarlo `src/downstream/polybench_runner.py` con `runpy` (`__main__`). `evaluate_predictions` usa `ThreadPool` (mismo proceso), por lo que la sustitución alcanza a todas las llamadas. El adaptador (`p1_official_adapter.py`) **no** lo usa todavía.
**Evidencia del fallo original (conservada):** `poly_probe/` (`probe_run1*`, `probe.log`, `probe_result.json`) y la prueba `test_original_raises_permission_error_on_windows_and_fixed_does_not`, que con `.venv-polybench` reproduce `PermissionError` en el método original y su ausencia en el corregido.
**Tests:** `tests/test_p1_polybench_launcher.py` (7; 5 con `.venv`, 7 con `.venv-polybench`): copia correcta y temporal borrado, conservación del modo texto, fallo de `put_archive` (devuelve `False`, registra el mensaje original y limpia), contenedor no creado (`AssertionError` como el original), error al escribir (se propaga y no deja temporales), `install()` solo sustituye ese método, `main` ejecuta el runner original con los mismos argumentos. Los 21 tests del adaptador siguen pasando.
**Control positivo (`poly_control/`, separado del piloto; no entra en sus estadísticas; el parche de referencia no se usa como contexto del modelo):** parche de referencia del dataset para `keras-team__keras-18871` (`gold.patch`, 6 342 bytes, 2 secciones `diff`), imagen local `polybench_python_keras-team__keras-18871`, evaluador oficial vía lanzador, `.venv-polybench`, `PYTHONUTF8=1`, ≈45 s, disco libre 7,09 GB (límite 3 GB). Resultado oficial: **`patch_applied=True`, `generation=True`, `resolved=True`**, `all_f2p_passed=True`, `no_p2p_failed=True`, `failed_tests=[]`, 14 pruebas pasadas (`keras/saving/saving_api_test.py`: `SaveModelTests`, `LoadModelTests`, `LoadWeightsTests`, `SaveModelTestsWarning`); sin `test patch apply error`. Informe: `poly_control/work/results/keras-team__keras-18871_result.json`; salidas: `stdout.txt`, `stderr.txt`.
**Conclusión:** la causa identificada queda confirmada y la intervención de compatibilidad produce una evaluación funcional válida de PolyBench. **[Superado: integrado en el adaptador y 4 condiciones reevaluadas] Pendiente de autorización (histórico):** integrar el lanzador en el adaptador del piloto y reevaluar las 4 condiciones de Poly (hoy `apply_undetermined`); el experimento principal tiene el mismo defecto en sus resultados de PolyBench (no revisado, fuera de alcance).

### Reevaluación de las 4 condiciones de Poly con el lanzador integrado (2026-11-27)
`p1_official_adapter.py` lanza `p1_polybench_launcher.py` solo para Poly (`POLY_LAUNCHER`; Verified y Pro no lo usan; el adaptador sigue sin modificar el evaluador ni el runner). Test de integración: Poly usa el lanzador con `.venv-polybench`, el lanzador ejecuta exactamente `src/downstream/polybench_runner.py`, Pro no lo usa. Tests: adaptador 24, lanzador 7. **Resultados** (`poly4_launcher/`, `-rp1`; mismos parches e imágenes locales; 7,13 GB libres): `patch_applied=True`, `generation=True` y `with_logs=True` en las 4; todas `not_resolved` con fallo real de pruebas (keras-18871 ×3: `test_h5_deprecation_warning`, 13 pasadas; transformers-29675: `test_bad_generation_config_fail_early`), P2P sin fallos; clasificación `not_resolved` con aplicación acreditada (criterio conservador sin cambios). El control positivo (parche de referencia, `poly_control/`) queda separado de las estadísticas del piloto. **Estado:** incidencia resuelta para el piloto; el experimento principal conserva el defecto en sus resultados de PolyBench (no revisado, fuera de alcance).

## TI-008 — Caídas de Podman durante la evaluación funcional de las 16 condiciones restantes (2026-11-27)

**Hechos verificados:**
- Primer lanzamiento con el Python del sistema: `No module named 'docker'` en las 16 condiciones (error de lanzamiento, resuelto usando `.venv`).
- Con la VPN activa, varias descargas de imágenes SWE-bench fallaron (`No se pudo descargar la imagen`, 95–140 s); tras quitar la VPN, los fallos de descarga siguieron en parte porque Podman ya estaba caído.
- Podman se cayó tres veces (`unable to connect to Podman socket: ssh: handshake failed: EOF`; `podman machine start` inicialmente fallaba con `getpwnam(root) failed` / `E_FAIL`). Se recuperó tres veces con `wsl --terminate podman-machine-default; wsl --shutdown; podman machine start`. La máquina, las imágenes y los volúmenes no se tocaron.
- Cada caída ocurrió tras evaluar entre 2 y 4 condiciones consecutivas, con las imágenes grandes de SWE-bench. RAM libre medida: 11,5 GB (antes del tercer intento), 7,4 GB tras la última condición (31,6 GB totales).

**Hipótesis (no confirmada):** falta de memoria disponible para la máquina de WSL/Podman. No se ha medido el consumo de la VM ni se ha cambiado la configuración de WSL; la VPN pudo contribuir a los fallos de descarga.

*[Superado: las 19 condiciones tienen resultado oficial.]* **Impacto:** 9 de las 19 condiciones aplicables siguen sin resultado oficial (ver `docs/experiment-log.md`). Se registran como errores de infraestructura, no como fallos del modelo ni como `not_resolved`.

*[Superado: los 9 pendientes se completaron.]* **Limitación y siguiente paso posible (requiere autorización):** reintentar los 9 pendientes tras recuperar Podman y, si se repite, ejecutar menos condiciones por lanzamiento. Para ejecuciones sin supervisión conviene el control de `podman info` entre condiciones que ya incluye `run_remaining12_retry3.py`.

**Actualización TI-008 (2026-11-27, tarde):**
- **Hecho verificado:** `C:` llegó a 0,7 GB libres y `podman machine start` falló con `E_FAIL` mientras el disco estaba lleno; con espacio libre (12,9 GB) Podman arrancó y se mantuvo operativo durante las 5 condiciones siguientes (sin caídas, RAM libre 13 GB). La hipótesis de memoria queda debilitada; el disco lleno es la explicación más compatible, aún sin confirmar como causa única de las caídas anteriores.
- **Espacio recuperado** (solo temporales de usuario sin `Temp\claude`, caché de pip y de npm): ≈7,3 GB. No se borraron imágenes, contenedores, OneDrive ni ficheros de proyectos; no se compactó `ext4.vhdx` (≈40 GB).
- **Imágenes (hecho):** exclusivas de condiciones ya evaluadas: `scikit-learn-13439`, `pytest-5809`, `xarray-6992`, `matplotlib-24177` (18,75 GB). Faltan por descargar: `sympy-19637` (c06), `transformers-29675` (c07), `qutebrowser` (c10). Borrar imágenes libera espacio dentro del disco virtual (reutilizable por Podman) pero no en `C:` sin compactar.
- *[Superado: c05 resuelta, ver «Resolución de c05».]* **Nuevo incidente:** c05 (Verified, `matplotlib-24627`) falla dos veces con `500 ... mounting storage for container ...`. Hipótesis (no verificada): capa de la imagen dañada tras el disco lleno (`podman system df` ya fallaba por una capa inexistente). Pendiente de autorización; no se ha investigado ni modificado la imagen.

**Actualización TI-008 (2026-11-27, noche):** con 12,8 GB libres y Podman estable, c06 (Verified) y c10 (Pro) se evaluaron sin incidencias de infraestructura; las descargas de imágenes funcionaron sin VPN. c07 (Poly, `transformers-29675`) falló con `RemoteDisconnected` de la API Docker (94 s) tras descargarse la imagen (≈2,7 GB); Podman siguió operativo después. Hipótesis (no verificada): desconexión del proxy de la API Docker durante la descarga/arranque de una imagen grande. Pendientes: c05 (almacenamiento de Podman) y c07; no se han reintentado ni investigado.

*[Hipótesis superada por «Resolución de c05»: la causa estaba en las capas de la imagen almacenada.]* **Diagnóstico de solo lectura de c05 (TI-008, 2026-11-27):** **Hechos verificados:** la imagen `matplotlib-24627` está íntegra a nivel de capas (10 capas, todas con su `diff`; el almacenamiento tiene 155 entradas en `overlay` y solo `tempdirs` carece de `diff`, que no es una capa). Existe un contenedor huérfano `49644e78ae58` (del primer intento c05, sufijo `-r3`, cuando Podman cayó con el disco lleno) cuya configuración está corrupta (bytes nulos: `expect { or n, but found \x00`) y cuya capa `0e290bef…/diff` no existe; ese contenedor es el que hace fallar `podman system df`. **Hipótesis (no verificada):** ese contenedor huérfano corrupto impide montar el almacenamiento de contenedores nuevos de la misma imagen (`mounting storage for container …`). **Posible solución, no aplicada:** eliminar solo ese contenedor huérfano (`podman rm -f 49644e78ae58`); no implica borrar imágenes ni volver a descargar, pero es un borrado de contenedor y requiere autorización. c07 se resolvió en el reintento (ver `experiment-log.md`); su fallo previo era `RemoteDisconnected` aislado.

*[Superado por «Resolución de c05».]* **Resultado del reintento de c05 (TI-008, 2026-11-27):** tras eliminar el contenedor huérfano corrupto `49644e78ae58`, `podman system df` vuelve a funcionar, pero c05 falla igual: `mounting storage for container ...: can't stat (or find?) lower layer "/home/user/.loc...`. **Corrección de la hipótesis anterior:** el contenedor huérfano no era la causa. **Hipótesis actual (no verificada):** falta una capa de solo lectura (`lower`) de la imagen `matplotlib-24627`, dañada o incompleta por el disco lleno; la comprobación previa solo verificó que las carpetas `diff` existían, no las capas inferiores efectivas. **Solución probable, no aplicada (requiere autorización):** volver a descargar la imagen (`podman rmi` + pull, ≈7,3 GB, caben con 7,6 GB libres solo tras liberar la imagen anterior). c05 permanece como resultado no concluyente por infraestructura, no contabilizado como fallo del modelo.

**Resolución de c05 (TI-008, 2026-11-27):** eliminar (sin `-f`) y volver a descargar `matplotlib-24627` resolvió el error `mounting storage ... lower layer`: misma identidad (id `576160b02ee5…`, digest `sha256:526b4c5c…d6d8`) y c05 se evaluó (`resolved`, 114,6 s). **Hecho verificado:** la causa estaba en las capas de la imagen almacenada, no en el contenedor huérfano (eliminado antes sin efecto). **Hipótesis (no confirmada):** capa dañada por el disco lleno. Incidente cerrado para c05; las 19 condiciones aplicables tienen resultado oficial.

## TI-009 — Respuestas vacías, `function_call` y `MAX_TOKENS` de Gemini en la ampliación (2026-11-28)

**Hechos verificados:** en las 114 generaciones de la ampliación hubo 14 `empty_response` (12,3 %) y 4 `finish_reason=MAX_TOKENS` (3,5 %), frente a 1/36 y 0/36 en el piloto; el SDK avisó de partes `function_call` (la petición no declara `tools`) y `response.text` devuelve `None` si no hay partes de texto. Razonamiento 0 tokens; misma `model_version`, cliente y parámetros que el piloto. Las 3 primeras condiciones detuvieron el lanzador (criterio de prueba demasiado estricto) y no tienen partes registradas ni recuperables sin repetir la llamada; desde la corrección, `generation.json` incluye `response_parts` (111 de 114). **Tratamiento:** conservadas como `model_output_error`, sin repetir ni excluir. **Limitación/hipótesis (no verificada):** comportamiento del modelo o cambio del servicio con el mismo nombre de versión. Diagnóstico y correcciones: `docs/extension-pilot-p1.md`; cifras: `docs/experiment-log.md`.

**Actualización TI-008 (2026-11-28, madrugada):** el lanzador de evaluación de la ampliación se detuvo tras 2 condiciones porque Podman dejó de responder (`Cannot connect to Podman`). Según el usuario, Podman 6.0.2 avisaba de incompatibilidad con WSL 2.7.3.0; se actualizó **WSL a 3.0.5.0** (kernel 6.18.58.1-1; Podman sin cambios) y tras reiniciar WSL y Podman todo responde. **Hecho verificado:** la versión nueva está instalada y Podman responde; **no demostrado:** que la incompatibilidad fuera la causa de esta ni de las caídas anteriores (en las que WSL era 2.7.3.0). Cambio registrado en `docs/reproducibility-pilot-p1.md`; correcciones del lanzador en `docs/extension-pilot-p1.md`, apartado 8.

## TI-010 — Los contenedores dejaron de arrancar tras actualizar WSL a 3.0.5.0: controlador `pids` de cgroups (2026-11-28)

**Hechos verificados.** Tras actualizar WSL a 3.0.5.0 (kernel 6.18.58.1) ningún contenedor arrancaba (tampoco `quay.io/podman/hello`): `crun: controller 'pids' is not available … OCI runtime error`. Podman rootless en cgroup v2 informaba `controllers=[]`; en la VM, el cgroup raíz tiene `pids` pero su `cgroup.subtree_control` está vacío y la sesión cuelga de `/non-systemd/…`; `delegate.conf` y `Delegate=yes` ya existían (la delegación estándar de systemd no era el problema). Antes de la actualización (kernel 6.6.114.1) todos los contenedores arrancaban (Astropy se evaluó antes). Consecuencias en el lanzador: Keras-19201 (PolyBench) dejó un contenedor `created` con ese error en el intento 1 y los intentos 2 y 3 fallaron con `409 Conflict` (nombre de contenedor ya en uso); Astropy dejó un contenedor `exited` residual que impedía `podman rmi` (rc 2).
**Causa inmediata demostrada:** `podman run --rm --pids-limit 0 quay.io/podman/hello` arrancaba y el valor por defecto (límite de procesos de Podman) no; **no demostrado** que la actualización de WSL sea la única causa (solo la coincidencia temporal y de versión).
**Solución aplicada (autorizada):** (1) eliminados solo los dos contenedores residuales (`48a6fb8eb462`, `d15081dfeee1`) con `podman rm` sin `-f`; (2) en la VM, `~/.config/containers/containers.conf` con `[containers]` y `pids_limit = 0`; (3) reinicio de la máquina (`wsl --terminate podman-machine-default; podman machine start`) para que el servicio (API compatible con Docker, la de los evaluadores) cargue la configuración. Verificado: `docker.from_env().containers.run('quay.io/podman/hello', remove=True)` y `podman run --rm` arrancan. No se desactivaron los cgroups.
**Reversión:** `podman machine ssh "rm ~/.config/containers/containers.conf"` y reiniciar la máquina. **Efecto sobre el experimento:** desde este cambio los contenedores de evaluación no tienen límite de procesos (por defecto Podman aplica uno); no altera parámetros experimentales ni resultados anteriores, pero las evaluaciones posteriores se ejecutan con esa configuración.

## TI-011 — Impacto del fallo de PolyBench (TI-007) sobre el experimento principal y reevaluación de `keras-19201`/semantic (2026-11-28)

**Hechos verificados.** El defecto de `DockerManager.copy_file_to_container` en Windows (TI-007) solo pudo afectar al experimento principal en las condiciones que llegaron al evaluador de PolyBench. De las 150 condiciones, la única es `keras-team__keras-19201`/semantic (las demás de PolyBench son `invalid_patch` y no se evaluaron). Su informe original (`logs/polybench/…/keras-team__keras-19201_result.json`) tiene `patch_applied=false` y `generation=false`; el pipeline lo convirtió en `not_resolved` porque solo lee `resolved` (`evaluation.py:405`).
**Reevaluación aislada (autorizada; una ejecución, mismo parche, lanzador de compatibilidad de P1, directorio nuevo).** `patch_applied=false`, `generation=true`, `resolved=false`: el test patch se aplica y el evaluador rechaza el **parche del modelo** (`patch apply error`). Hashes y evidencia: `docs/downstream-patch-diagnostics.md` §16.5 y `reproducibility/original-audit/`.
**Hipótesis (respaldada por evidencias, no demostrada como causa):** el parche del modelo repite en `distribution_lib_test.py` el mismo cambio que el test patch, que se aplica antes; coincide con las 3 condiciones de P1 de esta tarea. No se conserva la salida literal de git/patch del evaluador.
**Impacto en las cifras originales:** ninguno (2 `resolved`, 7 `not_resolved`, 141 `invalid_patch`); cambia la interpretación de 1 de los 7: es una condición localmente aplicable que el evaluador oficial rechaza, no un parche aplicado que falla los tests. El resultado histórico (`results/`, `logs/`) no se ha modificado.

## TI-012 — Imágenes de Poly y Pro: descargas por el SDK de Docker sin error visible; `OpenLibrary-910b0857` no se puede desempaquetar en Podman rootless (2026-11-28)

**Hechos verificados.** La condición `c15-f0faed4d-bm25-E1` (ronda 30, SWE-bench Pro) falló tres veces seguidas (`Failed to pull or find image locally … 404`, `Evaluation … returned None`), sin que se ejecutara ningún test. El evaluador descarga la imagen con el SDK de Docker sobre la API de Podman y `docker-py` consume el stream de la descarga sin comprobar sus errores (`for _ in pull_log: pass`), de modo que el error real se perdía y solo aparecía el 404 posterior de `images.get`. Verified no tenía el problema porque el adaptador precarga la imagen con la CLI (`ensure_podman_image`; precedente en TI-001).
**Corrección aplicada (solo lanzador `pilot_p1/run_extension_eval.py` y sus tests; evaluadores, parches y protocolo intactos).** Antes de evaluar una tarea de Poly o Pro cuya imagen no está en Podman, el lanzador ejecuta `podman pull` por la CLI (referencia de Poly de `image_plan`; la de Pro con la misma función `get_dockerhub_image_uri` del evaluador, truncado a 128 caracteres), con hasta 3 intentos y esperas de 30 y 90 s, comprobación de espacio antes de cada intento, la salida real de cada intento guardada en `pull_<tarea>__pNN.txt` y un evento `image_pull` con el código y el último mensaje de error. La imagen descargada se registra en `image_registry.json` (id y digests) justo después del `pull`, de modo que `--remove-downloaded` la elimina con las mismas garantías (solo las del lanzador, `podman rmi` sin `-f`, imágenes preexistentes protegidas). Si se agotan los intentos, el lanzador se detiene (salida 3) sin consumir intentos de evaluación. Tests: 32 en `tests/test_p1_extension_eval.py` (7 nuevos), todos correctos.
**Causa real descubierta con la precarga (3 de 3 intentos idénticos).** `podman pull` falla al desempaquetar la capa `sha256:75e861f4…` de la imagen: `potentially insufficient UIDs or GIDs available in user namespace (requested 120012366:120012366 for /app/node_modules/hpack.js/.npmignore)`. La VM de Podman es rootless y `/etc/subuid` y `/etc/subgid` concedían a `user` solo 1 000 000 de identificadores (`524288:1000000`); la imagen contiene ficheros con un UID de 120 012 366. Es un límite de configuración de la máquina, no un fallo de red ni de espacio (C: 5,5 GB libres; el tag existe en Docker Hub, 952 MB, linux/amd64). Las demás imágenes de Pro descargadas hasta ahora (ansible, qutebrowser y `openlibrary-e1e5…`) no tienen identificadores fuera de ese rango.
**Estado (pendiente de autorización).** No se ha cambiado la configuración de la VM. Opciones: (1) ampliar el rango en `/etc/subuid` y `/etc/subgid` de la VM (necesita `sudo` en la VM, `podman system migrate` y reiniciar la máquina; conserva la propiedad de los ficheros); (2) `ignore_chown_errors = "true"` en `~/.config/containers/storage.conf` de la VM (sin `sudo`; los ficheros con identificadores no mapeables quedan con otro propietario). Afecta a otras tareas pendientes de Pro solo si sus imágenes contienen identificadores igualmente altos (no comprobado; se verá al precargarlas).
**Resolución (autorizada, 2026-11-28).** En la VM se amplió el rango de `user` en `/etc/subuid` y `/etc/subgid` conservando su inicio: `524288:1000000` → `524288:4294443007` (hasta el UID 4 294 967 294; no hay otras entradas que solapar). Un primer ajuste a `524288:200000000` no bastó: el segundo intento falló con otro fichero de la misma capa con UID 1 516 583 083 (error real registrado en `pull_*__p03.txt`), así que se llevó al máximo de 32 bits para no repetir el problema con otros ficheros. Se ejecutó `podman system migrate` y se reinició la máquina (`wsl --terminate podman-machine-default; podman machine start`). **Copia y reversión:** `/etc/subuid.bak-ti012` y `/etc/subgid.bak-ti012` en la VM; `podman machine ssh "sudo cp /etc/subuid.bak-ti012 /etc/subuid; sudo cp /etc/subgid.bak-ti012 /etc/subgid; podman system migrate"` y reiniciar la máquina. **Verificado:** las 20 imágenes existentes siguen con los mismos IDs (`_logs/ti012_antes/imagenes_antes.txt` frente a `imagenes_despues*.txt`); `podman run` y el SDK de Docker arrancan contenedores; `pids_limit = 0` (TI-010) sigue en `containers.conf`; no se recreó la VM, no se pasó a rootful, no se usó `ignore_chown_errors` y no se eliminó ninguna imagen. **Comprobación real:** con la precarga del lanzador, `c15` descarga la imagen (registrada con id y digests, sin eliminar) y se evalúan sus 3 condiciones: bm25 `not_resolved` (aplicado), semantic `not_resolved` (aplicado) y hybrid `apply_undetermined` (indeterminado por criterio del lanzador: la aplicación no está acreditada; no es un fallo de la descarga). Los intentos fallidos de c15 (3 de evaluación y 6 de descarga) se conservan.

## TI-013 — C: agotado durante la descarga de `langchain-5609` (VM en solo lectura) y limpieza selectiva de imágenes (2026-11-28)

**Hechos verificados.** Durante la precarga de `ghcr.io/timesler/swe-polybench.eval.x86_64.langchain-ai__langchain-5609` (intento 1: `rc=125` a los 204 s) se agotó el espacio de `C:` y la VM de Podman quedó en solo lectura; el lanzador se detuvo («espacio insuficiente en C: antes de descargar la imagen»; ronda 50; 9 tareas y 20 condiciones clasificadas en ese lanzamiento: 11 `not_resolved`, 9 `resolved`). Se liberaron 4,5 GB en Windows y se reinició WSL. Estado comprobado después: `/` de la VM es ext4 `rw` (`errors=remount-ro`), con recuperación del diario completada («11 orphan inodes deleted») y sin más errores de ext4; la escritura funciona; 909 GB libres dentro de la VM; `podman system df -v` responde, sin contenedores ni volúmenes residuales; el SDK de Docker responde (`ping` True). Se paró a mano un `podman system check` (solo lectura) que tardaba demasiado; no se aplicó ninguna reparación.
**Causa no demostrada.** El lanzador estimaba 4,4 GB disponibles (hueco interno de la VM 2,74 GB + `C:` libre 4,7 GB − margen de 3 GB) para una descarga de tamaño desconocido, y el disco virtual (`ext4.vhdx`, 52,2 GiB, no se reduce solo) creció hasta llenar `C:`; no se ha medido el tamaño de esa imagen ni cuánto creció el disco virtual.
**Limpieza selectiva (autorizada).** Se eliminaron exclusivamente las 9 imágenes de SWE-bench Verified, ninguna necesaria para las 17 condiciones pendientes (todas de la ronda 50: Poly `langchain-5609`, `keras-19863`, `transformers-26752`, `yt-dlp-9862`; Pro `ansible-8127…`, `qutebrowser-473a…`, `qutebrowser-3fd8…`): matplotlib-24627 y -24177, xarray-6992, scikit-learn-14087 y -13439, sympy-17655 y -19637, pytest-5809 y requests-5414. Sin `-f` ni `prune`, `rc=0`. Antes se guardaron sus referencias, IDs, digests y tamaños en `pilot_p1_runs/p1_extension_functional/_logs/ti013_verified_antes_de_eliminar.json` (salida de `rmi` en `ti013_rmi_salida.txt`). Evidencia comprobada: las 3 tareas de Verified que están en la ampliación (`scikit-learn-14087`, `sympy-17655`, `requests-5414`) tienen sus 3 condiciones clasificadas y guardadas (37 registros clasificados en disco en total); las otras 6 son del experimento original o de la muestra de 12 tareas del piloto (resultados en `logs/`, `reproducibility/pilot-p1/definitive-results.csv` y `reproducibility/original-audit/`). No se tocaron las imágenes del Nivel 2 (Poly: keras-19201 y -18871, transformers-29675, langchain-4646; Pro: openlibrary-e1e5, qutebrowser-16de, ansible-7e1a y -39bd) ni `hello`. Eran imágenes preexistentes, no del registro del lanzador (`image_registry.json` no cambia).
**Efecto.** Quedan 9 imágenes locales. El hueco interno reutilizable de la VM pasa a 28,65 GB; `C:` no recupera espacio porque el disco virtual no se compacta (no se ha compactado). Reproducibilidad: las referencias, IDs y digests están en el fichero anterior; las imágenes se pueden volver a descargar por su etiqueta (`:latest` es mutable: el digest registrado es el de referencia).
**Pendiente.** Tras la limpieza `C:` tiene 1,5 GB libres (4,3 GB antes; el disco virtual no ha crecido, 52,2 GiB, así que el consumo es ajeno a Podman). El lanzador exige ≥ 3 GB libres en `C:` (`MIN_FREE_GB`) y se detendría; hay que liberar al menos 1,5 GB más en Windows antes de reanudar.
**Cierre de TI-013 (2026-11-28).** Al terminar las 73 condiciones se eliminó la imagen sobrante de `langchain-5609` (10,4 GB; id `d8bdb57e94db`, digest `sha256:9a50d3a9…`) con el propio lanzador (`--remove-downloaded`, `rc=0`) tras comprobar que sus 3 condiciones estaban clasificadas con evidencia y sin pendientes. Causa de que siguiera allí: el lanzador solo eliminaba las imágenes **nuevas** de la tarea (diferencia antes/después), y esta se había descargado en un lanzamiento anterior, de modo que solo se quitó la etiqueta `polybench_python_…`; la limpieza de «restos de un lanzamiento anterior» del siguiente arranque la retiró (sin cambiar código). Registro de imágenes final: 28 entradas, 28 eliminadas. Nivel 2 y `hello` intactos en ese momento (el Nivel 2 se eliminó después; ver más abajo); disco virtual sin compactar. Resumen de todas las incidencias del cierre: `docs/extension-pilot-p1.md` §9.5.

**Eliminación del Nivel 2 (autorizada, 2026-11-28).** Con las 73 condiciones evaluadas y auditadas y 0 pendientes, se eliminaron las 7 imágenes que quedaban (10 referencias; `rc=0`, sin `-f` ni `prune`): `keras-19201`
(`f6e45b929674`), `keras-18871` (`78f3017545b7`), `transformers-29675` (`91f9595d5cb3`), `openlibrary-e1e5…` (`abce418500de`), `qutebrowser-16de…` (`0cd90e9be979`), `ansible-7e1a…` (`bd4a25526434`) y
`ansible-39bd…` (`319d95544bde`); se conserva `quay.io/podman/hello`. Comprobado antes: ninguna condición pendiente y resultados conservados: `keras-19201` (3 condiciones de la ampliación y la del experimento original), `ansible-39bd` (2 de la ampliación),
`keras-18871`, `transformers-29675`, `qutebrowser-16de` y `ansible-7e1a` (muestra original del piloto; `definitive-results.csv`), y `openlibrary-e1e5…` (sin condiciones aplicables en P1; su resultado es el del experimento original, con logs en
`reproducibility/original-audit/logs-originales/`). IDs completos, digests, tamaños y verificación: `pilot_p1_runs/p1_extension_functional/_logs/ti013_nivel2_antes_de_eliminar.json` (salida de `rmi` en `ti013_nivel2_rmi_salida.txt`; copias en
`reproducibility/pilot-p1-extension/functional/_logs/`). **Espacio:** dentro de la VM, usado 21,27 → 4,00 GiB (**17,27 GiB liberados**), hueco reutilizable 30,95 → 48,22 GiB; en Windows, `C:` libre 4,41 → 4,41 GiB (el disco virtual, 52,22 GiB, no se compactó
y no devuelve espacio al sistema). Las imágenes se pueden volver a descargar por su etiqueta; los digests registrados son la referencia.
