# Piloto P1 — Registro de pruebas exploratorias de generación de parches

## 1. Objetivo

El piloto P1 tiene como objetivo explorar si el uso de instrucciones de generación basadas en bloques SEARCH/REPLACE permite mejorar la aplicabilidad de los parches producidos por el modelo de lenguaje.

En el experimento original se generaron 150 parches en formato unified diff, correspondientes a 50 tareas y tres estrategias de recuperación de contexto: BM25, recuperación semántica mediante UniXcoder y recuperación híbrida mediante RRF.

De estos 150 parches, 141 no resultaron aplicables. Por este motivo, se plantea una fase exploratoria para estudiar si un formato de edición diferente puede reducir los errores de generación y conversión.

El piloto contempla 12 tareas seleccionadas y las tres estrategias de recuperación, con un total previsto de 36 condiciones.

Antes de ejecutar las 36 generaciones definitivas, se realizan pruebas exploratorias para ajustar y congelar las instrucciones de generación.

## 2. Principios metodológicos

Para mantener la trazabilidad y facilitar la comparación:

- Se conservan los 150 parches originales sin modificaciones.
- Se reutilizan los prompts originales, manteniendo el enunciado de la tarea y los fragmentos de contexto recuperados.
- Únicamente se sustituye el bloque de instrucciones de generación.
- Se utiliza el mismo modelo y la misma configuración de generación que en el experimento original.
- Cada versión exploratoria se ejecuta en un directorio independiente.
- Se registran las instrucciones, sus hashes SHA-256, las respuestas generadas y los resultados de conversión.
- Las pruebas exploratorias se distinguen de las 36 generaciones definitivas.

## 3. Primera versión: SEARCH/REPLACE v1

**Archivo de instrucciones:** `pilot_p1/instructions_edit_v1.txt`

**Directorio de ejecución:** `pilot_p1_runs/p1_run_search_replace/`

### Modificación introducida

Se sustituyó la instrucción de generar un parche unified diff por la petición de generar bloques SEARCH/REPLACE.

El formato solicitado identifica el archivo que debe modificarse, el texto original que debe localizarse y el texto de sustitución.

También se exigió que el texto SEARCH coincidiera exactamente con el código original y que la respuesta no incluyera explicaciones ni bloques Markdown.

### Prueba realizada

Se ejecutó una generación real con Gemini para la condición:

`c00-d4108325-bm25-E1`

### Resultado

La generación se completó, pero la conversión devolvió:

- Estado: `parse_error`
- Categoría: `model_output_error`
- Causa: la respuesta comenzó con texto explicativo fuera de un bloque SEARCH/REPLACE.

### Interpretación

Las instrucciones v1 no fueron suficientes para garantizar que el modelo respetara el formato de salida.

Se decidió reforzar explícitamente las restricciones sobre el inicio, el contenido y el final de la respuesta.

## 4. Segunda versión: SEARCH/REPLACE v2

**Archivo de instrucciones:** `pilot_p1/instructions_edit_v2.txt`

**Directorio de ejecución:** `pilot_p1_runs/p1_run_search_replace_v2/`

**SHA-256 de las instrucciones:** `801d6a5965bc407ebbc73d40c96e94e90541e4a357bf899e1688345b670562e0`

### Modificaciones respecto a v1

Se mantuvo el formato SEARCH/REPLACE y se reforzaron las instrucciones para exigir:

1. Que toda la respuesta estuviera formada exclusivamente por bloques de edición.
2. Que la primera línea comenzara por `FILE:`.
3. Que el modelo no incluyera explicaciones, resúmenes ni texto introductorio.
4. Que utilizara rutas de archivo presentes en el contexto recuperado.
5. Que copiara literalmente el texto SEARCH, respetando espacios, indentación y saltos de línea.
6. Que utilizara fragmentos SEARCH lo más breves posible, siempre que identificaran de forma única el código.
7. Que la última línea de la respuesta fuera `>>>>>>> REPLACE`.

Se añadió la función `build_e2()` para construir los nuevos prompts sin modificar `build_e1()`.

El orquestador se adaptó para seleccionar explícitamente la versión de instrucciones, manteniendo v1 como opción predeterminada.

### Verificaciones previas

Antes de llamar al modelo se comprobó que:

- Se construían las 36 condiciones previstas.
- El contexto de cada prompt v2 se conservaba respecto al original.
- El orquestador seleccionaba las instrucciones v2.
- El manifiesto registraba la versión y el hash de las instrucciones.

### Prueba realizada

Se ejecutó una única generación real con Gemini para la misma condición utilizada en v1:

`c00-d4108325-bm25-E1`

### Resultado

La respuesta contenía dos bloques SEARCH/REPLACE, ambos reconocidos por el conversor.

| Archivo                          | Resultado          |
| -------------------------------- | ------------------ |
| `sklearn/pipeline.py`            | `search_not_found` |
| `sklearn/tests/test_pipeline.py` | `patch_ready`      |

**Estado global:** `search_not_found`

**Categoría:** `model_output_error`

El primer bloque intentaba añadir un método `__len__()` a la clase `Pipeline`, utilizando el método `__getitem__()` como texto SEARCH.

El segundo bloque ampliaba las pruebas de `Pipeline` y pudo localizarse correctamente.

La conversión completa no tuvo éxito porque el texto SEARCH del primer bloque no apareció en el archivo original.

### Interpretación

En esta prueba, v2 consiguió que el modelo respetara el formato SEARCH/REPLACE, a diferencia de v1.

Sin embargo, el cumplimiento sintáctico del formato no garantiza que los bloques sean aplicables.

El resultado permite distinguir dos problemas:

- **Cumplimiento del formato:** la respuesta debe poder interpretarse como bloques SEARCH/REPLACE.
- **Correspondencia con el código:** el texto SEARCH debe existir en el archivo original y permitir localizar la modificación.

La mejora observada corresponde a una única condición experimental y no permite todavía extraer conclusiones generales.

## 5. Investigación del fallo de v2

Se examinó la respuesta generada y se identificó que el bloque fallido utilizaba como SEARCH una reproducción extensa del método `__getitem__()`.

Se plantearon dos posibles explicaciones:

- El código original estaba disponible en el contexto recuperado, pero el modelo lo reprodujo incorrectamente.
- El contexto recuperado no contenía ese código y el modelo intentó reconstruirlo.

Una búsqueda de `def __getitem__` mediante `Select-String` sobre el prompt guardado no devolvió coincidencias.

Esta observación sugiere que el método podría no estar presente literalmente en el contexto proporcionado, pero requiere una comprobación adicional antes de establecer la causa.

No se ha atribuido todavía el fallo exclusivamente a las instrucciones de generación.

## 6. Próximos pasos

Antes de preparar una tercera versión de instrucciones:

1. Verificar qué fragmentos de `sklearn/pipeline.py` estaban realmente presentes en el contexto enviado.
2. Determinar si el bloque SEARCH falló por una reproducción incorrecta del código o por insuficiencia del contexto.
3. Decidir si está justificado modificar nuevamente las instrucciones.
4. Realizar pruebas exploratorias adicionales únicamente si son necesarias.
5. Congelar la versión seleccionada antes de ejecutar las 36 generaciones definitivas.

## 7. Estado actual

| Versión | Condiciones probadas | Formato reconocido | Conversión completa |
| ------- | -------------------: | ------------------ | ------------------- |
| v1      |                    1 | No                 | No                  |
| v2      |                    1 | Sí                 | No                  |

**Conclusión provisional:** el refuerzo de las instrucciones ha mejorado el cumplimiento del formato en la condición examinada, pero persisten problemas de correspondencia entre el texto SEARCH generado y el contenido real del repositorio.

Los resultados exploratorios se conservan para justificar las decisiones metodológicas, sin incorporarlos automáticamente a los resultados definitivos del piloto.

### Confirmación del contexto recuperado

Se inspeccionaron las rutas de los diez fragmentos incluidos en el prompt de la condición `c00-d4108325-bm25-E1`.

Se confirmó que ninguno de ellos pertenecía a `sklearn/pipeline.py`, aunque este era el archivo que Gemini intentó modificar para incorporar el método `__len__()`.

En cambio, varios fragmentos pertenecían a `sklearn/tests/test_pipeline.py`, cuyo bloque SEARCH/REPLACE sí pudo localizarse correctamente.

Este resultado respalda la hipótesis de que el fallo `search_not_found` estuvo relacionado con la ausencia del código original del archivo objetivo en el contexto recuperado.

La observación evidencia una limitación de la recuperación BM25 para esta condición concreta. No permite concluir que BM25 sea inferior a las demás estrategias sin analizar sus resultados correspondientes.

**Decisión:** no modificar todavía las instrucciones de generación. Antes se comprobará si las estrategias semántica e híbrida recuperan el archivo objetivo y si sus generaciones presentan el mismo problema.

### Análisis del comportamiento del modelo ante contexto insuficiente

El análisis de la respuesta de Gemini permite identificar un comportamiento relevante para el experimento.

Aunque el prompt proporcionado no contenía ningún fragmento de `sklearn/pipeline.py`, el modelo generó un bloque SEARCH/REPLACE destinado a modificar ese archivo.

El bloque proponía incorporar el método `__len__()` y utilizaba como referencia el método `__getitem__()`.

Este comportamiento demuestra que el modelo puede producir propuestas de modificación para archivos cuyo contenido no aparece en el contexto recuperado.

Existen varias explicaciones posibles:

- El modelo puede utilizar conocimiento previo adquirido durante su entrenamiento sobre la estructura y las implementaciones habituales de scikit-learn.
- Puede inferir la estructura probable del código a partir de la descripción del problema y de los fragmentos disponibles.
- Puede reconstruir aproximadamente código que considera necesario para resolver la tarea, aunque no haya sido proporcionado literalmente.

La evidencia disponible no permite determinar cuál de estos mecanismos intervino en esta generación concreta.

#### Implicaciones para el experimento

Este comportamiento pone de manifiesto que la generación de código y la recuperación de contexto son procesos diferentes.

Que una modificación propuesta sea técnicamente plausible no significa que el modelo haya utilizado información recuperada del repositorio ni que el texto SEARCH coincida con el código real.

El formato SEARCH/REPLACE permite detectar este problema durante la conversión, ya que exige localizar literalmente el contenido que se pretende sustituir.

Por tanto, la aplicabilidad de un parche depende tanto de la calidad de la generación como de

### Comparación del contexto entre estrategias

Se compararon los diez fragmentos recuperados para la tarea `scikit-learn__scikit-learn-13439` mediante BM25, UniXcoder y RRF.

Ninguna de las tres estrategias recuperó fragmentos del archivo `sklearn/pipeline.py`, que contenía la implementación que Gemini intentó modificar.

BM25 recuperó seis fragmentos de `sklearn/tests/test_pipeline.py`, RRF recuperó uno y UniXcoder no recuperó ninguno.

Este resultado confirma que, para esta tarea y con la configuración de recuperación utilizada, las tres estrategias omitieron el archivo de implementación objetivo.

La ausencia del archivo objetivo constituye una limitación del contexto recuperado y puede dificultar la generación de bloques SEARCH/REPLACE aplicables.

**Decisión experimental:** mantener provisionalmente las instrucciones v2. No introducir una tercera versión únicamente para corregir un problema que también está relacionado con la recuperación de contexto.

## Ejecución definitiva del piloto P1 — SEARCH/REPLACE v2

**Fecha:** 13 de noviembre de 2026.

### Configuración

Se ejecutaron las 36 condiciones experimentales correspondientes a 12 tareas y tres estrategias de recuperación: BM25, UniXcoder y RRF.

Se utilizó la versión v2 de las instrucciones SEARCH/REPLACE, cuyo hash SHA-256 fue verificado antes de comenzar:

`801d6a5965bc407ebbc73d40c96e94e90541e4a357bf899e1688345b670562e0`

Los resultados se almacenaron en:

`pilot_p1_runs/p1_run_search_replace_final/`

La ejecución se realizó con el cliente real de Gemini, sin generación sintética.

### Resultado de la ejecución

El orquestador devolvió:

- `new_generations`: 36
- `skipped_generations`: 0
- `derived_written`: 72
- `not_evaluable`: 0

Se completaron las 36 generaciones previstas.

### Resultados de conversión

| Estado           |  Casos | Porcentaje |
| ---------------- | -----: | ---------: |
| patch_ready      |     19 |     52,8 % |
| parse_error      |     11 |     30,6 % |
| search_not_found |      4 |     11,1 % |
| ambiguous_match  |      1 |      2,8 % |
| empty_diff       |      1 |      2,8 % |
| **Total**        | **36** |  **100 %** |

### Interpretación preliminar

El 52,8 % de las generaciones produjo un parche preparado por el conversor SEARCH/REPLACE.

Los errores más frecuentes fueron los de formato (`parse_error`), seguidos de los bloques SEARCH que no coincidían con el contenido del repositorio (`search_not_found`).

Este resultado permite evaluar la capacidad del modelo para producir ediciones estructuradas y localizables, pero no demuestra todavía que los parches sean aplicables o funcionalmente correctos.

### Próximos pasos

1. Comprobar la aplicabilidad real de los parches preparados.
2. Comparar los resultados con los parches originales en formato unified diff para las mismas 36 condiciones.
3. Desglosar los resultados por estrategia de recuperación.
4. Documentar las conclusiones y limitaciones del piloto.

No se realizarán nuevas generaciones para modificar los resultados de esta ejecución definitiva.

## Validación de aplicabilidad mediante Git

### Procedimiento

Se reutilizó el criterio de aplicabilidad del evaluador original, basado en `git apply --check`.

Se comprobó que `prepare_repository()` realiza un `git checkout --force`, por lo que se decidió no utilizarlo directamente para evitar modificaciones en los repositorios locales.

Como alternativa, se creó un worktree Git aislado en el commit exacto del benchmark. Este procedimiento permite comprobar la aplicabilidad sin modificar el repositorio principal ni aplicar los parches.

### Primera tarea evaluada

**Tarea:** `scikit-learn__scikit-learn-13439`

**Commit base:** `a62775e99f2a5ea3d51db7160fad783f6cd8a4c5`

**Worktree:** `pilot_p1_runs/worktree_scikit_13439`

| Estrategia           | Estado de conversión | Aplicabilidad  |
| -------------------- | -------------------- | -------------- |
| BM25                 | patch_ready          | Aplicable      |
| RRF (hybrid)         | patch_ready          | Aplicable      |
| UniXcoder (semantic) | parse_error          | No comprobable |

Los parches BM25 y RRF superaron `git apply --check` sobre el commit correcto.

Estos resultados confirman la aplicabilidad sintáctica y contextual de ambos parches, pero no su corrección funcional.

### Estado de la evaluación

Se han comprobado dos parches aplicables de una tarea. Queda pendiente evaluar las demás condiciones, comparar con los parches originales y analizar los resultados por estrategia de recuperación.
:::

## Resultados finales del piloto P1: SEARCH/REPLACE frente a unified diff

### Configuración experimental

El piloto evaluó 12 tareas y tres métodos de recuperación de contexto (BM25, Semantic y Hybrid/RRF), con un total de 36 condiciones por formato.

Se mantuvieron constantes las tareas, el contexto recuperado y la configuración del modelo. La variable estudiada fue el formato de edición solicitado al modelo: unified diff original frente a SEARCH/REPLACE.

Se utilizó la versión v2 de las instrucciones SEARCH/REPLACE, congelada antes de ejecutar las 36 generaciones definitivas.

### Resultados de SEARCH/REPLACE

Se completaron las 36 generaciones previstas, sin condiciones pendientes ni errores de infraestructura registrados durante la generación.

La conversión produjo:

| Estado           |  Casos |
| ---------------- | -----: |
| patch_ready      |     19 |
| parse_error      |     11 |
| search_not_found |      4 |
| ambiguous_match  |      1 |
| empty_diff       |      1 |
| **Total**        | **36** |

La comprobación posterior de aplicabilidad confirmó que los 19 parches convertidos correctamente eran aplicables mediante el evaluador local.

Por método:

| Método       | Parches aplicables | Porcentaje |
| ------------ | -----------------: | ---------: |
| BM25         |               7/12 |     58,3 % |
| Semantic     |               6/12 |     50,0 % |
| Hybrid (RRF) |               6/12 |     50,0 % |
| **Total**    |          **19/36** | **52,8 %** |

### Comparación con los parches originales

Se realizó una comprobación local adicional de los 36 parches originales correspondientes a las mismas condiciones.

Esta comprobación registró un parche aplicable de 36. Sin embargo, se detectó una discrepancia con informes anteriores de SWE-bench, que habían registrado aplicaciones satisfactorias en al menos dos condiciones clasificadas como no aplicables por el evaluador local.

Se verificó que el procedimiento de evaluación SWE-bench recibía directamente el contenido del archivo `patch.diff`, sin transformaciones del texto.

Dado que no se ha establecido la causa de la discrepancia entre ambos procedimientos, la tasa local de 1/36 no debe interpretarse como una estimación definitiva de la aplicabilidad de los parches originales ni utilizarse para cuantificar una mejora causal del formato SEARCH/REPLACE.

### Interpretación y limitaciones

El piloto demuestra que el formato SEARCH/REPLACE permitió generar 19 parches aplicables de 36 intentos bajo las condiciones experimentales establecidas.

Los errores de conversión muestran que el formato no elimina los problemas de generación: las respuestas pueden incumplir la sintaxis requerida, referirse a fragmentos inexistentes o producir coincidencias ambiguas.

La aplicabilidad de un parche tampoco implica que resuelva funcionalmente la tarea. La evaluación funcional completa de las 36 condiciones SEARCH/REPLACE no forma parte de los resultados obtenidos en este piloto.

Por tanto, la conclusión principal es que SEARCH/REPLACE constituye una alternativa técnicamente viable para generar modificaciones aplicables, pero los resultados disponibles no permiten afirmar que mejore de forma concluyente la resolución funcional de tareas ni establecer una superioridad estadística sobre el formato original.

### Artefactos de reproducibilidad

- Generaciones definitivas: `pilot_p1_runs/p1_run_search_replace_final/conditions/`
- Evaluación local de los originales: `pilot_p1_runs/p1_run_search_replace_final/original_applicability_results.json`
- Instrucciones congeladas: `pilot_p1/instructions_edit_v2.txt`
- Registro experimental: `docs/pilot-p1-exploratory-log.md`

### Resultados finales de aplicabilidad

Se evaluó la aplicabilidad de las 36 condiciones generadas mediante SEARCH/REPLACE v2 y se comparó con los 36 parches originales correspondientes a las mismas 12 tareas y tres estrategias de recuperación.

La comprobación utilizó el filtro de aplicabilidad implementado en `pilot_p1/gate.py`, basado en `git apply --check -p1`, sobre los archivos correspondientes al commit base de cada tarea.

El filtro comprueba si Git acepta el parche sin modificar el repositorio original. Esta prueba no determina si el parche resuelve funcionalmente la incidencia.

| Estrategia | Original aplicable | SEARCH/REPLACE aplicable |
| ---------- | -----------------: | -----------------------: |
| BM25       |         0/12 (0 %) |            7/12 (58,3 %) |
| UniXcoder  |         0/12 (0 %) |            6/12 (50,0 %) |
| RRF        |       1/12 (8,3 %) |            6/12 (50,0 %) |
| **Total**  |   **1/36 (2,8 %)** |       **19/36 (52,8 %)** |

Bajo la política de evaluación utilizada, los parches producidos mediante SEARCH/REPLACE y convertidos a unified diff presentaron una mayor tasa de aplicabilidad que los parches originales.

Esta diferencia debe interpretarse como un resultado exploratorio del piloto y no como evidencia de una mejora equivalente en la resolución funcional de las tareas.

### Comprobación de discrepancias con evaluaciones anteriores

Durante la revisión se identificaron dos casos en los que los informes anteriores de SWE-bench indicaban que el parche se había aplicado correctamente:

- `pytest-dev__pytest-5809`, estrategia BM25.
- `matplotlib__matplotlib-24177`, estrategia RRF.

Se compararon mediante SHA-256 los archivos `patch.diff` conservados por SWE-bench con los parches originales actuales.

En ambos casos, los hashes fueron diferentes. Por tanto, los informes anteriores correspondían a archivos de parche distintos de los utilizados en la comparación actual y no permiten contradecir directamente sus resultados de aplicabilidad.

No se realizaron nuevas evaluaciones funcionales para resolver estas diferencias.

### Limitaciones metodológicas

1. **Aplicabilidad frente a resolución funcional.** La aceptación de un parche por `git apply --check` no garantiza que resuelva el problema ni que supere las pruebas de SWE-bench.

2. **Política fija de aplicación.** El evaluador utiliza `git apply --check -p1` para ambos formatos. Algunos parches originales podrían requerir otro tratamiento de sus rutas o formato. Por tanto, los resultados reflejan su compatibilidad con esta política estricta, no necesariamente su máxima aplicabilidad bajo otros procedimientos.

3. **Dependencia del contexto recuperado.** La generación de bloques SEARCH/REPLACE aplicables depende de que el modelo disponga de información suficientemente precisa sobre los archivos y líneas que pretende modificar.

4. **Alcance exploratorio.** El piloto comprende 12 tareas y tres estrategias

### Diagnóstico de recuperación — scikit-learn\_\_scikit-learn-13439

Se realizó una comprobación del corpus de recuperación correspondiente a la tarea `scikit-learn__scikit-learn-13439`, utilizando el commit base `a62775e99f2a5ea3d51db7160fad783f6cd8a4c5`.

El corpus contiene 7.407 chunks. ContextBench identifica dos regiones _gold_ en `sklearn/pipeline.py`, y la comprobación de solapamiento detectó dos chunks correspondientes a dichas regiones:

- `sklearn/pipeline.py:190-200` — `Pipeline._iter`.
- `sklearn/pipeline.py:202-220` — `Pipeline.__getitem__`.

Sin embargo, ninguno de estos fragmentos apareció entre los diez primeros resultados de BM25, UniXcoder o RRF en el diagnóstico realizado.

**Conclusión provisional:** los fragmentos relevantes están presentes en el corpus y son identificables mediante el criterio de solapamiento utilizado. La ausencia de estos fragmentos del contexto seleccionado no se explica por su exclusión del corpus. Queda pendiente determinar sus posiciones en los rankings para caracterizar el problema de recuperación.

Esta comprobación no demuestra por sí sola un error de implementación ni permite atribuir los fallos posteriores de generación de parches exclusivamente a la recuperación.

#### Posiciones de los fragmentos gold en BM25

Se reconstruyó el ranking completo de BM25 para la tarea `scikit-learn__scikit-learn-13439`, utilizando los 7.407 chunks del corpus.

Los dos fragmentos que solapan con las regiones _gold_ ocuparon las siguientes posiciones:

| Fragmento              | Líneas  | Posición BM25 | Puntuación BM25 |
| ---------------------- | ------- | ------------: | --------------: |
| `Pipeline._iter`       | 190–200 |           277 |       98,827810 |
| `Pipeline.__getitem__` | 202–220 |           905 |       82,289806 |

Ambos fragmentos quedaron fuera del top 10 utilizado como contexto para Gemini y del top 100 de BM25 empleado en la fusión RRF.

Este resultado indica que, para esta tarea, la ausencia de contexto _gold_ entre los fragmentos seleccionados por BM25 se debe a su posición en el ranking, no a su inexistencia en el corpus. No permite concluir que exista un error de implementación ni generalizar este comportamiento al conjunto del benchmark.
seguimos

#### Comparación de posiciones gold: BM25, UniXcoder y RRF

Se reconstruyeron los rankings completos de BM25 y UniXcoder para la tarea `scikit-learn__scikit-learn-13439`, con un corpus de 7.407 chunks y reutilizando la caché de embeddings semánticos existente.

| Fragmento gold                   | Posición BM25 | Posición UniXcoder |
| -------------------------------- | ------------: | -----------------: |
| `Pipeline._iter` (190–200)       |           277 |              5.806 |
| `Pipeline.__getitem__` (202–220) |           905 |              3.601 |

Los dos fragmentos quedaron fuera del top 10 de ambos métodos y también del top 100 utilizado como profundidad de candidatos para RRF.

Dado que la fusión RRF se construye exclusivamente a partir de los primeros 100 resultados de BM25 y UniXcoder, ninguno de los dos fragmentos pudo participar en el ranking híbrido.

**Interpretación:** en esta tarea concreta, BM25 posicionó los fragmentos relevantes por delante de UniXcoder, aunque ninguno de los dos métodos consiguió incluirlos en el contexto finalmente seleccionado. El resultado evidencia una limitación de recuperación y muestra cómo la profundidad de candidatos condiciona la capacidad de la estrategia híbrida para recuperar fragmentos relevantes.

Este diagnóstico es exploratorio y no permite generalizar el comportamiento al conjunto de tareas de ContextBench.
