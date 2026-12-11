# Plan de aprendizaje autónomo — Grupo 4 (Entrega 1)

Evidencia para el indicador **AG-C06.01**. Cada integrante registra sus actividades reales en su
bitácora (`docs/bitacora/`): fecha, fuente consultada, lo aprendido, dónde se aplicó (archivo o
commit) y la dificultad resuelta.

| # | Conocimiento requerido | Responsable | Para qué se usa | Cómo se adquiere y verifica | Evidencia |
|---|---|---|---|---|---|
| N1 | Tiempo de viaje por franjas y propiedad FIFO | Aguilar | Modelo de tráfico p_j(s) | Ichoua, Gendreau y Potvin (2003); cálculo manual; prueba automática FIFO; hoja *Calculadora vuelta* | `traffic.py`, `tests/test_traffic.py` |
| N2 | Scheduling en máquinas paralelas idénticas; garantías de LS y LPT | Choque | Diseño de LS y LPT | Graham (1966, 1969); Pinedo (2016); peor caso de LPT reproducido en una prueba | `algorithms/greedy.py`, `tests/test_ls_lpt.py` |
| N3 | Listas ordenadas con búsqueda binaria (`bisect`) | Choque | Línea de tiempo de cada bus | Documentación de Python; Cormen et al. (2022) | `model.py` (`BusTimeline`) |
| N4 | Diseño de pruebas con pytest (básicas, límite, adversas) | Huacani | Plan de pruebas | Documentación de pytest | `tests/` |
| N5 | Validación de restricciones | Huacani | Verificador independiente | Formulación del modelo; pruebas de soluciones corrompidas | `validator.py` |
| N6 | Lectura y validación de datos con openpyxl/pandas | Moreano | Instancias y Excel | Documentación oficial; regla general de vueltas verificada contra la hoja | `builder.py`, `experiments/build_excel.py` |
| N7 | Visualización reproducible con matplotlib | Moreano | Gantt y gráficos de resultados | Documentación de matplotlib | `viz.py`, `results/fig_*.png` |
| N8 | Métodos exactos de referencia (Ramificación y Poda, CP-SAT) | Aguilar, Huacani | Referencia para instancias pequeñas en etapas posteriores | Land y Doig (1960); documentación de OR-Tools; prototipos iniciales | `algorithms/bnb.py`, `algorithms/cpsat.py` |

---

# Plan de aprendizaje autónomo — Entrega 2

Necesidades nuevas surgidas en el segundo periodo. Los responsables siguen las áreas de la
Entrega 1; cada integrante registra en su bitácora las sesiones reales (fecha, fuente, lo aprendido,
archivo o commit donde lo aplicó, dificultad y solución).

| # | Conocimiento requerido | Responsable | Para qué se usa | Cómo se adquiere y verifica | Evidencia |
|---|---|---|---|---|---|
| N9 | Ramificación y Poda: cotas, dominancia y simetría | Aguilar, Huacani | Método exacto para instancias pequeñas | Land y Doig (1960); Brucker (2007); equivalencia con fuerza bruta en 90/90 casos | `algorithms/bnb.py`, `tests/test_bnb.py` |
| N10 | Frentes de Pareto y programación de salidas con tiempos dependientes de la hora | Aguilar, Choque | Horas de salida exactas en B&B y en LS+R | Ichoua et al. (2003); prueba LS+R ≤ LS en 60 casos aleatorios (20 semillas × 3 escenarios) | `algorithms/bnb.py` (`BusFront`), `algorithms/retime.py` |
| N11 | Pruebas con instancias aleatorias reproducibles y marcadores de pytest | Huacani | Batería organizada por categorías | Documentación de pytest (markers, parametrize); semillas fijas | `tests/conftest.py`, `tests/test_aleatorias.py` |
| N12 | Medición de rendimiento: `perf_counter`, `tracemalloc`, conteo de operaciones, ajuste log-log | Moreano | Análisis de complejidad empírico | Documentación de Python; contraste con la complejidad teórica | `experiments/run_e3.py` |
| N13 | Diseño experimental reproducible (semillas, repeticiones, metadatos, piloto) | Moreano, Huacani | Experimentos preliminares | Jain (1991); McGeoch (2012); piloto con 20 controles | `experiments/config_e3.json`, `results/E3/` |
| N14 | Documentación técnica y LaTeX | Aguilar | Manual técnico y monografía | Documentación de LaTeX y Markdown | `docs/manual_tecnico.md`, `docs/entrega2/` |
| N15 | Interfaces de modo inmediato con OpenGL y Dear ImGui (imgui-bundle) | Aguilar | Interfaz gráfica para la demostración | Documentación de Dear ImGui, ImPlot e imgui-bundle; mismos valores que la CLI en las pruebas de la capa de servicio | `src/bus_sched/ui_gl/app.py`, `src/bus_sched/servicio.py`, `tests/test_servicio.py` |

# Plan de aprendizaje autónomo — Entrega final

Necesidades del tercer periodo. Los responsables siguen las áreas de los periodos anteriores;
cada integrante registra en su ficha y su bitácora las sesiones reales con las que las cubrió.

| # | Conocimiento requerido | Responsable | Para qué se usa | Cómo se adquiere y verifica | Evidencia |
|---|---|---|---|---|---|
| N16 | Búsqueda local: vecindarios, criterio de aceptación, óptimos locales | Aguilar, Choque | Mejorar la asignación de LS+R (LS+R+BL) | Aarts y Lenstra (1997); Hoos y Stützle (2004); LS+R+BL entre el óptimo y LS+R en las pruebas y en E4 | `algorithms/local_search.py`, `tests/test_busqueda_local.py` |
| N17 | Modelo computacional explícito y correspondencia con el código | Huacani, Aguilar | Avance 8: modelo, instancia pequeña y verificación | Formulación del proyecto; comando `modelo` con 7/7 restricciones y 7/7 alteraciones detectadas | `src/bus_sched/modelo.py`, `tests/test_modelo.py` |
| N18 | Simulación Monte Carlo y análisis de su salida | Moreano, Choque | Robustez de los planes (E5) | Law (2015); sin ruido reproduce el plan; semillas reproducibles | `src/bus_sched/simulation.py`, `tests/test_simulacion.py`, `results/FINAL/robustez.csv` |

