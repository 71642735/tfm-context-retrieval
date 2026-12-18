# Registro experimental del TFM

## Objetivo

Evaluar la influencia de diferentes estrategias de recuperación de contexto
en la capacidad de un LLM para resolver incidencias software a nivel de repositorio.

Estrategias previstas:

- Recuperación léxica mediante BM25.
- Recuperación semántica mediante embeddings.
- Recuperación híbrida mediante BM25 + embeddings + RRF.

La calidad del retrieval y la capacidad posterior del LLM para resolver la
incidencia se evaluarán de forma separada.

---

## Entorno experimental

### Lenguaje de implementación

Se utiliza Python para implementar el pipeline experimental.

Motivos:

- Facilitar la integración con ContextBench y Hugging Face Datasets.
- Facilitar posteriormente el uso de modelos de embeddings y herramientas
  del ecosistema ML/IR.
- Reducir la complejidad de integración durante la experimentación.

La posible reutilización posterior de las estrategias obtenidas en un agente
implementado en TypeScript queda fuera del experimento principal.

### Entorno

- Python: 3.14.4
- Entorno virtual: `.venv`
- Hugging Face Datasets: 5.0.1

---

## Benchmark

Benchmark seleccionado: ContextBench.

El dataset se carga mediante Hugging Face Datasets.

En la versión utilizada se han observado:

- Split: `train`
- Número de tareas: 1136

Campos disponibles:

- `instance_id`
- `original_inst_id`
- `repo`
- `repo_url`
- `language`
- `base_commit`
- `gold_context`
- `patch`
- `test_patch`
- `problem_statement`
- `f2p`
- `p2p`
- `source`

---

## Piloto

### Primera tarea

- `original_inst_id`: `astropy__astropy-12907`
- `instance_id`: `SWE-Bench-Verified__python__maintenance__bugfix__8adb3e00`
- Repositorio: `astropy/astropy`
- Lenguaje: Python
- `base_commit`: `d16bfe05a744909de4b27f5875fe0d4ed41ce607`

El repositorio se obtiene mediante Git y se realiza checkout exactamente sobre
el `base_commit` proporcionado por ContextBench.

Se verificó mediante:

`git rev-parse HEAD`

Resultado:

`d16bfe05a744909de4b27f5875fe0d4ed41ce607`

El working tree estaba limpio.

---

## Chunking

### Estrategia inicial

Se utiliza chunking estructural basado en el AST de Python.

Unidad principal de chunk:

- funciones;
- métodos;
- funciones anidadas.

Cada chunk conserva:

- `repository`
- `file_path`
- `symbol`
- `start_line`
- `end_line`
- `code`

Los símbolos anidados conservan su ámbito para evitar identificadores ambiguos.

Ejemplos:

- `_arith_oper._n_inputs_outputs`
- `_cdot._n_inputs_outputs`

### Decisión experimental

El mismo conjunto de chunks se utilizará para las estrategias léxica,
semántica e híbrida con el objetivo de mantener constante el chunking y
aislar la estrategia de recuperación.

### Corpus del piloto

Para el repositorio `astropy/astropy` en el commit seleccionado:

- Chunks generados: 15.765
- Archivos Python con al menos un chunk: 739

El recorrido de archivos se ordena para mantener un comportamiento
determinista.

Los errores de parsing o codificación se registrarán como exclusiones técnicas
en lugar de interrumpir la construcción completa del corpus.

En esta ejecución no se observaron errores de parsing ni de codificación.

### Limitaciones actuales del chunking

La versión inicial no genera chunks independientes para:

- imports;
- código a nivel de módulo;
- clases completas.

Estas limitaciones se mantienen para evitar convertir el TFM en una
comparación de estrategias de chunking. Solo se modificarán si se identifica
un problema general que impida ejecutar correctamente el experimento.

## Recuperación léxica: BM25

Se implementó la estrategia de recuperación léxica mediante BM25.

Configuración:

- Corpus: 15.765 chunks.
- Consulta: `problem_statement` de ContextBench.
- Representación de cada documento: `file_path + symbol + code`.
- Tokenización: extracción mediante la expresión regular `[A-Za-z0-9_]+`
  y conversión a minúsculas.
- Valores de evaluación: K = 5, 10 y 20.
- No se utiliza `gold_context`, `patch` ni `test_patch` durante la recuperación.

Para la tarea piloto, los dos primeros resultados del ranking fueron:

1. `astropy/modeling/separable.py:66-102` — `separability_matrix`
   — score 330.4252.
2. `astropy/modeling/separable.py:27-63` — `is_separable`
   — score 243.0295.

El resto del Top-20 contiene principalmente funciones de tests y otros módulos.

---

## Evaluación de recuperación

Para estudiar las métricas de ContextBench se obtuvo una copia del
repositorio oficial.

Versión utilizada:

- Commit de ContextBench:
  `1436c28a8eb95496da4ea69ad458b9f8a8eb7d61`

Se fija explícitamente el commit para garantizar que la definición e
implementación de las métricas utilizadas durante el experimento sea
reproducible.

### Granularidades utilizadas

Para la evaluación principal se utilizan dos granularidades:

- **File-level:** permite comprobar si el recuperador identifica los
  ficheros relevantes.
- **Line-level:** permite medir cuánto del contexto gold concreto está
  cubierto por los chunks recuperados.

Durante el piloto se exploró también la evaluación a nivel de símbolo
proporcionada por ContextBench. Finalmente no se incluyó como métrica
principal debido a que el chunking empleado está basado principalmente
en funciones y métodos, por lo que esta granularidad está estrechamente
relacionada con la propia unidad de recuperación.

Se optó por mantener fichero como granularidad gruesa y líneas como
granularidad fina para simplificar el diseño experimental.

Los intervalos de líneas solapados o adyacentes de un mismo fichero se
fusionan antes de calcular las métricas, evitando contar una misma línea
varias veces.

### Métricas

Se utilizan:

- **Coverage (Recall):** proporción del contexto gold que ha sido recuperado.
- **Precision:** proporción del contexto recuperado que pertenece al gold.
- **F1:** media armónica de Coverage y Precision.

### Resultados del piloto BM25

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   1.0000 |    0.2500 | 0.4000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   1.0000 |    0.1250 | 0.2222 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   1.0000 |    0.0714 | 0.1333 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

### Observación

BM25 recupera `astropy/modeling/separable.py` desde las primeras
posiciones del ranking, por lo que el Coverage a nivel de fichero es
1.0 para todos los valores de K evaluados.

Sin embargo, los chunks recuperados de dicho fichero dentro del Top-20
(`separability_matrix`, líneas 66-102, e `is_separable`, líneas 27-63)
no se solapan con las regiones del gold context (líneas 200-248,
242-248 y 290-317).

Por ello, las métricas line-level son 0 para K = 5, 10 y 20.

Al aumentar K, la precisión a nivel de fichero disminuye porque se
recuperan más ficheros que no pertenecen al gold context, sin aumentar
la cobertura para esta tarea piloto.

Este resultado corresponde únicamente a una tarea piloto y no permite
extraer conclusiones generales sobre el rendimiento de BM25.

Captura asociada:

`docs/screenshots/07-bm25-file-line.png`

### Validación de la implementación

La implementación de las métricas se verificó mediante tests unitarios.

Se comprobaron casos de:

- coincidencia completa entre predicción y gold;
- fichero correcto sin solapamiento de líneas;
- solapamiento parcial de líneas;
- coincidencia de símbolos durante la exploración de la granularidad
  symbol-level.

Los cuatro tests finalizaron correctamente.

Comando de validación:

`python -m unittest tests.test_retrieval_metrics -v`

## Recuperación semántica

### Modelo de embeddings

Para la recuperación semántica se utiliza `microsoft/unixcoder-base` (UniXcoder),
un modelo orientado a la representación y búsqueda de código.

El modelo se ejecuta localmente sobre CPU. Los embeddings generados tienen
una dimensión de 768.

### Benchmark inicial

Antes de generar los embeddings del repositorio completo se realizó una prueba
de rendimiento sobre 100 chunks de Astropy, utilizando los mismos chunks
empleados en la recuperación BM25.

Resultados:

- Chunks totales del repositorio: 15.765
- Chunks procesados en el benchmark: 100
- Dimensión del embedding: 768
- Tiempo total: 45,98 s
- Tiempo medio por chunk: 0,460 s
- Tiempo estimado para los 15.765 chunks: 120,8 min

La generación completa de embeddings es computacionalmente más costosa que
la recuperación léxica. Sin embargo, los embeddings pueden almacenarse y
reutilizarse, evitando su recálculo para consultas posteriores sobre el mismo
estado del repositorio.

Se mantiene la ejecución local como opción principal. El uso de GPU se
considerará únicamente si, al escalar el experimento a la muestra final,
el tiempo total de generación de embeddings resulta poco práctico.

### Configuración definitiva

La recuperación semántica utiliza `microsoft/unixcoder-base` (UniXcoder).

La representación del corpus mantiene los mismos chunks utilizados por BM25,
de forma que la estrategia de recuperación sea la principal variable que
cambia entre ambos métodos.

Para cada chunk se construye una representación textual formada por:

- ruta del fichero,
- símbolo,
- código del chunk.

La codificación utiliza el modo `encoder-only` de UniXcoder, con una longitud
máxima de 512 tokens. Las representaciones de los tokens válidos se agregan
mediante mean pooling y el vector resultante se normaliza mediante norma L2.

Para el repositorio Astropy en el commit
`d16bfe05a744909de4b27f5875fe0d4ed41ce607` se generaron:

- 15.765 embeddings,
- 768 dimensiones por embedding.

Los embeddings del corpus se almacenan en caché y pueden reutilizarse para
distintas consultas mientras se mantengan constantes el repositorio, commit,
modelo y procedimiento de codificación.

### Resultados del piloto semántico

La recuperación semántica se evaluó sobre la tarea piloto
`astropy__astropy-12907` utilizando los mismos chunks y las mismas métricas
empleadas para BM25.

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   1.0000 |    0.2500 | 0.4000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   1.0000 |    0.1667 | 0.2857 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   1.0000 |    0.0714 | 0.1333 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

En este caso piloto, la recuperación semántica localiza el fichero que
contiene el contexto gold, pero los chunks recuperados en los primeros
20 resultados no solapan con las líneas gold de ContextBench.

A nivel de fichero, BM25 y la recuperación semántica presentan resultados
similares, aunque la recuperación semántica obtiene mayor precisión y F1
en K=10 para esta tarea concreta.

Este resultado corresponde únicamente a una tarea piloto y no permite
extraer conclusiones generales sobre el rendimiento relativo de ambas
estrategias.

Captura: `docs/screenshots/08-semantic-file-line.png`

### Resultados del piloto híbrido

La estrategia híbrida combina los rankings obtenidos mediante BM25 y
recuperación semántica utilizando Reciprocal Rank Fusion (RRF).

Para la fusión se utilizan los primeros 100 resultados de cada estrategia
y una constante RRF de 60. La evaluación final se mantiene en K=5, K=10
y K=20.

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   1.0000 |    0.2500 | 0.4000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   1.0000 |    0.1111 | 0.2000 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   1.0000 |    0.0667 | 0.1250 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

En esta tarea piloto, la estrategia híbrida recupera el fichero que contiene
el contexto gold, pero ninguno de los chunks recuperados en los primeros
20 resultados solapa con las líneas gold de ContextBench.

La combinación mediante RRF no mejora los resultados respecto a las
estrategias individuales en esta tarea concreta. Este resultado no permite
extraer conclusiones generales, ya que corresponde únicamente a una tarea
piloto.

Captura: `docs/screenshots/09-hybrid-file-line.png`

### Validación del pipeline BM25 generalizado

Se generalizó la preparación del repositorio para obtener dinámicamente desde
ContextBench el repositorio, su URL y el `base_commit` correspondiente a cada
tarea.

Como comprobación de regresión, se volvió a ejecutar la tarea piloto
`astropy__astropy-12907`.

El pipeline generalizado produjo 15.765 chunks y reprodujo exactamente los
resultados BM25 obtenidos previamente para K=5, K=10 y K=20.

Esto confirma que la generalización de la infraestructura no modificó el
comportamiento experimental del recuperador BM25 en la tarea piloto.

**Evidencia:** `docs/screenshots/10-bm25-generalized-pipeline.png`

### Distribución de tareas Python en ContextBench

Se analizó la distribución de tareas disponibles en ContextBench antes de
seleccionar las incidencias del mini-piloto.

El benchmark contiene 1.136 tareas, de las cuales 512 corresponden a Python,
distribuidas entre 20 repositorios.

La distribución no es uniforme. Algunos repositorios concentran una proporción
considerable de las tareas, destacando `django/django` con 129 tareas,
`huggingface/transformers` con 67 y `sympy/sympy` y `ansible/ansible` con 52
cada uno.

Debido a esta concentración, se decidió no realizar una selección aleatoria
directa sobre todas las tareas Python para el mini-piloto.

Para validar la generalización del pipeline se utilizarán aproximadamente cinco
tareas pertenecientes a cinco repositorios diferentes, mediante un
procedimiento reproducible con semilla fija.

### Selección reproducible del mini-piloto

Para validar el funcionamiento del pipeline sobre múltiples repositorios se
seleccionaron cinco tareas Python de ContextBench pertenecientes a cinco
repositorios diferentes.

La selección se realizó mediante un procedimiento pseudoaleatorio reproducible
con semilla fija `42`. Primero se seleccionaron cinco repositorios diferentes
entre los 20 repositorios con tareas Python y posteriormente una tarea de cada
repositorio seleccionado.

Las tareas seleccionadas fueron:

1. `django__django-12663` — `django/django`
2. `Significant-Gravitas__AutoGPT-4652` — `Significant-Gravitas/AutoGPT`
3. `matplotlib__matplotlib-25479` — `matplotlib/matplotlib`
4. `langchain-ai__langchain-6765` — `langchain-ai/langchain`
5. `scikit-learn__scikit-learn-25931` — `scikit-learn/scikit-learn`

El objetivo de este mini-piloto no es obtener conclusiones comparativas
definitivas, sino comprobar que el pipeline experimental funciona correctamente
sobre tareas y repositorios diferentes antes de escalar el experimento.

**Evidencia:** `docs/screenshots/11-mini-pilot-selection.png`

### Validación de BM25 sobre un segundo repositorio

Como primera comprobación del pipeline generalizado fuera de la tarea piloto
de Astropy, se ejecutó BM25 sobre la tarea `django__django-12663`, perteneciente
al repositorio `django/django`.

El pipeline obtuvo automáticamente desde ContextBench el repositorio y el
`base_commit`, clonó el repositorio, realizó el checkout del estado requerido,
generó 24.541 chunks y ejecutó posteriormente la recuperación y evaluación.

La ejecución finalizó correctamente sin necesidad de modificar manualmente el
código para adaptarlo al nuevo repositorio.

A diferencia de la tarea piloto de Astropy, en esta tarea se obtuvo solapamiento
con el gold también a nivel de líneas. Para K=20 se alcanzó una cobertura de
fichero de 1,0000 y una cobertura de líneas de 0,0685.

Estos resultados no se utilizan todavía para extraer conclusiones comparativas
sobre BM25. La finalidad de esta ejecución es validar la generalización técnica
del pipeline antes de ejecutar el mini-piloto completo.

**Evidencia:** `docs/screenshots/12-bm25-django-generalization.png`

### Validación de la generalización de la recuperación semántica

Se validó la versión generalizada del pipeline de recuperación semántica
utilizando nuevamente la tarea `astropy__astropy-12907`.

El pipeline obtuvo dinámicamente el repositorio y `base_commit` desde
ContextBench, generó los mismos 15.765 chunks y reutilizó correctamente
la caché de embeddings correspondiente al repositorio y commit.

Los resultados de evaluación coincidieron exactamente con los obtenidos
antes de la generalización:

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   1.0000 |    0.2500 | 0.4000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   1.0000 |    0.1667 | 0.2857 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   1.0000 |    0.0714 | 0.1333 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

Esto confirma que la generalización de la infraestructura no modificó
el comportamiento del recuperador semántico.

### Validación de la generalización de la recuperación híbrida

Se validó la versión generalizada del pipeline híbrido BM25 + recuperación
semántica mediante RRF utilizando nuevamente la tarea
`astropy__astropy-12907`.

El pipeline obtuvo dinámicamente la tarea, repositorio y `base_commit`,
generó los mismos 15.765 chunks y reutilizó correctamente la caché de
embeddings semánticos. Para la fusión se utilizaron los 100 primeros
resultados de BM25 y los 100 primeros resultados semánticos.

Los resultados coincidieron exactamente con los obtenidos antes de la
generalización:

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   1.0000 |    0.2500 | 0.4000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   1.0000 |    0.1111 | 0.2000 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   1.0000 |    0.0667 | 0.1250 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

La prueba confirma que la generalización de la infraestructura no alteró
el comportamiento de la estrategia híbrida.

### Recuperación semántica sobre Django

Se ejecutó la recuperación semántica generalizada sobre la tarea
`django__django-12663`, perteneciente al repositorio `django/django`
en el `base_commit` especificado por ContextBench.

Se generaron 24.541 chunks y sus correspondientes embeddings mediante
UniXcoder. El índice semántico fue almacenado en caché para su
reutilización posterior.

Los resultados obtenidos fueron:

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   0.0000 |    0.0000 | 0.0000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   0.0000 |    0.0000 | 0.0000 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   0.0000 |    0.0000 | 0.0000 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

En esta tarea concreta, la estrategia semántica no recuperó ningún
fichero perteneciente al contexto gold dentro de los primeros 20
resultados. Este resultado contrasta con BM25, que alcanzó una cobertura
de fichero de 1.0000 en K=20.

El resultado corresponde únicamente a esta tarea y no permite todavía
extraer conclusiones generales sobre la superioridad de una estrategia.

**Evidencia:** `docs/screenshots/13-semantic-django-generalization.png`

### Recuperación híbrida sobre Django

Se ejecutó la estrategia híbrida BM25 + recuperación semántica mediante
RRF sobre la tarea `django__django-12663`.

El pipeline reutilizó correctamente los 24.541 embeddings previamente
almacenados para el repositorio y commit, calculando únicamente el
embedding correspondiente al issue. Para RRF se utilizaron los primeros
100 resultados de cada estrategia.

Los resultados obtenidos fueron:

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   0.1667 |    0.3333 | 0.2222 |
| 5   | line  |   0.0479 |    0.0809 | 0.0602 |
| 10  | file  |   0.1667 |    0.1250 | 0.1429 |
| 10  | line  |   0.0479 |    0.0449 | 0.0464 |
| 20  | file  |   0.1667 |    0.0714 | 0.1000 |
| 20  | line  |   0.0479 |    0.0218 | 0.0299 |

En esta tarea, la combinación mediante RRF no mejoró sistemáticamente
a BM25. El híbrido obtuvo un F1 de fichero ligeramente superior en K=5,
pero en K=20 BM25 alcanzó una cobertura de fichero de 1.0000 frente a
0.1667 del híbrido.

Estos resultados corresponden a una única tarea y no permiten todavía
extraer conclusiones generales sobre las estrategias.

**Evidencia:** `docs/screenshots/14-hybrid-django-generalization.png`

### BM25 sobre AutoGPT

Se ejecutó BM25 sobre la tarea
`Significant-Gravitas__AutoGPT-4652`, utilizando el `base_commit`
`9150f32f8b8602395534795ddd2d930a1684e419`.

El corpus resultante contiene 741 chunks.

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   0.0000 |    0.0000 | 0.0000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   0.0000 |    0.0000 | 0.0000 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   0.0000 |    0.0000 | 0.0000 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

BM25 no recuperó contexto gold dentro de los primeros 20 resultados
para esta tarea. El resultado se conserva como parte del mini-piloto
sin extraer todavía conclusiones generales.

### Recuperación semántica sobre AutoGPT

Se ejecutó la recuperación semántica sobre la tarea
`Significant-Gravitas__AutoGPT-4652`.

El corpus contiene 741 chunks, cuyos embeddings fueron generados mediante
UniXcoder y almacenados en caché para su reutilización posterior.

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   0.0000 |    0.0000 | 0.0000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   0.0000 |    0.0000 | 0.0000 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   0.0000 |    0.0000 | 0.0000 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

La estrategia semántica no recuperó contexto gold dentro de los primeros
20 resultados para esta tarea. Al igual que en BM25, el resultado se
conserva como parte del mini-piloto sin extraer todavía conclusiones
generales.

### Comprobación de cobertura del gold en AutoGPT

Debido a que BM25 y la recuperación semántica obtuvieron métricas nulas
hasta K=20 en la tarea `Significant-Gravitas__AutoGPT-4652`, se comprobó
si el contexto gold estaba representado en el corpus generado por el
chunking.

El contexto gold contiene 89 líneas distintas en
`autogpt/memory/message_history.py`. De ellas, 82 están cubiertas por al
menos un chunk del corpus, lo que supone una cobertura máxima posible de
0,9213.

Las líneas 14-20 no están representadas por ningún chunk, mientras que
las regiones comprendidas entre las líneas 123-204 sí están completamente
cubiertas.

Por tanto, las métricas nulas obtenidas por BM25 y recuperación semántica
en K=5, K=10 y K=20 no pueden atribuirse únicamente a la ausencia del
contexto relevante en el corpus. La mayor parte del gold era recuperable,
pero no apareció entre los primeros 20 resultados de estas estrategias.

La ausencia de las líneas 14-20 es coherente con las limitaciones conocidas
del chunking estructural utilizado, que no genera chunks independientes
para imports o código a nivel de módulo.

**Evidencia:** `docs/screenshots/16-autogpt-gold-coverage.png`

### Recuperación BM25 sobre LangChain

Se ejecutó la estrategia BM25 sobre la tarea
`langchain-ai__langchain-6765`, correspondiente al repositorio
`langchain-ai/langchain` en el commit
`ba622764cb7ccf4667878289f959857348ef8c19`.

El corpus generado mediante el chunking estructural contiene 5.751 chunks.

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   1.0000 |    0.3333 | 0.5000 |
| 5   | line  |   1.0000 |    0.0976 | 0.1778 |
| 10  | file  |   1.0000 |    0.1429 | 0.2500 |
| 10  | line  |   1.0000 |    0.0476 | 0.0909 |
| 20  | file  |   1.0000 |    0.0909 | 0.1667 |
| 20  | line  |   1.0000 |    0.0249 | 0.0486 |

BM25 recuperó todo el contexto gold ya en K=5, tanto a nivel de fichero
como de línea. Al aumentar K, la cobertura se mantuvo en 1.0000, mientras
que la precisión y el F1 disminuyeron debido a la incorporación de
resultados adicionales no pertenecientes al contexto gold.

Este resultado ilustra la utilidad de evaluar distintos valores de K:
aumentar el número de chunks recuperados no implica necesariamente una
selección más precisa del contexto relevante.

### Recuperación BM25 sobre scikit-learn

Se ejecutó la estrategia BM25 sobre la tarea
`scikit-learn__scikit-learn-25931`, correspondiente al repositorio
`scikit-learn/scikit-learn` en el commit
`e3d1f9ac39e4bf0f31430e779acc50fb05fe1b64`.

El corpus generado mediante el chunking estructural contiene 9.685 chunks.

| K   | Nivel | Coverage | Precision |     F1 |
| --- | ----- | -------: | --------: | -----: |
| 5   | file  |   0.0000 |    0.0000 | 0.0000 |
| 5   | line  |   0.0000 |    0.0000 | 0.0000 |
| 10  | file  |   0.0000 |    0.0000 | 0.0000 |
| 10  | line  |   0.0000 |    0.0000 | 0.0000 |
| 20  | file  |   0.0000 |    0.0000 | 0.0000 |
| 20  | line  |   0.0000 |    0.0000 | 0.0000 |

BM25 no recuperó contexto gold dentro de los primeros 20 resultados para
esta tarea. El resultado se conserva como parte del mini-piloto y no se
utiliza de forma aislada para extraer conclusiones generales sobre el
rendimiento de la estrategia.

## Automatización del mini-piloto de recuperación

Se automatizó la ejecución conjunta de las tres estrategias de recuperación
evaluadas en el trabajo: BM25, recuperación semántica mediante UniXcoder y
recuperación híbrida mediante Reciprocal Rank Fusion (RRF).

El runner experimental reutiliza para cada tarea el mismo repositorio en el
`base_commit` indicado por ContextBench y el mismo corpus de chunks para las
tres estrategias. Los rankings obtenidos se evalúan para K=5, K=10 y K=20
a nivel de fichero y línea.

La ejecución automatizada se realizó sobre las cinco tareas seleccionadas
previamente para el mini-piloto:

- `django__django-12663`
- `Significant-Gravitas__AutoGPT-4652`
- `matplotlib__matplotlib-25479`
- `langchain-ai__langchain-6765`
- `scikit-learn__scikit-learn-25931`

La ejecución finalizó correctamente para las cinco tareas y generó 90 filas
de resultados:

5 tareas × 3 estrategias × 3 valores de K × 2 niveles de evaluación = 90.

Los resultados se almacenaron de forma estructurada en:

`results/retrieval_results.csv`

El fichero contiene, para cada combinación experimental, el identificador de
la tarea, la estrategia de recuperación, K, el nivel de evaluación y las
métricas de coverage, precision y F1.

La automatización no modifica las estrategias de recuperación ni las métricas
utilizadas previamente, sino que permite ejecutar de forma reproducible el
mismo procedimiento sobre múltiples tareas y reducir errores derivados de la
recopilación manual de resultados.

**Evidencia:** `docs/screenshots/17-mini-pilot-automated.png`

## Validación del pipeline de recuperación semántica

Durante el análisis del mini-piloto se observó que la recuperación semántica
mediante UniXcoder no recuperaba contexto gold dentro de Top-5, Top-10 ni
Top-20 para las cinco tareas seleccionadas. Antes de interpretar este
resultado como comportamiento del método, se realizaron comprobaciones
adicionales para descartar un fallo básico de implementación.

En la tarea `django__django-12663` se inspeccionó el ranking semántico completo.
Los seis ficheros gold estaban presentes en el ranking, aunque su primera
aparición se producía en posiciones alejadas del Top-20. La mejor posición
observada fue 654 y la más baja 4492.

Posteriormente se realizó una prueba de autorrecuperación utilizando como
consulta la misma representación textual de un chunk existente en el corpus.
El chunk seleccionado se encontraba aproximadamente en la mitad del corpus,
evitando seleccionar manualmente un caso favorable.

El chunk utilizado fue:

- Fichero: `tests/distinct_on_fields/tests.py`
- Símbolo: `DistinctOnTests.test_transform`
- Líneas: 101-109

El sistema recuperó el mismo chunk en la posición 1 con una similitud coseno
de 1.000000.

Estas comprobaciones indican que los embeddings almacenados mantienen una
correspondencia coherente con los chunks y que el pipeline semántico es capaz
de recuperar correctamente una consulta idéntica a una unidad indexada.
Por tanto, no se encontraron indicios de que los resultados nulos observados
en Top-5, Top-10 y Top-20 se deban a un fallo básico de generación,
almacenamiento o asociación de los embeddings.

Este diagnóstico no implica que UniXcoder sea incapaz de recuperar contexto
relevante en general, sino que, para las consultas y tareas analizadas en el
mini-piloto, los chunks pertenecientes a los ficheros gold no fueron
posicionados dentro de los valores de K evaluados.

**Evidencias:**

- `docs/screenshots/19-semantic-gold-rank-django.png`
- `docs/screenshots/20-semantic-self-retrieval.png`

## Resultados agregados del mini-piloto

Tras completar la ejecución automatizada de las cinco tareas del mini-piloto,
se calcularon macro-promedios de las métricas de recuperación. Cada tarea
contribuye con el mismo peso al promedio, independientemente del tamaño del
repositorio o de la cantidad de contexto gold.

Los resultados agregados fueron:

| Método        |   K | Nivel   | Coverage | Precision |     F1 |
| ------------- | --: | ------- | -------: | --------: | -----: |
| BM25          |   5 | fichero |   0.2333 |    0.1167 | 0.1400 |
| BM25          |   5 | línea   |   0.2096 |    0.0406 | 0.0487 |
| BM25          |  10 | fichero |   0.3333 |    0.0971 | 0.1379 |
| BM25          |  10 | línea   |   0.2407 |    0.0517 | 0.0595 |
| BM25          |  20 | fichero |   0.5000 |    0.1268 | 0.1921 |
| BM25          |  20 | línea   |   0.2844 |    0.0617 | 0.0775 |
| UniXcoder     |   5 | fichero |   0.0000 |    0.0000 | 0.0000 |
| UniXcoder     |   5 | línea   |   0.0000 |    0.0000 | 0.0000 |
| UniXcoder     |  10 | fichero |   0.0000 |    0.0000 | 0.0000 |
| UniXcoder     |  10 | línea   |   0.0000 |    0.0000 | 0.0000 |
| UniXcoder     |  20 | fichero |   0.0000 |    0.0000 | 0.0000 |
| UniXcoder     |  20 | línea   |   0.0000 |    0.0000 | 0.0000 |
| Híbrido (RRF) |   5 | fichero |   0.0333 |    0.0667 | 0.0444 |
| Híbrido (RRF) |   5 | línea   |   0.0096 |    0.0162 | 0.0120 |
| Híbrido (RRF) |  10 | fichero |   0.2333 |    0.0450 | 0.0649 |
| Híbrido (RRF) |  10 | línea   |   0.2096 |    0.0141 | 0.0194 |
| Híbrido (RRF) |  20 | fichero |   0.2333 |    0.0254 | 0.0411 |
| Híbrido (RRF) |  20 | línea   |   0.2096 |    0.0071 | 0.0114 |

En este mini-piloto, BM25 obtuvo los mayores macro-promedios de F1 tanto a
nivel de fichero como de línea. Su mejor resultado se obtuvo con K=20, con
un F1 de 0.1921 a nivel de fichero y 0.0775 a nivel de línea.

La estrategia semántica mediante UniXcoder no recuperó contexto gold dentro
de Top-5, Top-10 ni Top-20 en las cinco tareas seleccionadas. Las
comprobaciones adicionales realizadas sobre el pipeline semántico no
mostraron indicios de un fallo básico en la generación, almacenamiento o
asociación de los embeddings.

La estrategia híbrida mediante RRF produjo resultados distintos de cero,
pero no mejoró los macro-promedios obtenidos por BM25. Este comportamiento
muestra que la combinación de recuperación léxica y semántica no garantiza
por sí misma una mejora del ranking.

Estos resultados se consideran preliminares debido al reducido tamaño del
mini-piloto. Su finalidad es validar la infraestructura experimental,
detectar posibles problemas y comprobar el comportamiento de las estrategias
antes de ejecutar la muestra final. No se utilizan para concluir que BM25
sea superior de forma general.

A partir de estos resultados se congela la configuración principal de
recuperación para la siguiente fase experimental:

- Estrategias: BM25, UniXcoder y combinación híbrida mediante RRF.
- Mismo chunking para las tres estrategias.
- Consulta: `problem_statement` de ContextBench.
- K: 5, 10 y 20.
- Evaluación: nivel de fichero y nivel de línea.
- Métricas: coverage, precision y F1.
- Parámetro RRF: k=60.
- Profundidad de rankings utilizados para la fusión: 100.

La configuración no se modificará en función de qué estrategia obtenga
mejores o peores resultados. Solo se realizarán cambios si se identifica un
error de implementación que comprometa la validez del experimento.

**Evidencia:** `docs/screenshots/18-mini-pilot-macro-results.png`

**Resultados reproducibles:**

- `results/retrieval_results.csv`
- `results/retrieval_summary.csv`

## Definición de la muestra experimental final

Una vez validado el pipeline mediante el mini-piloto, se fija la muestra
objetivo para la evaluación final de las estrategias de recuperación.

La muestra estará formada por 50 tareas de ContextBench que cumplan los
siguientes criterios:

- Lenguaje: Python.
- Tamaño objetivo: 50 tareas.
- Selección reproducible mediante semilla fija `seed=42`.
- Máximo de 5 tareas por repositorio.
- Ningún repositorio podrá representar, por tanto, más del 10 % de la muestra.
- La selección se realizará antes de ejecutar y analizar los resultados
  finales de recuperación.
- Las tareas no se seleccionarán ni descartarán en función del rendimiento
  obtenido por BM25, UniXcoder o RRF.

El límite por repositorio se introduce para reducir la concentración de la
muestra en los proyectos con mayor representación dentro de ContextBench y
aumentar la diversidad de repositorios evaluados.

El tamaño de 50 tareas se establece como un compromiso entre diversidad de
la muestra, coste computacional y viabilidad temporal del experimento. No se
asume que este tamaño garantice representatividad estadística del conjunto
completo de ContextBench.

La selección obtenida mediante estas reglas quedará fijada antes de comenzar
la ejecución experimental final.

### Resultado de la selección de la muestra final

Se ejecutó el procedimiento de selección reproducible definido previamente
para obtener la muestra experimental final.

El resultado fue:

- Tareas Python disponibles en ContextBench: 512.
- Repositorios Python disponibles: 20.
- Tareas seleccionadas: 50.
- Repositorios representados: 20.
- Máximo observado de tareas por repositorio: 3.
- Máximo peso de un único repositorio en la muestra: 6 %.
- Semilla utilizada: `42`.
- Límite previamente establecido: máximo 5 tareas por repositorio.

La selección resultante presenta representación de los 20 repositorios Python
disponibles en ContextBench. Aunque el límite máximo establecido era de cinco
tareas por repositorio, el procedimiento de selección por rondas produjo una
distribución más equilibrada, con entre una y tres tareas por repositorio.

La lista exacta de tareas seleccionadas se almacena en
`results/final_tasks.csv`. Este fichero fija la muestra que se utilizará en
la evaluación final y evita realizar modificaciones posteriores en función
de los resultados obtenidos por las estrategias de recuperación.

**Evidencia:** `docs/screenshots/21-final-sample-selection.png`

### Estimación del coste computacional de la recuperación semántica

Antes de ejecutar la evaluación final se realizó una medición del coste de generación de embeddings con _UniXcoder_ sobre uno de los estados de repositorio incluidos en la muestra final.

La prueba se realizó sobre `scikit-learn/scikit-learn`, en el commit `586f4318ffcdfbd9a1093f35ad43e81983740b66`, utilizando la misma configuración semántica definida para el experimento final (`batch_size=8`).

Se procesaron 10.049 chunks en 4.231,79 segundos (1,18 horas), obteniendo una velocidad aproximada de 2,37 chunks por segundo, equivalentes a 142,48 chunks por minuto.

A partir de los 567.285 chunks pendientes inicialmente en la muestra final, esta velocidad supone una estimación lineal aproximada de 66,36 horas de cálculo. Tras generar durante el benchmark los embeddings correspondientes a este estado, quedan aproximadamente 557.236 chunks, con una proyección de 65,18 horas adicionales.

Esta estimación se utiliza únicamente para planificar la ejecución computacional. El tiempo real puede variar entre repositorios debido a diferencias en la longitud y contenido de los chunks.

**Evidencia:** `docs/screenshots/22-semantic-performance-benchmark.png`

### Finalización de la evaluación de recuperación

Se completó la evaluación final de las tres estrategias de recuperación sobre la muestra experimental de 50 tareas de ContextBench.

Para cada tarea se evaluaron BM25, recuperación semántica mediante _UniXcoder_ y recuperación híbrida mediante _Reciprocal Rank Fusion_ (RRF), utilizando K=5, K=10 y K=20 y métricas a nivel de fichero y línea.

La ejecución produjo 900 filas de resultados:

- 50 tareas.
- 3 estrategias de recuperación.
- 3 valores de K.
- 2 niveles de evaluación.

La validación posterior confirmó 50 identificadores de tarea únicos y 18 combinaciones de resultados para cada tarea. No se registraron fallos durante la ejecución final.

Por tanto, el conjunto de resultados de recuperación se considera completo y válido para iniciar el análisis agregado.

**Resultados:** `results/final_retrieval_results.csv`

**Evidencia:** `docs/screenshots/23-final-retrieval-complete.png`

### Resultados agregados de la evaluación final de recuperación

Tras completar la evaluación sobre las 50 tareas seleccionadas, se agregaron los
resultados mediante macro-promedio por tarea. De esta forma, cada tarea tiene el
mismo peso en el resultado agregado, independientemente de sus características.

Se evaluaron las tres estrategias de recuperación (BM25, UniXcoder y RRF) para
K=5, K=10 y K=20, tanto a nivel de fichero como de línea.

| Método    |   K | Nivel | Coverage | Precision |     F1 |
| --------- | --: | ----- | -------: | --------: | -----: |
| BM25      |   5 | file  |   0.4033 |    0.2337 | 0.2578 |
| BM25      |   5 | line  |   0.1740 |    0.1352 | 0.1332 |
| BM25      |  10 | file  |   0.4757 |    0.1911 | 0.2438 |
| BM25      |  10 | line  |   0.2381 |    0.0991 | 0.1228 |
| BM25      |  20 | file  |   0.5652 |    0.1307 | 0.1939 |
| BM25      |  20 | line  |   0.2733 |    0.0627 | 0.0912 |
| UniXcoder |   5 | file  |   0.2617 |    0.1480 | 0.1673 |
| UniXcoder |   5 | line  |   0.1065 |    0.0901 | 0.0880 |
| UniXcoder |  10 | file  |   0.3289 |    0.1216 | 0.1604 |
| UniXcoder |  10 | line  |   0.1547 |    0.0631 | 0.0784 |
| UniXcoder |  20 | file  |   0.4369 |    0.1024 | 0.1521 |
| UniXcoder |  20 | line  |   0.1868 |    0.0404 | 0.0598 |
| RRF       |   5 | file  |   0.3556 |    0.2337 | 0.2505 |
| RRF       |   5 | line  |   0.1483 |    0.1229 | 0.1190 |
| RRF       |  10 | file  |   0.4273 |    0.1741 | 0.2222 |
| RRF       |  10 | line  |   0.2015 |    0.0855 | 0.1084 |
| RRF       |  20 | file  |   0.5629 |    0.1225 | 0.1862 |
| RRF       |  20 | line  |   0.2546 |    0.0555 | 0.0841 |

La validación del fichero agregado confirmó que las 18 combinaciones
correspondientes a 3 métodos, 3 valores de K y 2 niveles de evaluación contienen
exactamente 50 tareas cada una.

Los resultados muestran que, en la muestra evaluada, BM25 obtiene los mayores
valores de F1 en todas las configuraciones analizadas. La recuperación semántica
mediante UniXcoder presenta resultados inferiores a BM25 en las métricas agregadas de la muestra evaluada, mientras que la estrategia híbrida RRF se aproxima a BM25 pero no lo supera en F1.

También se observa un patrón consistente al aumentar K: aumenta la cobertura del
contexto gold, mientras disminuyen la precisión y el F1. Este comportamiento
refleja el compromiso entre recuperar una mayor proporción del contexto relevante
y añadir una mayor cantidad de contexto no relevante.

Estos resultados describen exclusivamente la calidad de la etapa de recuperación.
La evaluación downstream permitirá analizar posteriormente si las diferencias
observadas en retrieval se traducen o no en diferencias en la capacidad del LLM
para resolver los issues.

**Resultados:** `results/final_retrieval_summary.csv`

**Evidencia:** `docs/screenshots/24-final-retrieval-summary.png`

#### Análisis de resultados por tarea

Como complemento a las métricas agregadas, se comparó el F1 de las tres
estrategias individualmente para cada tarea, manteniendo fijos K y el nivel de
evaluación. Las tareas en las que los tres métodos obtuvieron F1=0 se
contabilizaron por separado y los empates con F1>0 no se asignaron
arbitrariamente a ningún método.

|   K | Nivel | BM25 | UniXcoder | RRF | Empates | Todos F1=0 |
| --: | ----- | ---: | --------: | --: | ------: | ---------: |
|   5 | file  |   12 |         7 |  12 |      10 |          9 |
|   5 | line  |   13 |         5 |   9 |       0 |         23 |
|  10 | file  |   17 |        12 |   8 |       5 |          8 |
|  10 | line  |   14 |         8 |  12 |       0 |         16 |
|  20 | file  |   17 |        12 |  10 |       5 |          6 |
|  20 | line  |   19 |         8 |   9 |       0 |         14 |

BM25 es el método con mayor número de victorias individuales en cinco de las
seis configuraciones y empata con RRF en K=5 a nivel de fichero. Esto es
coherente con su mejor rendimiento agregado en F1.

No obstante, UniXcoder y RRF obtienen el mejor F1 en determinados subconjuntos
de tareas. Por tanto, los resultados no indican que una estrategia domine
necesariamente en todos los issues, sino que existen diferencias de
comportamiento entre tareas.

También se observa que el número de tareas en las que los tres métodos obtienen
F1=0 disminuye al aumentar K. A nivel de línea pasa de 23 tareas con K=5 a 14
con K=20, lo que es consistente con el aumento de cobertura observado en los
resultados agregados.

#### Cierre de la fase de recuperación

El análisis por tarea confirma que el mejor rendimiento agregado de BM25 no
implica que esta estrategia sea superior en todos los issues. Existen tareas
concretas en las que UniXcoder o RRF obtienen un F1 superior.

Como ejemplos ilustrativos para K=10 a nivel de línea:

- `keras-team__keras-18871`: BM25 obtiene el mayor F1 (0.6880), frente a
  UniXcoder (0.5090) y RRF (0.5710).
- `sympy__sympy-16886`: UniXcoder obtiene el mayor F1 (0.4363), frente a
  BM25 (0.2181) y RRF (0.2847).
- `sphinx-doc__sphinx-9461`: RRF obtiene F1=0.1880, mientras que BM25 y
  UniXcoder obtienen F1=0.

Estos casos se utilizan únicamente como ejemplos ilustrativos de la variabilidad
observada entre tareas y no como evidencia adicional seleccionada para modificar
las conclusiones agregadas.

En consecuencia, en la muestra evaluada de 50 tareas, BM25 presenta el mejor
rendimiento agregado en F1, pero ninguna de las estrategias puede considerarse
dominante para todos los issues.

Con este análisis se considera cerrada la fase experimental de recuperación.
La siguiente fase evaluará si las diferencias observadas en la calidad del
contexto recuperado se traducen en diferencias en la capacidad de un LLM para
resolver los issues.

#### Inspección cualitativa de rankings

Como análisis complementario, se inspeccionaron los rankings de tres tareas
ilustrativas para K=10 a nivel de línea, sin modificar la configuración
experimental ni las estrategias de recuperación.

En `keras-team__keras-18871`, BM25 obtuvo el mayor F1 a nivel de línea
(0.6880). En su Top-10 aparecieron tres chunks con solapamiento con el contexto
gold, frente a dos en UniXcoder. RRF también recuperó tres chunks con
solapamiento, aunque obtuvo un F1 inferior a BM25.

En `sympy__sympy-16886`, UniXcoder obtuvo el mayor F1 (0.4363), aunque los tres
métodos recuperaron dos chunks con solapamiento con el gold dentro del Top-10.
Esto muestra que el número de chunks con solapamiento no explica por sí solo el
resultado: los métodos recuperan conjuntos de chunks con diferentes rangos de
líneas, lo que afecta a la precisión y al F1 a nivel de línea.

El caso `sphinx-doc__sphinx-9461` ilustra el comportamiento de la fusión RRF.
El chunk `Documenter.filter_members`, situado en las líneas 669-818 de
`sphinx/ext/autodoc/__init__.py`, ocupaba la posición 78 en BM25 y la posición
39 en UniXcoder, por lo que no aparecía en el Top-10 de ninguno de los dos
métodos. Al combinar ambos rankings mediante RRF, el chunk ascendió hasta la
posición 6 y pasó a formar parte del contexto recuperado para K=10. Esto explica
que RRF obtuviera F1=0.1880 en esta tarea mientras BM25 y UniXcoder obtuvieron
F1=0.

Esta inspección se utiliza únicamente como análisis cualitativo ilustrativo de
los resultados ya obtenidos y no se empleó para modificar parámetros,
seleccionar nuevas configuraciones ni alterar las conclusiones agregadas.

**Evidencia:**

- `docs/screenshots/25-rrf-ranking-inspection-sphinx.png`
- `docs/screenshots/26-rrf-gold-ranks-sphinx.png`

#### Auditoría de las métricas de recuperación

Antes de iniciar la evaluación downstream se realizó una revisión adicional de
la implementación de las métricas de recuperación.

Se ampliaron los tests unitarios para comprobar ocho casos, incluyendo
coincidencia completa, ausencia y solapamiento parcial de líneas, múltiples
ficheros, fichero incorrecto e intervalos solapados tanto en la predicción como
en el contexto gold. Los ocho tests finalizaron correctamente.

También se verificaron las 50 tareas de la muestra experimental para comprobar
la validez del contexto gold. Ninguna tarea presentó un `gold_context` vacío ni
intervalos con límites de línea inválidos.

Estas comprobaciones no modificaron la implementación de las métricas ni los
resultados experimentales, sino que se realizaron como validación adicional de
su corrección antes de iniciar la fase downstream.

**Evidencia:** `docs/screenshots/27-retrieval-metrics-audit.png`

#### Auditoría del pipeline de recuperación

Antes de iniciar la evaluación downstream se revisó adicionalmente el pipeline
de recuperación para comprobar la comparabilidad entre estrategias y descartar
posibles filtraciones de información del contexto gold.

La inspección del pipeline confirmó que BM25 y UniXcoder utilizan exclusivamente
el `problem_statement` como consulta y reciben el mismo corpus de chunks,
construido a partir del repositorio en el `base_commit` correspondiente.
El `gold_context` se utiliza únicamente después de generar los rankings para
calcular las métricas, mientras que `patch` y `test_patch` no intervienen en la
recuperación.

También se revisó la implementación de RRF. La fusión utiliza únicamente las
posiciones de los resultados de BM25 y UniXcoder, con `rrf_k=60` y una
profundidad de fusión de 100 resultados por método.

Como comprobación adicional de la caché semántica, se verificó el determinismo
del chunking sobre `sphinx-doc__sphinx`: dos ejecuciones independientes
produjeron 6071 chunks en exactamente el mismo orden, sin diferencias entre
posiciones.

Finalmente, se validaron las cachés semánticas correspondientes a las 50 tareas
de la muestra final. Las 50 cachés utilizadas presentaron metadatos coherentes
para repositorio, commit, modelo, modo de encoding y longitud máxima, y el
número declarado de chunks coincidió con el número de embeddings almacenados.
No se detectaron errores en esta comprobación.

La caché semántica no almacena actualmente una huella de la identidad y el orden
de los chunks, por lo que esta validación podría reforzarse en futuras versiones.
No obstante, las comprobaciones de determinismo, metadatos y autorrecuperación
realizadas no proporcionaron indicios de una desalineación entre chunks y
embeddings en los experimentos ejecutados.

**Evidencia:** `docs/screenshots/28-semantic-cache-audit.png`

#### Auditoría de la muestra final y de la agregación

Antes de iniciar la evaluación downstream se realizó una comprobación adicional
de la integridad de la muestra experimental y de los resultados finales de
recuperación.

La muestra final contiene 50 tareas únicas pertenecientes a 20 repositorios,
sin identificadores duplicados. El máximo observado fue de tres tareas por
repositorio, equivalente al 6 % de la muestra.

Los resultados finales contienen exactamente las mismas 50 tareas seleccionadas,
sin tareas ausentes ni adicionales. Cada tarea presenta las 18 combinaciones
experimentales previstas (3 métodos × 3 valores de K × 2 niveles), sin
combinaciones duplicadas, para un total de 900 filas.

También se recalcularon independientemente los macro-promedios de coverage,
precision y F1 directamente a partir de las 900 filas originales. Las 18
combinaciones recalculadas coincidieron numéricamente con
`results/final_retrieval_summary.csv`, salvo diferencias del orden de 10^-17
atribuibles a la representación en coma flotante.

El recálculo confirmó además que BM25 obtiene el mayor F1 agregado en las seis
configuraciones formadas por K={5,10,20} y los niveles de fichero y línea.

Estas comprobaciones no modificaron los resultados experimentales y se
realizaron para validar de forma independiente la integridad de la muestra y
el procedimiento de agregación.

**Evidencias:**

- `docs/screenshots/29-final-sample-results-audit.png`
- `docs/screenshots/30-final-aggregation-audit.png`

### Preparación de la evaluación downstream con LLM

Se inició la preparación de la fase downstream, cuyo objetivo es evaluar si las diferencias observadas entre las estrategias de recuperación se traducen en diferencias en la capacidad de un LLM para resolver los issues.

Como requisito de diseño, el LLM recibirá únicamente el `problem_statement` y el contexto proporcionado por la estrategia de recuperación correspondiente. El `gold_context`, el patch de referencia y el `test_patch` no se utilizarán como entrada del modelo, evitando así fuga de información (_data leakage_).

Se configuró el SDK `google-genai` (versión 2.30.0) y se validó correctamente el acceso a Gemini Developer API desde el entorno experimental.

Como candidato inicial se está evaluando `gemini-3.5-flash-lite`. Se comprobó mediante una llamada mínima que el modelo puede generar respuestas correctamente. Para el proyecto `tfm-context-retrieval`, Google AI Studio mostró un límite gratuito para generación de texto de 15 RPM, 250K TPM y 500 RPD, suficiente en número de peticiones para un diseño potencial de 50 tareas × 3 estrategias de recuperación (150 generaciones).

La selección del modelo todavía no se considera congelada. Antes se realizará un piloto con un issue real de ContextBench para comprobar su capacidad para generar un patch utilizable.

**Estado:** configuración técnica validada; modelo downstream todavía provisional.

**Evidencia:**

- docs/screenshots/32-gemini-free-tier-limits.png

### Evaluación de los patches generados

Para evaluar si los _patches_ generados por el LLM resuelven realmente cada _issue_, se utilizará el _harness_ de SWE-bench.

> Utilizamos el _harness_ de SWE-bench para evaluar de forma reproducible si los _patches_ generados por el LLM resuelven cada instancia, evitando definir manualmente un procedimiento de _testing_ diferente para cada repositorio.

### Primer piloto downstream validado

Se validó el pipeline downstream sobre la instancia `pytest-dev__pytest-5809`, primera tarea de la muestra final, utilizando recuperación BM25 con Top-K=10 y `gemini-3.5-flash-lite` como modelo candidato durante el piloto técnico.

El flujo evaluado fue:

`issue → recuperación BM25 Top-10 → prompt con contexto recuperado → generación de patch → aplicación del patch → evaluación mediante SWE-bench`.

El patch generado fue aplicado correctamente por el harness (`patch_successfully_applied=True`) y el grader oficial de SWE-bench clasificó la instancia como resuelta (`resolved=True`, `infra_failure=False`).

El test `FAIL_TO_PASS` fue resuelto correctamente:

- `testing/test_pastebin.py::TestPaste::test_create_new_paste`

Además, los tres tests `PASS_TO_PASS` continuaron pasando, sin introducir regresiones en los tests controlados por la instancia.

Este resultado valida técnicamente el pipeline completo para una instancia piloto. No se utiliza para modificar la configuración experimental ni permite extraer conclusiones comparativas entre las estrategias de recuperación.

Debido a incompatibilidades de infraestructura entre SWE-bench 5.0.2, Windows y Podman, la ejecución de los tests y la generación del informe final tuvieron que separarse: los tests se ejecutaron mediante el harness y el informe se regeneró posteriormente mediante `rewrite_reports=True` a partir del `test_output.txt` producido por la misma ejecución.

**Evidencia:** `docs/screenshots/33-first-downstream-pass.png`

### Validación del registro de consumo de tokens

Se comprobó que la API de Gemini proporciona metadatos de uso para cada generación, permitiendo registrar el consumo real de tokens durante la evaluación downstream.

En una ejecución piloto de `pytest-dev__pytest-5809` utilizando BM25 con K=10 y `gemini-3.5-flash-lite`, la API reportó:

- tokens de entrada: 3163;
- tokens de salida: 330;
- tokens de razonamiento reportados: ninguno;
- tokens totales: 3493.

Esta información se utilizará como dato auxiliar durante la evaluación downstream para controlar el consumo de la API y analizar el volumen de contexto procesado por cada estrategia. No se utilizará como métrica principal para determinar la calidad de las estrategias de recuperación.

**Evidencia:** `docs/screenshots/34-downstream-token-usage.png`

### Congelación del protocolo de evaluación downstream

Tras validar técnicamente el pipeline de generación y el registro de artefactos, se congela la configuración que se utilizará en la evaluación downstream.

La configuración fijada es:

- estrategias de recuperación: BM25, UniXcoder y RRF;
- muestra: las 50 tareas previamente seleccionadas y congeladas;
- K: 10 chunks recuperados por condición;
- LLM: `gemini-3.5-flash-lite`;
- máximo de tokens de salida: 4096;
- nivel de razonamiento: `minimal`;
- una única generación por condición (Pass@1);
- misma plantilla de prompt para las tres estrategias;
- mismo procedimiento de aplicación y evaluación mediante SWE-bench.

No se fijan explícitamente `temperature`, `top_p` ni `top_k` de generación, utilizándose el comportamiento por defecto del modelo.

El valor K=10 se selecciona como punto intermedio entre K=5, K=10 y K=20, buscando un compromiso entre cantidad de contexto y ruido. No se selecciona retrospectivamente en función de la estrategia que obtuvo mejores resultados de retrieval.

`gemini-3.5-flash-lite` se selecciona por su disponibilidad y viabilidad para ejecutar el volumen previsto de generaciones, y no por el resultado obtenido en la primera tarea piloto.

Para cada generación se conservarán como artefactos experimentales:

- el prompt exacto enviado al modelo;
- el patch generado;
- la configuración utilizada;
- los tokens de entrada;
- los tokens de salida;
- los tokens de razonamiento reportados;
- los tokens totales;
- posteriormente, el resultado de evaluación mediante SWE-bench.

Los prompts contienen únicamente el `problem_statement` y los chunks proporcionados por la estrategia de recuperación. No se proporciona al LLM `gold_context`, el patch de referencia ni `test_patch`.

Los errores de infraestructura o del proveedor se distinguirán de los fallos de resolución. Un patch generado con formato inválido o no aplicable se considerará un resultado de la generación y no se regenerará automáticamente, manteniendo una única generación por condición.

Esta configuración se congela antes de ejecutar la evaluación downstream comparativa para evitar modificar el protocolo en función de los resultados posteriores.

## Validación de la capa reutilizable de generación downstream

Se ha refactorizado el pipeline downstream para separar la recuperación de contexto y la generación mediante LLM en componentes reutilizables.

La capa de recuperación fue validada para las tres estrategias experimentales:

- BM25;
- UniXcoder;
- RRF.

En los tres casos se utiliza `K=10` como contexto proporcionado al LLM. Para RRF se mantiene una profundidad de fusión de 100 resultados, coherente con el experimento de recuperación previo. La recuperación semántica reutiliza las cachés de embeddings generadas durante dicho experimento.

La configuración de generación queda fijada en:

- modelo: `gemini-3.5-flash-lite`;
- `K=10`;
- `max_output_tokens=4096`;
- `thinking_level="minimal"`;
- una única generación válida por condición (Pass@1).

Se implementó además una política de reintentos controlados para errores temporales del proveedor. Los errores HTTP 429 y 503 pueden reintentarse hasta un máximo de tres intentos, mientras que los errores no considerados temporales se propagan sin reintento. Esta política fue validada mediante pruebas simuladas sin consumo de API.

Posteriormente se realizó una generación real de validación para la tarea `pytest-dev__pytest-5809` utilizando BM25 Top-10.

El consumo registrado fue:

- tokens de entrada: 3163;
- tokens de salida: 330;
- tokens de razonamiento: 0;
- tokens totales: 3493.

El patch generado se almacenó junto con el prompt y los metadatos de la generación. La comprobación mediante `git apply --check` sobre el `base_commit` correspondiente finalizó correctamente, por lo que el patch es aplicable. Este resultado no implica todavía que la incidencia esté resuelta; la resolución deberá determinarse posteriormente mediante la evaluación con SWE-bench.

**Evidencia:** `docs/screenshots/35-downstream-refactored-generation.png`

## Validación de la evaluación downstream reutilizable

Se implementó una capa reutilizable de evaluación downstream para evaluar un patch generado para una tarea concreta mediante el harness oficial de SWE-bench.

La evaluación distingue cuatro estados:

- `resolved`: SWE-bench determina que el patch resuelve la instancia.
- `not_resolved`: la evaluación termina correctamente, pero el patch no resuelve la instancia.
- `invalid_patch`: el patch generado no puede aplicarse sobre el `base_commit`.
- `infrastructure_error`: no puede obtenerse un resultado experimental válido debido a un fallo de infraestructura.

Antes de ejecutar SWE-bench se comprueba la aplicabilidad del patch mediante `git apply --check`. Un patch no aplicable se considera un resultado del modelo y no provoca una nueva generación bajo el protocolo Pass@1.

Durante la validación en Windows + Podman se reprodujo la desconexión ya observada entre Docker SDK y la API compatible de Podman después de finalizar los tests. Para evitar clasificar este caso como fallo experimental, la capa de evaluación comprueba si SWE-bench ha producido un `test_output.txt` completo mediante el marcador `>>>>> Test Exit Code:`. Si la salida es completa, se ejecuta únicamente el grader oficial de SWE-bench mediante `rewrite_reports=True`. Una salida inexistente o incompleta continúa clasificándose como `infrastructure_error`.

La validación se realizó sobre `pytest-dev__pytest-5809` con el contexto recuperado mediante BM25 en K=10. La ejecución automática recuperó correctamente el informe oficial de SWE-bench y obtuvo:

- `status = resolved`
- `resolved = True`
- `infrastructure_failure = False`

Este resultado valida el mecanismo de evaluación individual y su recuperación controlada ante la desconexión posterior a la ejecución de tests. No constituye todavía un resultado comparativo entre estrategias de recuperación.

**Evidencia:** `docs/screenshots/37-downstream-automatic-evaluation-recovery.png`

### Validación de reanudación del experimento downstream

Se validó el mecanismo de reanudación del ejecutor downstream mediante una ejecución limitada a una condición (`--limit 1`). El ejecutor cargó correctamente la muestra congelada de 50 tareas y las tres estrategias de recuperación, correspondientes a 150 condiciones experimentales.

La condición `pytest-dev__pytest-5809` con BM25 ya disponía de un resultado definitivo (`resolved`), por lo que fue detectada y omitida automáticamente. No se realizó una nueva generación mediante el LLM ni una nueva evaluación mediante SWE-bench.

Esta validación confirma que los resultados definitivos no se repiten al reanudar una ejecución y que los fallos de infraestructura pueden reintentarse sin conceder una nueva oportunidad de generación al modelo, preservando el protocolo Pass@1.

**Evidencia:** `docs/screenshots/38-downstream-resume-skip.png`

### Validación end-to-end del orquestador downstream

Tras separar los artefactos utilizados durante el desarrollo y la validación previa, se inició un espacio limpio para la ejecución experimental final. Se validó el orquestador mediante una ejecución limitada a una única condición (`--limit 1`).

La condición `pytest-dev__pytest-5809` con recuperación BM25 y K=10 recorrió automáticamente el pipeline completo: preparación del repositorio en el commit base, construcción del corpus de chunks, recuperación de contexto, generación del patch mediante `gemini-3.5-flash-lite`, persistencia de artefactos, comprobación de aplicabilidad y evaluación mediante SWE-bench.

La ejecución produjo un patch aplicable y el grader de SWE-bench devolvió `resolved=True`. Se registraron 3163 tokens de entrada, 330 de salida, 0 de razonamiento y 3493 tokens totales.

Esta ejecución valida el funcionamiento end-to-end del orquestador y su capacidad para persistir resultados de forma incremental. El resultado corresponde ya al espacio experimental final y no a los artefactos de validación previamente archivados.

**Evidencia:** `docs/screenshots/39-downstream-orchestrator-end-to-end.png`

### Primera ejecución comparativa de las tres estrategias downstream

Se ejecutaron las tres estrategias de recuperación sobre la primera tarea de la muestra final, `pytest-dev__pytest-5809`, utilizando K=10 y manteniendo fijo el resto del protocolo downstream.

BM25 produjo un patch aplicable que fue evaluado por SWE-bench como `resolved=True`. La recuperación semántica mediante UniXcoder y la estrategia híbrida RRF produjeron respuestas del LLM que no pudieron aplicarse al repositorio, por lo que ambas condiciones fueron clasificadas como `invalid_patch`.

Los resultados de esta única tarea no permiten establecer conclusiones comparativas entre las estrategias. Su finalidad en este punto es validar que el orquestador ejecuta y registra correctamente las tres condiciones experimentales y distingue resultados del modelo de fallos de infraestructura.

No se produjeron fallos de infraestructura en las tres condiciones. Los resultados definitivos registrados fueron:

- BM25: `resolved`.
- Semantic: `invalid_patch`.
- Hybrid: `invalid_patch`.

**Evidencia:** `docs/screenshots/39-downstream-orchestrator-end-to-end.png`, `docs/screenshots/40a-downstream-semantic-invalid-patch.png` y `docs/screenshots/40b-downstream-hybrid-invalid-patch.png`.

### Validación de resultados `invalid_patch` en el experimento downstream

Durante la validación del evaluador para tareas procedentes de SWE-PolyBench se observaron 12 condiciones consecutivas clasificadas como `invalid_patch`. Antes de continuar con nuevas generaciones se realizó una comprobación para descartar que esta clasificación fuese consecuencia de un problema del pipeline de extracción o de las marcas Markdown generadas por el LLM.

De las 12 respuestas analizadas:

- 9 no contenían un `diff --git` y, por tanto, no constituían un patch aplicable.
- 3 contenían un diff envuelto en marcas Markdown.
- Los 3 diffs fueron comprobados nuevamente eliminando únicamente el envoltorio Markdown y ejecutando `git apply --check` contra el commit correspondiente.
- Ninguno de los 3 diffs pudo aplicarse al repositorio.

Por tanto, no se encontró evidencia de que el pipeline estuviese rechazando patches válidos debido al envoltorio Markdown. Las 12 condiciones se mantienen como resultados `invalid_patch` y no se realiza ninguna regeneración, preservando el protocolo Pass@1.

Esta comprobación no modifica el prompt, el modelo, el contexto recuperado ni los patches originales.

#### Auditoría del contexto recuperado ante resultados `invalid_patch`

Ante la elevada frecuencia de resultados `invalid_patch` en las tareas procedentes de SWE-PolyBench, se realizó una auditoría diagnóstica sobre la tarea `huggingface__transformers-29675`, sin modificar el protocolo experimental ni realizar nuevas generaciones.

El `gold_context` de ContextBench identifica como relevante el fichero `src/transformers/generation/configuration_utils.py`, incluyendo, entre otras, las regiones 372–395 y 457–522.

Se reconstruyeron los rankings utilizando el mismo pipeline del experimento y K=10, correspondiente al contexto proporcionado al LLM. El fichero `configuration_utils.py` no apareció en el Top-10 de BM25, UniXcoder ni de la estrategia híbrida RRF.

Este resultado confirma que, para esta tarea, el LLM no recibió en su Top-10 el fichero principal identificado por el contexto gold. Sin embargo, todavía debe comprobarse si dicho contexto estaba correctamente representado en los chunks disponibles y, en caso afirmativo, en qué posición fue clasificado por cada método. Por tanto, no se atribuye todavía la causa definitiva al algoritmo de recuperación.

La auditoría es únicamente diagnóstica y no modifica la muestra, el chunking, los rankings originales, el prompt, K, el modelo ni los resultados Pass@1.

**Evidencia:** `docs/screenshots/44a-poly-gold-context.png` y `docs/screenshots/44b-poly-retrieval-top10.png`

Como comprobación adicional, se verificó la representabilidad del contexto gold dentro del corpus de chunks. El fichero `src/transformers/generation/configuration_utils.py` estaba representado mediante 18 chunks. En particular, la región gold 372–395 solapaba con los chunks `GenerationConfig.__init__` (301–393) y `GenerationConfig.__hash__` (395–396), mientras que la región 457–522 estaba contenida en el chunk `GenerationConfig.validate` (457–629).

Por tanto, para esta tarea concreta, la ausencia del contexto relevante en el Top-10 no se debe a que el chunking hiciera irrecuperable el código gold. El contexto relevante estaba representado en el corpus, pero ninguno de los tres métodos lo situó dentro del Top-10 proporcionado al LLM.

Este análisis se limita a una tarea diagnóstica y no se generaliza automáticamente al resto de resultados `invalid_patch`.

#### Primera evaluación downstream completada con SWE-PolyBench

Se validó correctamente el flujo de evaluación específico para tareas procedentes de SWE-PolyBench utilizando la tarea `keras-team__keras-19201`.

La condición correspondiente a recuperación semántica había generado previamente un patch aplicable. Tras resolver los problemas de infraestructura del evaluador, se reutilizó exactamente la generación existente para preservar el protocolo Pass@1, sin realizar una nueva llamada al LLM.

El evaluador oficial de SWE-PolyBench ejecutó la condición y produjo un resultado definitivo `not_resolved` (`resolved=False`). Las otras dos condiciones de la tarea, BM25 e híbrida, habían producido previamente `invalid_patch`.

Resultados definitivos de la tarea:

- BM25: `invalid_patch`
- Semantic: `not_resolved`
- Hybrid: `invalid_patch`

Con esta ejecución queda validado el flujo completo para tareas Poly: recuperación → generación Pass@1 → validación del patch → evaluación oficial → resultado definitivo.

**Evidencia:** `docs/screenshots/46-polybench-first-official-result.png`

#### Cierre de las tareas SWE-PolyBench de la muestra final

Se completó el procesamiento downstream de las 12 tareas procedentes de SWE-PolyBench incluidas en la muestra final congelada.

Cada tarea fue evaluada bajo las tres condiciones experimentales definidas: BM25, UniXcoder y RRF, utilizando K=10 y el mismo protocolo de generación Pass@1.

Las condiciones que produjeron un patch no aplicable se conservaron como resultados definitivos `invalid_patch`, sin regeneración. Cuando fue necesaria la ejecución del evaluador oficial de SWE-PolyBench, se reutilizó exactamente el patch generado originalmente.

Con ello, las 12 tareas SWE-PolyBench disponen de resultados definitivos para sus tres métodos de recuperación, completando las 36 condiciones downstream correspondientes a esta fuente.

**Evidencia:** `docs/screenshots/46-polybench-first-official-result.png` y `docs/screenshots/47-polybench-complete.png`

#### Correspondencia de las tareas SWE-bench Pro

Se verificó la correspondencia entre las tareas de ContextBench etiquetadas con la fuente `Pro` y el dataset oficial `ScaleAI/SWE-bench_Pro` utilizando su configuración `v1`.

Como comprobación inicial se utilizó la tarea
`instance_ansible__ansible-39bd8b99ec8c6624207bf3556ac7f9626dad9173-v1055803c3a812189a1133297f7f5468579283f86`.

La instancia fue localizada de forma unívoca en SWE-bench Pro V1 y coincidieron tanto el repositorio (`ansible/ansible`) como el commit base (`8502c2302871e35e59fb7092b4b01b937c934031`).

Por tanto, para las tareas de ContextBench procedentes de SWE-bench Pro se utilizará la configuración V1 del benchmark, manteniendo la correspondencia con las instancias originales de la muestra congelada.

### Validación del evaluador SWE-bench Pro V1

Las instancias `Pro` de la muestra congelada de ContextBench se evaluarán mediante SWE-bench Pro V1, ya que se comprobó que los identificadores, repositorios y commits base de las tareas seleccionadas corresponden a esta versión.

Se validó el flujo completo utilizando una condición con patch aplicable de la tarea `instance_internetarchive__openlibrary-e1e502986a3b003899a8347ac8a7ff7b08cbfc39-v08d8e8889ec945ab821fb156c04c7d2e2810debb`.

Para el método híbrido se reutilizó exactamente la generación Pass@1 existente después de resolver incidencias de infraestructura, sin realizar una nueva generación. El evaluador oficial finalizó correctamente y clasificó la condición como `not_resolved`.

Con esta prueba queda validada la integración del evaluador oficial de SWE-bench Pro V1 para continuar con las restantes instancias `Pro` de la muestra congelada.

**Evidencia:** `docs/screenshots/48-probench-first-official-result.png`

## Cierre de la evaluación downstream con SWE-bench Pro V1

Se completó la evaluación de las 9 tareas de la muestra final procedentes de SWE-bench Pro V1. Cada tarea fue evaluada con las tres estrategias de recuperación congeladas (BM25, semántica con UniXcoder e híbrida mediante RRF), dando lugar a 27 condiciones experimentales definitivas.

### Resultados

| Método    | invalid_patch | not_resolved | resolved |  Total |
| --------- | ------------: | -----------: | -------: | -----: |
| BM25      |             9 |            0 |        0 |      9 |
| Semantic  |             9 |            0 |        0 |      9 |
| Hybrid    |             7 |            2 |        0 |      9 |
| **Total** |        **25** |        **2** |    **0** | **27** |

En total, 25 de las 27 condiciones (92,6 %) produjeron un patch no aplicable (`invalid_patch`). Las 2 condiciones restantes (7,4 %), ambas correspondientes al método híbrido, produjeron patches aplicables pero no resolvieron la tarea según el evaluador oficial (`not_resolved`). No se obtuvo ningún resultado `resolved` en las tareas Pro.

Este resultado debe interpretarse teniendo en cuenta el protocolo downstream utilizado: un único intento por condición (Pass@1), K=10, el mismo modelo generativo y prompt para todos los métodos, sin acceso del modelo al gold context, al patch de referencia ni a los tests, y sin exploración libre del repositorio.

### Tratamiento de fallos de infraestructura

El fichero `results/downstream_results.jsonl` contiene 31 registros históricos asociados a estas tareas, aunque existen únicamente 27 condiciones experimentales. Los 4 registros adicionales corresponden a intentos que finalizaron con `infrastructure_error` y fueron posteriormente reevaluados reutilizando exactamente el patch generado originalmente.

Los fallos de infraestructura no se contabilizan como resultados experimentales. Para la agregación final se conservó un único resultado definitivo por pareja `(tarea, método)`, excluyendo los registros históricos con `infrastructure_error`.

Este criterio mantiene la semántica Pass@1: una reparación de la infraestructura de evaluación no proporciona al modelo una nueva oportunidad de generación.

### Procedimiento de agregación

La agregación final se realizó leyendo `results/downstream_results.jsonl`, identificando las tareas pertenecientes a `ScaleAI/SWE-bench_Pro` configuración `v1` y seleccionando un único resultado no `infrastructure_error` para cada pareja `(task_id, retrieval_method)`.

Comando utilizado para reproducir la agregación:

```powershell
@'
import json
from collections import Counter, defaultdict
from datasets import load_dataset

pro_ids = {
    row["instance_id"]
    for row in load_dataset("ScaleAI/SWE-bench_Pro", "v1", split="test")
}

rows = []
with open("results/downstream_results.jsonl", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            row = json.loads(line)
            task_id = row.get("task_id") or row.get("instance_id") or row.get("original_inst_id")
            if task_id in pro_ids:
                rows.append(row)

final = {}

for row in rows:
    task_id = row.get("task_id") or row.get("instance_id") or row.get("original_inst_id")
    method = row.get("retrieval_method") or row.get("method")
    status = row.get("status")

    if status != "infrastructure_error":
        final[(task_id, method)] = row

print("=== CIERRE FINAL SWE-BENCH PRO ===")
print("Registros históricos:", len(rows))
print("Condiciones definitivas:", len(final))
print()

statuses = Counter(r.get("status") for r in final.values())
print("POR ESTADO")
print(dict(statuses))
print()

print("POR MÉTODO")
by_method = defaultdict(Counter)

for (_, method), row in final.items():
    by_method[method][row.get("status")] += 1

for method in ("bm25", "semantic", "hybrid"):
    print(method, dict(by_method[method]))

print()
print("Tareas únicas:", len({task_id for task_id, _ in final}))
print("Resolved:", statuses.get("resolved", 0))
'@ | python -X utf8 -
```

La comprobación final produjo:

- Registros históricos: 31
- Condiciones definitivas: 27
- Tareas únicas: 9
- `invalid_patch`: 25
- `not_resolved`: 2
- `resolved`: 0

**Evidencia:** `docs/screenshots/49-probench-final-summary.png`

### Auditoría de `invalid_patch` en las fuentes cerradas

Antes de continuar con las tareas Verified se realizó una auditoría de los resultados `invalid_patch` obtenidos en las fuentes Poly y Pro, debido a su elevada frecuencia.

En las 63 condiciones definitivas completadas hasta este punto (36 Poly y 27 Pro), 60 fueron clasificadas como `invalid_patch`.

El análisis de los artefactos `patch.diff` produjo:

| Clasificación                                         | Pro | Poly | Total |
| ----------------------------------------------------- | --: | ---: | ----: |
| `invalid_patch`                                       |  25 |   35 |    60 |
| Sin diff reconocible                                  |  10 |    8 |    18 |
| Con diff reconocible                                  |  15 |   27 |    42 |
| Estructura completa (`diff --git`, cabeceras y hunks) |   3 |    7 |    10 |
| Unified diff sin cabecera `diff --git`                |  12 |   20 |    32 |
| Estructura parcial/malformada                         |   0 |    0 |     0 |

Por tanto, 18 de los 60 patches inválidos (30 %) no contienen una estructura de diff reconocible, mientras que 42 (70 %) sí contienen una estructura reconocible. Entre estos últimos, 10 presentan los elementos estructurales comprobados de un diff completo y 32 presentan un unified diff sin cabecera `diff --git`.

Esta clasificación describe únicamente la estructura de los artefactos. No permite atribuir causalmente el fallo de aplicación a la ausencia de una cabecera `diff --git` ni al método de recuperación. Todos estos artefactos habían sido previamente clasificados como no aplicables mediante la validación del pipeline.

La auditoría no motivó cambios en el protocolo experimental: se mantienen el modelo, prompt, K=10, Pass@1 y las tres estrategias de recuperación previamente congeladas.

**Evidencia:** `docs/screenshots/50-invalid-patch-audit-pro-poly.png`

### Inicio de la evaluación downstream de Verified

Se inició la evaluación de las 29 tareas de la muestra final procedentes de la fuente `Verified`, correspondientes a 87 condiciones experimentales (29 tareas × 3 estrategias de recuperación).

Como validación inicial del flujo se utilizó la primera tarea Verified de la muestra congelada:

- Tarea: `astropy__astropy-13398`
- Método: BM25
- K: 10
- Modelo: `gemini-3.5-flash-lite`
- Protocolo: Pass@1

La generación se realizó una única vez y se conservaron el prompt, el patch y los metadatos correspondientes.

El patch generado no superó la validación de aplicabilidad y fue clasificado como:

- Estado: `invalid_patch`
- Resolved: `False`
- Detalle: `patch fragment without header at line 75`

De acuerdo con el protocolo congelado, el patch no se corrigió ni se regeneró. El resultado se considera una condición experimental definitiva y no un fallo de infraestructura.

Tras esta primera condición, el estado global del experimento downstream es de 64/150 condiciones definitivas, de las cuales 1/87 corresponde a Verified.

**Evidencia:** `docs/screenshots/51-verified-first-result.png`

La ejecución completa de la primera tarea Verified confirmó el funcionamiento del orquestador con las tres estrategias. Las tres condiciones (`bm25`, `semantic` e `hybrid`) finalizaron como `invalid_patch`, alcanzándose 3/3 condiciones definitivas para la tarea.

**Evidencia adicional:** `docs/screenshots/52-verified-first-task-complete.png`

### Cierre de la ejecución downstream

Se completó la evaluación downstream de las 50 tareas seleccionadas con las tres estrategias de recuperación (BM25, semántica mediante UniXcoder e híbrida mediante RRF), alcanzando un total de 150/150 condiciones definitivas.

Los errores de infraestructura encontrados durante la ejecución fueron resueltos y las condiciones afectadas se reevaluaron reutilizando los patches generados originalmente, preservando así el criterio Pass@1.

**Estado final:** 150/150 condiciones definitivas.

**Evidencia:** `docs/screenshots/53-downstream-150-complete.png`

#### Resultados finales de la evaluación downstream

Una vez completadas las 150 condiciones experimentales (50 tareas × 3 estrategias de recuperación), se realizó la agregación definitiva de los resultados.

Resultados globales:

| Método    | Resolved | Not resolved | Invalid patch |   Total |
| --------- | -------: | -----------: | ------------: | ------: |
| BM25      |        2 |            1 |            47 |      50 |
| Semantic  |        0 |            2 |            48 |      50 |
| Hybrid    |        0 |            4 |            46 |      50 |
| **Total** |    **2** |        **7** |       **141** | **150** |

La tasa global de resolución fue de 2/150 (1,33 %). BM25 fue la única estrategia que produjo condiciones resueltas, con 2/50 (4 %), mientras que las estrategias semántica e híbrida no produjeron ninguna resolución en la configuración experimental evaluada.

Dado el reducido número absoluto de incidencias resueltas, este resultado se considera descriptivo y no permite concluir por sí solo una superioridad general de BM25 en capacidad de resolución downstream.

El estado predominante fue `invalid_patch`, con 141/150 condiciones (94,00 %). La auditoría de estos casos mostró que 113/141 (80,1 %) contenían un diff reconocible y 28/141 (19,9 %) no lo contenían. Entre los diffs reconocibles, 33 presentaban estructura completa y 80 correspondían a unified diffs sin cabecera Git. Por tanto, la elevada proporción de `invalid_patch` no puede atribuirse únicamente a la ausencia de una estructura de diff en la salida del modelo.

Para el subconjunto Verified (29 tareas, 87 condiciones), se obtuvieron 2 condiciones `resolved`, 4 `not_resolved` y 81 `invalid_patch`. Las dos resoluciones correspondieron igualmente a BM25.

**Evidencia:**

- `docs/screenshots/54-downstream-verified-analysis.png`
- `docs/screenshots/55-downstream-global-analysis.png`

## Cruce entre calidad de recuperación y resultado downstream

Se cruzaron los resultados de recuperación correspondientes a K=10 con las
150 condiciones definitivas de la evaluación downstream. Se utilizó K=10
porque es el número de chunks proporcionado al LLM en el experimento
downstream.

Las condiciones se analizaron tanto por estado final (`invalid_patch`,
`not_resolved` y `resolved`) como por aplicabilidad del patch. Se consideraron
aplicables las condiciones clasificadas como `not_resolved` o `resolved`.

En las 141 condiciones que produjeron `invalid_patch`, la cobertura a nivel
de líneas presentó una media de 0.1863 y una mediana de 0.0000, mientras que
el F1 a nivel de líneas presentó una media de 0.0982 y una mediana de 0.0000.

En las 9 condiciones que produjeron un patch aplicable, la cobertura a nivel
de líneas alcanzó una media de 0.3832 y una mediana de 0.4048, mientras que
el F1 a nivel de líneas alcanzó una media de 0.1811 y una mediana de 0.1882.

Por tanto, en la muestra evaluada, las condiciones que produjeron patches
aplicables presentaron descriptivamente mejores métricas de recuperación,
especialmente a nivel de líneas. No obstante, el reducido número de patches
aplicables impide establecer una relación concluyente o causal entre la
calidad de recuperación y la aplicabilidad del patch.

Los dos únicos casos `resolved` correspondieron a BM25. Su cobertura a nivel
de líneas fue de 0.5400 y 0.8070 respectivamente. Aunque este resultado es
coherente con el mejor rendimiento agregado obtenido por BM25 en la evaluación
de recuperación, dos casos resueltos son insuficientes para establecer una
superioridad downstream estadísticamente sustentada.

En consecuencia, los resultados sugieren una posible relación entre una mejor
recuperación de contexto relevante y la capacidad de producir patches
aplicables, pero la elevada proporción de `invalid_patch` limita la capacidad
del experimento downstream para determinar si las diferencias entre estrategias
de recuperación se traducen sistemáticamente en una mayor resolución de
incidencias.

**Evidencia:** `docs/screenshots/56-retrieval-downstream-cross-analysis.png`

## Generación de tablas y figuras finales

A partir de los resultados experimentales congelados se generaron de forma
reproducible cuatro figuras y tres tablas destinadas a resumir los principales
resultados del experimento.

Las figuras generadas son:

- `results/figures/retrieval-f1-by-k.png`: F1 medio de recuperación por
  estrategia y valor de K, diferenciando evaluación a nivel de fichero y líneas.
- `results/figures/downstream-status-by-method.png`: distribución de los
  resultados downstream (`invalid_patch`, `not_resolved` y `resolved`) para
  cada estrategia de recuperación.
- `results/figures/retrieval-by-patch-applicability.png`: comparación de la
  calidad media de recuperación a nivel de líneas en K=10 entre condiciones
  que produjeron patches aplicables y no aplicables.

Las tablas generadas son:

- `results/tables/retrieval-summary.csv`: métricas agregadas de coverage,
  precision y F1 para cada estrategia, K y nivel de evaluación.
- `results/tables/downstream-summary.csv`: resultados downstream absolutos y
  porcentuales por estrategia.
- `results/tables/retrieval-by-applicability.csv`: media y mediana de las
  métricas de recuperación en K=10 según la aplicabilidad del patch.
- `results/figures/task-distribution-by-repository.png`: distribución de las
  50 tareas de la muestra final entre los 20 repositorios representados.
  El máximo observado es de tres tareas por repositorio, equivalente al 6 %
  de la muestra.

La tabla de retrieval confirma que BM25 obtuvo el mayor F1 medio en las seis
combinaciones evaluadas de K y nivel. En las tres estrategias y en ambos
niveles de evaluación se observa además un aumento de coverage y una
disminución de precision al incrementar K. En la muestra evaluada, este
compromiso se tradujo en una disminución del F1 medio al aumentar K.

La tabla downstream confirma el predominio de `invalid_patch`, con 141 de las
150 condiciones definitivas (94 %). Se obtuvieron 7 condiciones
`not_resolved` y 2 condiciones `resolved`. Los dos únicos casos `resolved`
correspondieron a BM25.

En el análisis por aplicabilidad, las 9 condiciones que produjeron un patch
aplicable presentaron un `line_coverage` medio de 0.3832 y un `line_f1` medio
de 0.1811, frente a 0.1863 y 0.0982 respectivamente en las 141 condiciones
con patch no aplicable. Las medianas de `line_coverage` y `line_f1` fueron
0.4048 y 0.1882 en el grupo aplicable, frente a 0.0000 y 0.0000 en el grupo
no aplicable.

Estas diferencias son descriptivas. El reducido número de patches aplicables
(n=9), y especialmente de incidencias resueltas (n=2), impide establecer a
partir de estos resultados una relación causal o una superioridad downstream
estadísticamente sustentada entre las estrategias de recuperación.

## Congelación definitiva del experimento

Tras completar la evaluación de recuperación, la evaluación downstream y el
análisis conjunto de ambos bloques, se da por finalizada y congelada la fase
experimental.

La configuración experimental definitiva queda formada por:

- muestra final de 50 tareas de ContextBench;
- estrategias de recuperación BM25, UniXcoder y RRF;
- evaluación de recuperación con K=5, K=10 y K=20;
- métricas de recuperación a nivel de fichero y líneas;
- evaluación downstream con K=10;
- 150 condiciones downstream definitivas (50 tareas × 3 estrategias);
- protocolo Pass@1 con una única generación válida por condición;
- mismo modelo, prompt y configuración de generación para las tres estrategias.

A partir de este punto no se modifican la muestra, las estrategias de
recuperación, los valores de K, las métricas, el modelo, el prompt ni el
protocolo experimental en función de los resultados observados.

Las tablas y figuras finales se generan de forma reproducible a partir de los
resultados experimentales congelados.

La fase experimental se considera cerrada. Cualquier posible mejora del
pipeline o extensión del experimento se reserva para el apartado de
limitaciones y trabajo futuro.


---

## Nota de corrección metodológica (2026-11-11)

Esta nota se añade al final y **no sustituye ni borra** el registro anterior.

La auditoría de los `invalid_patch` registrada más arriba (113/141 con diff reconocible y 28/141 sin diff;
33 con estructura completa y 80 unified diffs sin cabecera Git) se obtuvo con la heurística de subcadenas de
`src/downstream/analysis.py` (`analyze_invalid_patches`, líneas 188-191). Una revisión posterior detectó que esa
heurística tuvo un falso positivo (`sphinx-doc__sphinx-8721`, estrategia semantic, una respuesta de texto) y omitió
cinco parches con cabecera de fichero defectuosa (`openlibrary-910b0857...`, `qutebrowser-473a15f7...`
y `scikit-learn-26323` con hybrid, `django-14373` con semantic, `sympy-17655` con bm25).

Criterio adoptado: estructura de parche reconocible por Git (el error de `git apply --check` no es
`No valid patches in input`). Con él, **117/141 (83 %)** `invalid_patch` tienen estructura reconocible
(112 con cabeceras completas y 5 con cabecera defectuosa) y **24/141 (17 %)** no contienen diff.

Es una corrección de la clasificación descriptiva. Los estados de las 150 condiciones (141 `invalid_patch`,
7 `not_resolved`, 2 `resolved`), los parches y los resultados originales no se han modificado. El desglose
33/80 del registro anterior corresponde al criterio original y no se ha recalculado.

Detalle, casos discrepantes y justificación: `docs/downstream-patch-diagnostics.md` (sección 2.1 y registro D-001).


---

## Decisión metodológica D-004 (2026-11-12): alcance del diagnóstico de aplicabilidad

Se añade, sin sustituir ni reinterpretar el resultado original, un diagnóstico de **aplicabilidad** de los parches (matriz de
finales de línea del parche y del árbol × `-p`, con línea base de 150 reproducida y solo lectura). Decisión: el resultado
downstream del experimento sigue siendo el original (141 `invalid_patch`, 7 `not_resolved`, 2 `resolved`); los `invalid_patch`
se describen como "no aplicables según el filtro `git apply --check` del TFM", **no** como "rechazados por el evaluador
oficial" ni como "errores del modelo". El diagnóstico se da por cerrado y no se repite la generación con el LLM. Detalle y
limitaciones: `docs/downstream-patch-diagnostics.md` (secciones 12-14).


---

## Decisión (2026-11-12): preparar el protocolo de un piloto de formato de edición (D-005)

Se decide **preparar y documentar** el protocolo P1 de un piloto de formato de edición (`docs/downstream-patch-diagnostics.md`,
sección 15). **Esta entrada no autoriza ejecutar el piloto**: el experimento no está aprobado, no se ha generado nada y no se
ha modificado el generador. Los resultados originales no cambian. La ejecución requiere una aprobación explícita posterior.


---

## Primera fase técnica de P1 (2026-11-12): conversor SEARCH/REPLACE → diff

**Esto es una validación técnica, no una ejecución del piloto P1** (D-005 sigue sin aprobar). No se hicieron generaciones con
el LLM, llamadas a la API, evaluaciones funcionales, checkout ni fetch; los resultados originales no cambian.

- **Objetivo:** comprobar, antes de gastar ninguna generación, que el mecanismo del formato de edición alternativo funciona:
  convertir bloques SEARCH/REPLACE literales en un diff de forma determinista.
- **Implementación:** paquete independiente `pilot_p1/` (parser estricto `edit_format.py`, aplicador `applier.py`, pruebas y
  `README.md`). Solo lee los repositorios (`git ls-tree` / `git cat-file`), trabaja en copias temporales, exige coincidencia
  única, rechaza rutas inseguras, ambigüedades, solapamientos y operaciones inconsistentes, y genera un diff reproducible.
- **Validación inicial:** 93 pruebas locales correctas, cada caso aceptado contrastado con `git apply` real. Contraste con
  parches conocidos: 19 de los 150 originales pasan `git apply --check` sobre los ficheros del `base_commit` (8 ya
  aplicables en el experimento y 11 recuperables bajo condiciones alternativas); el aplicador los acepta todos con resultado
  idéntico al de Git. No contradice los 9 parches que llegaron a evaluación: son condiciones distintas (el original usa
  `-p1` y el árbol real; el contraste admite `-p0` y blobs en LF) y los 19 no son tareas resueltas. Ampliado a altas de
  fichero, el contraste cubre 20 (los 9 evaluados más los 11 recuperables).
- **Problemas detectados en la revisión y correcciones:** el parámetro `workdir` podía sobrescribir ficheros (sustituido por
  copias en un subdirectorio nuevo y aislado, con rutas peligrosas rechazadas); un fallo de Git se confundía con "fichero
  inexistente" (ahora se informa como error del entorno, no del modelo); `rstrip()` ignoraba más blancos de los previstos
  (solo espacios y tabuladores); sin límites de tiempo (60 s por llamada a Git); fixtures expuestos a `core.autocrlf`
  (protegidos con un `.gitattributes` propio dentro de `pilot_p1/`); casos límite de creación de ficheros.
- **Resultado final:** 139 pruebas correctas (0 fallos, 0 omitidas). Limitaciones pendientes: no cambia el salto final de
  fichero, sin renombrados ni borrados de fichero, y **no verificado en Linux/Docker** (diff generado con `difflib`,
  aceptación por el evaluador real).
- **Integridad:** antes y después, SHA-256 idénticos en los 605 ficheros versionados, los 450 de `logs/downstream` (150
  parches), `results/` y HEAD e índice de los 21 repositorios.

Detalle técnico y reproducción: `pilot_p1/README.md`. Siguen pendientes (no autorizados) los prompts, el normalizador, la
selección de tareas, las 72 generaciones y la evaluación funcional.


---

## Segunda fase técnica de P1 (2026-11-12): prompts O1/E1, normalizador N y selección de tareas

**Preparación y validación local; no es una ejecución del piloto P1** (D-005 sigue sin aprobar). No hubo generaciones con el
LLM, llamadas a la API, filtro G ni evaluación funcional, y los resultados originales no cambian.

- **Prompts O1/E1** (`pilot_p1/prompts.py`): O1 se reconstruye a partir del `prompt.txt` original deshaciendo la traducción de
  saltos de línea de `write_text` en Windows (sin nueva recuperación y conservando los CRLF internos de los fragmentos); E1 solo
  sustituye el bloque INSTRUCTIONS por el formato EDIT-v1, con una regla explícita para crear ficheros (SEARCH vacío). Instrucciones
  E1 congeladas con SHA-256 `3577b64d079143810dd018d805677146fe515bc49904d2862dded53f8db293be`; contexto idéntico entre O1 y E1 en las 150 condiciones.
- **Normalizador N** (`pilot_p1/normalizer.py`): solo añade `a/` y `b/` cuando todas las cabeceras carecen de ellos; no repara
  contadores ni hunks; idempotente; los 11 parches recuperables quedan normalizados y equivalentes a `git apply -p0`.
- **Selección determinista** (`pilot_p1/select_tasks.py`): las 12 tareas del protocolo (7 Verified, 3 Poly, 2 Pro) y hash
  `6dbd0c9f9365690c`, coincidente con el del protocolo.
- **Pruebas:** 208 locales (139 de la fase 1 + 69 nuevas), todas superadas. Pendientes y sin ejecutar: orquestación de las 72
  generaciones, filtro G, verificación en Linux/Docker y ejecución experimental. Integridad: SHA-256 idénticos en los 150 parches,
  `results/` y los 21 repositorios.

Detalle: `pilot_p1/README.md`.


---

## Cierre de la revisión del protocolo P1 (2026-11-12)

**Revisión documental; no hubo ejecución experimental** (ni generaciones con el LLM, ni llamadas a la API, ni filtro G, ni
evaluaciones funcionales). P1 sigue siendo un borrador no aprobado y los resultados originales no cambian.

Decisiones adoptadas (detalle en `docs/downstream-patch-diagnostics.md`, sección 15.4 y 15.6):
- **Estados del aplicador:** se documentan los doce estados reales. `patch_ready` es una conversión técnica (no implica
  aplicabilidad ni resolución); los demás, salvo `environment_error`, son fallos de la salida o de aplicabilidad. Ante
  `environment_error` se reintenta la aplicación de la misma salida, sin regenerar; si persiste, la condición se registra como no
  evaluable por infraestructura, se separa de los denominadores del modelo y se informa siempre de cuántas se excluyeron.
- **Métricas de formato:** dos independientes, presencia de vallas Markdown (comprobación aparte, sin modificar respuesta ni
  parser) y parseabilidad con el parser existente; una respuesta con vallas puede ser parseable y cuenta en ambas. Parseabilidad,
  aplicabilidad y resolución funcional no se confunden.
- **Comparación primaria:** `E1` frente a `O1n` evalúa el efecto del formato de edición con las estrategias de recuperación y el
  contexto constantes; no demuestra mejoras de recuperación. `N` sigue siendo conservador.
- **Calendario:** actualizado para distinguir la preparación técnica ya hecha (fases 1 y 2, 12/11) de la ejecución.
- **Sin cambios:** 12 tareas × 3 métodos × 2 brazos = 72 generaciones, umbrales de éxito, abandono e inconcluso, hash de selección
  `6dbd0c9f9365690c` y SHA-256 de E1 `3577b64d079143810dd018d805677146fe515bc49904d2862dded53f8db293be`. Las 208 pruebas técnicas
  de `pilot_p1/` no son resultados experimentales.


---

## Fase 3A de P1 (2026-11-12): orquestación aislada y simulacro sintético

**Preparación técnica; no es una ejecución del piloto P1** (D-005 sigue sin aprobar). **No se realizó ninguna generación real, ni
llamada a la API, ni filtro G, ni evaluación funcional**; los resultados originales no cambian.

- **Orquestación** (`pilot_p1/orchestrator.py`, `client.py`): 72 condiciones (12 tareas × 3 métodos × 2 brazos) con cliente
  inyectable y solo cliente falso; manifiesto, registro de eventos encadenado por hashes, ficheros de escritura única, respuestas
  guardadas sin modificar, reanudación verificada sin duplicados y política de hasta 3 intentos solo ante `environment_error`
  (misma respuesta, sin regenerar), con las condiciones no evaluables por infraestructura separadas e informadas.
- **Aislamiento:** salidas solo en `pilot_p1_runs/<ejecución>/` (añadida a `.gitignore`), que sustituye a las rutas previstas en el
  protocolo sin cambiar el diseño; prohibidas `src/`, `repos/`, `results/`, `logs/`, `diagnostics/` y `docs/`.
- **Decisiones aclaradas antes de generar nada:** mejora neta = victorias de E1 − victorias de O1n (umbrales sin cambios; se registran
  victorias, empates y neta); vallas Markdown en tres indicadores (externas, internas y unión, equivalente a la métrica original).
- **Pruebas y simulacro:** 303 pruebas técnicas (208 previas + 95), todas superadas. El simulacro de 72 condiciones usó prompts
  originales, respuestas sintéticas y registros marcados `synthetic: true`; sus estados no son resultados experimentales.
- **Integridad:** SHA-256 idénticos en los 150 parches, `results/` y los 21 repositorios; hashes de E1 (`3577b64d…`) y de selección
  (`6dbd0c9f9365690c`) sin cambios.

Detalle: `pilot_p1/README.md` y `docs/downstream-patch-diagnostics.md` (15.4).


---

## Fase 3B.1 de P1 (2026-11-12): filtro común G e integración técnica de la evaluación funcional

**Preparación técnica; no es una ejecución del piloto P1** (D-005 sigue sin aprobar). **No se realizó ninguna generación real, ni
llamada a la API, ni evaluación con el evaluador oficial; no se usó la red ni se instalaron o descargaron dependencias o
repositorios**; los resultados originales no cambian. **Estado: implementada y validada técnicamente (364 pruebas superadas,
0 fallidas, 0 omitidas) y revisada; P1 no se ha ejecutado con generaciones reales y su protocolo sigue pendiente de aprobación.**

- **Filtro común G** (`pilot_p1/gate.py`): `git apply --check -p1` sobre una copia temporal de los ficheros que toca el parche
  (blobs del `base_commit` leídos con `git cat-file`), con el parche pasado byte a byte y la misma función para `O1n` y `E1`
  (`gate_check` no recibe el brazo). Los artefactos del parche original, el normalizado (`o1n.patch`) y el convertido
  (`diff.patch`) se conservan por separado. Aplicabilidad no es resolución funcional.
- **Evaluación funcional integrada con evaluadores sintéticos** (`pilot_p1/functional.py` y etapas del orquestador): interfaz
  inyectable, solo evaluador falso; solo se evalúan los parches que G aprobó; estados `resolved`, `not_resolved`, `not_evaluable`;
  hasta 3 intentos ante errores de infraestructura (sin excluir el par de la decisión), regla de pausa si más del 25 % falla por
  infraestructura y reanudación sin duplicados. No existe ningún adaptador del evaluador oficial.
- **Garantías de aislamiento:** el evaluador original no se reutiliza (hace `git fetch` y `git checkout --force` sobre `repos/`,
  usa la red, escribe en `logs/` con `run_id` fijo y parchea `Path.write_text` globalmente); G solo trabaja en directorios
  temporales fuera del proyecto y de cualquier árbol git; ningún módulo de `pilot_p1` importa el evaluador original, `docker`,
  `swebench` ni librerías de red; se impide mezclar registros sintéticos y reales; ningún artefacto se sobrescribe.
- **Hallazgo (`response.strip() + "\n"`):** el generador original guarda la respuesta con ese tratamiento, de modo que un diff que
  acaba en una línea de contexto en blanco la pierde y el hunk queda truncado (parche corrupto). Se conserva el comportamiento
  original (`O1`); el normalizador N lo detecta (`unchanged_malformed`) pero **no repara el hunk**. Fue la causa de un parche `O1`
  no aplicable inesperado en el simulacro sintético. No se ha medido cuántos de los 150 parches originales se vieron afectados.
- **Reproducibilidad:** `python -B -m unittest discover -s pilot_p1/tests -t .` (Windows 11, Python 3.14.4, git 2.52.0.windows.1; sin credenciales ni red). Resultado:
  `Ran 364 tests … OK` en ≈ 32 min (303 de las fases 1 a 3A + 61 nuevas: 19 de G y 42 de etapas, evaluación y simulacro de 72
  condiciones con respuestas sintéticas). Los veredictos del simulacro se deducen de cómo se construyeron las respuestas sintéticas:
  **no son resultados del piloto**. Integridad: SHA-256 idénticos en los 150 parches, `results/` y los 21 repositorios.
- **Limitaciones:** G mide exactamente `git apply --check` (no detecta, por ejemplo, un alta bajo un directorio que en realidad es un
  fichero); solo se ha probado en Windows (sin Linux/Docker); la clasificación de errores de git usa una lista acotada de mensajes.
- **Pendiente (3B.2, no autorizado):** adaptador del evaluador oficial en un entorno aislado, cliente real de la API, G y evaluación
  sobre salidas reales, revisar el efecto de `strip()` sobre `O1n`, verificación en Linux/Docker, y aprobación y congelación del
  protocolo.

Detalle técnico y reproducción: `pilot_p1/README.md` (fase 3B.1).


---

## Nota sobre los datos sintéticos de las fases 3A y 3B.1 (2026-11-12)

Registro de cómo se construyeron los datos sintéticos de los simulacros (detalle técnico y referencias a archivos y funciones en
`pilot_p1/README.md`, apartado 11). **No hubo generaciones reales del LLM, ni llamadas a la API, ni ejecución del evaluador oficial.**

- **Respuestas de `O1` y `E1`:** fabricadas a partir del primer fragmento de contexto de los prompts reales de las 12 tareas seleccionadas
  (plantilla determinista, con variaciones de vallas, espacios y CRLF); solo añaden un comentario, no intentan resolver la incidencia.
- **Entradas reales, solo en lectura:** prompts, repositorios (`git ls-tree` / `git cat-file`) y algunos de los 150 parches originales.
- **Evaluador funcional simulado:** el veredicto lo determina el hash del parche; no ejecuta las pruebas oficiales.
- **Errores de infraestructura:** inyectados deliberadamente para comprobar su tratamiento (reintentos, no evaluables, exclusión de pares).
- **Alcance de las 364 pruebas:** verifican el comportamiento esperado de la infraestructura en los escenarios ensayados; **no demuestran
  mejoras de aplicabilidad ni de resolución funcional**, y los veredictos del simulacro se deducen de cómo se construyeron las respuestas.

**Tarea pendiente:** Valorar la incorporación de la validación sintética de P1 a la memoria final del TFM, diferenciándola de los
resultados experimentales.


---

## Diagnóstico previo a la implementación de P1 — fase 3B.2 (2026-11-12)

**Diagnóstico de solo lectura; no se ha implementado nada, no se ha ejecutado ninguna prueba, API, evaluador ni contenedor, y no se ha
modificado ningún resultado original.** Las propuestas de esta entrada **no son decisiones aprobadas**. Cada punto se etiqueta como
**[VERIFICADO]** (comprobado por inspección del código o de los ficheros), **[HIPÓTESIS]** (no comprobado) o **[PENDIENTE]** (por
comprobar o decidir).

**1. Estado de partida.** [VERIFICADO] La fase 3B.1 está terminada, revisada y registrada en el commit `81060e9`, con 364 pruebas
automáticas superadas (0 fallidas, 0 omitidas) usando datos sintéticos y evaluadores simulados. P1 no se ha ejecutado con generaciones
reales ni con el evaluador oficial; su protocolo sigue pendiente de aprobación definitiva.

**2. Componentes pendientes para conectar P1 con un modelo real y con el evaluador oficial** (todos [PENDIENTES] de implementar):
- adaptador aislado del evaluador oficial, que ejecute cada evaluador en un subproceso con directorio de trabajo, entorno y rutas
  controlados dentro de la ejecución de P1;
- cliente real de la API (hoy solo existe `FakeClient`; el generador original usa `google.genai.Client()` y `genai` está instalado en el
  entorno), con lectura de la clave solo desde el entorno;
- comprobaciones previas sin red (versiones, hashes, espacio, existencia de la clave sin mostrarla) y punto de entrada con modo de ensayo;
- mecanismo de autorización explícita: hoy el orquestador rechaza toda ejecución real y toda ejecución con evaluador no sintético;
- verificación en Linux/Docker de las 364 pruebas, de los hashes de los diffs y de los evaluadores.
En esta sesión no está definida ninguna de las variables `GEMINI_API_KEY`/`GOOGLE_API_KEY` ([VERIFICADO], solo se comprobó su existencia);
la disponibilidad del modelo y la cuota [PENDIENTE] de comprobar con una única llamada autorizada.

**3. Riesgos detectados en los evaluadores existentes** [VERIFICADO por lectura de `src/downstream/evaluation.py`, `src/repo_manager.py`,
`polybench_runner.py`, `probench_runner.py` y `swebench`]:
- `prepare_repository` ejecuta `git clone`, `git fetch origin` y `git checkout --force` sobre `repos/` (operaciones destructivas sobre
  los repositorios de trabajo y uso de la red);
- descargas: datasets de Hugging Face, `podman pull`, clones de PolyBench y, en Pro, imágenes de Docker Hub (`--dockerhub_username`);
- contenedores creados y eliminados a la fuerza;
- escritura en `logs/`: `swebench.run_instance` usa `logs/run_evaluation/` relativo al directorio de trabajo, y `evaluate_patch` fija
  `run_id = downstream-<método>`, que colisiona entre tareas, entre brazos de P1 y con los originales;
- `probench_runner.py` **modifica en sitio** `external/SWE-bench_Pro/swe_bench_pro_eval.py` (adaptación de saltos de línea), y
  `external/SWE-bench_Pro` ya tiene modificaciones locales sin commitear (ese fichero y un `run_script.sh`): las versiones de los
  evaluadores deben fijarse por hash para que sean reproducibles;
- el evaluador original lee el parche con `read_text()`, que convierte CRLF en LF y rompería un diff sobre un fichero con CRLF nativo
  (el adaptador debe leer bytes);
- parche global temporal de `Path.write_text` y de `swe_run.cleanup_container`.
[PENDIENTE] Estudiar sin ejecutar `poly_bench_evaluation` y los comandos de aplicación de parches de cada evaluador.

**4. Filtro G frente a la aplicación por el evaluador.** [VERIFICADO] G aplica `git apply --check -p1` sobre una copia temporal parcial
y coincide con un árbol completo en los 8 casos probados; no detecta conflictos de fichero y directorio porque tampoco los detecta
`git apply --check`. [HIPÓTESIS] Los evaluadores aplican los parches con otros comandos (SWE-bench podría recurrir a `patch` con
tolerancia), por lo que un parche aprobado por G podría ser rechazado por el evaluador y al revés; la equivalencia no está probada.
[PENDIENTE] Medir esa discrepancia y decidir cómo se registra («aprobado por G pero rechazado por el evaluador» frente a `not_resolved`).
No se propone cambiar G.

**5. Efecto de `response.strip() + "\n"` sobre O1.** [VERIFICADO] El generador original guarda la respuesta con ese tratamiento y
`O1`/`O1n` lo heredan; puede truncar un hunk cuando elimina una línea necesaria para su estructura. [VERIFICADO] De los 150 parches
originales solo se guardó el parche ya recortado, no la respuesta cruda, por lo que el efecto **no se puede medir retroactivamente** y no
se altera el experimento original. [HIPÓTESIS] Se podría guardar además la respuesta cruda de O1 y calcular G sobre ella como análisis de
sensibilidad, sin cambiar el criterio primario. **No se ha aprobado ninguna modificación metodológica**: queda por decidir si el brazo
primario usa el parche recortado (fidelidad al original) o el crudo.

**6. Decisiones pendientes de aprobación** (ninguna tomada): aprobación definitiva y congelación del protocolo, y tag de los resultados
originales; tratamiento de `strip()`; estado y contabilidad de un parche aprobado por G y rechazado por el evaluador; adaptaciones
permitidas de los evaluadores y fijación de sus versiones; parámetros de generación y qué hacer si cambia la versión del modelo;
presupuesto y condiciones de parada (incluida la pausa si más del 25 % de las evaluaciones fallan por infraestructura); conservación y
archivo de los resultados reales (`pilot_p1_runs/` está ignorada por Git); y calendario (nada experimental antes de la entrega del
07/12/2026, según el protocolo).
Para orientar el presupuesto, [VERIFICADO] los 150 `result.json` originales dan una entrada media de ≈ 6.700 tokens (máximo ≈ 34.900) y una
salida con razonamiento media de ≈ 370 (máximo 4.095).

**7. Próximo paso.** Preparación técnica y pruebas sintéticas (comprobaciones previas, adaptador de evaluación probado con ejecutables
falsos, cliente de API probado con la API simulada, puerta de autorización y verificación en Linux/Docker), **sin ejecutar el piloto real**.
La ejecución experimental (llamada mínima de comprobación, 72 generaciones, G sobre salidas reales y evaluación funcional real) requiere
autorización expresa y las decisiones del punto 6.


---

## Decisión metodológica provisional sobre `response.strip()` (2026-11-12)

**Decisión provisional, pendiente de aprobación definitiva del protocolo.** Todavía **no se ha ejecutado ninguna generación real** ni
se ha aprobado definitivamente el protocolo; no se ha implementado ningún cambio de código. El diagnóstico previo de 3B.2 (entrada anterior)
describe el problema; esta entrada registra la decisión sobre el tratamiento de `strip()` para `O1`.

- **Alternativas consideradas:** **A** mantener `response.strip() + "\n"` como primario (fiel al original, pero hereda un artefacto de la
  tubería que podría sesgar a favor de `E1`); **B** usar la respuesta cruda como primario (más justa para `O1n`, pero rompe «`O1` sin
  tocar», la comparabilidad con `O0` y redefine la línea base); **C** mantener el original como primario y añadir un análisis secundario
  de sensibilidad con la respuesta cruda.
- **Elección provisional: C.** Conserva el protocolo y la fidelidad al experimento original, y permite cuantificar cuánto depende la
  comparación de `strip()`. La decisión primaria y sus umbrales no cambian; el análisis con la respuesta cruda es descriptivo y, si la conclusión cambia
  entre ambos procesamientos, se informará de esa dependencia. No se alteran `O0` ni los 150 parches originales. La aclaración está en
  `docs/downstream-patch-diagnostics.md` (15.4) como **propuesta pendiente de aprobación definitiva**.
- **Hallazgo exploratorio:** en una lectura en memoria de los 150 parches originales (sin modificarlos), 14 tienen el último hunk
  truncado justo al final del texto con el mismo faltante en el contador antiguo y en el nuevo (de 1 a 3 líneas), un patrón **compatible**
  con el truncamiento por `strip()`. **No demuestra que `strip()` sea la causa**: también encajaría un contador mal escrito por el modelo, y
  la respuesta cruda original no se guardó, de modo que no se puede comprobar. Otros 3 parches se truncan en mitad del texto (no explicable por
  `strip()`) y 7 muestran un faltante asimétrico u otro patrón.
- **Pendiente:** aprobación definitiva del protocolo (incluida esta aclaración), implementación técnica y pruebas sintéticas del análisis
  secundario, y el resto de decisiones listadas en el diagnóstico previo de 3B.2.


---

## Decisión metodológica provisional: parches aprobados por G y rechazados por el evaluador (2026-11-13)

**Decisión provisional, pendiente de aprobación definitiva del protocolo.** Todavía no se ha ejecutado ninguna generación real, ni el
evaluador oficial, ni se ha implementado ningún cambio de código. El texto metodológico completo está en
`docs/downstream-patch-diagnostics.md` (15.4, «Aclaración metodológica propuesta: parches aprobados por G y rechazados al aplicarse en el
evaluador oficial»); aquí solo se registra la decisión cronológicamente.

- **Propuesta:** alternativa **E**: mantener G como criterio primario y clasificar aparte, de forma descriptiva, los parches aprobados por G que
  fallan al aplicarse dentro del evaluador (`evaluator_apply_failed`) y los casos sin evidencia suficiente para distinguir un fallo de
  aplicación de un resultado funcional negativo (`apply_undetermined`), junto con `resolved`, `not_resolved` y
  `not_evaluable_infrastructure`. No cambia G, la comparación primaria ni los umbrales.
- **Por qué:** [VERIFICADO] los evaluadores aplican los parches con comandos distintos de G (SWE-bench con una cadena tolerante, PolyBench con
  `--ignore-whitespace --reject` y `patch`, Pro con `git apply -v`), el evaluador original convierte CRLF en LF al leer el parche y, en
  SWE-bench, un fallo de aplicación termina clasificado como `infrastructure_error`. [HIPÓTESIS] En Pro, un fallo de aplicación podría quedar
  indistinguible de un fallo de pruebas.
- **Alternativas descartadas:** A (contarlos como `not_resolved`: mezcla causas y puede sesgar entre brazos), B (tratarlos como infraestructura:
  atribuye a la infraestructura algo que puede ser del parche), D (reclasificarlos como no aplicables: cambia el criterio primario). C (estado
  propio) se consideró insuficiente por sí sola, porque no cubre los casos sin evidencia.
- **Informe previsto:** desglose por brazo y estrategia; los indeterminados, bajo los dos escenarios extremos, sin reintento automático.
- **[PENDIENTE] de verificar:** la discrepancia real entre G y la aplicación del evaluador en Linux/Docker, y la evidencia que dejan realmente
  PolyBench (`patch_applied`, que el ejecutor del proyecto hoy no lee) y Pro (salida de `git apply -v`); implementación y pruebas sintéticas;
  aprobación definitiva del protocolo.


---

## Decisión provisional sobre el aislamiento de los evaluadores oficiales (2026-11-13)

**Decisión provisional, pendiente de aprobación definitiva; no autoriza implementar, descargar dependencias ni ejecutar evaluadores.**
**No se ha ejecutado ningún evaluador real de P1**, ni se ha modificado código ni resultados originales. El texto completo está en
`docs/downstream-patch-diagnostics.md` (15.4, «Aclaración metodológica propuesta: aislamiento de los evaluadores oficiales»).

- **Alternativas estudiadas:** A ejecutar los evaluadores actuales; B copias independientes de repositorios y directorios; C adaptador aislado
  (directorios, rutas, identificadores y comprobaciones de integridad controlados); D contención del entorno (Linux/Docker protegido).
- **Decisión provisional: C + D**, complementarias: C evita colisiones, reutilización de informes y errores de rutas o bytes; D impide por el
  sistema las escrituras y descargas que C no puede evitar dentro del evaluador. A se descartó (toca `repos/` y `logs/`, reutiliza informes y
  modifica `external/`); B no basta (los evaluadores no usan `repos/`).
- **Justificación [VERIFICADO por lectura del código]:** `swebench.run_instance` devuelve el informe ya existente para el mismo `run_id`, y los
  `run_id` originales (`downstream-<método>`) existen en `logs/run_evaluation/`; SWE-bench Pro reescribe `external/SWE-bench_Pro` y ese
  repositorio ya tiene cambios locales sin commitear; `logs/run_evaluation/`, `logs/polybench/` y `logs/probench/` no están versionados; los
  evaluadores hacen descargas, crean y borran contenedores y escriben en rutas relativas al directorio de trabajo.
- **Para Pro:** copia independiente fijada por hash, con adaptaciones explícitas y documentadas, sin modificar el original durante P1.
- **Riesgos y verificaciones [PENDIENTE]:** el aislamiento **no está demostrado** en Linux/Docker; cachés, imágenes, red, `/tmp` de PolyBench
  (hipótesis: fuera del directorio controlado en Windows), contenedores y versiones; qué cambió en los dos ficheros locales de Pro; y las pruebas
  sintéticas y manifiestos de hashes previos, ampliados a los registros sin rastrear.
- **Sigue requiriendo autorización expresa:** implementación, descargas, entorno Linux/Docker, versiones, copia de seguridad y la primera
  ejecución real de cualquier evaluador.


---

## Decisiones autorizadas para orientar la implementación sintética de la fase 3B.2 (2026-11-13)

**Se distinguen tres cosas:** (1) **autorización para implementar y probar de forma sintética** las cuatro decisiones siguientes (concedida);
(2) **aprobación definitiva del protocolo P1** (pendiente); (3) **autorización para ejecutar evaluadores reales, API, descargas, contenedores o
generaciones reales (no concedida)**. No se ha implementado nada todavía ni ejecutado ningún evaluador o API. Texto completo en
`docs/downstream-patch-diagnostics.md` (15.4, «Decisiones autorizadas para orientar la implementación sintética de la fase 3B.2»).

- **1. `response.strip()` — alternativa C.** *Problema:* `strip()` del generador original puede truncar un hunk (solo afecta a `O1`). *Alternativas:* A, B, C.
  *Elección:* primario con `response.strip() + "\n"`; sensibilidad con el texto crudo exacto de la API (sin añadir ni quitar caracteres, codificación UTF-8 y
  hash), normalizado con N y evaluado solo con G, sin segunda evaluación funcional ni cambio de la decisión primaria. *Motivos:* fidelidad y medición del sesgo.
  *Limitaciones:* efecto no medible en los 150 originales; [HIPÓTESIS] un parche sin salto final podría tratarse distinto en git (se comprobará de forma sintética).
  *Evidencia:* [VERIFICADO] `generation.py`; 14 de 150 originales con el último hunk truncado (patrón compatible, no prueba de causa). *Estado:* autorizada para
  implementación sintética; aprobación definitiva pendiente.
- **2. Estados funcionales — alternativa E.** *Problema:* un parche aprobado por G puede fallar al aplicarse en el evaluador. *Alternativas:* A–E. *Elección:* `resolved`,
  `not_resolved`, `evaluator_apply_failed`, `apply_undetermined` y `not_evaluable` (valor técnico conservado por compatibilidad; equivale a
  `not_evaluable_infrastructure`). Clasificar `applied` o `not_applied` exige evidencia suficiente; sin evidencia concluyente, `apply_undetermined`, salvo error de
  infraestructura identificable. No afecta a G ni a los umbrales. *Motivos:* preserva G y no impone una clasificación sin evidencia. *Limitaciones:* [PENDIENTE] la
  evidencia real de PolyBench y Pro; [ABIERTO] el criterio mínimo de «evidencia suficiente». *Evidencia:* [VERIFICADO] cadenas de aplicación distintas de G y
  clasificación original de un fallo de aplicación de SWE-bench como infraestructura. *Estado:* autorizada para implementación sintética; aprobación definitiva pendiente.
- **3. Aislamiento — alternativa C + D.** *Problema:* los evaluadores originales no están aislados de los originales. *Alternativas:* A–D. *Elección:* se autoriza diseñar
  e implementar **C** mediante pruebas sintéticas; **D** (Linux/Docker protegido) sigue como requisito de seguridad **pendiente de validación real**; **no se considera
  demostrado el aislamiento completo**. *Motivos:* complementarias. *Limitaciones:* D no se puede demostrar en Windows ni con datos sintéticos. *Evidencia:* [VERIFICADO]
  reutilización de informes por `run_id`, cambios locales sin commitear en `external/SWE-bench_Pro`, registros originales sin versionar y efectos secundarios de los evaluadores.
  *Estado:* C autorizada para implementación sintética; D y aprobación definitiva pendientes.
- **4. Informe de la sensibilidad.** Informa de la aplicabilidad por brazo y de cualquier cambio de categoría de decisión, sin sustituir la decisión primaria; el veredicto
  de G se reutiliza solo si el parche crudo normalizado es idéntico al primario, tras verificar la identidad. *Limitaciones:* descriptiva y solo G. *Estado:* autorizada
  para implementación sintética; aprobación definitiva pendiente.


---

## Implementación sintética de la decisión E: estados funcionales y evidencia de aplicación (2026-11-13)

**Implementado y probado solo con datos sintéticos y evaluadores falsos; sin commit.** La decisión E está autorizada únicamente para implementación
sintética (`docs/downstream-patch-diagnostics.md`, 15.4, «Decisiones autorizadas para orientar la implementación sintética de la fase 3B.2»); la
aprobación definitiva del protocolo P1 sigue pendiente. **No se ejecutó ningún evaluador real, API, contenedor ni descarga**, y no se tocó el
experimento original (los 150 parches, `results/`, `logs/downstream/`, los 21 repositorios y los 20 archivos sin rastrear permanecen idénticos).

- **Qué se implementó** (`pilot_p1/functional.py`, `pilot_p1/orchestrator.py`, `pilot_p1/tests/test_functional_states.py`):
  - Se mantienen `resolved`, `not_resolved` y `not_evaluable` (este último por compatibilidad; equivale a `not_evaluable_infrastructure` del protocolo) y se
    añaden `evaluator_apply_failed` y `apply_undetermined` como estados **descriptivos**.
  - El evaluador informa `apply_status` (`applied`, `not_applied`, `unknown`) y un registro `apply_evidence`; `classify_response` aplica reglas conservadoras:
    `resolved` exige aplicación acreditada; `not_resolved` con aplicación acreditada permanece `not_resolved`; un rechazo acreditado es `evaluator_apply_failed`;
    sin evidencia suficiente o con evidencia contradictoria, `apply_undetermined`; un error de infraestructura identificable (incluso declarado en la evidencia)
    se reintenta (hasta 3 intentos) y acaba en `not_evaluable`. Los estados descriptivos **no se reintentan** y **no cuentan en el numerador de la pausa del 25 %**.
  - `functional.json` registra el resultado informado, el estado declarado y el efectivo, la evidencia (acotada), su suficiencia y las notas de clasificación;
    `verify` reproduce la clasificación a partir de la evidencia y detecta registros manipulados; los registros sin los campos nuevos siguen siendo válidos.
  - El resumen añade `stages.functional_secondary` y `functional_breakdown` (por brazo, estrategia y brazo × estrategia, con los **dos escenarios extremos** de los
    indeterminados: todos como `not_resolved` y todos como `evaluator_apply_failed`). Es descriptivo y no interviene en G, en la comparación primaria ni en los umbrales.
- **Criterio mínimo de suficiencia de la evidencia** (definido para las pruebas sintéticas; no se asume que los evaluadores reales lo cumplan): `apply_status` es
  `applied` o `not_applied`; `source` y `evaluator` no vacíos; `patch_sha256` coincide con el parche enviado; al menos una observación (`exit_code` entero,
  `result_field` booleano o `output_excerpt` no vacío); y sin contradicción (con `exit_code`, `applied` exige 0 y `not_applied` distinto de 0). Justificación técnica
  actual: son los elementos mínimos para atribuir el resultado a la aplicación del parche (qué, quién, sobre qué parche y qué se observó) sin exigir un formato que
  los evaluadores reales todavía no han demostrado producir. `command` y la versión del evaluador se recomiendan y se conservan.
- **Decisiones técnicas nuevas:** el denominador de la pausa del 25 % incluye **todos** los parches evaluados (los estados descriptivos cuentan en el denominador pero
  nunca como infraestructura); el evaluador falso acredita aplicación sintética en `resolved`/`not_resolved` para conservar el comportamiento previo.
- **Alternativas técnicas descartadas:** mezclar los estados nuevos en `stages.functional` (rompería los resúmenes y pruebas existentes: se separaron en
  `functional_secondary`); renombrar `not_evaluable` (decidido conservarlo); que el evaluador decida el estado final (se clasifica en el orquestador para que sea
  simétrico, reproducible y verificable); aceptar `resolved` sin evidencia (contradice la regla conservadora); aceptar el estado declarado ante evidencia contradictoria;
  excluir los descriptivos del denominador de la pausa (inflaría la fracción de infraestructura); exigir `command` y versión para la suficiencia (demasiado estricto para
  evaluadores aún no verificados); reintentar los fallos de aplicación (no son infraestructura).
- **Pruebas:** 31 nuevas (`test_functional_states.py`: tabla de clasificación y suficiencia, recuentos y extremos, estados producidos por el orquestador sin reintentos,
  pausa del 25 %, igualdad entre brazos, reanudación, decisión primaria sin cambios, evidencia acotada, integridad y registros antiguos). Suite completa
  (`python -B -m unittest discover -s pilot_p1/tests -t .`, Windows, Python 3.14.4, sin red): **395 pruebas superadas, 0 fallidas, 0 omitidas** (364 + 31), ≈ 26 min.
- **Limitaciones pendientes:** [PENDIENTE] qué evidencia dejan realmente PolyBench (`patch_applied`) y Pro (salida de `git apply -v`) y cómo extraerla (adaptadores reales, fuera
  de esta fase); el criterio mínimo solo está validado con datos sintéticos; `pilot_p1/README.md` aún no refleja esta implementación (no se modificó en esta tarea).

## Análisis estadístico pareado de la recuperación (2026-11-24)

**Alcance.** Complemento de la evaluación de recuperación solicitado por el director: contrastar si las diferencias de F1 entre BM25, UniXcoder y RRF son estadísticamente apreciables. No repite experimentos, no ejecuta modelos y solo lee `results/final_retrieval_results.csv` (sin modificarlo).

**Carácter exploratorio.** El análisis **no está prerregistrado**: antes de fijar el diseño se consultaron p-valores exploratorios. Las decisiones de diseño se justificaron por las propiedades de los datos (F1 acotado, muchos ceros y empates, n pequeño), no por los resultados.

**Metodología.**

- Métrica: F1 por tarea. Datos: 50 tareas pareadas en cada una de las 18 celdas (3 métodos × 3 K × 2 niveles); sin duplicados ni valores ausentes (el módulo aborta si los hubiera).
- 18 contrastes: 3 parejas (BM25–UniXcoder, BM25–RRF, RRF–UniXcoder) × K∈{5, 10, 20} × nivel∈{file, line}. Diferencia = F1(A) − F1(B) por tarea, redondeada a 12 decimales para que el ruido de coma flotante no cree falsos no-empates.
- Wilcoxon de rangos con signo, bilateral, `zero_method="wilcox"` (descarta diferencias nulas), `method="auto"`, `correction` por defecto de SciPy (`False`): **sin corrección de continuidad**. Con n=50 y ceros/empates (9–28 diferencias nulas por contraste) el método efectivo fue la aproximación normal con corrección de la varianza por empates en los 18 contrastes (la exacta solo se usa sin ceros ni empates); queda registrado en la columna `wilcoxon_method`.
- IC 95 % de la diferencia media por bootstrap pareado: 10.000 remuestreos de tareas con reemplazo, IC percentil (2,5–97,5 %), `numpy.random.default_rng(42)`, mismos índices en los 18 contrastes. Los IC **no** están ajustados por multiplicidad.
- Corrección de Holm sobre la familia completa de 18 contrastes; α = 0,05.
- Implementación: `src/evaluation/statistical_analysis.py`; pruebas: `tests/test_statistical_analysis.py` (9). Salidas: `results/tables/retrieval-paired-tests.csv` y `retrieval-paired-tests-meta.json` (semilla, parámetros, SHA-256 de la entrada y versiones: Python 3.14.4, numpy 2.5.3, pandas 3.0.6, scipy 1.18.1). Comandos en `docs/commands.md`.

**Resultados.** V/D/E = tareas en que A gana / pierde / empata.

| Nivel | K | Comparación (A vs B) | Δ F1 medio (A−B) | IC 95 % | V/D/E | p bruto | p Holm |
| --- | --: | --- | --: | --- | --: | --: | --: |
| file | 5 | BM25 vs UniXcoder | +0,0905 | [+0,0206; +0,1662] | 19/12/19 | 0,0259 | 0,3625 |
| file | 5 | BM25 vs RRF | +0,0073 | [-0,0530; +0,0714] | 13/16/21 | 0,9827 | 1,0000 |
| file | 5 | RRF vs UniXcoder | +0,0833 | [+0,0290; +0,1398] | 22/8/20 | 0,0066 | 0,1184 |
| file | 10 | BM25 vs UniXcoder | +0,0834 | [+0,0208; +0,1521] | 25/16/9 | 0,0197 | 0,2998 |
| file | 10 | BM25 vs RRF | +0,0215 | [-0,0347; +0,0798] | 18/15/17 | 0,4584 | 1,0000 |
| file | 10 | RRF vs UniXcoder | +0,0619 | [+0,0211; +0,1036] | 25/13/12 | 0,0114 | 0,1933 |
| file | 20 | BM25 vs UniXcoder | +0,0419 | [+0,0065; +0,0797] | 24/16/10 | 0,0529 | 0,5292 |
| file | 20 | BM25 vs RRF | +0,0077 | [-0,0177; +0,0352] | 19/18/13 | 0,6949 | 1,0000 |
| file | 20 | RRF vs UniXcoder | +0,0341 | [+0,0056; +0,0634] | 25/16/9 | 0,0432 | 0,4754 |
| line | 5 | BM25 vs UniXcoder | +0,0452 | [+0,0029; +0,0919] | 17/9/24 | 0,1124 | 1,0000 |
| line | 5 | BM25 vs RRF | +0,0143 | [-0,0151; +0,0457] | 13/11/26 | 0,5677 | 1,0000 |
| line | 5 | RRF vs UniXcoder | +0,0310 | [+0,0032; +0,0654] | 16/6/28 | 0,0262 | 0,3625 |
| line | 10 | BM25 vs UniXcoder | +0,0445 | [+0,0081; +0,0857] | 22/10/18 | 0,0379 | 0,4552 |
| line | 10 | BM25 vs RRF | +0,0145 | [-0,0100; +0,0410] | 16/14/20 | 0,4528 | 1,0000 |
| line | 10 | RRF vs UniXcoder | +0,0300 | [-0,0012; +0,0662] | 19/9/22 | 0,1161 | 1,0000 |
| line | 20 | BM25 vs UniXcoder | +0,0314 | [+0,0077; +0,0564] | 25/9/16 | 0,0187 | 0,2998 |
| line | 20 | BM25 vs RRF | +0,0071 | [-0,0161; +0,0292] | 20/12/18 | 0,2540 | 1,0000 |
| line | 20 | RRF vs UniXcoder | +0,0243 | [+0,00004; +0,0520] | 19/12/19 | 0,1892 | 1,0000 |

- **Ninguno de los 18 contrastes alcanza significación estadística tras la corrección de Holm** (menor p ajustado: 0,1184). Sin corregir, 8 de los 18 tienen p bruto < 0,05 (todos con UniXcoder).
- BM25 y RRF presentan valores medios superiores a UniXcoder en las 6 configuraciones, y el IC 95 % de esas diferencias excluye el cero salvo en un caso: RRF frente a UniXcoder a **nivel de línea con K=10** (IC [−0,0012; +0,0662]). En línea con K=20 el límite inferior de RRF frente a UniXcoder es positivo pero prácticamente nulo (+0,00004). Estos IC no están ajustados por multiplicidad y, tras Holm, la ventaja sobre UniXcoder no puede afirmarse como significativa.
- BM25 frente a RRF: diferencias medias pequeñas (+0,007 a +0,021 a favor de BM25) con IC que incluyen el cero y p brutos de 0,25 a 0,98. Con estos datos no se puede afirmar que difieran; tampoco que sean equivalentes (no se ha realizado ninguna prueba de equivalencia, y un resultado no significativo no la demuestra).

**Limitaciones.**

- Las 50 tareas proceden de 20 repositorios (hasta 3 por repositorio). Se trata cada tarea como independiente; la agrupación por repositorio no se modela, de modo que los errores estándar, los IC y los p-valores pueden ser demasiado optimistas. Un bootstrap por clúster con 20 repositorios desiguales sería inestable y no se ha realizado.
- La inferencia se limita a esta muestra de 50 tareas Python, no representativa de ContextBench, y a una única configuración de UniXcoder.
- Con n=50 y muchos empates, la potencia es limitada y la corrección de Holm sobre 18 contrastes correlacionados es conservadora.
- Análisis exploratorio y no prerregistrado; solo F1 (coverage y precision no se contrastan).

## Fase 3B.2 — adaptador del evaluador oficial de P1 (2026-11-26)

Autorizada la implementación del adaptador (no su ejecución). Cambios: `p1_official_adapter.py` (nuevo, fuera de `pilot_p1/`) y una rama en
`pilot_p1/functional.py::check_evaluator_allowed` que habilita explícitamente al adaptador solo en ejecuciones reales. Decisiones: reutilizar los
runners existentes sin modificarlos; `run_id` = `run_label` con prefijo `p1-`; logs solo en el directorio del piloto; evidencia de aplicación =
`git apply --check` local sobre el parche exacto y el commit base (`gate_check`), etiquetada `p1_local_git_apply` / `official_apply_observed=False`
(no es la aplicación del evaluador oficial). Detalle en `pilot_p1/README.md`, §10. Pruebas: `tests/test_p1_official_adapter.py` (8, mocks, OK);
`pilot_p1.tests.test_functional`: 42 pruebas, 16 fallos y 12 errores NO atribuibles a este cambio (el `orchestrator.py` sin confirmar en el árbol de trabajo ya no tiene `decision_report` ni la clave `by_arm["O1"]`, que sí existen en HEAD); la prueba de `check_evaluator_allowed` pasa. Pendiente de decidir por separado: reconciliar `orchestrator.py` con esas pruebas. No se han ejecutado evaluaciones funcionales, ni generado parches, ni llamado al LLM; las 36
generaciones y los resultados del experimento principal no se han tocado. **Pendiente (antes de ejecutar):** comprobar imágenes/red (Podman, Pro),
`.venv-polybench`, que `orchestrator.verify()` acepte el directorio de logs, y la aprobación definitiva de la decisión E.

### Comprobaciones previas a la evaluación funcional (2026-11-26)

- **Cambios de esta fase:** solo `p1_official_adapter.py` y `tests/test_p1_official_adapter.py` (nuevos), la rama del adaptador en `pilot_p1/functional.py::check_evaluator_allowed`, `pilot_p1/README.md` (§10) y estas notas (`docs/commands.md`, `docs/experiment-log.md`). `orchestrator.py`, `prompts.py` y el resto de `M` del árbol son anteriores. Sin cambios rastreados en `src/`, `results/`, `logs/` ni `repos/`, y ningún fichero de esos directorios es más reciente que el adaptador.
- **Fallos de `test_functional`:** en una copia temporal sin la rama del adaptador (ya eliminada) fallan las mismas 24 pruebas que con ella. Las otras 4 (`FullSimulationWithGate`) no pudieron reproducirse en la copia (se omiten) y tienen las mismas causas. Causa: el `orchestrator.py` sin confirmar pasó a solo E1 (36 condiciones; sin O1, `decision_report` ni `pair_results`) y las pruebas siguen esperando 72. No dependen del adaptador ni de `evaluate_functional`/`classify_response`.
- **Evidencia local:** `git apply --check` queda registrada con `source=p1_local_git_apply` y `official_apply_observed=False`, pero `classify_response` (criterio E2) la trata como aplicación acreditada: `apply_status=applied` y resultado `resolved`/`not_resolved`; un rechazo local da `evaluator_apply_failed`. La distinción solo consta en `apply_evidence`, no en el estado. Pendiente de decidir.

### Corrección: evidencia local frente a aplicación del evaluador oficial (2026-11-26)

Autorizada la corrección mínima. `git apply --check` local pasa a ser solo precomprobación (`local_apply_check`) y `assess_apply_evidence` la rechaza como
evidencia de aplicación (`LOCAL_PRECHECK_SOURCE`, `pilot_p1/functional.py`). El adaptador ya no omite la ejecución oficial ante un rechazo local ni falla por un
error de git local. Evidencia oficial: `patch_successfully_applied` del informe SWE-bench (Verified). Poly/Pro no la exponen (los runners no se modifican): sus
resultados quedan como `apply_undetermined` con el resultado comunicado en `outcome_reported`; **consecuencia esperada: los 8 parches Poly/Pro no tendrán
aplicación acreditada**. Pruebas: `tests.test_p1_official_adapter` 9 OK. `orchestrator.py` y las pruebas preexistentes no se tocaron.

### Aplicación efectiva en PolyBench (2026-11-26)

*[Superado: los 4 parches de Poly no podían acreditar aplicación por el defecto de Windows de `copy_file_to_container` (TI-007); resuelto con el lanzador de compatibilidad. Ver «Cierre experimental del piloto».]*

Autorizada la solución solo para Poly (detalle y hechos verificados en `docs/technical-issues.md`, TI-006): el adaptador lee `patch_applied` y `generation` del informe oficial. Los 4 parches de Poly pueden acreditar aplicación o rechazo efectivo; los 4 de Pro siguen `apply_undetermined` (resultado comunicado conservado). Pruebas: `tests.test_p1_official_adapter` 11 OK. Entorno `.venv-polybench` recuperado después (ver abajo).

### Recuperación del entorno de PolyBench (2026-11-26)

`.venv-polybench` no arrancaba (Python 3.11.9 base ausente). Reinstalado Python 3.11.9 por usuario en su ruta original con el instalador oficial (firma válida; sin PATH ni lanzador `py`). `.venv-polybench` vuelve a importar `poly_bench_evaluation`; dependencias y demás entornos sin tocar. Comandos y detalle en `docs/technical-issues.md` (TI-006). Sin evaluaciones ejecutadas.

### Primera ejecución real de la evaluación funcional: una condición por benchmark (2026-11-26, 3B.2)

*[Entrada histórica superada: se conserva por trazabilidad. Cifras y estado definitivos: «Cierre experimental del piloto» al final de este documento.]*

Decisión E definitiva autorizada. Driver: `pilot_p1_runs/p1_functional_smoke/run_smoke.py` (`python pilot_p1_runs/p1_functional_smoke/run_smoke.py`, entorno original; usa los `diff.patch` existentes y `OfficialAdapter`; salidas, `run.log` y `c*.json` en esa carpeta). Condiciones: Verified `c01-637f2a94-bm25-E1` (pytest-5809), Poly `c09-e1c6ef43-bm25-E1` (keras-18871), Pro `c11-26723e00-bm25-E1` (ansible-7e1a…). Ejecución 15:58–16:12 UTC; sin LLM ni parches nuevos.

| Condición | Resultado | Tiempo |
|---|---|---|
| Verified c01 | **infraestructura**: `UnicodeEncodeError` (cp1252, `│`) al escribir `test_output.txt` en `swebench.run_instance`; las pruebas sí corrieron (525 s) | 555 s |
| Poly c09 | **infraestructura**: runner con código de salida 1 (causa no determinada: el adaptador no conserva el stderr del runner; la imagen de keras-18871 se descargó durante la ejecución) | 213 s |
| Pro c11 | `not_resolved` oficial; clasificación `apply_undetermined` (limitación conocida de Pro: sin evidencia oficial de aplicación; `local_apply_check` = applicable, `official_apply_observed=False`) | 40 s |

Aislamiento comprobado: instantánea de `logs/`, `results/`, `src/`, `external/SWE-bench_Pro`, `external/SWE-PolyBench` antes/después sin diferencias (0 de 11 700 ficheros), y HEAD/estado de `repos/` (pytest, keras, ansible) sin cambios. `patch_applied` en Poly **no pudo comprobarse** (no hubo informe). Pendiente: decidir cómo resolver las dos incidencias (ejecutar con UTF-8 activado; conservar el stderr del runner de Poly).

### Reintento de Verified y Poly con PYTHONUTF8=1 (2026-11-26, 16:25–16:27 UTC)

*[Parcialmente superado: `apply_undetermined` de Poly c09 bm25 sustituido por el resultado de `poly4_launcher/` (aplicado, `not_resolved`).]*

Comando (raíz, entorno original): `$env:PYTHONUTF8='1'; python pilot_p1_runs/p1_functional_smoke/run_retry1.py`. Mismos `diff.patch`; `run_label` con sufijo `-r2`; salidas en `pilot_p1_runs/p1_functional_smoke/retry1/` (las del primer intento intactas); stderr del runner de Poly en `retry1/runner_c09-….txt`. Pro no se repitió.

| Condición | Resultado oficial | Clasificación P1 | Tiempo |
|---|---|---|---|
| Verified c01 (pytest-5809) | `resolved` | `resolved`, aplicación acreditada (`patch_successfully_applied=True`) | 39 s |
| Poly c09 (keras-18871) | `not_resolved` | `apply_undetermined`: `patch_applied=False` con `generation=False` (falló el test patch del evaluador, no el parche del modelo) | 28 s |

`patch_applied`/`generation` se interpretan correctamente (desconocido, no rechazo). Aislamiento comprobado de nuevo (0 diferencias en `logs/`, `results/`, `src/` y evaluadores; `repos/` intactos). Detalle y causas pendientes en `docs/technical-issues.md` (TI-007).

### Evaluación funcional de las 16 condiciones restantes (2026-11-27) — parcial, detenida por caída de Podman

*[Entrada histórica superada: se conserva por trazabilidad. Cifras y estado definitivos: «Cierre experimental del piloto» al final de este documento.]*

Los 19 parches aplicables (11 Verified, 4 Poly, 4 Pro) = 3 iniciales + 16 restantes. Todo con `.venv` y `PYTHONUTF8=1`, mismos `diff.patch`, adaptador `OfficialAdapter`; salidas en `pilot_p1_runs/p1_functional_smoke/` (una carpeta por intento, ninguna se sobrescribe). Comando: `$env:PYTHONUTF8='1'; .\.venv\Scripts\python.exe pilot_p1_runs/p1_functional_smoke/<driver>.py`.

| Intento (carpeta / driver) | Resultado |
|---|---|
| `remaining16_attempt0_wrong_python/` | 16 errores de infraestructura de lanzamiento: se usó el Python del sistema (sin `docker`), no `.venv`. Error mío de lanzamiento; 1–2 s por condición |
| `remaining16/` (`run_remaining16.py`) | 2 resueltas (Verified c01 hybrid 162 s, c01 semantic 25 s); 14 con error de infraestructura (descarga de imagen con VPN activa; Podman caído después) |
| `remaining16_retry2/` (`run_remaining16_retry2.py`, sufijo `-r2`) | 2 resueltas (Verified c00 bm25 91 s, c00 hybrid 25 s); 12 con error (Podman caído de nuevo tras c00) |
| `remaining12_retry3/` (`run_remaining12_retry3.py`, sufijo `-r3`; `podman info` entre condiciones) | 3 con resultado oficial; 1 error de infraestructura (c05); detenido antes de c06 por Podman caído |

Resultados oficiales acumulados (Verified, aplicación acreditada por `patch_successfully_applied=True`): c00 bm25 `resolved`, c00 hybrid `resolved`, c01 bm25/hybrid/semantic `resolved`, c02 semantic `not_resolved` (135 s), c04 bm25 `not_resolved` (102 s), c04 hybrid `not_resolved` (93 s). Poly c09 bm25 `not_resolved` / `apply_undetermined`; Pro c11 bm25 `not_resolved` / `apply_undetermined` (limitaciones TI-006/TI-007 vigentes).

**Pendientes (9, sin resultado por infraestructura, no son fallos del modelo):** Verified c05 semantic (SWE-bench no devolvió informe, 151 s), c06 bm25 y hybrid; Poly c07 semantic, c09 hybrid y semantic; Pro c10 bm25, c11 hybrid y semantic. Podman se detuvo antes de c06 en el último intento.

Recuperación de Podman (mismo procedimiento las tres veces, sin tocar máquina, imágenes ni volúmenes): `wsl --terminate podman-machine-default; wsl --shutdown; podman machine start; podman info`. RAM libre antes del tercer intento: 11,5 GB de 31,6 GB; bajó a 7,4 GB tras c05.

Aislamiento: instantáneas de `logs/`, `results/`, `src/`, `external/SWE-bench_Pro`, `external/SWE-PolyBench` y `repos/` (51 806 ficheros) tras cada intento: 0 diferencias (comprobado también al terminar).

### Condiciones con imagen ya descargada: c05, c09 y c11 (2026-11-27, 19:30–21:48 aprox.)

*[Parcialmente superado: las clasificaciones `apply_undetermined` de Poly c09 y Pro c11 se sustituyeron por las de `poly4_launcher/` y de la captura de logs de Pro; c05 se recuperó después.]*

Tras liberar espacio en disco (temporales 1,2 GB, caché de pip 0,85 GB, caché de npm 5,21 GB; `C:` pasó de 0,7 a 12,9 GB libres) y recuperar Podman con el procedimiento de TI-008, se ejecutaron una a una, con comprobación de disco (parada si < 3 GB), RAM y `podman info` entre condiciones. Driver `run_remaining5_retry5.py` (`.venv`, `PYTHONUTF8=1`, sufijo `-r5`, salidas en `remaining5_retry5/`). Disco libre constante (12,89 GB), RAM libre 13,0–13,6 GB, Podman operativo todo el tiempo.

| Condición | Resultado oficial | Clasificación P1 | Tiempo |
|---|---|---|---|
| Poly c09 hybrid (keras-18871) | `not_resolved` | `apply_undetermined` (`patch_applied=False`, `generation=False`: limitación del test patch, TI-007) | 25,8 s |
| Poly c09 semantic | `not_resolved` | `apply_undetermined` (igual) | 21,0 s |
| Pro c11 hybrid (ansible) | `not_resolved` | `apply_undetermined` (Pro sin evidencia de aplicación, TI-006) | 18,5 s |
| Pro c11 semantic | `not_resolved` | `apply_undetermined` (igual) | 13,5 s |
| Verified c05 semantic (matplotlib-24627) | — | error de infraestructura | 13,7 s |

c05: Podman devolvió `500 ... mounting storage for container ...` al arrancar el contenedor (`run_instance.log`); es el segundo intento fallido de c05 con la misma imagen. No es un fallo del modelo. Causa no investigada.

**Estado acumulado (19 aplicables):** 14 con resultado oficial; 5 pendientes: c05 semantic (error de almacenamiento de Podman), c06 bm25 y hybrid (imagen `sympy-19637` sin descargar), c07 semantic (imagen `transformers-29675` sin descargar) y c10 bm25 (imagen `qutebrowser` sin descargar). Aislamiento: 0 diferencias (51 806 ficheros) tras este intento.

### Condiciones con descarga de imagen: c06, c07 y c10 (2026-11-27, 21:51–21:56)

*[Parcialmente superado: c07 (error de infraestructura) se resolvió en `c07_retry7/` y luego `poly4_launcher/`; c10 (`apply_undetermined`) con la captura de logs de Pro.]*

Una condición cada vez (`run_remaining4_retry6.py`, `.venv`, `PYTHONUTF8=1`, sufijo `-r6`, salidas en `remaining4_retry6/`), con control de disco (parada si < 3 GB), RAM y `podman info`; el evaluador descargó cada imagen justo antes de su condición. Podman operativo durante todo el intento y tras él.

| Condición | Resultado oficial | Clasificación P1 | Tiempo | Disco libre tras la condición |
|---|---|---|---|---|
| Verified c06 bm25 (sympy-19637) | `resolved` | `resolved`, aplicación acreditada | 63,6 s | 11,79 GB |
| Verified c06 hybrid | `not_resolved` | `not_resolved`, aplicación acreditada | 24,2 s | 11,81 GB |
| Poly c07 semantic (transformers-29675) | — | error de infraestructura: runner con código 1, `RemoteDisconnected` de la API Docker | 94,3 s | 9,09 GB |
| Pro c10 bm25 (qutebrowser) | `not_resolved` | `apply_undetermined` (Pro sin evidencia de aplicación, TI-006) | 80,1 s | 7,62 GB |

Las descargas consumieron ≈1,0 GB (sympy), ≈2,7 GB (transformers, tras el fallo) y ≈1,5 GB (qutebrowser); el disco libre pasó de 12,79 a 7,62 GB. RAM libre: 13,2 → 7,1 GB al llegar a c10. c07 no es un fallo del modelo; causa no investigada.

**Estado acumulado (19 aplicables):** 17 con resultado oficial; 2 pendientes por infraestructura: c05 semantic (error de almacenamiento de Podman, TI-008) y c07 semantic (desconexión de la API Docker). Aislamiento: 0 diferencias (51 806 ficheros).

### Reintento de c07 (2026-11-27, 22:00 aprox.)

*[Entrada histórica superada: se conserva por trazabilidad. Cifras y estado definitivos: «Cierre experimental del piloto» al final de este documento.]*

`run_c07_retry7.py` (`.venv`, `PYTHONUTF8=1`, sufijo `-r7`, salidas en `c07_retry7/`; imagen ya descargada). Poly c07 semantic (transformers-29675): `not_resolved` / `apply_undetermined` (`patch_applied=False`, `generation=False`: limitación del test patch de Poly, TI-007), 25,5 s; disco libre 7,61 GB. El intento anterior (`remaining4_retry6/`, `RemoteDisconnected`) se conserva.

**Estado final (19 aplicables):** 18 con resultado oficial; 1 pendiente por infraestructura: Verified c05 semantic (error de almacenamiento de Podman, TI-008, pendiente de autorización). Aislamiento: 0 diferencias (51 806 ficheros).

### Reintento de c05 tras eliminar el contenedor huérfano (2026-11-27, 22:21)

*[Superado: c05 se recuperó borrando y descargando de nuevo la imagen (ver «Recuperación de c05»).]*

Eliminado exclusivamente el contenedor `49644e78ae58` (verificado: intento c05 `-r3`, `Exited`, imagen `matplotlib-24627`) con `podman rm -f`; `podman info` y `podman system df` funcionan (0 contenedores, 20 imágenes). `run_c05_retry8.py` (`.venv`, `PYTHONUTF8=1`, sufijo `-r8`, salidas en `c05_retry8/`): **vuelve a fallar** (12,5 s) con `500 ... mounting storage for container ...: can't stat (or find?) lower layer ...`. Error de infraestructura, no del modelo. Detenido; sin más investigación.

**Estado final (19 aplicables):** 18 con resultado oficial; 1 sin resultado: Verified c05 semantic. Aislamiento: 0 diferencias (51 806 ficheros). Disco libre 7,61 GB.

| Benchmark | Estrategia | Condiciones | Resultado oficial | Aplicación acreditada | No concluyentes |
|---|---|---|---|---|---|
| Verified | bm25 | 4 | 3 `resolved`, 1 `not_resolved` | 4 | 0 |
| Verified | hybrid | 4 | 2 `resolved`, 2 `not_resolved` | 4 | 0 |
| Verified | semantic | 3 | 1 `resolved`, 1 `not_resolved` | 2 | 1 sin resultado (c05, infraestructura) |
| Poly | bm25 / hybrid / semantic | 1 / 1 / 2 | 4 `not_resolved` (comunicado) | 0 | 4 `apply_undetermined` (test patch, TI-007) |
| Pro | bm25 / hybrid / semantic | 2 / 1 / 1 | 4 `not_resolved` (comunicado) | 0 | 4 `apply_undetermined` (TI-006) |

### Recuperación de c05 (2026-11-27, 22:30 aprox.)

*[Parcialmente superado: las clasificaciones `apply_undetermined` de Poly y Pro citadas en su «Estado final» se resolvieron después.]*

Procedimiento autorizado: se registró la identidad de la imagen `matplotlib-24627` (id `576160b02ee5…`, digest `sha256:526b4c5c1b786ecf4dbfecb7c3ef847a0749d2de721932871abb46d8ca3dd6d8`, 10 capas); `podman rmi` solo de esa imagen, sin `-f`; `podman pull` de la misma referencia. Tras la descarga, mismo id y mismo digest, 10 capas. Disco libre durante la operación: mínimo 7,61 GB (límite de seguridad 3 GB). No se eliminaron otras imágenes, contenedores ni volúmenes.

Reintento: `run_c05_retry9.py` (`.venv`, `PYTHONUTF8=1`, sufijo `-r9`, salidas en `c05_retry9/`): Verified c05 semantic (matplotlib-24627) → `resolved`, aplicación acreditada (`patch_successfully_applied=True`), 114,6 s, disco libre 7,2 GB. Los intentos anteriores (`remaining16*`, `remaining12_retry3/`, `remaining5_retry5/`, `c05_retry8/`) se conservan como errores de infraestructura.

**Estado final (19 aplicables): 19 con resultado oficial.** Verified (11): bm25 3 `resolved` / 1 `not_resolved`; hybrid 2 / 2; semantic 2 `resolved` / 1 `not_resolved` (c05 `resolved`, c01 `resolved`, c02 `not_resolved`); todos con aplicación acreditada. Poly (4) y Pro (4): `not_resolved` comunicado, `apply_undetermined` (TI-007 y TI-006). Aislamiento: 0 diferencias (51 806 ficheros).

### Prototipo de captura del log del contenedor de Pro: c11 hybrid (2026-11-27)

*[Superado por «Extensión de la captura de logs a Pro»: el intento 1 (`-rc1`) quedó conservador por un error de diseño ya corregido.]*

Objetivo: acreditar la aplicación del parche en Pro sin modificar el evaluador (detalle, hechos y limitaciones en TI-006). Adaptador modificado (`container_log_runner`, opt-in; 11 tests existentes OK); mismos parche e imagen (ansible-7e1a…); `.venv`, `PYTHONUTF8=1`; salidas separadas, sin tocar los intentos previos (`remaining5_retry5/`). Disco libre 7,2 GB constante (límite 3 GB).

| Intento | Carpeta / driver | Resultado |
|---|---|---|
| 1 (`-rc1`) | `c11hybrid_capture1/`, `run_c11hybrid_capture1.py` | `not_resolved`; log capturado, `git apply` aplicado, pero identidad del parche comparada con `tfm_patch.diff` (CRLF) → `apply_undetermined` (21,3 s) |
| 2 (`-rc2`, identidad con `workspace/patch.diff`) | `c11hybrid_capture2/`, `run_c11hybrid_capture2.py` | `not_resolved`, **`applied`**, evidencia suficiente (22,5 s) |

Evidencia del intento 2: `p1_pro_container_log`, `container_id` `722944673b38…`, sha256 del parche montado = original (`8b4e4a77…`), líneas `Checking patch lib/ansible/modules/network/icx/icx_linkagg.py...` / `Applied patch … cleanly.` (1 sección esperada, 1 aplicada, 0 `error:`); log completo en `c11hybrid_capture2/logs/pro/<run_label>/container_log.txt`. Aislamiento: 0 diferencias (51 806 ficheros). Pendiente de autorización: tests propios y extensión a c10 bm25, c11 bm25 y c11 semantic.

### Extensión de la captura de logs a Pro: c10 bm25, c11 bm25, c11 semantic (2026-11-27)

*[Parcialmente superado: el recuento «4 no concluyentes» (PolyBench) se resolvió con el lanzador; ver «Cierre experimental del piloto».]*

Parser reforzado (coincidencia por fichero y multiplicidad) y 10 tests nuevos (21 en `tests/test_p1_official_adapter.py`, todos OK). Ejecución secuencial con `run_pro3_capture.py` (`.venv`, `PYTHONUTF8=1`, sufijo `-rc3`, salidas en `pro3_capture/`; los intentos anteriores se conservan); disco libre 7,16 GB constante (límite 3 GB), Podman operativo. Aislamiento: 0 diferencias (51 806 ficheros). La fuente de la evidencia es `p1_pro_container_log`; `result_field` es un booleano derivado del log del contenedor, no un campo emitido por el evaluador (TI-006).

| Condición | Resultado oficial | Clasificación P1 | Parche aplicado (log del contenedor) | Tiempo |
|---|---|---|---|---|
| Pro c10 bm25 (qutebrowser) | `not_resolved` | `not_resolved`, aplicación acreditada | `qutebrowser/config/qtargs.py` 1/1, 0 errores | 54,6 s |
| Pro c11 bm25 (ansible) | `not_resolved` | `not_resolved`, aplicación acreditada | `icx_linkagg.py` 1/1, 0 errores | 22,4 s |
| Pro c11 semantic | `not_resolved` | `not_resolved`, aplicación acreditada | `icx_linkagg.py` 1/1, 0 errores | 19,2 s |
| Pro c11 hybrid (`c11hybrid_capture2/`) | `not_resolved` | `not_resolved`, aplicación acreditada | `icx_linkagg.py` 1/1, 0 errores | 22,5 s |

**Estado acumulado (19 aplicables):** 7 `resolved` con aplicación acreditada (Verified); 8 aplicadas y `not_resolved` (4 Verified y 4 Pro); 4 no concluyentes respecto a la aplicación (PolyBench, TI-007). Los recuentos de «8 no concluyentes» en `README`, `docs/archivo/plan-trabajo-entrega3.md` y `commands.md` quedan desactualizados (ahora 4) hasta su próxima actualización.

### Sonda diagnóstica de PolyBench (2026-11-27)

`poly_probe/probe.py` (`.venv-polybench`, `PYTHONUTF8=1`; imagen local `polybench_python_keras-team__keras-18871`; test patch del `dataset.csv` de la condición c09; contenedor temporal `p1probe_*` creado y eliminado; sin descargas, sin evaluación del parche del modelo; disco libre 7,1 GB constante, límite 3 GB). Dos ejecuciones conservadas: `probe_run1*` (se detiene en la excepción) y `probe.log`/`probe_result.json` (continúa tras ella).

Resultado: **causa identificada** (detalle exacto en TI-007): `PermissionError [WinError 32]` en el `finally` de `DockerManager.copy_file_to_container` (borrado del temporal con el fichero aún abierto), tras un `put_archive` correcto y antes de cualquier `exec_run`; el evaluador lo oculta como `test patch apply error` (`patch_applied=False`, `generation=False`). Con el fichero ya copiado, `exec_run` da códigos de salida enteros correctos y `git apply -v --ignore-whitespace --reject` aplica el test patch limpiamente (`exit_code 0`, ` M keras/saving/saving_api_test.py`). Solución mínima propuesta (lanzador del piloto que corrige solo el orden del borrado, con control positivo del parche de referencia) pendiente de autorización. Aislamiento: 0 diferencias (51 806 ficheros).

### Lanzador de compatibilidad de PolyBench y control positivo (2026-11-27)

Implementado `p1_polybench_launcher.py` (solo piloto; sustituye en proceso `DockerManager.copy_file_to_container` cambiando únicamente el momento del borrado del temporal, tras cerrarlo; ejecuta el runner original con `runpy`; detalle exacto en TI-007) y `tests/test_p1_polybench_launcher.py` (7 tests: OK con `.venv` —5 + 2 omitidos— y con `.venv-polybench` —7, incluido el que reproduce el `PermissionError` original—). Los 21 tests del adaptador siguen OK.

Control positivo (`poly_control/`, 23:05–23:06; no forma parte de las estadísticas del piloto): `.\.venv-polybench\Scripts\python.exe -X utf8 p1_polybench_launcher.py --instance-id keras-team__keras-18871 --patch-path pilot_p1_runs/p1_functional_smoke/poly_control/gold.patch --work-dir pilot_p1_runs/p1_functional_smoke/poly_control/work` (`PYTHONUTF8=1`; parche de referencia del dataset; imagen local; evaluador oficial). Resultado: `patch_applied=True`, `generation=True`, `resolved=True`, `all_f2p_passed=True`, `no_p2p_failed=True`, 14 pruebas pasadas, 0 fallidas, ≈45 s; sin descargas, sin contenedores residuales, disco libre 7,08 GB. Aislamiento: 0 diferencias (51 806 ficheros). Las 4 condiciones de Poly del piloto **no** se han reevaluado (pendiente de autorización; el adaptador aún no usa el lanzador).

### Reevaluación de las 4 condiciones de PolyBench con el lanzador de compatibilidad (2026-11-27, 23:10–23:12)

Lanzador integrado en el adaptador solo para Poly (`POLY_LAUNCHER`, TI-007); test de integración (Poly usa el lanzador y el entorno de Poly; el lanzador ejecuta el mismo `polybench_runner.py`; Pro no lo usa). Tests: adaptador 24 OK (`.venv`), lanzador 7 OK (`.venv-polybench`; 5 + 2 omitidos con `.venv`). `run_poly4_launcher.py` (`.venv`, `PYTHONUTF8=1`, sufijo `-rp1`, salidas en `poly4_launcher/`; intentos anteriores y control positivo en `poly_control/` conservados y separados). Mismos parches e imágenes locales; disco libre 7,13 GB constante (límite 3 GB); sin descargas; Podman operativo.

| Condición | `patch_applied` / `generation` | Resultado oficial | Clasificación P1 | Pruebas | Tiempo |
|---|---|---|---|---|---|
| Poly c07 semantic (transformers-29675) | True / True | `not_resolved` | `not_resolved`, aplicación acreditada | F2P fallida: `tests/trainer/test_trainer_seq2seq.py:Seq2seqTrainerTester:test_bad_generation_config_fail_early`; P2P sin fallos | 34,7 s |
| Poly c09 bm25 (keras-18871) | True / True | `not_resolved` | `not_resolved`, aplicación acreditada | 13 pasadas; F2P fallida: `saving_api_test.py:SaveModelTestsWarning:test_h5_deprecation_warning`; P2P sin fallos | 33,1 s |
| Poly c09 hybrid | True / True | `not_resolved` | `not_resolved`, aplicación acreditada | ídem | 27,8 s |
| Poly c09 semantic | True / True | `not_resolved` | `not_resolved`, aplicación acreditada | ídem | 33,4 s |

Los informes oficiales traen `with_logs=True` y ya no aparece `test patch apply error`; la aplicación del parche del modelo es ahora observación oficial (`patch_applied`+`generation`). Aislamiento: 0 diferencias (51 806 ficheros).

**Tabla definitiva de las 36 generaciones originales** (filtro G local; resultado = último informe oficial de cada condición, intentos fallidos conservados en sus carpetas):

| Benchmark | Estrategia | Generaciones | No aplicables (G) | Aplicables | `resolved` (aplicado) | `not_resolved` (aplicado) | No concluyentes |
|---|---|---|---|---|---|---|---|
| Verified | bm25 | 7 | 3 | 4 | 3 | 1 | 0 |
| Verified | hybrid | 7 | 3 | 4 | 2 | 2 | 0 |
| Verified | semantic | 7 | 4 | 3 | 2 | 1 | 0 |
| Poly | bm25 | 3 | 2 | 1 | 0 | 1 | 0 |
| Poly | hybrid | 3 | 2 | 1 | 0 | 1 | 0 |
| Poly | semantic | 3 | 1 | 2 | 0 | 2 | 0 |
| Pro | bm25 | 2 | 0 | 2 | 0 | 2 | 0 |
| Pro | hybrid | 2 | 1 | 1 | 0 | 1 | 0 |
| Pro | semantic | 2 | 1 | 1 | 0 | 1 | 0 |
| **Total** | | **36** | **17** | **19** | **7** | **12** | **0** |

Las 19 aplicables tienen aplicación acreditada: 7 resueltas (todas Verified) y 12 aplicadas y no resueltas (4 Verified, 4 PolyBench, 4 Pro); 0 no concluyentes. Las 17 no aplicables no se evalúan funcionalmente (G). El piloto no se cierra todavía: pendiente revisar los resultados.

### Cierre experimental del piloto (2026-11-27)

**Cierre experimental de la muestra original de 12 tareas y 36 generaciones.** No se añaden generaciones ni evaluaciones. De las 36 generaciones, 19 son aplicables localmente (filtro G) y 17 no aplicables; las 19 aplicables tienen informe oficial y aplicación acreditada: **7 `resolved`** (todas Verified) y **12 `not_resolved`** (4 Verified, 4 PolyBench, 4 Pro); **0 no concluyentes**. La tabla definitiva por benchmark y estrategia es la de «Reevaluación de las 4 condiciones de PolyBench con el lanzador de compatibilidad». Los reintentos y sondas no son generaciones (no existe ningún `generation.json` fuera de `p1_run_search_replace_final/conditions/`; 76 registros funcionales de intento corresponden a 19 condiciones) y el control positivo de PolyBench (`poly_control/`, parche de referencia) queda excluido de las estadísticas. Experimento principal intacto (instantáneas con 0 diferencias tras cada ejecución).

**`run_label` repetidos (auditoría).** 16 `run_label` aparecen dos veces: en `remaining16_attempt0_wrong_python/` (lanzamiento con el Python del sistema, sin `docker`: `ModuleNotFoundError` en 1–2 s por condición; la carpeta solo contiene los 16 JSON, `run.log` y `started.txt`) y en `remaining16/` (relanzamiento con `.venv`, que no llevaba sufijo `-rN`). **No hay colisión:** en el primer intento ningún evaluador llegó a ejecutarse (no se crearon contenedores ni logs con esa etiqueta) y cada intento escribe en su propia carpeta, de modo que el par (carpeta, `run_label`) es único (verificado: 0 repeticiones dentro de una misma carpeta). El resto de intentos usan sufijos distintos (`-r2` … `-r9`, `-rc1` … `-rc3`, `-rp1`).

**Higiene (auditoría).** Los logs que el evaluador de PolyBench escribió en `run_logs_python/` (raíz) se movieron a `pilot_p1_runs/p1_functional_smoke/poly_evaluator_run_logs/` con `ORIGEN.txt` (procedencia y fechas conservadas); `pilot_p1/functional.py` se restauró a saltos de línea LF (391 CRLF convertidos; contenido idéntico salvo CR y AST idéntico; sin cambios lógicos).

**Conservación de la evidencia (propuesta; ejecutada después: ambas carpetas se versionaron completas y anonimizadas en el commit `999433c`).** `pilot_p1_runs/` está en `.gitignore`. Revisión previa de datos sensibles sobre sus 1 921 ficheros: sin claves, tokens ni credenciales (0 coincidencias de claves de Google/OpenAI/GitHub/HF/AWS, `Bearer`, claves privadas); los correos que aparecen son autores del código de terceros y configuraciones regionales; no hay datos corporativos; sí aparece el nombre de usuario de Windows en rutas absolutas (83 ficheros). Propuesta: versionar solo `pilot_p1_runs/p1_run_search_replace_final/` (1,2 MB: generaciones, parches, aplicabilidad) y un subconjunto de `p1_functional_smoke/` (≈1,6 MB: JSON por condición, informes `*_result.json`, `container_log.txt`, drivers, sondas), con `git add -f` o excepciones en `.gitignore`, dejando fuera los logs voluminosos (`test_output.txt`, `tfm_stdout.log`, `stdout.log`; ≈3,2 MB) y las carpetas de fases anteriores y el `worktree_scikit_13439` (15,8 MB); opcionalmente archivar el conjunto completo (≈6 MB) en un `.zip` fuera del control de versiones. Anonimizar antes las rutas con el usuario de Windows si se publica.

### Mejora de la reproducibilidad del piloto (2026-11-27)

Segundo commit sobre la rama `pilot-p1-functional-closure`; sin generaciones ni evaluaciones nuevas y sin modificar resultados ni el experimento principal. Añadido: dependencias de ambos entornos (`reproducibility/pilot-p1/requirements-*.txt`, Python 3.14.4 y 3.11.9), guía `docs/reproducibility-pilot-p1.md` (versiones de Windows, Podman 6.0.2 y WSL 2.7.3.0, modelo y parámetros, evaluadores externos con repositorios y commits exactos y sus modificaciones de compatibilidad, correcciones de Windows/Podman, tests antiguos y su relación con el protocolo O1/E1, información no recuperable), registro de digests de imágenes (`image-digests.md`: 4 IDs verificados durante las ejecuciones y 10 actuales), `pilot_p1/run_generation.py` (lanzador reconstruido; solo `check` ejecutado: reproduce `manifest_core_sha256 f6751ffa…`), `pilot_p1/final_table.py` (reconstruye la tabla; verificado: coincide exactamente con la tabla definitiva, 36 / 17 / 19 / 7 / 12 / 0) y tests (`test_p1_final_table` 5, `test_p1_run_generation` 6). Rutas personales de `docs/commands.md` sustituidas por rutas genéricas. No recuperable: el script histórico de generación, los parámetros de muestreo (no se fijaron) y los IDs de 6 imágenes en el momento de las ejecuciones.

### Preparación de la ampliación del piloto a 50 tareas (2026-11-28)

Sin llamadas a la API, sin descargas ni eliminación de imágenes y sin evaluaciones funcionales; muestra original y artefactos originales intactos. Protocolo, rondas anidadas (20: 12/5/3, 30: 17/7/6, 50: 29/12/9), orden de evaluación, regla de parada del 1 de diciembre y gestión secuencial de imágenes en `docs/extension-pilot-p1.md`. Adaptados con compatibilidad `select_tasks.py`, `run_generation.py` y `final_table.py` (salida original idéntica byte a byte) y añadidos `replay_validation.py`, `image_plan.py`, `pilot_p1/data/extension_selection.json` y `tests/test_p1_extension.py`. Validación sin API: la conversión SEARCH/REPLACE → diff y el filtro G rehechos sobre las 36 respuestas conservadas, en `pilot_p1_runs/p1_run_validation_replay`, **coinciden con los históricos en las 36 condiciones** (prompts, respuestas, métricas de formato, conversión y parches idénticos byte a byte; `applicability.json` idéntico salvo la duración medida en 19; los 19 aplicables y los 17 no aplicables coinciden). Pendiente de autorización: generaciones nuevas (clave de API y gasto).

### Ampliación: generación de las 114 condiciones, no iniciada por falta de clave de API (2026-11-28)

Autorizadas las 114 generaciones y el gasto, se hizo un commit de la preparación (`17b2d07`), se añadió el lanzador autónomo y reanudable `pilot_p1/run_extension.py` (prueba con 3 condiciones, vigilancia de versión del modelo y de consumo, filtro G y tablas de aplicabilidad; 10 tests con orquestador falso) y se lanzó en la terminal del usuario. Terminó de inmediato por `config_error`: no hay clave de API (`GEMINI_API_KEY`/`GOOGLE_API_KEY`) en el proceso, en las variables de usuario ni de máquina, ni en la sesión de la terminal; no existe `.env`. Incidencia técnica: bloqueo de configuración, sin ninguna llamada a la API y sin generaciones. Pendiente: que el usuario defina la clave en su sesión y relance el mismo comando (reanudable).

### Ampliación: incidencia de las 3 primeras generaciones y correcciones (2026-11-28)

Lanzada la ejecución con la clave, se generaron las 3 condiciones de `django__django-10880` (bm25: `MAX_TOKENS`, 4.092 tokens de texto libre; hybrid: `MAX_TOKENS`, sin texto; semantic: `STOP`, 12 tokens, sin texto; aviso del SDK por partes `function_call`; razonamiento 0) y el lanzador se detuvo por un criterio de prueba demasiado estricto. Diagnóstico solo con artefactos (sin nuevas llamadas): comportamiento del modelo, no del lanzador ni de la configuración (mismo cliente, parámetros, prompt y `model_version` que el piloto); el cliente descartaba las partes no textuales. Corregido sin tocar la petición: registro de partes de la respuesta, validación técnica de la prueba, umbral de control del 40 % desde 10 condiciones (no excluye resultados). Las 3 generaciones se conservan sin regenerar; su evidencia de partes no se registró y no es recuperable sin repetir la llamada (no autorizada). Detalle en `docs/extension-pilot-p1.md`.

### Ampliación a 50 tareas: generación y aplicabilidad completadas (2026-11-28)

Ejecución autónoma (`pilot_p1.run_extension`) de las 114 condiciones de las 38 tareas nuevas (run `pilot_p1_runs/p1_run_extension_50`), con conversión y filtro G; la muestra original de 12 tareas permanece cerrada y se informa por separado. **Pendiente: la evaluación funcional de las 54 condiciones aplicables.**

| Conjunto | Generaciones | Aplicables (filtro G local) | No aplicables |
|---|---|---|---|
| Piloto original (12 tareas) | 36 | 19 (52,8 %) | 17 |
| Ampliación (38 tareas) | 114 | 54 (47,4 %) | 60 |
| **Total SEARCH/REPLACE (50 tareas)** | **150** | **73 (48,7 %)** | **77** |

**Contraste de las cifras con los artefactos** (`generation.json`, `applicability.json`, `conversion.json` y `p1_extension_logs/`): coinciden 36/19, 114/54, 150/73/77 y los porcentajes; **846.520 tokens** (entrada 775.755, salida 70.765, razonamiento 0; la estimación previa era ≈ 913 k: −7 % en total, pero la salida real superó en un 34 % la estimada, 70,8 k frente a ≈ 53 k); **`model_version` `gemini-3.5-flash-lite` en las 114** (la misma que declaró el piloto); 0 `generation_failed.json`; 54 aplicables = 54 evaluaciones funcionales pendientes. **Matices que no figuran en «sin fallos de ejecución» (no son discrepancias numéricas):**
- 10 condiciones necesitaron más de un intento de API (reintentos de errores transitorios 429/503 resueltos dentro de la política del protocolo).
- Anomalías de salida conservadas sin repetir ni excluir: **14 `empty_response` (12,3 %)** y **4 `MAX_TOKENS` (3,5 %)** (15 sin respuesta útil en total, 13,2 %), frente a 1/36 (2,8 %) y 0/36 en el piloto. De las 111 condiciones con partes registradas, 103 partes son de texto y 3 de `function_call`; las 3 primeras condiciones (`django-10880`) no tienen partes registradas (TI-009). El umbral de control del 40 % no se activó.
- Causas de las 60 no aplicables según `conversion.json` (**descriptivo y preliminar; el análisis causal queda pendiente**): `parse_error` 41, `search_not_found` 17, `empty_diff` 2; todas con categoría `model_output_error`.
- Línea base de la comparación: 9/150 parches originales (unified diff) aplicables = 6,0 %.
- El desglose de aplicabilidad por estrategia, benchmark y ronda está generado (`pilot_p1_runs/p1_extension_logs/applicability_tables.md`) pero **aún no se ha auditado**.

**Precauciones de interpretación:**
1. **No atribuir causalmente al formato SEARCH/REPLACE** el incremento de aplicabilidad del 6,0 % al 48,7 %: los procedimientos de comprobación y los momentos de ejecución difieren.
2. Aplicabilidad local (`git apply --check`) y resolución funcional son cosas distintas; solo la segunda se mide con los evaluadores oficiales.
3. La misma `model_version` declarada **no garantiza** que el servicio haya permanecido internamente inalterado (la ampliación se generó ≈ 2 semanas después del piloto).
4. Las generaciones anómalas se conservan, sin repetirlas ni excluirlas.
5. Las condiciones experimentales no se modifican tras observar los resultados.

### Ampliación: lanzador de evaluación funcional y primera tarea real (2026-11-28)

Preparado `pilot_p1/run_extension_eval.py` (autónomo, reanudable, control de `C:` y del hueco interno del disco virtual de Podman, registro de imágenes con id y digests, eliminación opcional solo de las descargadas por él). Pendientes confirmados contra `applicability_tables.md`: 7 / 12 / 35 condiciones por ronda (54; acumuladas 7, 19, 54). Primera tarea real, `psf__requests-2931` (ronda 20): `c01-2f48e580-bm25-E1` → `not_resolved`, aplicación acreditada, 64,7 s, imagen descargada de 1,24 GB (de 8,88 a 7,64 GB libres). Sin llamadas a Gemini; resultados y evidencias en `pilot_p1_runs/p1_extension_functional/`.

### Ampliación: primer lanzamiento nocturno de la evaluación funcional, detenido por caída de Podman (2026-11-28)

Evaluadas 2 de las 54 condiciones (`c01-2f48e580-bm25-E1` de `psf__requests-2931` y `c03-c0ecedb8-bm25-E1` de `astropy__astropy-13398`: ambas `not_resolved` con aplicación acreditada, 64,7 s y 108 s). Tras la segunda, `podman images` falló y el lanzador se detuvo; Podman seguía sin responder al diagnosticar. Resultados y registros guardados; la imagen de `requests-2931` se había registrado y eliminado correctamente (id y digests antes del `rmi`) y la de Astropy no se registró. Corregido con reintentos limitados de las consultas de solo lectura y reconciliación del registro al reanudar (detalle en `docs/extension-pilot-p1.md`, apartado 8). Pendiente: recuperar Podman y relanzar (52 condiciones).

Actualización (2026-11-28): WSL actualizado de 2.7.3.0 a 3.0.5.0 (Podman 6.0.2 sin cambios) por un aviso de incompatibilidad notificado por el usuario; Podman responde y quedan 52 condiciones pendientes (5 en la ronda 20, 12 en la 30 y 35 en la 50). La causa de la caída no está demostrada.

### Ampliación: infraestructura restablecida y tarea `keras-19201` evaluada (2026-11-28)

Causa y arreglo de los contenedores que no arrancaban tras WSL 3.0.5.0 en TI-010 (`pids_limit = 0` en la VM; reversión documentada). Evaluadas con el lanzador corregido las 3 condiciones aplicables de `keras-team__keras-19201` (ronda 20): las tres `evaluator_apply_failed` (`patch_applied=False`, `generation=True`, rechazo efectivo del parche por el evaluador oficial, a pesar de ser aplicables en el filtro G local). El parche del modelo modifica `keras/backend/jax/distribution_lib_test.py`, el mismo fichero que el test patch, que PolyBench aplica antes; es coherente con un conflicto entre ambos, pero no se ha verificado con la salida del evaluador. Se conservan los 3 intentos fallidos previos de infraestructura (contenedor residual). Quedan 49 evaluaciones pendientes.

### Auditoría de validez del experimento downstream original y reevaluaciones aisladas (2026-11-28)

**Auditoría (solo lectura; cerrada).** Se revisaron los diagnósticos, los logs oficiales y el código de evaluación para decidir si las correcciones de P1 afectaban a los resultados originales (141 `invalid_patch`, 7 `not_resolved`, 2 `resolved`). Detalle, tablas y estados (demostrado / hipótesis / pendiente): `docs/downstream-patch-diagnostics.md` §16. Conclusión: **no cambia ninguna cifra**; sí cambia la lectura de los 7: **6 aplicados oficialmente sin resolver y 1 localmente aplicable pero rechazado por el evaluador oficial**. Desglose completo: 141 no aplicables localmente · 1 rechazado por el evaluador oficial · 6 aplicados oficialmente sin resolver · 2 resueltos.

**Reevaluaciones aisladas (una ejecución cada una; sin llamadas a Gemini, sin descargar imágenes, sin regenerar ni modificar parches).**

| Condición | Resultado oficial | Evidencia |
|---|---|---|
| `pytest-dev__pytest-5809` / BM25, parche **definitivo** conservado (el evaluado en octubre era otra versión del fichero, distinta solo en el número de línea de un hunk) | `resolved`; aplicado, 33 s | sha256 disco `e1586692…13a1`, LF `bb21d212…1e38`; `report.json` y logs en `reproducibility/original-audit/pytest-5809-bm25/` |
| `keras-team__keras-19201` / semantic, parche original | `not_resolved`; **no aplicado** (`patch_applied=false`, `generation=true`) | sha256 disco `373bdabc…b8c5`, LF `bf87352a…7a0e`; `reproducibility/original-audit/keras-19201-semantic/` |

**Trazabilidad.** Antes de ejecutar se guardó un manifiesto SHA-256 de 21 ficheros originales (logs de PolyBench y SWE-bench, `patch.diff`, `downstream_results_final.jsonl`); después se verificó que **ninguno cambió**. Las ejecuciones escribieron solo en `pilot_p1_runs/original_recheck_keras19201/` y `…_pytest5809/` (locales, sin versionar); la copia anonimizada con hashes está en `reproducibility/original-audit/`. No quedaron contenedores. **Tablas, figuras y scripts del pipeline no se han modificado**; lo que debe actualizarse en la memoria está en §16.2 del documento de diagnóstico. El efecto de `response.strip()` sobre las respuestas antes de guardarlas **sigue sin cuantificarse**.

Incidencia asociada: `docs/technical-issues.md` TI-011. Procedimiento: `docs/reproducibility-pilot-p1.md` §12. No se abre S1 ni se hacen más reevaluaciones del experimento original; se vuelve al bloqueo de OpenLibrary de la ampliación de P1.

### Ampliación: bloqueo de OpenLibrary-910b0857 y precarga de imágenes por la CLI (2026-11-28)

`c15-f0faed4d-bm25-E1` (ronda 30) fallaba por infraestructura (3 intentos, 01:05–01:08 UTC): el evaluador de Pro no obtenía la imagen y el error de descarga del SDK no se registraba. El lanzador precarga ahora las imágenes de Poly y Pro con `podman pull` (3 intentos, salida real guardada, espacio comprobado, registro y eliminación segura conservados); detalle y tests en `docs/technical-issues.md` TI-012. Primera comprobación real con c15: la precarga muestra la causa real, que es independiente del SDK: `unpacking failed … insufficient UIDs or GIDs available in user namespace (requested 120012366)` (rango subuid de la VM de 1 000 000). El lanzador se detuvo (salida 3) tras 3 intentos sin consumir intentos de evaluación y sin dejar imagen parcial; pendiente de autorización cambiar la configuración de la VM. No se ha modificado ningún parche, evaluador, resultado ni criterio; sin llamadas a Gemini.

### Cierre de la extensión P1: 73 condiciones evaluadas y auditadas (2026-11-28)

La evaluación funcional de la ampliación terminó (7 tareas finales: 14 `not_resolved` y 3 `resolved`) y se hizo una auditoría final de solo lectura: **73 condiciones aplicables (G), 73 con resultado, 0 pendientes, sin duplicados, inconsistencias, evidencias ausentes ni fallos de trazabilidad** (parche en disco ↔ `applicability.json` ↔ evidencia). Resultado global: **23 `resolved`, 46 `not_resolved`, 3 `evaluator_apply_failed` (keras-19201; conflicto con el test patch solo como hipótesis) y 1 `apply_undetermined` (se mantiene indeterminada)**; denominadores 150 generadas, 73 aplicables, 72 con aplicación concluyente y 69 aplicadas oficialmente (tasas de resolución: 15,3 %, 31,5 %, 31,9 % y 33,3 %). Desgloses por estrategia, benchmark, muestra y ronda, incidencias (9 intentos fallidos de infraestructura en 5 condiciones, todas clasificadas), cambios de entorno y limitaciones: `docs/extension-pilot-p1.md` §9. Datos: `reproducibility/pilot-p1/extension-pooled-results.csv`, `audit_extension_final.py` y `extension-final-audit.txt`.

**Imagen sobrante de `langchain-5609` eliminada.** Tras comprobar que sus 3 condiciones (`c31-3b71ff81`) estaban clasificadas con evidencia guardada y que no quedaban pendientes, el lanzador (`--remove-downloaded`, sin evaluar nada) eliminó `ghcr.io/…/langchain-ai__langchain-5609:latest` (`rc=0`, 10,4 GB, id `d8bdb57e94db`, digest `sha256:9a50d3a9…`); el lanzador solo había quitado antes la etiqueta `polybench_python_…`. Registro de imágenes: 28 entradas, 28 eliminadas. Las imágenes del Nivel 2 y `hello` se conservaron en ese momento (el Nivel 2 se eliminó después, ver TI-013; queda `hello`); sin compactar el disco virtual ni modificar código, parches o resultados.

**Evidencia publicable de la ampliación preparada (2026-11-28).** `reproducibility/pilot-p1-extension/`: 1290 ficheros (114 generaciones, 54 evaluaciones y sus logs; 12 MB), anonimizada con el criterio de la muestra original (solo el usuario de Windows en 105 ficheros de texto; parches, respuestas, prompts, informes y `dataset.csv` tal cual) y con `ANONIMIZACION_SHA256.txt` (0 discrepancias). Sin credenciales ni datos del autor; cobertura de las 54 condiciones y coherencia con el CSV y con las cifras auditadas comprobadas. Originales intactos; sin commit.

**Imágenes del Nivel 2 eliminadas (2026-11-28).** Con 0 condiciones pendientes y los resultados conservados, se eliminaron las 7 imágenes restantes (10 referencias, `rc=0`, sin `-f` ni `prune`); queda `hello`. IDs, digests y tamaños en `_logs/ti013_nivel2_antes_de_eliminar.json`. Dentro de la VM se liberaron 17,27 GiB (usado 21,27 → 4,00 GiB); `C:` libre sin cambios (4,41 GiB) porque el disco virtual no se compactó. Detalle en `docs/technical-issues.md` TI-013.

## Análisis pareado de la evaluación downstream: estrategias y procedimiento (2026-11-28)

**Alcance.** Complemento del análisis de recuperación del 24 de noviembre, con su misma metodología general. Contrasta si la aplicabilidad local, la aplicación oficial y la resolución difieren entre BM25, UniXcoder y RRF, y compara el experimento original con SEARCH/REPLACE (mismas 150 condiciones). El objeto principal del TFM sigue siendo la recuperación de contexto; la tarea descendente es una comprobación bajo condiciones controladas, no un agente de programación (`docs/archivo/pendientes-memoria-entrega3.md`). No repite experimentos, no ejecuta modelos y solo lee resultados existentes; **no repite ni modifica el análisis de recuperación** (`retrieval-paired-tests*.csv` y `statistical_analysis.py` quedan intactos; SHA-256 comprobados antes y después).

**Carácter exploratorio.** No prerregistrado: los recuentos descriptivos se conocían antes de fijar el diseño. Los IC no están ajustados por multiplicidad.

**Metodología.**

- Unidad de análisis: la tarea (50 tareas pareadas en cada contraste), con las 3 estrategias como bloque. Criterios, sobre las **150 condiciones generadas**: **resolución** (`resolved`; primario); **aplicabilidad local** (el parche supera el filtro local) y **aplicación oficial** (`resolved` o `not_resolved`: el evaluador oficial aplicó el parche) como secundarios. Denominadores: 150 generadas, 73 aplicables según el filtro local, 72 con aplicación concluyente y 69 aplicadas oficialmente.
- **Única adaptación respecto al 24 de noviembre: McNemar exacto en lugar de Wilcoxon**, porque los resultados son binarios (0/1 por tarea y estrategia). Es la prueba exacta bilateral sobre los **pares discordantes** (tareas en que una estrategia tiene éxito y la otra no): binomial con p = 0,5; las tareas concordantes no aportan información. **Si no hay pares discordantes se registra p = 1.** La columna `p_min_exact` da el menor p alcanzable con ese número de discordantes (2·0,5^n) y documenta la potencia.
- Diferencia de proporciones A − B por tarea, con IC 95 % por bootstrap pareado (10.000 remuestreos de tareas, `numpy.random.default_rng(42)`, percentil 2,5–97,5, mismas funciones que el análisis de recuperación) y V/D/E = tareas en que A gana / pierde / empata (victorias y derrotas son los pares discordantes).
- Pares y orden como en el análisis de recuperación: BM25–UniXcoder, BM25–RRF, RRF–UniXcoder. Holm y α = 0,05.
- **Familias de contrastes para Holm.** (a) *Estrategias:* familia **primaria** de los 3 contrastes de resolución (m = 3) y familia **secundaria** de los 6 de aplicabilidad local y aplicación oficial (m = 6); la columna `p_holm_all9` aplica Holm sobre los 9, la convención de «familia completa» del 24 de noviembre, como comprobación conservadora. Separar el criterio primario evita que se penalice por contrastes secundarios. (b) *Procedimiento (original frente a SEARCH/REPLACE):* una única familia de 12 contrastes (3 criterios × [3 McNemar exactos por estrategia + 1 contraste global por tarea]).
- **Original frente a SEARCH/REPLACE, respetando la agrupación por tarea.** Las 3 condiciones de una tarea no son independientes, así que no se aplica McNemar sobre las 150 condiciones agrupadas. Por estrategia se usa McNemar exacto (una condición por tarea y estrategia: 50 pares independientes entre tareas). El contraste global trabaja a nivel de tarea: la diferencia de proporciones de éxito por tarea (SEARCH/REPLACE − original, en tercios) con media, IC bootstrap de tareas, V/D/E por tarea y **Wilcoxon** (como el 24 de noviembre). Para el original, la aplicación oficial sigue la auditoría: aplicadas = `resolved` o `not_resolved` salvo `keras-19201`/semantic (rechazada por el evaluador).
- **Condición indeterminada** (`apply_undetermined`, OpenLibrary-910b0857, RRF): cuenta como **ausencia de aplicación y de resolución confirmadas, no como fallo funcional demostrado**. Sensibilidad en 4 escenarios: principal (0/0); aplicada y no resuelta (resultado comunicado por el evaluador); tarea excluida (n = 49); cota superior (aplicada y resuelta, no observada).
- **Sensibilidad de Pro (original):** las 2 condiciones de Pro del original (aplicación oficial inferida, no acreditada) se reanalizan como aplicadas (principal) y como no aplicadas.
- **Descriptivos por benchmark e IC:** razones con IC por bootstrap de **tareas** (las condiciones de una tarea se remuestrean juntas); no se usan IC de Wilson como si las 150 condiciones fueran independientes.
- **Relación recuperación–resultados:** descriptiva y exploratoria, sin contrastes ni p-valores: F1 a K = 10 (fichero y línea, como el 24 de noviembre) por grupo de resultado y por estrato F1 = 0 / F1 > 0, con IC bootstrap de tareas.
- **Identidad del contexto.** Antes de comparar procedimientos se comparó, condición a condición, el contexto proporcionado al modelo: **el bloque de contexto recuperado es idéntico en las 150 condiciones** (10 fragmentos en todas), igual que el preámbulo; las instrucciones difieren en las 150 por diseño; el enunciado de la incidencia es idéntico en 42 y difiere solo en caracteres CR en las otras 108 (36 tareas; los prompts originales los conservan y los de SEARCH/REPLACE no).
- Implementación: `src/evaluation/downstream_paired_analysis.py`, que importa `holm_adjust`, `bootstrap_indices`, `bootstrap_ci` y `wilcoxon_test` de `statistical_analysis.py`; pruebas: `tests/test_downstream_paired_analysis.py` (25). Salidas nuevas: `results/tables/downstream-paired-tests.csv`, `downstream-sensitivity-indeterminate.csv`, `downstream-procedure-comparison.csv`, `downstream-procedure-sensitivity.csv`, `downstream-by-benchmark.csv`, `downstream-retrieval-relation-groups.csv`, `downstream-retrieval-relation-strata.csv`, `downstream-context-identity.csv` y `downstream-paired-tests-meta.json` (semilla, parámetros, SHA-256 de las entradas, familias, limitaciones y versiones). Comandos en `docs/commands.md`.

**Resultados: estrategias.** Proporción sobre las 50 tareas por estrategia (cada tarea aporta una condición): resolución BM25 0,20 (10/50), UniXcoder 0,16 (8/50), RRF 0,10 (5/50); aplicabilidad local BM25 0,56, UniXcoder 0,44, RRF 0,46; aplicación oficial BM25 0,54, UniXcoder 0,42, RRF 0,42. Δ = diferencia de proporciones (A − B); V/D/E por tarea; Holm por familia (m = 3 para la resolución, m = 6 para los secundarios).

| Criterio | Comparación (A vs B) | Δ (A−B) | IC 95 % | V/D/E | p bruto | p Holm (familia) | p Holm (9) |
|---|---|---|---|---|---|---|---|
| resolución | BM25 vs UniXcoder | +0,04 | [−0,08; +0,16] | 6/4/40 | 0,754 | 0,906 | 1,000 |
| resolución | BM25 vs RRF | +0,10 | [+0,02; +0,20] | 5/0/45 | 0,0625 | 0,188 | 0,563 |
| resolución | RRF vs UniXcoder | −0,06 | [−0,16; +0,04] | 2/5/43 | 0,453 | 0,906 | 1,000 |
| aplic. local | BM25 vs UniXcoder | +0,12 | [−0,04; +0,28] | 12/6/32 | 0,238 | 1,000 | 1,000 |
| aplic. local | BM25 vs RRF | +0,10 | [−0,02; +0,24] | 8/3/39 | 0,227 | 1,000 | 1,000 |
| aplic. local | RRF vs UniXcoder | +0,02 | [−0,12; +0,18] | 8/7/35 | 1,000 | 1,000 | 1,000 |
| aplic. oficial | BM25 vs UniXcoder | +0,12 | [−0,04; +0,28] | 12/6/32 | 0,238 | 1,000 | 1,000 |
| aplic. oficial | BM25 vs RRF | +0,12 | [0,00; +0,26] | 9/3/38 | 0,146 | 0,876 | 1,000 |
| aplic. oficial | RRF vs UniXcoder | 0,00 | [−0,16; +0,16] | 8/8/34 | 1,000 | 1,000 | 1,000 |

- **Ningún contraste alcanza significación tras Holm** (menor p ajustado: 0,188). El IC sin ajustar excluye el cero solo para BM25 frente a RRF en la resolución (Δ = +0,10; 5 victorias, 0 derrotas); sin corregir su p exacto es 0,0625, el **mínimo alcanzable con 5 discordantes**, de modo que ese contraste no podía ser significativo ni siquiera sin corrección.
- **Baja potencia.** Solo 14 de las 50 tareas se resuelven con alguna estrategia y 36 con ninguna (no aportan información a los contrastes); los discordantes de la resolución son 10, 5 y 7 (`p_min_exact` 0,002, 0,0625 y 0,0156). Un resultado no significativo no demuestra equivalencia.
- **Sensibilidad de la condición indeterminada.** En los 4 escenarios no cambia la significación de ningún contraste y no invierte ninguna diferencia no nula. Solo se mueven los p de los contrastes con RRF: en la resolución, BM25 frente a RRF pasa de 0,0625 (principal, aplicada-no-resuelta y excluida) a 0,219 en la cota superior; en la aplicación oficial, BM25 frente a RRF pasa de 0,146 a 0,227 si se cuenta como aplicada. La conclusión (sin diferencias demostradas entre estrategias) es robusta a este tratamiento.

**Resultados: original frente a SEARCH/REPLACE (150 condiciones emparejadas, mismo contexto).** Proporciones sobre las 50 tareas por estrategia; «global» = proporción sobre las 150 condiciones, con la tarea como unidad (diferencia de proporciones por tarea; V/D/E por tarea). Holm sobre la familia de 12.

| Criterio | Alcance | Original | SEARCH/REPLACE | Δ (SR−orig.) | IC 95 % | V/D/E | Prueba | p bruto | p Holm |
|---|---|---|---|---|---|---|---|---|---|
| resolución | BM25 | 0,04 | 0,20 | +0,16 | [+0,06; +0,28] | 9/1/40 | McNemar | 0,0215 | 0,043 |
| resolución | UniXcoder | 0,00 | 0,16 | +0,16 | [+0,06; +0,26] | 8/0/42 | McNemar | 0,0078 | 0,023 |
| resolución | RRF | 0,00 | 0,10 | +0,10 | [+0,02; +0,18] | 5/0/45 | McNemar | 0,0625 | 0,0625 |
| resolución | global | 0,013 | 0,153 | +0,140 | [+0,067; +0,220] | 14/1/35 | Wilcoxon | 0,0013 | 0,0053 |
| aplic. local | BM25 | 0,06 | 0,56 | +0,50 | [+0,36; +0,64] | 25/0/25 | McNemar | 6·10⁻⁸ | 7·10⁻⁷ |
| aplic. local | UniXcoder | 0,04 | 0,44 | +0,40 | [+0,26; +0,54] | 20/0/30 | McNemar | 2·10⁻⁶ | 2·10⁻⁵ |
| aplic. local | RRF | 0,08 | 0,46 | +0,38 | [+0,24; +0,52] | 20/1/29 | McNemar | 2·10⁻⁵ | 1,3·10⁻⁴ |
| aplic. local | global | 0,060 | 0,487 | +0,427 | [+0,327; +0,527] | 35/1/14 | Wilcoxon | 2·10⁻⁷ | 2·10⁻⁶ |
| aplic. oficial | BM25 | 0,06 | 0,54 | +0,48 | [+0,34; +0,62] | 24/0/26 | McNemar | 1·10⁻⁷ | 1,3·10⁻⁶ |
| aplic. oficial | UniXcoder | 0,02 | 0,42 | +0,40 | [+0,26; +0,54] | 20/0/30 | McNemar | 2·10⁻⁶ | 2·10⁻⁵ |
| aplic. oficial | RRF | 0,08 | 0,42 | +0,34 | [+0,20; +0,48] | 18/1/31 | McNemar | 8·10⁻⁵ | 3,8·10⁻⁴ |
| aplic. oficial | global | 0,053 | 0,460 | +0,407 | [+0,307; +0,507] | 34/1/15 | Wilcoxon | 3·10⁻⁷ | 2,5·10⁻⁶ |

- **La mejora de la aplicabilidad es grande y muy consistente en las tres estrategias** (casi todas las discordancias a favor de SEARCH/REPLACE). En la resolución es significativa tras Holm para BM25, UniXcoder y el contraste global, y no para RRF (5 discordantes: p mínimo 0,0625).
- **No se atribuye al formato de salida.** La comparación mide el efecto conjunto del cambio de procedimiento: prompt (instrucciones nuevas), formato SEARCH/REPLACE con conversión determinista a diff en lugar de un diff escrito por el modelo, filtro de aplicación (G en lugar del `git apply --check` original), caracteres CR del enunciado en 36 tareas, momento de la generación y entorno. No existe un brazo que cambie solo el formato.
- **Sensibilidad de Pro (original).** Si las 2 condiciones de Pro del original (aplicación oficial inferida) se tratan como no aplicadas, la aplicación oficial del original en RRF baja de 0,08 a 0,04 (Δ de +0,34 a +0,38) y la global de 0,053 a 0,040 (Δ de +0,407 a +0,420); no cambia la significación de ningún contraste.

**Resultados descriptivos por benchmark** (SEARCH/REPLACE; original entre paréntesis). IC 95 % de la resolución sobre lo generado por bootstrap de tareas. El nº de tareas es distinto (29, 12, 9) y cada benchmark tiene su evaluador: no se comparan entre sí.

| Benchmark | Tareas / generadas | Aplicables locales | Aplicadas oficialmente | Resueltas | Resueltas / generadas (IC 95 %) | Resueltas / aplicadas oficialmente |
|---|---|---|---|---|---|---|
| Verified | 29 / 87 | 35 (6) | 35 (6) | 18 (2) | 0,207 [0,092; 0,333] (0,023) | 0,514 |
| Poly | 12 / 36 | 22 (1) | 19 (0) | 5 (0) | 0,139 [0,056; 0,222] (0,000) | 0,263 |
| Pro | 9 / 27 | 16 (2) | 15 (2) | 0 (0) | 0,000 [0,000; 0,000] (0,000) | 0,000 |
| **Total** | 50 / 150 | 73 (9) | 69 (8) | 23 (2) | 0,153 [0,080; 0,240] (0,013) | 0,333 |

Un IC bootstrap **degenerado** con cero eventos (Pro: [0; 0]) **no significa ausencia de incertidumbre**: refleja que ningún remuestreo de las 9 tareas contiene un evento; con una muestra tan pequeña la incertidumbre es grande. Las proporciones condicionadas (resueltas / aplicadas) tienen denominadores distintos entre estrategias y no son muestras directamente comparables.

**Resultados exploratorios: recuperación y resultados descendentes** (SEARCH/REPLACE, 150 condiciones agrupadas por tarea; F1 a K = 10; descriptivo, sin contrastes). Media de F1 en los grupos «sí» / «no» y diferencia con IC bootstrap de tareas:

| Resultado | F1 fichero (sí / no) | Δ [IC 95 %] | F1 línea (sí / no) | Δ [IC 95 %] |
|---|---|---|---|---|
| resuelta (23 / 127) | 0,306 / 0,191 | +0,115 [0,000; +0,225] | 0,213 / 0,083 | +0,130 [+0,044; +0,206] |
| aplicable local (73 / 77) | 0,262 / 0,159 | +0,103 [+0,015; +0,189] | 0,178 / 0,032 | +0,145 [+0,079; +0,213] |
| aplicada oficialmente (69 / 81) | 0,247 / 0,176 | +0,071 [−0,016; +0,158] | 0,161 / 0,054 | +0,107 [+0,034; +0,181] |

Por estratos: a nivel de línea, resolvieron 3 de 78 condiciones con F1 = 0 (0,038) y 20 de 72 con F1 > 0 (0,278); la aplicación oficial fue 0,218 (17/78) y 0,722 (52/72). A nivel de fichero, la resolución fue 0,040 (2/50) con F1 = 0 y 0,210 (21/100) con F1 > 0. Los resultados son más frecuentes cuando la recuperación incluye parte del contexto relevante, pero **la asociación no es causal**: se mezclan estrategias, benchmarks y dificultad de las tareas, y las tablas por estrategia (`downstream-retrieval-relation-*.csv`) son aún más pequeñas.

**Limitaciones.**

- **No se puede verificar** que los 10 fragmentos de cada prompt sean exactamente los 10 primeros de la clasificación utilizada para calcular las métricas de recuperación: las clasificaciones no se conservaron. Solo se verifica que el contexto es idéntico entre ambos procedimientos y que hay 10 fragmentos en cada prompt.
- Las 50 tareas proceden de 20 repositorios (hasta 3 por repositorio): la independencia entre tareas es **aproximada** y no se modela la agrupación por repositorio (un bootstrap por clúster con 20 repositorios desiguales sería inestable).
- **Baja potencia** (pocos pares discordantes, `p_min_exact`) y carácter exploratorio y no prerregistrado; los IC no están ajustados por multiplicidad.
- Los resultados sobre las 150 condiciones generadas y los condicionados a la aplicabilidad (73, 72, 69) no son muestras equivalentes; los segundos solo se describen, con sus denominadores.
- La condición indeterminada y las 3 rechazadas por el evaluador (`keras-19201`) cuentan como **ausencia de resolución y de aplicación confirmadas**, no como fallo funcional demostrado; la sensibilidad no cambia las conclusiones.
- El contraste original frente a SEARCH/REPLACE es no causal (cambios simultáneos de procedimiento y entorno), y la aplicación oficial de 2 condiciones de Pro del original se infiere pero no está acreditada.
- La relación entre recuperación y resultados es descriptiva y exploratoria; el contexto es el mismo para ambos procedimientos, pero no se conoce el efecto individual de las restricciones del diseño (modelo ligero, K = 10, una sola generación, sin exploración, sin recuperación iterativa ni autocorrección).

## Diagnóstico descriptivo de SEARCH/REPLACE: causas observables (2026-11-28)

**Alcance y carácter.** Diagnóstico de solo lectura sobre las 150 condiciones SEARCH/REPLACE, con evidencias existentes; **exploratorio, post hoc, no prerregistrado y ajeno al diseño experimental original**; sin evaluaciones, modelos ni inferencia, y sin tocar resultados ni el análisis estadístico del 24 de noviembre y del 28 de noviembre. Metodología (categorías fijadas antes de contar, niveles verificada / plausible / indeterminada, excluyentes y no excluyentes), tablas, ejemplos y limitaciones: `docs/downstream-patch-diagnostics.md` §17. Código `src/evaluation/search_replace_diagnosis.py` (21 pruebas) y tablas `results/tables/p1-diagnosis-*`.

**Resultados principales (denominadores entre paréntesis).**
- **Las 77 no aplicables fallan durante la conversión de SEARCH/REPLACE a diff, no durante `git apply`** (hecho verificado: en ninguna se llegó a ejecutar `git apply`). Causas registradas: `parse_error` 52 (prosa antes o fuera de los bloques 35, respuesta vacía 15 —sin texto; 3 con una parte `function_call` que la petición no solicitaba (no declara herramientas)—, truncada 1, otro formato 1), `search_not_found` 21 (dos ausencias distintas: el texto SEARCH no está en el contexto proporcionado al modelo en los 21 y tampoco en el fichero del repositorio, contrastado con `git show`: en 18 ni normalizando espacios y en 3 solo salvo espacios; el fichero existe en los 21), `empty_diff` 3 y `ambiguous_match` 1. Las etiquetas `model_output_error`/`model_fault` del protocolo no demuestran por sí solas la causa.
- **Las 46 aplicadas y no resueltas** (12 de la muestra original: Verified 4, Poly 4, Pro 4; 34 de la ampliación: Verified 13, Poly 10, Pro 11; esto corrige una cifra de la planificación previa): resultado observable de los tests, ningún F2P pasa 38, todos los F2P pasan con regresión P2P 3, sin resultados por test 5; regresión P2P en 7 (independiente de los F2P). La interpretación es plausible en 22 (13 con la zona correcta y lógica incorrecta o incompleta; 9 con contexto sin la zona de la referencia) e indeterminada en 24. No se atribuye ningún fallo a la recuperación solo por su F1.
- **Casos especiales:** las 3 rechazadas (`keras-19201`) añaden en el fichero de test exactamente líneas del test patch (conflicto con el test patch: hipótesis respaldada, no demostrada); la condición indeterminada (`c15-f0faed4d-hybrid-E1`) sigue indeterminada (sin `git apply -v` en el log y error de recolección en la tarea); las 3 resueltas con F1 de línea nulo editan las mismas líneas que la referencia sin que el contexto las cubra (el F1, de ContextBench, y las líneas del parche de referencia son referencias distintas); de las 5 no resueltas con F1 de línea ≥ 0,3 (umbral operativo, no validado), 4 tienen el contexto con la zona de la referencia y un parche distinto; en Pro no hay resoluciones (0 de 16) y los campos `interface` y `requirements` del benchmark no estaban en ningún prompt.
- **Implicaciones sin atribución causal:** no se midió el efecto individual de las restricciones del diseño (modelo ligero, K = 10, una generación, sin exploración dinámica, sin recuperación iterativa, sin autocorrección con los tests); el objetivo del TFM sigue siendo evaluar estrategias de recuperación de contexto, no construir un agente completo.

**Revisión individual de las 46 aplicadas y no resueltas (2026-11-28).** Revisión cualitativa y exploratoria (post hoc, no prerregistrada, ajena al diseño original) de cada condición, hecha por un asistente de IA, sin validación independiente ni acuerdo entre revisores. Tabla `results/tables/p1-diagnosis-review.csv`, módulo `src/evaluation/review_dossiers.py` (7 pruebas) y resultados en `docs/downstream-patch-diagnostics.md` §17.8: localización correcta 10, parcial 18, otra zona 18; tipo incompleta 16, alternativa que no resuelve 16, lógica incorrecta 11, ajena 3; contexto aparentemente suficiente 16, insuficiente para la zona 12, indeterminado 18; 13 de Pro esperan símbolos o firmas nuevos (no explícitos en el enunciado en 10; inferibles del contexto, sin demostrarlo, en 4; presentes en el `interface` de Pro, omitido del prompt, en 6); 7 regresiones P2P. Las 22 interpretaciones plausibles previas se confirman (15) o se matizan (7), ninguna se contradice.

**Cruce descriptivo de incompletas y alternativas (2026-11-28).** Recuento exploratorio de las 32 condiciones (16 y 16) a partir de `p1-diagnosis-review.csv`, sin tabla nueva ni contrastes (`docs/downstream-patch-diagnostics.md` §17.9). Las 13 condiciones de Pro con símbolos nuevos están todas entre ellas (9 incompletas y 4 alternativas); el contexto «insuficiente para la zona» se concentra en las alternativas (9 de 16) y 7 incompletas tienen contexto aparentemente suficiente. No se atribuye causalidad.
