# Bitácora individual de aprendizaje — Aguilar Quispe, Yon (111276)

Necesidades asignadas en el plan: **N1, N2** (ver `docs/plan_aprendizaje.md`).

Registrar **una fila por sesión de trabajo**, en el momento en que ocurre. La rúbrica evalúa
esta evidencia de forma individual (AG-C06.01 y AG-C06.02).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-09-02 | Aprender a modelar tiempos de viaje variables según la hora de salida de una vuelta. | Revisión del modelo de tiempos de viaje por franjas y de la referencia de Ichoua et al; realización de cálculos manuales para comprobar cómo cambia la duración de una vuelta según su hora de salida. | Artículo de Ichoua et al. | Se aprendió a representar el tiempo de viaje como una función dependiente de la hora de salida. | Este conocimiento se aplicó en el modelo de tráfico utilizado por LS y LPT para determinar la duración real de cada vuelta según la hora en que el algoritmo la programa; Cálculos manuales, hoja de cálculo de contraste y código correspondiente al modelo de tiempos de viaje. | Profundizar en la evaluación de diferentes escenarios de tráfico y su efecto sobre la planificación. | — |
| 2026-10-02 | Aprender y verificar la propiedad FIFO en el modelo de tiempos de viaje dependientes de la hora. | Revisión de la propiedad FIFO, realización de ejemplos manuales con diferentes horas de salida y comprobación mediante pruebas automáticas del comportamiento del modelo. | Artículo de Ichoua et al. | Se comprendió la propiedad FIFO, esto permite verificar que el modelo de tiempos de viaje no produzca resultados temporalmente inconsistentes. | La propiedad FIFO se utiliza para validar el modelo de tráfico y apoyar la búsqueda de posiciones factibles dentro de la línea de tiempo de cada bus; Ejemplos de cálculo, prueba automática de FIFO y resultados obtenidos durante la validación del modelo. | Analizar cómo las variaciones de tráfico pueden afectar la factibilidad y el rendimiento de LS y LPT. | — |

## Reflexión al cierre de la entrega

* ¿Qué sabía antes y qué sé ahora?
* ¿Qué fuente me resultó más confiable y por qué?
* ¿Qué necesito aprender para la siguiente entrega?

---

## Entrega 2 (segundo periodo)

Necesidades del plan para esta entrega: ver `docs/plan_aprendizaje.md` (N9–N14).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-10-23 | Aprender Ramificación y Poda exacta: cota inferior, dominancia y simetría para un problema con ventanas de inicio y tiempos de viaje dependientes de la hora. | Estudio de Ramificación y Poda y de scheduling exacto; diseño de la cota inferior y de las reglas de dominancia y simetría; verificación contra una implementación de fuerza bruta independiente en instancias pequeñas. | Land y Doig (1960); Brucker (2007), Scheduling algorithms. | Se aprendió a ramificar sobre la asignación vuelta-bus y a podar con una cota inferior (máximo entre la carga actual y la carga total más el mínimo pendiente repartido entre los buses), con dominancia de estados y simetría entre buses equivalentes. | Método exacto (módulo bnb) usado como referencia para medir la distancia al óptimo de LS, LPT y LS+R en el experimento E2; Módulo algorithms/bnb y prueba tests/test_bnb; B&B coincide con la fuerza bruta en 90 de 90 casos (results/E2_equivalencia.csv). | El método es exponencial y solo resuelve hasta unas 12-14 vueltas; falta una cota más ajustada para instancias mayores. | — |
| 2026-11-05 | Aprender a usar frentes de Pareto para calcular horas de salida óptimas cuando el tiempo de viaje depende de la hora. | Revisión de tiempos de viaje dependientes de la hora y de dominancia de Pareto; diseño de estados (fin, carga, almuerzo) por bus; pruebas con 20 instancias aleatorias con semilla en 3 escenarios de tráfico (60 casos) y en las 35 rutas. | Ichoua, Gendreau y Potvin (2003); Brucker (2007), Scheduling algorithms. | Se aprendió a representar las opciones de un bus como un frente de estados no dominados, lo que da las salidas óptimas de sus vueltas sin enumerar todas las combinaciones. | Se usa en el B&B (pasó de unos 8 s a unos 0.05 s con 8 vueltas) y en LS+R, la mejora del grupo que reprograma las salidas de LS: reduce la distancia media al óptimo a 1.6-2.2 % sin perder vueltas; Módulos algorithms/retime y algorithms/bnb (BusFront) y prueba tests/test_lsr; LS+R nunca empeora a LS en los 60 casos aleatorios ni en las 35 rutas (results/E3/rutas_reales.csv). | LS+R no cambia la asignación ni recupera vueltas perdidas; falta una búsqueda local que intercambie vueltas entre buses (tercera entrega). | — |

### Reflexión al cierre de la Entrega 2

* ¿Qué parte del sistema puedo explicar y modificar por mi cuenta?
* ¿Qué resultado experimental me sorprendió y cómo lo interpreto?
* ¿Qué necesito aprender para la Entrega 3?

---

## Entrega final (tercer periodo)

Necesidades del plan para esta entrega: ver `docs/plan_aprendizaje.md` (N16–N18). Las filas de
los tres periodos coinciden con la ficha individual acumulativa (AG-C06.01); las horas las
registra el integrante.

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-12-10 | N16 | Estudio de búsqueda local y de sus vecindarios; diseño de cuatro movimientos y de una clave de aceptación (U, L_max, suma de L_i^2); comparación con el óptimo de B&B en instancias pequeñas. | Aarts y Lenstra (1997); Hoos y Stützle (2004). | Aceptar solo mejoras estrictas garantiza no empeorar la solución inicial; el intercambio entre buses es el movimiento más útil cuando los buses están casi llenos; la búsqueda termina en un óptimo local. | `algorithms/local_search.py`, `tests/test_busqueda_local.py` (commit 2a539e8); E4: óptimo en 13 y 16 de 46 instancias con tráfico. | Con 800 vueltas alcanza el límite de 600 s; queda probar cadenas de más de dos movimientos. | — |

### Reflexión al cierre del proyecto

* ¿Qué parte del sistema puedo explicar y defender por mi cuenta?
* ¿Qué aprendí en el semestre que no sabía al empezar?
* ¿Qué haría distinto en un proyecto similar?
