# Avisos sobre contenido de terceros

Este documento identifica la **procedencia**, las **licencias comprobadas** y las **condiciones de uso** del contenido de terceros presente o referenciado en el
repositorio. **No concede ni asigna ninguna licencia** sobre contenido alguno, propio o ajeno, y no presenta el repositorio como un proyecto de código abierto.
No es asesoramiento jurídico. Base: [`reproducibility/LICENCIAS-Y-REDISTRIBUCION.md`](reproducibility/LICENCIAS-Y-REDISTRIBUCION.md) (revisión de 2026-11-28) y los ficheros
`LICENSE` de `external/`, comprobados de nuevo en local.

Estados usados: **Verificada** (comprobada en un fichero local o ficha local citada), **Pendiente** (no comprobada aquí; no debe darse por cierta).
Ninguna redistribución se considera autorizada salvo donde se indique expresamente, y para el contenido marcado «Pendiente» no se ha comprobado que lo esté.

## 1. Código y documentación propios

Código (`src/`, `pilot_p1/`, scripts, pruebas), documentación, memoria y figuras del autor. **No se les asigna ninguna licencia en este repositorio** y no hay fichero `LICENSE`.
Quedan fuera del ámbito de este documento, salvo en lo que incorporen de terceros (secciones 3 y 4).

## 2. Herramientas externas (no se versionan: `external/`, clonadas en commits fijados)

| Herramienta | Commit usado | Licencia | Estado | Evidencia |
|---|---|---|---|---|
| ContextBench (herramienta de evaluación) | `1436c28a8eb95496da4ea69ad458b9f8a8eb7d61` | Apache-2.0 | Verificada | `external/ContextBench/LICENSE` |
| SWE-PolyBench (harness) | `9c836c5d7f3cb991934132b77d29e6941d912a07` | MIT (Amazon Science) | Verificada | `external/SWE-PolyBench/LICENSE` |
| SWE-bench Pro (harness) | `66f92766bba642462d4bbe5479e83f91f9211862` | MIT (Scale AI) | Verificada | `external/SWE-bench_Pro/LICENSE` |
| Harness de SWE-bench | — | MIT (según su README oficial) | Pendiente | sin `LICENSE` local |
| Dependencias Python (`requirements*.txt`), modelo UniXcoder y API de Gemini (`gemini-3.5-flash-lite`) | — | — | Pendiente | licencias y términos de uso no revisados |

`external/` no se redistribuye. La copia local de SWE-bench Pro tiene una modificación sin commit de una línea; ver [`docs/modificaciones-locales-externos.md`](docs/modificaciones-locales-externos.md).
Las imágenes de contenedor no se redistribuyen (solo referencias y digests).

## 3. Conjuntos de datos

| Conjunto | Licencia | Estado | Evidencia |
|---|---|---|---|
| SWE-PolyBench (Hugging Face) | MIT | Verificada | ficha local con `license: mit` |
| SWE-bench Pro (contenido de las tareas) | la de **cada repositorio de origen** | Verificada la condición; pendiente cada licencia | la ficha indica que el contenido sigue sujeto a sus licencias respectivas |
| SWE-bench y SWE-bench Verified | no declarada en las fichas locales ni en la ficha oficial de Verified; el README de SWE-bench indica MIT para el proyecto (harness), no para los datos | Pendiente | fichas locales, README oficial |
| ContextBench (datos, `Contextbench/ContextBench`) | no declarada en la ficha local; otro espacio de nombres declara Apache-2.0, no comprobado que sea el mismo conjunto | Pendiente | ficha local y búsqueda externa |

## 4. Fragmentos de terceros incluidos en las evidencias

Las evidencias contienen código fuente, enunciados, parches de referencia y salidas de pruebas de **20 repositorios de código abierto**, y respuestas y parches generados por Gemini derivados de ese código.
Ubicación: `logs/downstream/` (150 prompts y 150 parches, versionados desde el commit `d2a6a7f`), `reproducibility/pilot-p1-extension/` (prompts, `dataset.csv`, respuestas, `test_output.txt`, scripts `.sh`),
`reproducibility/original-audit/`, `pilot_p1_runs/p1_functional_smoke/` y `p1_run_search_replace_final/`, y `diagnostics/`. Este repositorio es **público**.

### 4.1 Licencias verificadas localmente (2026-12-18)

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
se conservan literalmente en [`third-party-licenses/`](third-party-licenses/README.md) (una subcarpeta por repositorio, con índice de rutas y commits base). Los textos de licencia de GPL, AGPL, Apache y BSD/MIT incluyen el aviso de copyright del proyecto,
que debe conservarse al redistribuir fragmentos sustanciales. Solo se copiaron los ficheros de la raíz y de las carpetas `licenses/`, `licences/` y `LICENSE/` indicadas; entre ellos solo `psf/requests` incluye `NOTICE`. No se revisaron licencias de otros subdirectorios ni de ficheros individuales.

Cada fragmento **conserva la licencia y los derechos de su proyecto de origen**; su presencia aquí es evidencia de investigación y no implica relicenciarlo ni que su redistribución esté autorizada.
No se ha comprobado que esta redistribución cumpla esas licencias ni los términos de Gemini sobre el contenido generado. Los datos personales de terceros que aparezcan (autores y correos en cabeceras de código o metadatos) proceden de esas fuentes.

### 4.2 Condiciones y obligaciones

- **MIT, BSD, Apache-2.0, PSF/matplotlib y Unlicense** (14 repositorios): al redistribuir porciones sustanciales debe conservarse el aviso de copyright y el texto de licencia. Los textos de licencia y avisos de la raíz de cada proyecto están en [`third-party-licenses/`](third-party-licenses/README.md), pero **no están junto a cada fragmento** de las evidencias ni se ha comprobado que ello baste. Obligación **parcialmente atendida; la suficiencia no está verificada**.
- **Copyleft** (ansible y qutebrowser GPL-3.0, pylint GPL-2.0, Open Library AGPL-3.0): fragmentos en 33 de los 150 prompts de `logs/downstream/` (9, 9, 6 y 9) y en ficheros de las demás carpetas. Si aplican a esta redistribución las condiciones de esas licencias (licenciar esas porciones bajo la licencia original, entregar su texto) es una cuestión jurídica **no resuelta aquí**.
- **Apache-2.0** (transformers, keras, requests, xarray): solo `requests` incluye `NOTICE` en la raíz (copiado a `third-party-licenses/`); no se revisaron los demás ni otros subdirectorios.
- La historia del repositorio no se reescribe, de modo que el contenido ya publicado sigue accesible aunque se deje de versionar.

## 5. Pendiente de verificar

- Datasets de ContextBench (`Contextbench/ContextBench`), SWE-bench y SWE-bench Verified: sin licencia declarada en las fichas locales ni en la ficha oficial consultada de Verified. No se extiende a ellos la licencia de sus herramientas.
- Términos de Gemini; licencias de UniXcoder y de las dependencias de `requirements*.txt`.
- Licencias de subdirectorios o ficheros individuales de los 20 repositorios; contenido de terceros de `docs/screenshots/` y `diagnostics/`.
- Tratamiento definitivo del contenido copyleft ya versionado, y cumplimiento de la conservación de avisos (4.2).
