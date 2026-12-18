# Scripts exploratorios

Scripts de la fase inicial de desarrollo (3–9 de octubre de 2026, según el historial de Git): pruebas de humo, mediciones de tiempos e
inspecciones de una sola tarea o repositorio. **No producen ningún resultado final**, no los importa ningún otro módulo y no se citan en la memoria.
El pipeline final está en la raíz del repositorio (`select_final_tasks.py`, `run_experiments.py`, `run_downstream_experiments.py`,
`summarize_results.py`) y en `src/`; sus comandos están en `docs/commands.md`.

Se trasladaron desde la raíz con `git mv` sin modificar su contenido.

## Cómo ejecutarlos

Desde la **raíz del repositorio**, con el entorno `.venv` (`requirements.txt`) y como módulo, para que `src/` se encuentre y las rutas relativas
(`repos/`, `cache/`, `external/ContextBench`, `results/`) sigan resolviéndose:

```powershell
python -m scripts.exploration.<nombre>      # sin la extensión .py
```

`python scripts/exploration/<nombre>.py` no funciona, porque en ese caso `src/` no está en la ruta de importación.
Ninguno acepta argumentos: la tarea o el repositorio están fijados en constantes del propio script. Varios necesitan descargas (conjunto de datos de
ContextBench y modelo `microsoft/unixcoder-base` de Hugging Face, clones de repositorios en `repos/`) y escriben en `cache/`; ejecutarlos
es opcional y no forma parte de la reproducción de resultados.

## Contenido (propósito según el código de cada script)

| Script | Propósito | Necesita |
|---|---|---|
| `inspect_task.py` | Muestra los campos de una tarea de ContextBench (`astropy__astropy-12907`) | Conjunto de datos de Hugging Face |
| `select_pilot_tasks.py` | Selección de las tareas del mini-piloto inicial (semilla fija) | Conjunto de datos de Hugging Face |
| `benchmark_embeddings.py` | Mide el tiempo de generar embeddings de los chunks de un repositorio | UniXcoder, `repos/` |
| `benchmark_semantic.py` | Mide el tiempo de la recuperación semántica de un repositorio | UniXcoder, `repos/` |
| `build_semantic_index.py` | Construye el índice semántico de un repositorio | UniXcoder, `repos/`, escribe en `cache/` |
| `evaluate_semantic_retrieval.py` | Evalúa la recuperación semántica de una tarea | UniXcoder, `repos/`, `external/ContextBench` |
| `evaluate_hybrid_retrieval.py` | Evalúa la recuperación híbrida (RRF) de una tarea | UniXcoder, `repos/`, `external/ContextBench` |
| `inspect_semantic_gold_rank.py` | Inspecciona en qué posición recupera la búsqueda semántica el contexto de referencia de una tarea | UniXcoder, `repos/` |
| `test_embeddings.py` | Prueba de humo: carga el tokenizador y el modelo UniXcoder y genera embeddings | UniXcoder |
| `test_semantic_retriever.py` | Prueba de humo: instancia `SemanticRetriever` | UniXcoder |
| `test_semantic_retrieval.py` | Prueba de recuperación semántica con 100 chunks de astropy | UniXcoder, `repos/astropy`, `cache/` |
| `test_semantic_self_retrieval.py` | Prueba de autorrecuperación: usa un chunk como consulta (`django__django-12663`) | UniXcoder, `repos/` |

Los `test_*.py` no son pruebas unitarias: son scripts que imprimen resultados y no los recoge `python -m unittest discover -s tests`.
Las pruebas unitarias del proyecto están en `tests/` y `pilot_p1/tests/`.

No ejecutar `pytest` sobre este directorio: recogería los `test_*.py` y ejecutaría cargas de modelos y accesos a `repos/`. `unittest discover` no los descubre (el directorio no es un paquete).
