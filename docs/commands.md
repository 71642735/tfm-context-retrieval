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
