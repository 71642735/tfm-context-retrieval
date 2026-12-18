# Licencias y redistribución del contenido de terceros (2026-11-28; actualizado 2026-12-18)

Revisión **previa a una eventual publicación del repositorio**. Distingue lo comprobado en los ficheros locales de lo que debe verificarse antes de publicar. No es
asesoramiento jurídico. Ámbito: la evidencia de `reproducibility/` (`pilot-p1-extension/`, `original-audit/`, `pilot-p1/`), los artefactos del experimento principal
ya versionados (`logs/downstream/`, `results/`) y la muestra original del piloto (`pilot_p1_runs/p1_run_search_replace_final/`, `p1_functional_smoke/`).

## Qué contenido de terceros hay

- **Código fuente de 20 repositorios de código abierto** en los prompts (`prompt.txt`, fragmentos recuperados), en los parches (propios del modelo, derivados de ese código), en los
  `dataset.csv` (enunciado de la incidencia, parche de referencia, test patch) y en las salidas de tests. Volumen en la copia de la ampliación: ≈ 2,7 MB de prompts, ≈ 1,0 MB de
  `dataset.csv` y ≈ 4,2 MB de `test_output.txt`; además, `logs/downstream/` (150 prompts, ≈ 3,5 MB) **ya está versionado** desde el commit `d2a6a7f`.
- **Salidas de Gemini** (respuestas y parches generados) derivadas de ese código.
- **Datos de los benchmarks**: instancias de SWE-bench Verified, SWE-PolyBench y SWE-bench Pro.
- **No se redistribuyen** las imágenes de contenedor (solo referencias y digests), `external/` ni `repos/`.

## Licencias: comprobado localmente

| Elemento | Licencia | Evidencia |
|---|---|---|
| SWE-PolyBench (harness) y su conjunto en Hugging Face | MIT | `external/SWE-PolyBench/LICENSE`; ficha del dataset con `license: mit` |
| SWE-bench Pro (harness) | MIT (Scale AI) | `external/SWE-bench_Pro/LICENSE` |
| SWE-bench Pro (contenido de las tareas) | **la de cada repositorio de origen** | la ficha del dataset dice que el contenido «remains subject to their respective licenses» |
| ContextBench (herramienta) | Apache-2.0 | `external/ContextBench/LICENSE` y README |

## Licencias de los 20 repositorios de origen: comprobado localmente (2026-12-18)

| Repositorio (`repos/<dir>`) | Licencia principal | Texto en el commit base | Licencias adicionales incluidas en el árbol |
|---|---|---|---|
| ansible/ansible | GPL-3.0 (copyleft) | `COPYING` | `licenses/` (Apache-2.0, MIT, PSF, BSD simplificada) |
| qutebrowser/qutebrowser | GPL-3.0 (copyleft) | `LICENSE` | — |
| pylint-dev/pylint | GPL-2.0 (copyleft) | `LICENSE` | — |
| internetarchive/openlibrary | AGPL-3.0 (copyleft de red) | `LICENSE` | — |
| astropy/astropy | BSD | `LICENSE.rst` | `licenses/` (ERFA, WCSLIB, NumPy, PLY, jQuery, etc.) |
| django/django | BSD | `LICENSE` | `LICENSE.python` (PSF) |
| mwaskom/seaborn | BSD | `LICENSE.md` | `licences/` (SciPy, NumpyDoc, Packaging, etc.) |
| pallets/flask | BSD | `LICENSE.rst` | — |
| scikit-learn/scikit-learn | BSD | `COPYING` | — |
| sympy/sympy | BSD | `LICENSE` | — |
| matplotlib/matplotlib | licencia propia de matplotlib (basada en PSF) | `LICENSE/LICENSE` | `LICENSE/` (STIX, Bakoma, ColorBrewer, etc.) |
| huggingface/transformers | Apache-2.0 | `LICENSE` | — |
| keras-team/keras | Apache-2.0 | `LICENSE` | — |
| psf/requests | Apache-2.0 | `LICENSE` | — |
| pydata/xarray | Apache-2.0 | `LICENSE` | `licenses/` (Dask, NumPy, pandas, Python, etc.) |
| langchain-ai/langchain | MIT | `LICENSE` | — |
| pytest-dev/pytest | MIT | `LICENSE` | — |
| sphinx-doc/sphinx | MIT | `LICENSE` | — |
| Significant-Gravitas/AutoGPT | MIT | `LICENSE` (solo raíz en ese commit) | — |
| yt-dlp/yt-dlp | Unlicense (dominio público) | `LICENSE` | — |

Cómo se verificó: lectura de los ficheros de licencia en los 50 `base_commit` de `results/final_tasks.csv` sobre los clones locales de `repos/` (los 50 commits existen). Los textos
se conservan literalmente en [`../third-party-licenses/`](../third-party-licenses/README.md). Los textos de licencia de GPL, AGPL, Apache y BSD/MIT incluyen el aviso de copyright del proyecto,
que debe conservarse al redistribuir fragmentos sustanciales. Solo se copiaron los ficheros de la raíz y de las carpetas `licenses/`, `licences/` y `LICENSE/` indicadas; solo `psf/requests` incluye `NOTICE`. No se revisaron otros subdirectorios ni ficheros individuales.

## Licencias: sin verificar

- **SWE-bench y SWE-bench Verified** (conjuntos de datos): las fichas locales no declaran licencia y la ficha oficial consultada tampoco muestra un campo de licencia. El README de SWE-bench indica MIT para el proyecto (harness), lo que no implica la licencia de los datos.
- **ContextBench** (conjunto de datos usado, `Contextbench/ContextBench`): la ficha local no declara licencia. Otro espacio de nombres (`context-language-model/ContextBench`) declara Apache-2.0, pero no se ha comprobado que sea el mismo conjunto; no se extiende esa licencia.
- **Términos de Gemini** (uso y redistribución del contenido generado): no revisados.
- **Modelo UniXcoder** y **dependencias** de `requirements*.txt`: licencias no revisadas.
- **Licencias de otros subdirectorios o ficheros individuales** dentro de los 20 repositorios: no revisadas. **`docs/screenshots/` y `diagnostics/`**: contenido de terceros no inspeccionado.

## Obligaciones identificadas y estado

1. **Atribución y conservación de avisos** (MIT, BSD, Apache-2.0, PSF/matplotlib, Unlicense): la evidencia versionada reproduce fragmentos de estos proyectos sin acompañarlos de su texto de licencia ni de su aviso de copyright junto a cada fragmento (los textos de la raíz de cada proyecto están ahora en `third-party-licenses/`; no se ha comprobado que baste).
   Esta tabla y la remisión al commit base documentan la procedencia, pero **no sustituyen** la inclusión de los avisos. Obligación **sin resolver**.
2. **Copyleft** (ansible y qutebrowser GPL-3.0, pylint GPL-2.0, Open Library AGPL-3.0): hay fragmentos suyos en 33 de los 150 prompts de `logs/downstream/` (9, 9, 6 y 9) y en ficheros de `reproducibility/pilot-p1-extension/`,
   `pilot_p1_runs/` y `reproducibility/original-audit/`. Si procede aplicar las condiciones de esas licencias a esta redistribución (licenciar esas porciones bajo la licencia original, entregar el texto de licencia) es una
   cuestión jurídica **no resuelta aquí**. Obligación **sin resolver**.
3. **Apache-2.0** (transformers, keras, requests, xarray): solo `requests` incluye `NOTICE` (copiado a `third-party-licenses/`).
4. El repositorio es **público**, de modo que el contenido ya versionado, incluido el de `logs/downstream/` desde el commit `d2a6a7f`, es accesible. La historia no se reescribe.
5. Nada de lo anterior concede licencia sobre el código, la documentación o las figuras propios, que siguen sin licencia explícita; el repositorio no se presenta como proyecto de código abierto.

## Limitaciones para una futura publicación

1. **Redistribución de fragmentos de código copyleft** (prompts, `dataset.csv`, parches, salidas de tests de ansible, qutebrowser, Open Library y pylint) puede exigir conservar sus avisos de licencia y condiciones; un repositorio **público** que los incluya debería llevar un `NOTICE` con atribución y licencia por proyecto, o excluir ese contenido.
2. **El repositorio propio no tiene `LICENSE` por decisión del autor:** el código, la documentación y las figuras propios no tienen licencia explícita y el repositorio no se presenta como proyecto de código abierto. El repositorio es público.
3. **Opción de mínima exposición:** publicar solo identificadores, hashes (`ANONIMIZACION_SHA256.txt`, `patch_sha256`), CSV de resultados y scripts, y excluir `prompt.txt`, `dataset.csv`, `test_output.txt` y respuestas, que son regenerables con los scripts y los conjuntos de datos públicos (los hashes permiten comprobar la identidad). Quedan sin redistribuir los datos de terceros.
4. **Datos personales de terceros:** direcciones de correo y autores que aparecen en el código público y en los benchmarks (p. ej. cabeceras de código, `setup@swebench.com`); no son datos del autor, pero un repositorio público debería valorar si los conserva.
5. **Lo ya versionado** (`logs/downstream/`, muestra original del piloto) tiene el mismo contenido de terceros; si el repositorio se hace público, aplicar el mismo criterio a esos ficheros.
6. **Imágenes de contenedor:** no se redistribuyen; las etiquetas `:latest` son mutables, por lo que se registran los digests (`reproducibility/pilot-p1/image-digests.md` y `functional/_logs/image_registry.json`).
