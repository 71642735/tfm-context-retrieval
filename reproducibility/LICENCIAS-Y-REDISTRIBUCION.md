# Licencias y redistribución del contenido de terceros (2026-11-28)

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

## Licencias: sin verificar (comprobar antes de publicar)

- **SWE-bench y SWE-bench Verified** (conjuntos de datos): las fichas en la caché local no declaran licencia; consultar la ficha oficial. El harness de SWE-bench se distribuye con licencia MIT (dato general, no comprobado aquí).
- **ContextBench** (conjunto de datos): la ficha local no declara licencia.
- **Los 20 repositorios de origen** (muestra de 50 tareas; licencias según el conocimiento general, **no verificadas aquí**): astropy, django, matplotlib, seaborn (`mwaskom`), flask (`pallets`), requests (`psf`), xarray (`pydata`),
  pylint (`pylint-dev`), pytest, scikit-learn, sphinx, sympy, AutoGPT (`Significant-Gravitas`), transformers (`huggingface`), keras, langchain, yt-dlp, ansible, Open Library (`internetarchive`) y qutebrowser. La mayoría son permisivas (BSD, MIT, Apache-2.0, Unlicense),
  pero **ansible y qutebrowser (GPL-3.0), Open Library (AGPL-3.0) y pylint (GPL-2.0) son copyleft**, y AutoGPT tiene licencias distintas según el directorio. Confirmar cada una en su repositorio.
- **Términos de Gemini** (uso y redistribución del contenido generado): no revisados.

## Limitaciones para una futura publicación

1. **Redistribución de fragmentos de código copyleft** (prompts, `dataset.csv`, parches, salidas de tests de ansible, qutebrowser, Open Library y pylint) puede exigir conservar sus avisos de licencia y condiciones; un repositorio **público** que los incluya debería llevar un `NOTICE` con atribución y licencia por proyecto, o excluir ese contenido.
2. **El repositorio propio no tiene `LICENSE`** (solo `README.md`): hay que elegir la licencia del código del autor antes de publicar, compatible con lo que se incluya.
3. **Opción de mínima exposición:** publicar solo identificadores, hashes (`ANONIMIZACION_SHA256.txt`, `patch_sha256`), CSV de resultados y scripts, y excluir `prompt.txt`, `dataset.csv`, `test_output.txt` y respuestas, que son regenerables con los scripts y los conjuntos de datos públicos (los hashes permiten comprobar la identidad). Quedan sin redistribuir los datos de terceros.
4. **Datos personales de terceros:** direcciones de correo y autores que aparecen en el código público y en los benchmarks (p. ej. cabeceras de código, `setup@swebench.com`); no son datos del autor, pero un repositorio público debería valorar si los conserva.
5. **Lo ya versionado** (`logs/downstream/`, muestra original del piloto) tiene el mismo contenido de terceros; si el repositorio se hace público, aplicar el mismo criterio a esos ficheros.
6. **Imágenes de contenedor:** no se redistribuyen; las etiquetas `:latest` son mutables, por lo que se registran los digests (`reproducibility/pilot-p1/image-digests.md` y `functional/_logs/image_registry.json`).
