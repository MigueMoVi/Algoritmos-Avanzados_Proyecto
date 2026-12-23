# Bitácora individual de aprendizaje — Choque Mamani, Brayan Isau (215719)

Necesidades asignadas en el plan: **N3, N4** (ver `docs/plan_aprendizaje.md`).

Registrar **una fila por sesión de trabajo**, en el momento en que ocurre. La rúbrica evalúa
esta evidencia de forma individual (AG-C06.01 y AG-C06.02).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-10-02 | aprender las garantías teóricas de LS y LPT | revisión de Graham y Pinedo y prueba de un caso desfavorable de LPT. |  | LS y LPT tienen garantías de aproximación en máquinas paralelas idénticas | análisis y comparación de LS y LPT; algorithms/greedy.py y pruebas de LPT | analizar su desempeño con ventanas y tráfico | — |
| 2026-10-02 | aprender listas ordenadas y búsqueda binaria | revisión de documentación de Python y Cormen |  | búsqueda binaria para ubicar posiciones en listas ordenadas | manejo de BusTimeline; model.py | analizar su desempeño con ventanas y tráfico | — |

## Reflexión al cierre de la entrega

* ¿Qué sabía antes y qué sé ahora?
* ¿Qué fuente me resultó más confiable y por qué?
* ¿Qué necesito aprender para la siguiente entrega?

---

## Entrega 2 (segundo periodo)

Necesidades del plan para esta entrega: ver `docs/plan_aprendizaje.md` (N9–N14).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-11-05 | Aprender a reprogramar las horas de salida de un bus cuando el tiempo de viaje depende de la hora (frentes de Pareto aplicados a LS+R). | Revisión de tiempos de viaje dependientes de la hora y de dominancia de Pareto; comparación de la variante descartada con la reprogramación después de asignar en las 35 rutas. | Ichoua, Gendreau y Potvin (2003); Brucker (2007), Scheduling algorithms. | Reprogramar después de asignar conserva las vueltas atendidas y permite elegir, en cada bus, las salidas que minimizan su carga. | LS+R atiende las mismas vueltas que LS con L_max menor o igual; la distancia media al óptimo baja de 6.4 % a 2.2 % (T1) y de 5.5 % a 1.6 % (T2); Módulo algorithms/retime y prueba tests/test_lsr; results/E3/rutas_reales.csv (L_max menor en las 35 rutas con tráfico). | LS+R no cambia la asignación ni recupera vueltas perdidas; falta una búsqueda local que intercambie vueltas entre buses. | — |
| 2026-11-05 | Verificar a mano las cuatro alternativas (LS, LPT, LS+R y B&B) sobre la instancia manual para explicar por qué sus resultados difieren. | Resolución a mano de la instancia manual con tráfico T2 y contraste con la salida del comando compare. | Graham (1969); Ichoua, Gendreau y Potvin (2003). | LPT rompe el orden temporal de las ventanas; LS+R retrasa J3 y J4 para acortar el viaje; B&B hace esos retrasos y además cambia de bus J5, J7 y J8. | Ejemplo manual de la monografía (sección 6.7) con las cuatro alternativas y verificaciones automáticas de compare; Comando python -m bus_sched compare --route DEMO --traffic T2: LS 329.0, LPT 333.2, LS+R 322.1 y B&B 311.6 min. | Extender el ejemplo a una instancia con vueltas no atendidas para mostrar el primer criterio del objetivo. | — |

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
| 2026-12-10 | N16 | Diseño de pruebas de propiedades con instancias aleatorias de vueltas cortas (duración base de 30 min); comparación de LS+R+BL contra LS+R y el óptimo. | Documentación de pytest (parametrize y marcadores); Hoos y Stützle (2004). | Expresar una garantía del algoritmo como propiedad verificable (óptimo ≤ LS+R+BL ≤ LS+R) y cubrir con semillas los casos que las rutas reales no generan. | `tests/test_busqueda_local.py::test_aleatorio_bl_con_vueltas_cortas` (commit 2a539e8): 10 semillas sin violaciones. | Con vueltas cortas la solución inicial no siempre se reconstruía en orden de ventana; se usa el orden de salida de la solución base como respaldo. | — |

### Reflexión al cierre del proyecto

* ¿Qué parte del sistema puedo explicar y defender por mi cuenta?
* ¿Qué aprendí en el semestre que no sabía al empezar?
* ¿Qué haría distinto en un proyecto similar?
