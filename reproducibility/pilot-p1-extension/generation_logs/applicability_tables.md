# Aplicabilidad (filtro G local) de la ampliacion y del conjunto de 50 tareas

## AMPLIACION (38 tareas nuevas, 114 condiciones)

**Por benchmark y estrategia**

| Benchmark / estrategia | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| Verified / bm25 | 22 | 10 | 12 | 0 | 45.5 % |
| Verified / hybrid | 22 | 8 | 14 | 0 | 36.4 % |
| Verified / semantic | 22 | 6 | 16 | 0 | 27.3 % |
| Poly / bm25 | 9 | 8 | 1 | 0 | 88.9 % |
| Poly / hybrid | 9 | 4 | 5 | 0 | 44.4 % |
| Poly / semantic | 9 | 6 | 3 | 0 | 66.7 % |
| Pro / bm25 | 7 | 3 | 4 | 0 | 42.9 % |
| Pro / hybrid | 7 | 5 | 2 | 0 | 71.4 % |
| Pro / semantic | 7 | 4 | 3 | 0 | 57.1 % |
| **Total** | 114 | 54 | 60 | 0 | 47.4 % |

**Por estrategia**

| Estrategia | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| bm25 | 38 | 21 | 17 | 0 | 55.3 % |
| hybrid | 38 | 17 | 21 | 0 | 44.7 % |
| semantic | 38 | 16 | 22 | 0 | 42.1 % |

**Por benchmark**

| Benchmark | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| Verified | 66 | 24 | 42 | 0 | 36.4 % |
| Poly | 27 | 18 | 9 | 0 | 66.7 % |
| Pro | 21 | 12 | 9 | 0 | 57.1 % |

**Acumulada por ronda: bm25**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 8 | 4 | 4 | 0 | 50.0 % |
| hasta la ronda 30 | 18 | 9 | 9 | 0 | 50.0 % |
| hasta la ronda 50 | 38 | 21 | 17 | 0 | 55.3 % |

**Acumulada por ronda: hybrid**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 8 | 2 | 6 | 0 | 25.0 % |
| hasta la ronda 30 | 18 | 6 | 12 | 0 | 33.3 % |
| hasta la ronda 50 | 38 | 17 | 21 | 0 | 44.7 % |

**Acumulada por ronda: semantic**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 8 | 1 | 7 | 0 | 12.5 % |
| hasta la ronda 30 | 18 | 4 | 14 | 0 | 22.2 % |
| hasta la ronda 50 | 38 | 16 | 22 | 0 | 42.1 % |

**Acumulada por ronda: todas las estrategias**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 24 | 7 | 17 | 0 | 29.2 % |
| hasta la ronda 30 | 54 | 19 | 35 | 0 | 35.2 % |
| hasta la ronda 50 | 114 | 54 | 60 | 0 | 47.4 % |

## CONJUNTO de 50 tareas (12 originales + 38 nuevas; la muestra original permanece cerrada y se informa aparte)

**Por benchmark y estrategia**

| Benchmark / estrategia | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| Verified / bm25 | 29 | 14 | 15 | 0 | 48.3 % |
| Verified / hybrid | 29 | 12 | 17 | 0 | 41.4 % |
| Verified / semantic | 29 | 9 | 20 | 0 | 31.0 % |
| Poly / bm25 | 12 | 9 | 3 | 0 | 75.0 % |
| Poly / hybrid | 12 | 5 | 7 | 0 | 41.7 % |
| Poly / semantic | 12 | 8 | 4 | 0 | 66.7 % |
| Pro / bm25 | 9 | 5 | 4 | 0 | 55.6 % |
| Pro / hybrid | 9 | 6 | 3 | 0 | 66.7 % |
| Pro / semantic | 9 | 5 | 4 | 0 | 55.6 % |
| **Total** | 150 | 73 | 77 | 0 | 48.7 % |

**Por estrategia**

| Estrategia | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| bm25 | 50 | 28 | 22 | 0 | 56.0 % |
| hybrid | 50 | 23 | 27 | 0 | 46.0 % |
| semantic | 50 | 22 | 28 | 0 | 44.0 % |

**Por benchmark**

| Benchmark | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| Verified | 87 | 35 | 52 | 0 | 40.2 % |
| Poly | 36 | 22 | 14 | 0 | 61.1 % |
| Pro | 27 | 16 | 11 | 0 | 59.3 % |

**Acumulada por ronda: bm25**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 20 | 11 | 9 | 0 | 55.0 % |
| hasta la ronda 30 | 30 | 16 | 14 | 0 | 53.3 % |
| hasta la ronda 50 | 50 | 28 | 22 | 0 | 56.0 % |

**Acumulada por ronda: hybrid**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 20 | 8 | 12 | 0 | 40.0 % |
| hasta la ronda 30 | 30 | 12 | 18 | 0 | 40.0 % |
| hasta la ronda 50 | 50 | 23 | 27 | 0 | 46.0 % |

**Acumulada por ronda: semantic**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 20 | 7 | 13 | 0 | 35.0 % |
| hasta la ronda 30 | 30 | 10 | 20 | 0 | 33.3 % |
| hasta la ronda 50 | 50 | 22 | 28 | 0 | 44.0 % |

**Acumulada por ronda: todas las estrategias**

| Ronda | Generaciones | Aplicables (G) | No aplicables (G) | No evaluables | % aplicables |
|---|---|---|---|---|---|
| hasta la ronda 20 | 60 | 26 | 34 | 0 | 43.3 % |
| hasta la ronda 30 | 90 | 38 | 52 | 0 | 42.2 % |
| hasta la ronda 50 | 150 | 73 | 77 | 0 | 48.7 % |
