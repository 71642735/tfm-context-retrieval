# Pendientes de la memoria del TFM (entrega 3)

Documento de trabajo con lo que debe reflejar la memoria. Cada contenido se redacta **una sola vez** en el apartado indicado y los demás apartados remiten a él. Cifras y su
procedencia: `docs/extension-pilot-p1.md` §9 (SEARCH/REPLACE), `docs/downstream-patch-diagnostics.md` §16 (experimento original) y, cuando exista, el análisis estadístico final.

## 1. Objetivo del trabajo (a declarar en el alcance)

**El objetivo no es construir un agente de programación completo, sino evaluar estrategias de recuperación de contexto (BM25, UniXcoder/semántica y RRF/híbrida) bajo condiciones controladas.**
La generación de parches es una **tarea descendente de comprobación**: sirve para observar si el contexto recuperado permite producir un parche aplicable y, en su caso, funcional, con un
protocolo idéntico para las tres estrategias. Los resultados no deben leerse como el rendimiento que alcanzaría un agente de programación, ni como una comparación entre modelos o formatos de salida.

## 2. Restricciones del diseño y cómo reflejarlas

Todas son decisiones de diseño o de recursos, no defectos. **No se conoce el efecto individual de ninguna de ellas ni de su combinación**: no se ha hecho ningún experimento que las varíe una a una, y la memoria
no debe afirmar en qué medida cada una explica los resultados.

| Restricción | Qué implica (a declarar) | Efecto esperado y límite de la afirmación |
|---|---|---|
| **Modelo ligero** (Gemini 3.5 Flash-Lite, razonamiento mínimo, 4096 tokens de salida) | Coste y tiempo acotados y mismas condiciones para todas las condiciones; menor capacidad de razonamiento, de seguir formatos estrictos y de usar contexto largo o ruidoso | Probablemente reduce la aplicabilidad y la resolución en términos absolutos; no se sabe si también cambia el orden entre estrategias. Un modelo más capaz podría reducir o ampliar sus diferencias |
| **K = 10 en la evaluación funcional** | El modelo solo ve 10 fragmentos por condición; la recuperación se evaluó también a K = 5 y K = 20, pero la tarea descendente solo a K = 10 | La resolución depende de si los 10 fragmentos contienen lo necesario (cobertura a K = 10 entre 0,33 y 0,48 a nivel de fichero según estrategia); no se puede extrapolar a otros K |
| **Una sola generación por condición** (Pass@1) | Sin repeticiones ni estimación de la variabilidad del modelo ni de la API; cada condición es un único resultado | La varianza por muestreo del modelo no está medida y se suma a la de las tareas; las diferencias pequeñas pueden deberse a la aleatoriedad de la generación |
| **Sin exploración dinámica del repositorio** | El modelo no abre ficheros ni busca por su cuenta: solo recibe el contexto recuperado de forma estática | Es lo que aísla el efecto de la recuperación, pero impide compensar un contexto incompleto; en 46 de 96 parches no aplicables el modelo editó ficheros que no vio (dato exploratorio del diagnóstico) |
| **Sin recuperación iterativa** | Una sola consulta de recuperación por tarea, sin reformular ni pedir más contexto | No se mide cómo se comportarían las estrategias en un bucle de recuperación; las conclusiones valen para la recuperación de un solo paso |
| **Sin autocorrección con retroalimentación de los tests** | El modelo no ve el resultado de aplicar el parche ni de ejecutar los tests y no puede corregirse | Un fallo de aplicación o de test es definitivo; un agente con bucle de reparación resolvería probablemente más, y no se sabe si de forma uniforme entre estrategias |

## 3. Dónde se refleja cada cosa (sin redundancia)

| Apartado de la memoria | Qué contiene | Qué no repite |
|---|---|---|
| **Alcance** | El objetivo (§1) y la frase de que la tarea descendente es una comprobación, no un agente | Los detalles de cada restricción |
| **Metodología** | El diseño tal como se ejecutó: modelo y parámetros, K = 10, una generación, contexto estático, sin iteración ni feedback; denominadores (150 generadas, 73 aplicables según G, 72 con aplicación concluyente, 69 aplicadas oficialmente), definición de «aplicable localmente» frente a «aplicado oficialmente» y la política de la condición indeterminada | La interpretación de los resultados |
| **Discusión de resultados** | Interpretación acotada: diferencias descriptivas o exploratorias, no causales; remisión a Limitaciones para el alcance | Las restricciones completas |
| **Limitaciones** (apartado único) | La tabla del §2: cada restricción, su implicación y que **no se conoce su efecto individual**; además, entorno cambiante, contenido de terceros y licencias, efecto no cuantificado de `response.strip()`, conflicto de Keras con el test patch solo como hipótesis | — |
| **Trabajo futuro** | Variar una restricción cada vez: modelo más capaz, otros K, varias generaciones por condición (Pass@k), exploración dinámica, recuperación iterativa, bucle con retroalimentación de tests; formato de salida frente a prompt como factores separados | Lo ya dicho en Limitaciones, solo como líneas de acción |

## 4. Otros pendientes de la memoria ya identificados (solo referencias)

- **Tablas y figuras del experimento original:** definir «aplicable» como «aplicable localmente» y citar el desglose 141 / 1 / 6 / 2 (`docs/downstream-patch-diagnostics.md` §16.2); la etiqueta «Aplicable, no resuelto» (7) incluye una condición que el evaluador oficial rechazó.
- **Cifras de la extensión de P1:** usar siempre el denominador (`docs/extension-pilot-p1.md` §9.1 y §9.3); distinguir las 3 `evaluator_apply_failed` y la 1 `apply_undetermined` del resto de «no concluyentes».
- **No atribuir causalmente** el aumento de aplicabilidad (6,0 % → 48,7 %) al formato SEARCH/REPLACE: cambian a la vez el prompt, la conversión a diff, el filtro de aplicación y el momento de la generación.
- **Efecto no cuantificado** de `response.strip()` y del guardado en Windows sobre las respuestas originales (§16.4 del diagnóstico).
- **Licencias y contenido de terceros** antes de publicar el repositorio (`reproducibility/LICENCIAS-Y-REDISTRIBUCION.md`).
- **Análisis estadístico downstream:** ya realizado (`docs/experiment-log.md`, sección «Análisis pareado de la evaluación downstream»; tablas `results/tables/downstream-*`). Pendiente: incorporar a la memoria las tablas con denominadores, los pies de figura y las limitaciones; es **exploratorio y no prerregistrado** (§5).
- **Pendiente técnico antes del depósito:** fusión de la rama `pilot-p1-functional-closure` (commits temáticos ya hechos al cierre); compactación opcional del disco virtual de Podman (sin impacto en los resultados).

## 5. Metodología estadística de la evaluación downstream (a redactar una sola vez en Metodología)

La evaluación downstream mantiene la metodología general del análisis de recuperación del 24 de noviembre (ya incorporado a la memoria): las mismas 50 tareas como unidad de análisis, comparaciones pareadas entre BM25, UniXcoder y RRF,
bootstrap pareado de 10.000 remuestreos con semilla 42, intervalos del 95 %, corrección de Holm, α = 0,05, diferencias medias, victorias, derrotas y empates, y carácter exploratorio y no prerregistrado.

**Única adaptación: McNemar exacto en lugar de Wilcoxon.** Justificación para la memoria:

- El resultado de cada condición es **binario** (aplicable o no, aplicado oficialmente o no, resuelto o no). Wilcoxon exige diferencias con magnitud y orden y no tiene sentido con diferencias que solo valen −1, 0 o +1; McNemar es la prueba pareada estándar para dos resultados binarios sobre las mismas unidades.
- Solo aportan información los **pares discordantes** (tareas en que una estrategia tiene éxito y la otra no); las concordantes no cambian el contraste. Con muchos empates y pocos eventos (23 resoluciones de 150), la versión **exacta** (binomial bilateral con p = 0,5 sobre los discordantes) no depende de una aproximación asintótica que sería poco fiable; si no hay pares discordantes, p = 1.
- Se mantienen el **bootstrap** (la diferencia de proporciones con su IC sigue siendo la medida del efecto, como la diferencia de F1) y **Holm** (los contrastes se agrupan en familias: primaria de 3 contrastes de resolución, secundaria de 6 y, para original frente a SEARCH/REPLACE, una de 12; ver el registro experimental).
- No se introducen Cochran Q, Friedman, regresión logística ni otros tamaños del efecto, para conservar la coherencia con el análisis ya incorporado y porque con tan pocos discordantes añadirían complejidad sin más información.
- **Baja potencia:** con 5 discordantes del mismo lado el menor p exacto posible es 0,0625; la ausencia de significación no demuestra equivalencia. La relación entre recuperación y resultados es solo descriptiva.
- Mantener la distinción entre **ausencia de resolución o de aplicación confirmadas** (la condición indeterminada y las rechazadas por el evaluador) y **fallo funcional demostrado**.

Todo esto debe leerse junto con la delimitación del objetivo (§1): se evalúan estrategias de recuperación de contexto, no un agente de programación completo, y no se conoce el efecto individual de las restricciones del diseño (§2).

## 6. Hallazgos del diagnóstico de SEARCH/REPLACE para la memoria (2026-11-28)

Detalle en `docs/downstream-patch-diagnostics.md` §17 y cronología en `docs/experiment-log.md`. A redactar una sola vez en Resultados y Limitaciones, con estas precauciones:

- **Las 77 condiciones no aplicables fallan durante la conversión de SEARCH/REPLACE a diff, no durante `git apply`.** Debe decirse así para no confundir la causa con el filtro de aplicación del experimento original.
- **Es un análisis exploratorio y post hoc, no prerregistrado y ajeno al diseño experimental original:** debe presentarse como diagnóstico descriptivo posterior a los resultados, separado del protocolo P1 y del análisis estadístico.
- **No confundir dos ausencias en los 21 `search_not_found`:** la del texto SEARCH en el contexto proporcionado al modelo (21 de 21) y la de ese texto en el fichero del repositorio donde se intenta aplicar (21 de 21 literal; 18 también normalizando espacios; 3 solo salvo espacios). Una *respuesta vacía* es la que no tiene texto (15), incluidas 3 con una `function_call` no solicitada.
- **Distinguir hechos, hipótesis e indeterminados** (tabla de §17.5): el resultado observable de los tests no es una causa; modificar otros ficheros o líneas que el parche de referencia no implica una solución incorrecta; las categorías «plausible» no están demostradas.
- **No confundir las dos referencias:** el F1 de recuperación usa las anotaciones de contexto de ContextBench; la localización de la edición usa las líneas del parche de referencia del benchmark. Un F1 bajo o nulo no es un fallo de recuperación (3 condiciones resueltas con F1 de línea nulo), ni uno alto garantiza la resolución (5 condiciones con F1 de línea ≥ 0,3 sin resolver). El umbral 0,3 es operativo y no está validado científicamente.
- **Relación con las restricciones del diseño** (modelo ligero, K = 10, una generación, sin exploración dinámica, sin recuperación iterativa, sin autocorrección con los tests): los hallazgos son compatibles con ellas, pero **no se conoce el efecto individual de ninguna**; no se atribuyen causalmente los fallos. Declarar las restricciones una sola vez en Limitaciones (§2) y remitir a ellas.
- **Pro:** 0 resoluciones de 16 aplicables; los campos `interface` y `requirements` del benchmark no figuran en el prompt (protocolo común a los tres benchmarks); no se puede atribuir la ausencia de resoluciones a una causa.
- **El objetivo del TFM es evaluar estrategias de recuperación de contexto bajo condiciones controladas, no desarrollar un agente de programación completo;** el diagnóstico es descriptivo y no sustituye al análisis estadístico.
- **Revisión individual de las 46 aplicadas y no resueltas** (`docs/downstream-patch-diagnostics.md` §17.8; `results/tables/p1-diagnosis-review.csv`): citarla como revisión cualitativa **realizada por un asistente de IA, sin validación independiente ni acuerdo entre revisores**, exploratoria y post hoc. Incluir que «contexto aparentemente suficiente» no es suficiencia demostrada, que un parche distinto del de referencia no es incorrecto por serlo, y que 13 condiciones de Pro esperan símbolos o firmas nuevos (no explícitos en el enunciado en 10, potencialmente inferibles del contexto en 4, presentes en el `interface` omitido del prompt en 6; protocolo común), y que las 24→5 indeterminadas son interpretaciones plausibles, no causas demostradas. No atribuir causalmente ningún resultado a las restricciones del diseño.

## 7. Cierre de la fase experimental: conclusiones, auditoría y limitaciones (2026-11-28)

A redactar una sola vez en Discusión y Limitaciones (sin repetir §1-§6). Detalle: `docs/downstream-patch-diagnostics.md` §17-18.

- **Respuesta a los objetivos.** Los resultados permiten comparar las tres estrategias de recuperación y relacionarlas con el resultado descendente **dentro de las limitaciones del diseño**, aunque las tasas de resolución sean bajas; el objetivo no es maximizarlas.
- **Recuperar no es resolver, y las dos métricas no son equivalentes.** Recuperar contexto relevante no garantiza la resolución funcional (hay resueltas con F1 de línea nulo y no resueltas con F1 alto). Las métricas de recuperación y la resolución funcional son dimensiones relacionadas, no equivalentes.
- **Inferencia.** La ausencia de significación no demuestra equivalencia entre estrategias; la baja potencia (pocos discordantes) limita las conclusiones comparativas de resolución (§5).
- **Tipo de afirmación.** Cada conclusión debe etiquetarse como hecho demostrado, asociación descriptiva, hipótesis o limitación; los cruces de §17.8-17.9 son asociaciones descriptivas, no causas.
- **Auditoría de corrección técnica (§18).** Búsqueda acotada de defectos de implementación sobre validaciones previas aceptadas: no se identificó ningún error que invalide los resultados. **No se afirma la ausencia absoluta de errores:** es la ausencia de defectos identificados con las comprobaciones realizadas, sin repetir las históricas.
- **Limitaciones declaradas por la auditoría:** (1) **sin control positivo en SWE-bench Pro** (0 resoluciones; no consta ejecución con el parche de referencia); (2) **desviación del protocolo oficial de Pro**: se omiten `interface` y `requirements` del prompt (protocolo común), sin evidencia para atribuirle la ausencia de resoluciones; (3) **excepción a Pass@1** en la condición original `matplotlib-26208` con la estrategia híbrida (respuesta vacía registrada como `infrastructure_error` y regenerada; sin efecto en las cifras de resueltas); (4) **cuatro respuestas de Gemini** con tokens de salida consumidos y sin texto visible, de causa indeterminada (`c00-ad30920e` híbrida y semántica, `c09-d37549ce` BM25, `c12-be08ef8f` híbrida); no se pueden recuperar sin repetir la llamada; (5) **tests del orquestador anterior** (64 de 415 fallan por el paso de 72 condiciones O1/E1 a 36 E1): coherente con causas documentadas y con el código recuperable en `fd298e0`, pero **no se ejecutaron ni se atribuyó cada fallo uno a uno**.
