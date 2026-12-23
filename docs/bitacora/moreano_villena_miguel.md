# Bitácora individual de aprendizaje — Moreano Villena, Miguel Angel (211859)

Necesidades asignadas en el plan: **N7, N8, N9** (ver `docs/plan_aprendizaje.md`).

Registrar **una fila por sesión de trabajo**, en el momento en que ocurre. La rúbrica evalúa
esta evidencia de forma individual (AG-C06.01 y AG-C06.02).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-10-02 | Aprender a leer y validar los datos de las rutas desde Excel con openpyxl y pandas. | Revisión de la documentación de openpyxl y pandas; implementación de la regla general de generación de vueltas y contraste con la hoja del Excel. | Documentación oficial de openpyxl y pandas. | Se aprendió a leer hojas de cálculo, validar sus columnas y generar las vueltas de cada ruta con una regla única verificada contra el Excel. | Comando build: 35 instancias JSON (4 733 vueltas) más la instancia DEMO, usadas por LS y LPT en el experimento E1; Módulo builder, prueba tests/test_datos y carpeta data/instances. | Casos de mitad exacta al generar vueltas: se documentó el redondeo al par; falta contrastar los tiempos base con datos actuales. | — |
| 2026-10-02 | Aprender a generar visualizaciones reproducibles con matplotlib: diagramas de Gantt por bus y gráficos de resultados. | Revisión de la documentación de matplotlib; construcción del Gantt con las franjas de tráfico de fondo y de los gráficos del experimento E1. | Documentación oficial de matplotlib. | Se aprendió a dibujar un Gantt con barras horizontales, sombrear las franjas de congestión y guardar las figuras desde el código, sin pasos manuales. | Gantt de cada ejecución (opción --gantt del comando run) y figuras del experimento E1 en la monografía; Módulo viz y figuras results/fig_*.png. | Hacer interactivo el Gantt para la demostración (zoom y detalle de cada vuelta). | — |

## Reflexión al cierre de la entrega

* ¿Qué sabía antes y qué sé ahora?
* ¿Qué fuente me resultó más confiable y por qué?
* ¿Qué necesito aprender para la siguiente entrega?

---

## Entrega 2 (segundo periodo)

Necesidades del plan para esta entrega: ver `docs/plan_aprendizaje.md` (N9–N14).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-11-05 | Aprender a medir tiempo, memoria y número de operaciones para contrastar la complejidad teórica con la empírica. | Uso de perf_counter y tracemalloc; conteo de evaluaciones del tiempo de viaje como operación dominante; ajuste de la pendiente en escala log-log. | Documentación oficial de Python (time, tracemalloc); McGeoch (2012), A guide to experimental algorithmics. | Contar la operación dominante da conclusiones que no dependen del equipo; medir la memoria en una ejecución aparte evita alterar el tiempo medido. | Pendientes de 2.00 (tiempo) y 2.01 (evaluaciones) en LS y LPT, memoria lineal y crecimiento exponencial de B&B (sección 6.8 de la monografía); Script experiments/run_e3 y results/E3/escalabilidad.csv. | LS+R muestra pendiente 1.52 en el rango medido; falta medir tamaños mayores para confirmar que converge al orden de LS. | — |
| 2026-11-05 | Aprender a diseñar experimentos reproducibles: semillas, repeticiones, metadatos y experimento piloto. | Definición del diseño en un archivo de configuración con cuatro familias de experimentos y ejecución de un piloto con controles de validez y reproducibilidad. | Jain (1991), The art of computer systems performance analysis; McGeoch (2012). | Un piloto con controles automáticos detecta errores del procedimiento antes de gastar horas de cómputo; los metadatos permiten repetir cada resultado. | Diseño experimental definitivo E3 y piloto con 20 de 20 controles correctos (sección 9 de la monografía); experiments/config_e3.json, results/E3/metadatos.json y results/E3/piloto. | Extender el diseño al experimento de robustez de la tercera entrega. | — |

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
| 2026-12-10 | N18 | Estudio de simulación de Monte Carlo; diseño de ruido lognormal por vuelta y de un factor común del día; 200 réplicas por ruta con semilla fija (E5). | Law (2015), Simulation Modeling and Analysis; módulo random de Python. | Separar la variación por vuelta de la variación común del día y resumir con media y percentil 95. | `src/bus_sched/simulation.py`, `tests/test_simulacion.py` (commit 2a539e8); `experiments/run_final.py`, `results/FINAL/resumen_robustez.csv` (commit 7c9fb29). | Los factores de variación son supuestos; falta calibrarlos con datos GPS. | — |

### Reflexión al cierre del proyecto

* ¿Qué parte del sistema puedo explicar y defender por mi cuenta?
* ¿Qué aprendí en el semestre que no sabía al empezar?
* ¿Qué haría distinto en un proyecto similar?
