# Bitácora del proyecto — Grupo 4

Registro de la evolución del proyecto a partir del historial del repositorio (`git log`). Las
bitácoras individuales de aprendizaje están en esta misma carpeta y las completa cada integrante.

| Fecha | Hito | Qué se hizo | Evidencia (archivos) | Dificultad y solución |
|---|---|---|---|---|
| 2026-10-06 | Entrega 1 | Modelo con tráfico dependiente de la hora, LS y LPT, validador, pruebas, experimento E1 sobre 35 rutas | `traffic.py`, `greedy.py`, `validator.py`, `run_experiments.py` | Almuerzo fijo hacía infactible RTI-01 → almuerzo con ventana e invariante de factibilidad |
| 2026-10-06 | Entrega 1 | Regla general de generación de vueltas verificada contra el Excel | `builder.py`, `tests/test_datos.py` | Casos de mitad exacta → redondeo de Python (mitad al par) |
| 2026-10-06 | Entrega 1 | Cota inferior calculada sobre las vueltas atendidas | `metrics.py` | Brechas negativas cuando quedaban vueltas sin atender |
| 2026-10-08 | Repositorio | Proyecto publicado en GitHub; paquete renombrado a `bus_sched` | repositorio | Conflicto de nombre del paquete → `bus_sched` |
| 2026-10-23 | Avance 4 | LS integrado; generación de instancias; validación de entradas; referencia por fuerza bruta | `model.py`, `reference.py`, `cli.py` | Un campo `null` se descartaba sin aviso → se informa como error |
| 2026-10-23 | Avance 5 | Ramificación y Poda exacta; interfaz común `solve`/`compare`; experimento E2 | `bnb.py`, `run_e2.py` | B&B inicial tardaba ~8 s en 8 vueltas → frentes de Pareto por bus (~0.05 s) |
| 2026-11-05 | Avance 6 | Batería organizada por categorías (334 pruebas), pruebas aleatorias con semilla, de componentes y de escala | `tests/` | Las pruebas nuevas detectaron que el validador fallaba con un bus ajeno a la ruta → corregido |
| 2026-11-05 | Avance 6 | LS+R: reprogramación óptima de salidas sobre la asignación de LS | `retime.py` | La regla «retrasar si acorta» perdía vueltas en rutas completas → reprogramar después de asignar |
| 2026-11-05 | Avance 6–7 | Diseño experimental definitivo, piloto con 20 controles, experimentos E3 | `config_e3.json`, `run_e3.py`, `results/E3/` | Medir sin alterar el tiempo → repeticiones para el tiempo y una ejecución aparte con `tracemalloc` y contador |
| 2026-11-05 | Avance 7 | Manual técnico y monografía de la Entrega 2 | `docs/manual_tecnico.md`, `docs/entrega2/` | — |
| 2026-11-17 | Entrega 2 | Monografía con la estructura de la guía (secciones 1 a 14) | `docs/entrega2/` | La numeración no coincidía con la guía → secciones reorganizadas sin cambiar el contenido |
| 2026-11-17 | Entrega 2 | Interfaz gráfica OpenGL + Dear ImGui sobre una capa de servicio común; 14 pruebas nuevas (348 en total) | `servicio.py`, `ui_gl/app.py`, `tests/test_servicio.py` | La fuente por defecto no trae algunos símbolos → se reemplazan; capturas sin pantalla con `xvfb-run` |
