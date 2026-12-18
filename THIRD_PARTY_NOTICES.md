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
| Harness de SWE-bench | — | MIT (dato general) | Pendiente | no comprobada aquí |
| Dependencias Python (`requirements*.txt`), modelo UniXcoder y API de Gemini (`gemini-3.5-flash-lite`) | — | — | Pendiente | licencias y términos de uso no revisados |

`external/` no se redistribuye. La copia local de SWE-bench Pro tiene una modificación sin commit de una línea; ver [`docs/modificaciones-locales-externos.md`](docs/modificaciones-locales-externos.md).
Las imágenes de contenedor no se redistribuyen (solo referencias y digests).

## 3. Conjuntos de datos

| Conjunto | Licencia | Estado | Evidencia |
|---|---|---|---|
| SWE-PolyBench (Hugging Face) | MIT | Verificada | ficha local con `license: mit` |
| SWE-bench Pro (contenido de las tareas) | la de **cada repositorio de origen** | Verificada la condición; pendiente cada licencia | la ficha indica que el contenido sigue sujeto a sus licencias respectivas |
| SWE-bench y SWE-bench Verified | no declarada en las fichas locales | Pendiente | consultar la ficha oficial |
| ContextBench (datos) | no declarada en la ficha local | Pendiente | consultar la ficha oficial |

## 4. Fragmentos de terceros incluidos en las evidencias

Las evidencias contienen código fuente, enunciados, parches de referencia y salidas de pruebas de **20 repositorios de código abierto** (astropy, django, matplotlib, seaborn,
flask, requests, xarray, pylint, pytest, scikit-learn, sphinx, sympy, AutoGPT, transformers, keras, langchain, yt-dlp, ansible, Open Library, qutebrowser), y respuestas
y parches generados por Gemini derivados de ese código. Ubicación: `logs/downstream/` (150 prompts, versionado desde el commit `d2a6a7f`, por tanto en la historia), `results/` y la
evidencia de `reproducibility/` y `pilot_p1_runs/` (prompts, `dataset.csv`, parches, salidas de pruebas).

- **Estado: Pendiente.** Las licencias de los 20 repositorios no se han comprobado en este repositorio. Según el conocimiento general, la mayoría son permisivas, pero **ansible y
  qutebrowser (GPL-3.0), Open Library (AGPL-3.0) y pylint (GPL-2.0) serían copyleft** y AutoGPT tendría licencias distintas por directorio. Debe confirmarse cada una en su repositorio.
- Cada fragmento **conserva la licencia y los derechos de su proyecto de origen**; su presencia aquí es evidencia de investigación y no implica relicenciarlo ni que su redistribución esté autorizada.
- No se ha comprobado que la redistribución de este contenido sea conforme a esas licencias ni a los términos de Gemini para el contenido generado.
- Los datos personales de terceros que aparezcan (autores y correos en cabeceras de código o metadatos de los conjuntos de datos) proceden de esas fuentes.

## 5. Pendiente de verificar

Licencias de los 20 repositorios de origen; fichas de SWE-bench, SWE-bench Verified y ContextBench (datos); términos de Gemini; licencias de las dependencias y del modelo UniXcoder;
tratamiento del contenido de terceros ya versionado antes de cualquier publicación adicional.
