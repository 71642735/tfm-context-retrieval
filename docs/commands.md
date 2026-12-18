$env:PYTHONPATH = "$PWD\external\ContextBench;$PWD"
python run_semantic_retrieval.py astropy\_\_astropy-12907

Para volver al entorno original del TFM, copia y ejecuta estas tres líneas en PowerShell:
deactivate
cd <ruta-del-proyecto>\tfm-context-retrieval
.\.venv\Scripts\Activate.ps1

Y para volver al entorno de reproducibilidad:
deactivate
cd <ruta-del-proyecto>\tfm-reproducibilidad
.\.venv\Scripts\Activate.ps1

Análisis estadístico pareado de la recuperación (desde la raíz del proyecto, con el entorno original activado; solo lee results/final_retrieval_results.csv):
python -m src.evaluation.statistical_analysis
python -m src.evaluation.statistical_analysis --output-dir $env:TEMP\stats_check
python -m unittest tests.test_statistical_analysis
La segunda orden escribe en otro directorio para comparar ejecuciones sin tocar results/tables/.

Análisis pareado de la evaluación downstream (McNemar exacto; solo lee resultados existentes y escribe results/tables/downstream-*; no toca el análisis de recuperación):
python -m src.evaluation.downstream_paired_analysis
python -m unittest tests.test_downstream_paired_analysis

Diagnóstico descriptivo de SEARCH/REPLACE (solo lectura; escribe results/tables/p1-diagnosis-*; necesita pilot_p1_runs/ y la caché local de Hugging Face, sin red):
python -m src.evaluation.search_replace_diagnosis
python -m unittest tests.test_search_replace_diagnosis
python -m src.evaluation.review_dossiers --out <directorio>      (dossiers por tarea para la revisión individual; regenerables)
python -m unittest tests.test_review_dossiers

Piloto P1, fase 3B.2 (adaptador del evaluador oficial; solo pruebas con mocks, no ejecuta evaluaciones ni red; entorno original activado):
python -m unittest tests.test_p1_official_adapter
python -m unittest discover -s pilot_p1/tests -t .

Piloto P1, evaluación funcional real de las 19 condiciones aplicables (desde la raíz; requiere Podman operativo, `.venv` y `PYTHONUTF8=1`; los detalles, tiempos y resultados están en `docs/experiment-log.md`):
$env:PYTHONUTF8='1'; .\.venv\Scripts\python.exe pilot_p1_runs/p1_functional_smoke/run_smoke.py
$env:PYTHONUTF8='1'; .\.venv\Scripts\python.exe pilot_p1_runs/p1_functional_smoke/run_remaining5_retry5.py
Los demás drivers de `pilot_p1_runs/p1_functional_smoke/` (`run_retry1.py`, `run_remaining16*.py`, `run_remaining12_retry3.py`, `run_remaining4_retry6.py`, `run_c07_retry7.py`, `run_c05_retry8.py`, `run_c05_retry9.py`) siguen el mismo patrón (una condición o un bloque, sufijo `-rN` en `run_label`, salida en su propia carpeta; los intentos anteriores no se sobrescriben). Resultados: un `<condición>.json` por condición dentro de cada carpeta, con `logs/` (informes oficiales) y `runner_<condición>.txt` (salida de los runners de Poly y Pro).
Para acreditar la aplicación en Pro (captura del log del contenedor, opt-in): `OfficialAdapter(..., container_log_runner=p1_official_adapter.podman_cli)`; drivers `run_c11hybrid_capture2.py` y `run_pro3_capture.py` en `pilot_p1_runs/p1_functional_smoke/` (resultados y logs en `c11hybrid_capture2/`, `pro3_capture/`, `logs/pro/<run_label>/container_log.txt`). Tests del adaptador (21): `python -m unittest tests.test_p1_official_adapter`.
Recuperación de Podman cuando la máquina no responde (no borra la máquina, las imágenes ni los volúmenes; comprobar antes que `C:` tiene espacio libre):
wsl --terminate podman-machine-default; wsl --shutdown; podman machine start; podman info
PolyBench del piloto (lanzador de compatibilidad para el defecto de Windows de `copy_file_to_container`, TI-007; el adaptador lo usa solo para Poly):
$env:PYTHONUTF8='1'; .\.venv\Scripts\python.exe pilot_p1_runs/p1_functional_smoke/run_poly4_launcher.py
python -m unittest tests.test_p1_official_adapter   # 24, con .venv
.\.venv-polybench\Scripts\python.exe -m unittest tests.test_p1_polybench_launcher   # 7 (con .venv: 5 y 2 omitidos)
Control positivo, separado de las estadísticas (parche de referencia, no del modelo): `.\.venv-polybench\Scripts\python.exe -X utf8 p1_polybench_launcher.py --instance-id keras-team__keras-18871 --patch-path pilot_p1_runs/p1_functional_smoke/poly_control/gold.patch --work-dir pilot_p1_runs/p1_functional_smoke/poly_control/work`. Resultados en `poly4_launcher/` (piloto), `poly_control/` (control) y `poly_probe/` (sonda diagnóstica del fallo original).
Nota: al ejecutarse, el evaluador de PolyBench escribe sus logs en `run_logs_python/` (raíz del proyecto, no versionada); tras cada ejecución del piloto moverlos a `pilot_p1_runs/p1_functional_smoke/poly_evaluator_run_logs/` (ver `ORIGEN.txt`).
Reproducibilidad del piloto P1 (guía completa y limitaciones en `docs/reproducibility-pilot-p1.md`; dependencias en `reproducibility/pilot-p1/`):
python -m pilot_p1.run_generation check   # solo lectura, sin API: reproduce el manifiesto de la ejecución conservada
python -m pilot_p1.final_table --csv reproducibility/pilot-p1/definitive-results.csv --check-doc docs/experiment-log.md   # reconstruye la tabla definitiva
python -m unittest tests.test_p1_official_adapter tests.test_p1_final_table tests.test_p1_run_generation   # el lanzador de PolyBench: con .venv-polybench, tests.test_p1_polybench_launcher
Los tests antiguos de `pilot_p1/tests` (protocolo de 72 condiciones O1/E1) fallan por diseño frente al orquestador E1-solo; ver el apartado 11 de ese documento.
Ampliación del piloto P1 a 50 tareas (protocolo, orden, regla de parada e imágenes en `docs/extension-pilot-p1.md`; sin API salvo `generate`):
python -m pilot_p1.select_tasks --extension-check   # rondas anidadas 20/30/50 y 38 tareas nuevas; `--check` sigue verificando las 12 originales
python -m pilot_p1.run_generation check --sample extension   # reproduce la huella esperada del manifiesto de las 114 condiciones
python -m pilot_p1.replay_validation --out-dir pilot_p1_runs/p1_run_validation_replay   # rehace conversión y filtro G de las 36 respuestas conservadas (0 llamadas a la API)
python -m pilot_p1.image_plan --local   # plan de imágenes en el orden de evaluación (solo lectura de `podman images`)
python -m pilot_p1.final_table --sample pooled --by-round   # original, ampliación y agrupado, separados (la ampliación aún no tiene run)

Generación autónoma y reanudable de la ampliación (114 condiciones; definir antes `GEMINI_API_KEY` o `GOOGLE_API_KEY` en la sesión; ver `docs/extension-pilot-p1.md`, apartado 7):
python -B -X utf8 -m pilot_p1.run_extension
python -B -X utf8 -m pilot_p1.final_table --sample pooled --applicability --by-round   # tablas de aplicabilidad (tras la generación y el filtro G)

Evaluación funcional autónoma y reanudable de las 54 condiciones aplicables de la ampliación (ver `docs/extension-pilot-p1.md`, apartado 8):
python -B -X utf8 -m pilot_p1.run_extension_eval --dry-run   # solo informa de pendientes, espacio y Podman
python -B -X utf8 -m pilot_p1.run_extension_eval --remove-downloaded   # ejecucion completa; elimina solo las imagenes que descarga el propio lanzador


## Comandos de los resultados finales (referencia)

Esta sección enumera los comandos que producen los resultados finales y los clasifica según lo que necesitan. Se han redactado leyendo los scripts; **no se han ejecutado al prepararla**. Todos se lanzan desde la raíz del repositorio con el entorno `.venv` activado (`requirements.txt`) y, cuando se indica, con `PYTHONPATH` apuntando a `external/ContextBench` (ver el inicio de este documento). Los resultados congelados están en `results/` y no deben regenerarse en el árbol de trabajo salvo que se quiera sustituirlos: para comprobar un script, ejecutarlo en una copia del repositorio o con `--output-dir` cuando exista.

### A. Reproducen análisis o figuras sobre resultados existentes (sin red, sin modelos, sin evaluaciones; las excepciones se indican en cada línea)

```powershell
python summarize_results.py                                          # results/final_retrieval_results.csv -> results/final_retrieval_summary.csv (sobrescribe el resumen)
python -m src.evaluation.final_analysis                              # tablas y figuras de recuperación y downstream; SOBRESCRIBE results/figures/{retrieval-f1-by-k,downstream-status-by-method,retrieval-by-patch-applicability,task-distribution-by-repository}.png y las tablas generadas en results/tables/
python -m src.evaluation.statistical_analysis                        # Tabla 6 de la memoria (ver arriba)
python -m src.evaluation.downstream_paired_analysis                  # Tablas 10-12 de la memoria (ver arriba)
python -m src.evaluation.search_replace_diagnosis                    # Tablas 13-17 (usa evidencias versionadas; algunas comprobaciones necesitan además clones locales en repos/ y la caché local de Hugging Face; ver arriba)
python -m src.evaluation.p1_figure                                   # Figura 6 (se niega a sobrescribir si ya existe)
python -m src.evaluation.p1_figure_comparison                        # Figura 7 (se niega a sobrescribir si ya existe)
python scripts/validate_reproducibility.py --mode consolidated       # revalida el CSV consolidado results/reproducibility_validation.csv frente a final_retrieval_results.csv
python -m pilot_p1.final_table --sample pooled --csv reproducibility/pilot-p1/extension-pooled-results.csv   # reconstruye la tabla de las 150 condiciones; SOLO si existen las carpetas locales no versionadas de pilot_p1_runs/ (p1_run_extension_50, p1_extension_functional); sobrescribe el CSV versionado
python -m unittest tests.test_retrieval_metrics tests.test_statistical_analysis tests.test_downstream_paired_analysis tests.test_search_replace_diagnosis
```

### B. Requieren recomputar la recuperación (cálculo local, pero con descargas: clones de repositorios, `Contextbench/ContextBench` y `microsoft/unixcoder-base` de Hugging Face)

```powershell
python select_final_tasks.py                                         # selección reproducible de las 50 tareas (semilla 42); ESCRIBE results/final_tasks.csv, que es la muestra congelada
python estimate_final_experiment.py                                  # estimación de tamaño del experimento (prepara los repositorios); escribe results/final_experiment_estimate.csv
python run_experiments.py                                            # recuperación de las 50 tareas (BM25, UniXcoder, RRF; K = 5, 10, 20); escribe/reanuda results/final_retrieval_results.csv
python run_experiments.py --task <original_inst_id>                  # una sola tarea
python run_semantic_retrieval.py <original_inst_id>                  # una tarea, solo recuperación semántica (exploratorio, imprime métricas)
python run_hybrid_retrieval.py <original_inst_id>                    # una tarea, recuperación híbrida (exploratorio, imprime métricas)
```

Estos comandos modifican `results/` (en particular `final_tasks.csv` y `final_retrieval_results.csv`); ejecutarlos solo en una copia del repositorio. La validación numérica independiente de 20 tareas (360 combinaciones) está descrita en `docs/reproducibility-test.md`.

### C. Requieren nuevas generaciones con el LLM, evaluadores funcionales o contenedores (llamadas a la API de Gemini, imágenes de contenedor, tiempo y disco)

```powershell
# Procedimiento original (unified diff). Necesita GEMINI_API_KEY o GOOGLE_API_KEY en la sesión, Podman/Docker y los evaluadores de external/.
python run_downstream_experiments.py --limit 3                       # solo para probar el orquestador
python run_downstream_experiments.py --task-id <original_inst_id>    # una tarea
python run_downstream_experiments.py                                 # 150 condiciones; ESCRIBE results/downstream_results.jsonl y logs/downstream/

# Procedimiento complementario SEARCH/REPLACE (P1): generación y evaluación autónomas y reanudables
python -B -X utf8 -m pilot_p1.run_extension                          # generación de la ampliación (API de Gemini)
python -B -X utf8 -m pilot_p1.run_extension_eval --dry-run           # informa de pendientes, espacio y Podman (sin evaluar)
python -B -X utf8 -m pilot_p1.run_extension_eval --remove-downloaded # evaluación funcional completa (descarga imágenes)
```

El resto de comandos del piloto P1 (comprobaciones de solo lectura, replay con 0 llamadas a la API y drivers de evaluación) están en las secciones anteriores y en `docs/reproducibility-pilot-p1.md` y `docs/extension-pilot-p1.md`.

### D. Preparación del entorno externo (descargas)

Los repositorios de `external/` no se versionan. Hay que clonarlos en estos commits (`docs/reproducibility-pilot-p1.md`, sección de código externo):

| Repositorio | URL | Commit |
|---|---|---|
| ContextBench | `https://github.com/EuniAI/ContextBench.git` | `1436c28a8eb95496da4ea69ad458b9f8a8eb7d61` |
| SWE-PolyBench | `https://github.com/amazon-science/SWE-PolyBench.git` | `9c836c5d7f3cb991934132b77d29e6941d912a07` |
| SWE-bench Pro | `https://github.com/scaleapi/SWE-bench_Pro-os.git` | `66f92766bba642462d4bbe5479e83f91f9211862` |

En la copia local usada para el experimento, `external/SWE-bench_Pro` tiene además una modificación de una línea en `swe_bench_pro_eval.py` (`open(dst, "w", newline="\n")`, para escribir con finales de línea LF en Windows) que no está en el commit indicado. Detalle, evidencias y límites en `docs/modificaciones-locales-externos.md`. SWE-PolyBench se instala en `.venv-polybench` como paquete editable (`requirements-polybench.txt`).
