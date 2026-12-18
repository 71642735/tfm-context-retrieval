# Plan de trabajo — Entrega 3 del TFM

**Proyecto:** Evaluación de estrategias de recuperación de contexto para agentes de programación basados en LLM  
**Director:** Pablo Negre Rodríguez  
**Fecha de planificación:** 11/11/2026  
**Próxima entrega:** 07/12/2026  
**Entrega definitiva prevista:** Febrero de 2027

## 1. Objetivo

Aplicar las correcciones de la segunda entrega indicadas por el director, priorizando los cambios técnicos de mayor incertidumbre y mejorando la estructura, el rigor metodológico y la presentación de la memoria.

El trabajo se organizará teniendo en cuenta que no habrá disponibilidad durante la semana del 16 al 22 de noviembre.

### Prioridades

1. Investigar y, si es viable, mejorar la aplicabilidad de los parches generados por el LLM.
2. Incorporar análisis estadístico pareado de las estrategias.
3. Reestructurar la memoria de nueve a cinco capítulos y eliminar repeticiones.
4. Completar las explicaciones teóricas y las ecuaciones.
5. Revisar formato, figuras, tablas, resumen y referencias.

## 2. Calendario

| Fechas                   | Actividad principal                        | Tiempo estimado     |
| ------------------------ | ------------------------------------------ | ------------------- |
| 11–12 noviembre          | Diagnóstico de los parches del LLM         | 2–4 h               |
| 13–15 noviembre          | Implementación y prueba piloto de mejora   | 4–6 h               |
| 16–22 noviembre          | Sin disponibilidad                         | —                   |
| 23–25 noviembre          | Experimentos y análisis estadístico        | 3–6 h + ejecuciones |
| 26–29 noviembre          | Reestructuración de la memoria             | 4–6 h               |
| 30 noviembre–2 diciembre | Teoría y metodología                       | 2–4 h               |
| 3–4 diciembre            | Formato, figuras, tablas y resúmenes       | 2–3 h               |
| 5–6 diciembre            | Revisión integral y preparación de entrega | 2–3 h               |
| 7 diciembre              | Entrega 3                                  | —                   |

**Estimación total:** 19–32 horas de trabajo efectivo, sin incluir posibles tiempos largos de ejecución o depuración.

## 3. Fase 1 — Diagnóstico de la evaluación con LLM

**Fechas:** 11–12 de noviembre

### Situación actual

- 50 tareas de ContextBench.
- Tres estrategias: BM25, UniXcoder y RRF.
- 150 generaciones de parches.
- 141 parches no aplicables (94 %).
- 9 parches aplicables.
- 113 de los 141 parches rechazados tienen un formato de diff reconocible.

### Tareas

- [ ] Guardar una copia de seguridad del código y los resultados originales.
- [ ] Localizar los módulos responsables de generar, validar y aplicar los parches.
- [ ] Revisar los errores de `git apply --check`.
- [ ] Clasificar los fallos por causa: formato, rutas, contexto, coincidencia con el código original u otros.
- [ ] Inspeccionar ejemplos representativos de parches rechazados.
- [ ] Identificar las causas predominantes.
- [ ] Documentar los hallazgos antes de modificar la implementación.

**Entregable:** diagnóstico técnico de los fallos de aplicación.

## 4. Fase 2 — Prueba piloto de mejora del LLM

**Fechas:** 13–15 de noviembre

### Objetivo

Evaluar un formato de edición alternativo que permita aplicar los cambios generados por el LLM de forma más robusta.

### Tareas

- [ ] Seleccionar un formato alternativo: búsqueda y reemplazo o reescritura de funciones.
- [ ] Diseñar el mecanismo de conversión de la salida del modelo a modificaciones aplicables.
- [ ] Implementar una primera versión.
- [ ] Ejecutar una prueba piloto sobre una muestra pequeña de tareas.
- [ ] Comparar la aplicabilidad frente al protocolo original.
- [ ] Verificar que el procedimiento se puede aplicar de manera equivalente a BM25, UniXcoder y RRF.
- [ ] Documentar los resultados del piloto.
- [ ] Decidir si procede repetir el experimento completo.

### Criterio de decisión

**Fecha límite: 15 de noviembre.**

- Si el piloto muestra una mejora clara y el procedimiento es reproducible, preparar la repetición de la evaluación.
- Si no mejora o introduce demasiados problemas, conservar el experimento original y documentar el diagnóstico y las limitaciones.

En cualquier caso, mantener intactos los resultados originales para garantizar la trazabilidad.

## 5. Fase 3 — Experimentos y análisis estadístico

**Fechas:** 23–25 de noviembre

### Evaluación con LLM

- [ ] Repetir las ejecuciones si la prueba piloto resulta satisfactoria.
- [ ] Mantener condiciones equivalentes para las tres estrategias.
- [ ] Registrar parches generados, aplicabilidad, errores y resolución funcional.
- [ ] Comparar los resultados originales con los del protocolo alternativo.
- [ ] Actualizar los resultados y sus limitaciones si corresponde.

### Análisis estadístico

- [ ] Recuperar las métricas individuales de las 50 tareas.
- [ ] Comprobar que los resultados están emparejados por tarea.
- [ ] Calcular intervalos de confianza mediante bootstrap pareado para las diferencias entre estrategias.
- [ ] Comparar BM25 frente a UniXcoder, BM25 frente a RRF y UniXcoder frente a RRF.
- [ ] Analizar las diferencias para los valores de K y niveles de evaluación relevantes.
- [ ] Interpretar los resultados sin confundir diferencias numéricas con evidencia estadística concluyente.
- [ ] Preparar una tabla o figura para la memoria.

**Entregable:** resultados experimentales consolidados y análisis estadístico.

## 6. Fase 4 — Reestructuración de la memoria

**Fechas:** 26–29 de noviembre

### Estructura objetivo

1. Introducción.
2. Contexto y estado del arte.
3. Objetivos y metodología.
4. Resultados.
5. Conclusiones y trabajo futuro.

Las referencias, la declaración de uso responsable de IA y los anexos quedarán fuera de la numeración de capítulos.

### Tareas

- [ ] Crear una copia de trabajo de la versión 8.0.
- [ ] Fusionar el capítulo de planteamiento de la comparativa con objetivos y metodología.
- [ ] Eliminar descripciones duplicadas de preparación de datos, BM25, UniXcoder, RRF y evaluación.
- [ ] Integrar la discusión en el capítulo de resultados.
- [ ] Eliminar los apartados de resumen redundantes.
- [ ] Conservar la información técnica relevante de los capítulos originales.
- [ ] Situar los problemas de desarrollo en metodología o en un anexo.
- [ ] Reubicar la declaración de uso responsable de IA.
- [ ] Actualizar el párrafo de la introducción que describe la organización de la memoria.
- [ ] Revisar la continuidad y fluidez entre apartados.
- [ ] Mantener los anexos de reproducibilidad.

**Entregable:** memoria reorganizada en cinco capítulos.

## 7. Fase 5 — Ampliación teórica y ecuaciones

**Fechas:** 30 de noviembre–2 de diciembre

### BM25

- [ ] Explicar su fundamento léxico.
- [ ] Incorporar la fórmula de puntuación BM25.
- [ ] Explicar el peso IDF.
- [ ] Describir los parámetros `k₁` y `b`.
- [ ] Explicar la normalización por longitud del documento.

### UniXcoder

- [ ] Describir su arquitectura.
- [ ] Explicar los modos encoder-only, decoder-only y encoder-decoder.
- [ ] Describir el preentrenamiento y el aprendizaje contrastivo.
- [ ] Justificar su uso para representar código y lenguaje natural en un espacio compartido.

### Métricas y ecuaciones

- [ ] Añadir fórmulas de cobertura, precisión y F1 a nivel de fichero y línea, coherentes con las definiciones utilizadas en el experimento.
- [ ] Corregir el subíndice de la fórmula RRF a `rank_r(d)`.
- [ ] Numerar todas las ecuaciones consecutivamente.
- [ ] Incorporar referencias a las ecuaciones desde el texto.

**Entregable:** metodología teóricamente completa y con ecuaciones correctamente presentadas.

## 8. Fase 6 — Formato y presentación

**Fechas:** 3–4 de diciembre

### Portada y resúmenes

- [ ] Añadir «Febrero de 2027» en la portada.
- [ ] Completar el nombre del director: Pablo Negre Rodríguez.
- [ ] Añadir una frase de estado del arte y contribución al resumen.
- [ ] Aplicar la misma mejora al abstract.

### Estilos

- [ ] Capítulos: 18 pt.
- [ ] Apartados de primer nivel: 16 pt.
- [ ] Apartados de segundo nivel: 14 pt.
- [ ] Texto principal: 12 pt.
- [ ] Mantener el azul de la plantilla.
- [ ] Eliminar tabulaciones y sangrías innecesarias de los títulos.
- [ ] Acortar los títulos de los subapartados metodológicos.
- [ ] Revisar cursivas de términos ingleses.
- [ ] Aplicar monoespaciado a identificadores, comandos, rutas y estados del código.

### Figuras y tablas

- [ ] Colocar los títulos de las figuras debajo de cada figura.
- [ ] Mejorar la legibilidad de las Figuras 1 y 2.
- [ ] Unificar el estilo de los títulos de las Figuras 3–7.
- [ ] Unificar el estilo de los títulos de las Tablas 6 y 7.
- [ ] Explicar qué representa N en la Tabla 7.
- [ ] Indicar que las métricas de la Tabla 7 corresponden a K = 10.
- [ ] Reducir los resultados numéricos a tres decimales cuando sea apropiado.
- [ ] Comprobar que figuras y tablas se entienden sin depender del texto circundante.

## 9. Fase 7 — Revisión final

**Fechas:** 5–6 de diciembre

- [ ] Verificar que se han atendido todas las correcciones de Pablo.
- [ ] Comprobar que no quedan repeticiones importantes.
- [ ] Revisar la coherencia entre objetivos, metodología, resultados y conclusiones.
- [ ] Comprobar que los resultados numéricos coinciden con los archivos experimentales.
- [ ] Revisar citas y bibliografía.
- [ ] Comprobar títulos, numeración y referencias cruzadas.
- [ ] Actualizar el índice general, el índice de figuras y el índice de tablas.
- [ ] Revisar anexos y referencias a ellos.
- [ ] Comprobar saltos de página, paginación y espacios en blanco.
- [ ] Realizar una lectura final de la memoria.
- [ ] Preparar el documento para la entrega.

**Fecha objetivo de finalización:** 6 de diciembre.

## 10. Riesgos y medidas de contingencia

| Riesgo                                                  | Medida                                                            |
| ------------------------------------------------------- | ----------------------------------------------------------------- |
| No se identifica la causa de los parches rechazados     | Conservar resultados originales y documentar el diagnóstico       |
| El nuevo formato no mejora la aplicabilidad             | No repetir el experimento completo                                |
| La repetición del experimento requiere demasiado tiempo | Priorizar una evaluación reproducible y correctamente documentada |
| Las diferencias estadísticas son poco concluyentes      | Presentar intervalos y reconocer la incertidumbre                 |
| La reestructuración provoca pérdida de contenido        | Trabajar sobre una copia y revisar cada apartado fusionado        |
| Aparecen problemas de formato en Word                   | Reservar los últimos días para revisión visual e índices          |

## 11. Hitos de control

- **15/11:** diagnóstico y decisión sobre el piloto del LLM.
- **25/11:** experimentos y análisis estadístico cerrados, si son viables.
- **29/11:** estructura de cinco capítulos completada.
- **02/12:** teoría y metodología completadas.
- **04/12:** formato, figuras, tablas y resúmenes revisados.
- **06/12:** versión preparada para entrega.
- **07/12:** Entrega 3.

## 12. Criterios de finalización

El trabajo se considerará preparado para la tercera entrega cuando:

- La memoria tenga una estructura clara de cinco capítulos.
- Se hayan eliminado las duplicidades señaladas por el director.
- Las explicaciones de BM25, UniXcoder, RRF y las métricas estén completas.
- Las comparaciones entre estrategias incorporen análisis de incertidumbre.
- La evaluación con LLM esté mejorada o sus limitaciones estén justificadas con evidencia.
- Las figuras, tablas, ecuaciones y estilos sean consistentes.
- Los resultados sean trazables y reproducibles.
- Se hayan revisado todas las observaciones de la segunda entrega.

---

**Estado inicial:** pendiente de comenzar.

**Primera tarea:** analizar los fallos de aplicación de los parches generados por el LLM.

---

## Seguimiento del diagnóstico downstream — noviembre 2026

**Última actualización:** 12/11/2026. Los detalles técnicos están en
[`downstream-patch-diagnostics.md`](downstream-patch-diagnostics.md) (secciones 2.1, 11 y 12); aquí solo se
resume el estado para retomar el trabajo.

### Objetivo

Investigar los 141 parches `invalid_patch` para **distinguir errores de generación del modelo, de formato del
parche y del entorno de evaluación**, sin modificar los resultados originales. Es un medio para justificar
limitaciones o mejoras (Fase 2 de este plan), no un fin en sí mismo.

### Estado

- **Diagnóstico inicial documentado** y guardado en el commit local `4fa7f48` (clasificación por causa, prefijos,
  `-p0`, reconstrucciones temporales, LF/CRLF, validación 39/39, decisión D-001 sobre 117 frente a 113).
- **Script de matriz LF/CRLF × `-p` implementado, pendiente de ejecución real:**
  `diagnostics/downstream-patches/scripts/eol_prefix_matrix.py` (v1.0). Revisado solo de forma estática; solo se ha
  ejecutado el **modo plan** del piloto (7 parches, 84 comprobaciones previstas), que no ejecuta ninguna
  comprobación de aplicabilidad.
- La sección 12 del diagnóstico, el script y esta nota **no están commiteados** a fecha de esta actualización.

### Hallazgos confirmados

- Los 141 `invalid_patch` se reparten en 45 fichero inexistente, 41 parche corrupto, 24 sin diff, 24 contexto que no
  coincide y 7 fragmento sin cabecera.
- **117 de 141** tienen estructura de parche reconocible por Git (112 con cabeceras completas, 5 con cabecera
  defectuosa) y **24** no contienen diff. Esta cifra **sustituye al 113** de la sección 3 de este plan (se conserva
  el texto original como registro histórico).
- 94 parches no llevan prefijos `a/` `b/` (criterio sobre las líneas `---`); con `-p1`, Git elimina el primer
  componente de la ruta, lo que explica 44 de los 45 "fichero inexistente". Los 9 parches aplicables sí llevan
  prefijos.
- Con `-p0`, parche CRLF y árbol CRLF (reconstrucción validada 39/39), pasan `git apply --check` 9 de los 94.
- Los 150 `patch.diff` están guardados con finales de línea CRLF y el equipo tiene `core.autocrlf=true`.

### Limitaciones (lo que no se puede afirmar)

- **No hay equivalencia demostrada con el entorno oficial Linux/Docker.** La lectura del código de los evaluadores es
  una inspección, no una ejecución; un árbol LF es solo una prueba de sensibilidad.
- Que `git apply --check` funcione tras normalizar no implica que el evaluador acepte el parche ni que resuelva la
  incidencia.
- **Siguen siendo hipótesis, no resultados:** que el CRLF proceda de `write_text`; que explique parte de los fallos de
  contexto; que los 24 sin diff sean fallos de recuperación; que un formato de edición alternativo mejore la
  aplicabilidad.

### Próximos pasos

1. Revisar el plan del piloto (selección, reparto de comprobaciones y casos especiales).
2. Ejecutar el piloto (`--pilot --run`) **solo con autorización**.
3. Validar la línea base: debe reproducir el resultado original de `git apply --check`; si no, el script se detiene
   y se genera un informe de discrepancias.
4. Si procede, ejecutar la matriz completa una sola vez (1 200 celdas principales y 600 de robustez).
5. Documentar los resultados en el diagnóstico y en las preguntas de defensa, y decidir qué entra en la memoria.

### Decisiones pendientes

- Autorizar la ejecución del piloto y, después, la de la matriz completa.
- Cómo tratar el parche mixto `qutebrowser-3fd8e129…` (bm25), que el script clasifica como indeterminado.
- Si la Fase 2 de este plan (formato de edición alternativo del LLM) se ejecuta o se documenta como línea futura.
- Qué cifras (117 y 24) se trasladan a la sección 6.5 de la memoria.
- Cuándo commitear la documentación y el script.

### Criterio propuesto para cerrar la investigación (a confirmar)

Cerrar cuando se cumpla **una** de estas condiciones, sin añadir celdas, evaluadores ni réplicas:

1. La línea base se reproduce, la matriz completa se ejecuta una vez y los resultados quedan documentados con sus
   limitaciones.
2. La línea base no se reproduce: se documenta el informe de discrepancias como limitación, con a lo sumo un ajuste
   justificado y un único reintento.
3. Se llega al **15/11** sin resultados: se documenta el estado y las limitaciones y se continúa con el resto del plan.

### Fechas y prioridad

- **Próxima entrega:** 07/12/2026. **Predepósito:** 03/02/2027.
- **Prioridad:** proteger el tiempo de revisión del Word (reestructuración, teoría y formato entre el 26/11 y el
  06/12) y **no ampliar innecesariamente el experimento**. Plazo máximo para el diagnóstico: 15/11, antes de la
  semana sin disponibilidad (16–22/11).

### Actualización del 12/11/2026

Esta actualización **no sustituye** el texto anterior del apartado; solo lo pone al día. Detalles y tablas en
[`downstream-patch-diagnostics.md`](downstream-patch-diagnostics.md), sección 13.

- **Piloto ejecutado** (7 parches, 84 comprobaciones): línea base reproducida en 7/7, sin discrepancias ni casos no
  evaluables, integridad intacta. Son resultados diagnósticos del piloto y no se extrapolan a los 150.
- **Línea base completa validada:** 150 de 150 reproducen el resultado original de `git apply --check`, sin
  discrepancias; integridad intacta (parches, resultados, 20 repositorios e índices). La matriz completa y la réplica
  de robustez **no** se han ejecutado.
- **Hallazgo por inspección de código** (no ejecutado en los evaluadores): los evaluadores reciben el parche leído con
  `read_text`, es decir, con finales de línea LF, mientras que el filtro previo usaba el fichero CRLF. Por eso
  `invalid_patch` equivale a "no aplicable según el filtro del TFM", no a "rechazado por el evaluador".
- **Incidencia menor** en el registro del `manifest.json` (muestra la configuración del repositorio principal): no
  afecta a los resultados; corrección mínima propuesta y pendiente de autorización.
- **Pendiente:** autorización para la matriz completa (1 200 celdas principales y 600 de robustez), una única vez.
- **Fechas:** próxima entrega **07/12/2026**; predepósito **03/02/2027**. El plazo propuesto para cerrar el
  diagnóstico sigue siendo el 15/11. La prioridad se mantiene: proteger el tiempo de revisión del Word y no ampliar
  innecesariamente el experimento.

- **Estado de la tarea "corrección del manifest" (12/11/2026):** realizada en la versión 1.1 del script; pendiente de
  validación en la próxima ejecución real. No afecta a los resultados ya documentados. La matriz completa sigue
  pendiente de autorización.

### Actualización del 12/11/2026 (matriz completa)

Detalles y tablas en [`downstream-patch-diagnostics.md`](downstream-patch-diagnostics.md), sección 14. Lo anterior se
conserva como registro histórico.

- **Estado:** matriz completa ejecutada **una vez** (1 200 celdas principales y 600 de robustez) tras validar la línea base
  de 150 (150/150). Sin celdas no evaluables, integridad intacta. Es aplicabilidad (`git apply --check`), no resolución.
- **Resultado principal:** con el `-p` natural de cada parche aplican 11 de 123 (8,9 %) en la mejor celda (LL) y 9 en el
  filtro original reconstruido (CC); con `-p1`, como los evaluadores, **0 de 141** en cualquier combinación CRLF/LF. Los
  fallos restantes son sobre todo de contenido del diff (78 %: contexto o `corrupt`).
- **Cierre propuesto, pendiente de aprobación:** el criterio 1 de cierre se cumple; no ejecutar más celdas ni evaluadores.
  Llevar a la memoria una subsección breve de diagnóstico y las limitaciones.
- **Siguientes pasos:** (1) decidir el cierre; (2) actualizar las preguntas de defensa; (3) incorporar el diagnóstico a la
  memoria sin ampliar el experimento; (4) decidir si se aborda la Fase 2 (formato de edición alternativo) o se deja como
  trabajo futuro; (5) commitear documentación y scripts.
- **Fechas y prioridad:** próxima entrega **07/12/2026**; predepósito **03/02/2027**. Proteger el tiempo de revisión del Word.

### Cierre del diagnóstico experimental (12/11/2026)

Tras una revisión de consistencia de solo lectura (detalle en [`downstream-patch-diagnostics.md`](downstream-patch-diagnostics.md),
sección 14.14), **el diagnóstico experimental queda cerrado** (D-004). Cumple el criterio 1 de cierre de este apartado: línea
base reproducida (150/150), matriz ejecutada una vez y documentada.

- **Comprobado:** los 11 parches que aplican en LL son exactamente los que aplican en alguna celda y 130 de 141 no aplican en
  ninguna; denominadores y porcentajes coherentes (141 = 30 + 93 + 17 + 1; 123 = 30 + 93); las sumas por estrategia cuadran.
- **Precisiones introducidas:** los 96 fallos de contexto o `corrupt` ya no se describen como "de contenido del diff": su origen
  no está determinado (modelo, prompt, formato, recuperación; en 46 de los 96 el parche edita ficheros que el modelo no vio,
  dato exploratorio); no se interpretan diferencias entre estrategias como significativas; se distingue siempre entre pasar
  `git apply --check`, aceptación del evaluador y resolución funcional. Lo escrito arriba ("contenido del diff") queda
  sustituido por esta precisión.
- **Siguiente:** incorporar el diagnóstico a la memoria según la lista de cambios de 14.14 (el Word no se ha modificado),
  sin ampliar el experimento; decidir si la Fase 2 de este plan (formato de edición alternativo) se hace o queda como trabajo
  futuro; actualizar `defensa-tfm-preguntas.md` (hecho, sección 7) y commitear.
- **Fechas:** próxima entrega **07/12/2026**; predepósito **03/02/2027**. Prioridad: proteger el tiempo de revisión del Word.

### Piloto de formato de edición: pendiente de decisión (12/11/2026)

**Estado: análisis de viabilidad y protocolo P1 documentados** en [`downstream-patch-diagnostics.md`](downstream-patch-diagnostics.md),
sección 15. **El experimento NO está aprobado ni ejecutado**; esta nota no lo autoriza.

- **Avance técnico (12/11/2026; no es ejecución del piloto):** las **fases técnicas 1 y 2 están completadas y validadas
  localmente** (`pilot_p1/`, 208 pruebas correctas; detalle en `pilot_p1/README.md` y `experiment-log.md`): conversor
  SEARCH/REPLACE → diff (fase 1), y prompts O1/E1 con contexto idéntico e instrucciones E1 congeladas por hash, normalizador N y
  selección determinista de las 12 tareas con el hash del protocolo (fase 2). **Siguen pendientes** la orquestación de las 72
  generaciones, el filtro G, la verificación en Linux/Docker y la ejecución experimental; **no se han ejecutado** las
  generaciones ni la evaluación funcional. Continuar con el piloto completo sigue **pendiente de autorización y de viabilidad
  temporal** (nada experimental antes de la entrega del 07/12/2026).
- **Revisión del protocolo cerrada (12/11/2026; sin ejecución):** se documentaron los doce estados del aplicador (con
  `environment_error` como infraestructura: se reintenta la aplicación sin regenerar y, si persiste, la condición queda
  excluida e informada), las dos métricas de formato (vallas Markdown y parseabilidad), el alcance de la comparación primaria
  (`E1` frente a `O1n` mide el efecto del formato, no mejoras de recuperación) y el calendario. No cambian las 12 tareas, las
  72 generaciones ni los umbrales. **Pendiente antes de ejecutar:** orquestación, filtro G, integración de la evaluación,
  verificación en Linux/Docker, aprobación y congelación del protocolo en un commit propio.

- **Fase técnica 3A completada (12/11/2026; sin ejecución):** orquestación aislada de las 72 generaciones probada con un cliente
  falso y un simulacro sintético (303 pruebas técnicas en total, ninguna es un resultado experimental); salidas en
  `pilot_p1_runs/` (ignorada por Git); mejora neta y vallas aclaradas en el protocolo. **Pendiente al cierre de 3A (fase 3B):** cliente real, filtro G,
  evaluación funcional, verificación en Linux/Docker, aprobación y congelación del protocolo, y la ejecución; sin generaciones ni API
  reales hasta autorización.
- **Fase técnica 3B.1 implementada, validada y revisada (12/11/2026; sin ejecución con generaciones reales; protocolo pendiente de aprobación):** filtro común G (misma política
  para `O1n` y `E1`, sobre copias temporales) e integración técnica de la evaluación funcional con evaluadores **sintéticos**,
  con aislamiento verificado: 364 pruebas superadas, 0 fallidas, 0 omitidas (`python -B -m unittest discover -s pilot_p1/tests -t .`; detalle en `pilot_p1/README.md`).
  Hallazgo documentado: el `response.strip() + "\n"` del generador original puede truncar un diff que termine en una línea de
  contexto en blanco; se conserva y N no lo repara. Ninguna de estas pruebas es un resultado del piloto. **Pendiente para 3B.2
  (no autorizada):** adaptador del evaluador oficial en un entorno aislado, cliente real de la API, G y evaluación sobre salidas
  reales, verificación en Linux/Docker, revisión del efecto de `strip()` sobre `O1n` y aprobación/congelación del protocolo.
- **Qué se propone (resumen):** un piloto pequeño del formato de edición alternativo que pidió el director: 12 tareas × 3
  estrategias = 36 condiciones, con cuatro brazos (originales `O0`, nueva generación con el prompt original `O1`, `O1`
  normalizado `O1n` y formato de edición `E1`), comparación primaria `E1` frente a `O1n`, una generación por condición y brazo
  generado y sin reintentos, y criterios de éxito y de abandono fijados antes de ejecutar. Las **72 generaciones nuevas** corresponden
  a `O1` y `E1` (12 tareas × 3 estrategias × 2 generaciones); `O1n` no se genera: se obtiene normalizando las salidas de `O1`, y `O0`
  son los resultados originales reutilizados, sin regenerar. Como análisis secundario opcional, la recuperación
  mecánica de los 11 parches (`S1`), siempre separada de P1.
- **Hallazgo que condiciona la propuesta:** el formato no corrige que el modelo cite código que no existe ni que edite ficheros
  que no vio; de los 96 fallos de contexto o corrupt, solo 20 anclan todos sus hunks por contenido en el repositorio. La cifra
  "50 de 96" de visibilidad de ficheros no es un techo de convertibilidad (sección 15.2).
- **Fechas propuestas (no aprobadas):** nada experimental antes de la entrega del **07/12/2026**; abordar las tareas técnicas pendientes de 3B.2 (adaptador del evaluador oficial en un entorno
  aislado, cliente real de la API, verificación en Linux/Docker y revisión del efecto de `strip()` sobre `O1n`; la orquestación y el
  filtro G ya están implementados en 3A y 3B.1) y congelar el protocolo el 8–12/12; ejecutar el 14–18/12; decisión hacia el 20/12; solo si hay éxito, una ampliación a las 50 tareas el
  5–16/1 con protocolo propio; integrar en la memoria el 26/1–2/2; **predepósito el 03/02/2027**. La Fase 2 original de este plan
  (13–15/11, con decisión el 15/11) no se ejecutaría en esas fechas si se aprueba esta propuesta; hasta entonces sigue pendiente. **Estas fechas son una propuesta no aprobada y esta nota no autoriza ninguna
  ejecución experimental** (ni generaciones reales, ni llamadas a la API, ni evaluaciones).
- **Prioridad:** proteger el tiempo de revisión del Word y no ampliar el experimento sin aprobación.
- **Decisiones pendientes:** aprobar o modificar P1 (formato, selección, brazos y umbrales); incluir o no S1; aprobar el
  calendario; comentarlo o no con el director antes del 7/12; etiquetar en Git los resultados originales.

### Actualización del 13/11/2026 — Resultados del piloto P1

Se completó la ejecución exploratoria del piloto P1 con el formato SEARCH/REPLACE v2, sobre 12 tareas y tres estrategias de recuperación (36 condiciones).

**Resultados confirmados:**

- Se realizaron las 36 generaciones previstas con Gemini.
- Se obtuvieron 19 parches aplicables mediante comprobación local con Git (52,8 %).
- Por estrategia: BM25, 7/12; UniXcoder, 6/12; RRF, 6/12.
- La comparación local con los parches originales presentó discrepancias respecto a informes anteriores de SWE-bench. Por tanto, no se considera suficiente para cuantificar una mejora causal concluyente.
- No se ha realizado una evaluación funcional completa de los nuevos parches. *(Actualizado el 27/11/2026: ver más abajo.)*

**Diagnóstico adicional de recuperación:**

En la tarea `scikit-learn__scikit-learn-13439`, los dos fragmentos relevantes estaban presentes en el corpus, pero quedaron fuera de los primeros 100 resultados de BM25 y UniXcoder. Por ello, tampoco pudieron participar en la fusión RRF.

Este caso se conserva como evidencia exploratoria de las limitaciones de recuperación, sin generalizarlo al conjunto del benchmark.

**Decisión provisional:**

Se considera completado el piloto exploratorio SEARCH/REPLACE v2. No se realizarán nuevas generaciones ni se ampliará el experimento antes de revisar los resultados y decidir su incorporación a la memoria.

El protocolo experimental más amplio de 72 generaciones, descrito anteriormente, sigue siendo una propuesta distinta y no debe confundirse con el piloto exploratorio ejecutado.

**Siguientes prioridades:**

1. Incorporar a la memoria los resultados y limitaciones del piloto.
2. Realizar el análisis estadístico pareado de las estrategias de recuperación.
3. Aplicar las correcciones de estructura, teoría y formato indicadas por el director.

Se mantiene la fecha de la tercera entrega: **7 de diciembre de 2026**.

### Actualización del 27/11/2026 — Evaluación funcional del piloto P1

- 36 generaciones; 19 aplicables localmente y 17 no aplicables. **Las 19 aplicables tienen informe oficial** (SWE-bench Verified, PolyBench y SWE-bench Pro).
- 7 resueltas con aplicación acreditada (Verified); 12 aplicadas y no resueltas (4 Verified; 4 Pro con aplicación acreditada por el log del contenedor, TI-006; 4 PolyBench tras corregir en un lanzador del piloto el defecto de Windows de `copy_file_to_container`, TI-007).
- 0 no concluyentes respecto a la aplicación: las 19 aplicables tienen aplicación acreditada. Las 17 no aplicables (filtro G) no se evalúan funcionalmente.
- 24 tests del adaptador y 7 del lanzador superados; control positivo de PolyBench (parche de referencia de keras-18871: `resolved`) separado de las estadísticas.
- Experimento principal intacto (0 diferencias en las instantáneas). Incidencias de infraestructura (Podman, disco lleno, imagen dañada) resueltas y documentadas en TI-008.
- Detalle y tiempos: `docs/experiment-log.md`; comandos y rutas: `docs/commands.md`; estado técnico: `pilot_p1/README.md` (§10).
- **Cierre experimental (27/11/2026) de la muestra original de 12 tareas y 36 generaciones:** no se añaden generaciones ni evaluaciones (detalle, `run_label` repetidos y propuesta de conservación de la evidencia en `docs/experiment-log.md`, «Cierre experimental del piloto»). Pendiente solo: revisar los resultados con el director, decidir su incorporación a la memoria y archivar la evidencia; el experimento principal conserva el mismo defecto de PolyBench en sus resultados (no revisado).
- Fechas: **fecha límite del trabajo experimental, 1 de diciembre de 2026; entrega, 7 de diciembre de 2026.**

### Actualización del 28/11/2026 — Ampliación del piloto SEARCH/REPLACE a 50 tareas

- **Estado:** generación y comprobación de aplicabilidad completadas (original 19/36, 52,8 %; ampliación 54/114, 47,4 %; total 73/150, 48,7 %, 77 no aplicables). **Pendientes 54 evaluaciones funcionales.** Cifras contrastadas con los artefactos y precauciones de interpretación en `docs/experiment-log.md`.
- **Consideraciones para incorporar a la memoria** (metodología, discusión de resultados, limitaciones y trabajo futuro; redactarlas una sola vez en Limitaciones y remitir a ellas desde los demás apartados). El objetivo no es construir el mejor agente de programación, sino **comparar estrategias de recuperación de contexto en condiciones controladas**. Restricciones que pueden explicar los resultados (**no se ha medido el efecto individual de ninguna**): modelo ligero (Gemini 3.5 Flash-Lite); contexto limitado a 10 fragmentos; sin exploración autónoma del repositorio; sin retroalimentación ni corrección iterativa; una única generación por condición; incidencias reales de tres benchmarks distintos. Las precauciones metodológicas (no atribuir causalmente a SEARCH/REPLACE el 6,0 % → 48,7 %, aplicabilidad local ≠ resolución funcional, versión declarada del modelo ≠ servicio inalterado, anomalías conservadas, condiciones no modificadas) están en `docs/experiment-log.md`.
- **Próximos pasos:** (1) auditar los artefactos de la ampliación; (2) obtener y revisar el desglose de aplicabilidad por estrategia, benchmark y ronda; (3) analizar las causas de los parches no aplicables; (4) preparar un lanzador autónomo y reanudable para las 54 evaluaciones funcionales, optimizando el espacio en disco (imágenes de una en una, reutilizadas por tarea; `docs/extension-pilot-p1.md`, apartado 3); (5) analizar la relación entre las métricas de recuperación y los resultados funcionales; (6) preservar y versionar las evidencias experimentales; (7) mantener el **1 de diciembre a las 23:59** como fecha límite experimental y el **7 de diciembre** como fecha de entrega.

### Actualización del 28/11/2026 — Auditoría del experimento downstream original: completada

- **Estado: auditoría completada y cerrada**, con dos reevaluaciones aisladas (`pytest-5809`/BM25 `resolved`; `keras-19201`/semantic `not_resolved`, parche rechazado por el evaluador). **Las cifras originales (141 / 7 / 2) no cambian**; desglose: 141 no aplicables localmente · 1 rechazado por el evaluador oficial · 6 aplicados sin resolver · 2 resueltos. Detalle: `docs/downstream-patch-diagnostics.md` §16; cronología: `docs/experiment-log.md`; incidencia: TI-011; procedimiento: `docs/reproducibility-pilot-p1.md` §12.
- **Para la memoria:** distinguir «aplicable localmente» de «aplicado por el evaluador oficial» (§16.2); citar el efecto no cuantificado de `response.strip()` y el guardado en Windows en Limitaciones.
- **No se abre S1 ni se hacen más reevaluaciones del experimento original.** Siguiente: bloqueo de OpenLibrary y continuación de la ampliación de P1 (49 evaluaciones funcionales pendientes antes del 1/12/2026 23:59).

### Actualización del 28/11/2026 — Extensión P1 cerrada: 73 condiciones evaluadas y auditadas

- **Estado:** las **73 condiciones previstas (aplicables según G; 19 originales + 54 de la ampliación) han sido evaluadas y auditadas; 0 pendientes**. Resultado: 23 `resolved`, 46 `not_resolved`, 3 `evaluator_apply_failed` (`keras-19201`; conflicto con el test patch solo como hipótesis) y 1 `apply_undetermined` (indeterminada, no es fallo funcional). Denominadores: 150 generadas, 73 aplicables, 72 con aplicación concluyente, 69 aplicadas oficialmente. Detalle, tasas e incidencias: `docs/extension-pilot-p1.md` §9; cronología: `docs/experiment-log.md`; incidencias de entorno: TI-010, TI-012 y TI-013. Esto sustituye al «pendientes 54 evaluaciones funcionales» de la actualización anterior de esta sección.
- **Cerrado el trabajo experimental de P1** (generaciones y evaluaciones; fecha límite 1/12/2026 23:59 cumplida). **Pendiente:** (1) commit y fusión de la rama `pilot-p1-functional-closure` (sin commit desde `34504bc`; la evidencia anonimizada de la ampliación está preparada en `reproducibility/pilot-p1-extension/`); (2) incorporar a la memoria las tablas, los pies de figura con las definiciones de denominador y las limitaciones (§9.7 de `extension-pilot-p1.md`; «aplicable localmente» frente a «aplicado oficialmente»); (3) revisión final de la memoria antes de la entrega del 7/12/2026.

### Actualización del 28/11/2026 — Análisis estadístico downstream y diagnóstico de SEARCH/REPLACE completados

- **Estado:** análisis pareado de la evaluación downstream (McNemar exacto, bootstrap pareado, Holm; mismas convenciones que el análisis de recuperación del 24/11/2026, que no se modificó) y diagnóstico descriptivo de las causas de no aplicabilidad y no resolución, ambos **exploratorios, posteriores a los resultados, no prerregistrados y ajenos al diseño experimental original**. Detalle: `docs/experiment-log.md` (secciones del 28/11/2026), `docs/downstream-patch-diagnostics.md` §17, tablas `results/tables/downstream-*` y `p1-diagnosis-*`. Hallazgo para la memoria: las 77 no aplicables fallan en la conversión de SEARCH/REPLACE a diff, no en `git apply`.
- **Pendiente:** incorporar a la memoria las tablas, los pies de figura con denominadores y las limitaciones (`docs/archivo/pendientes-memoria-entrega3.md`, §5 y §6); revisión final, commit y fusión de la rama `pilot-p1-functional-closure`.
