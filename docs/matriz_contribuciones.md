# Matriz de contribuciones — Entrega 1

Completar con los commits reales de cada integrante (`git log --author="..." --oneline`).
R = responsable, A = apoyo, V = revisión.

| Componente | Aguilar | Choque | Huacani | Moreano |
|---|---|---|---|---|
| Formulación y modelo de tráfico (`traffic.py`) | R | V | V | A |
| Modelo de datos y línea de tiempo (`model.py`) | R | A | V | |
| List Scheduling y LPT (`algorithms/greedy.py`) | A | R | V | |
| Validador y métricas (`validator.py`, `metrics.py`) | A | | R | V |
| Pruebas (`tests/`) | A | A | R | A |
| Datos, instancias y Excel (`builder.py`, `build_excel.py`) | V | | | R |
| Experimento E1 y gráficos (`run_experiments.py`, `viz.py`) | A | | V | R |
| Ejemplo manual | A | R | R | V |
| Mecanismos de referencia (prototipos, etapa posterior) | R | | A | |
| Informe de la Entrega 1 | R | A | A | A |

---

# Componentes de la Entrega 2

Completar con R (responsable), A (apoyo) o V (revisión) según las contribuciones reales; cada fila
debe poder verificarse con `git log --author="..." -- <archivo>`.

| Componente | Archivos | Aguilar | Choque | Huacani | Moreano |
|---|---|---|---|---|---|
| Ramificación y Poda y fuerza bruta | `algorithms/bnb.py`, `algorithms/reference.py` |  |  |  |  |
| LS+R (reprogramación de salidas) | `algorithms/retime.py` |  |  |  |  |
| Interfaz común y línea de comandos | `algorithms/__init__.py`, `cli.py` |  |  |  |  |
| Validación de entradas | `model.py`, `timeutil.py` |  |  |  |  |
| Batería de pruebas | `tests/` |  |  |  |  |
| Diseño experimental y E3 | `experiments/config_e3.json`, `experiments/run_e3.py` |  |  |  |  |
| Experimento E2 | `experiments/run_e2.py` |  |  |  |  |
| Manual técnico y README | `docs/manual_tecnico.md`, `README.md` |  |  |  |  |
| Monografía de la Entrega 2 | `docs/entrega2/` |  |  |  |  |

---

# Componentes de la entrega final (tercer periodo)

Asignación según el plan de aprendizaje (N16–N18) y las áreas de los periodos anteriores. Cada
integrante la confirma o corrige con sus commits reales antes de la predefensa
(`git log --author="..." -- <archivo>`).

| Componente | Archivos | Aguilar | Choque | Huacani | Moreano |
|---|---|---|---|---|---|
| Búsqueda local LS+R+BL | `algorithms/local_search.py`, `tests/test_busqueda_local.py` | R | A | V | |
| Modelo computacional explícito | `modelo.py`, comando `modelo`, `tests/test_modelo.py` | A | | R | V |
| Simulación de robustez | `simulation.py`, `tests/test_simulacion.py` | | A | V | R |
| Experimentos definitivos E4 y E5 | `experiments/config_final.json`, `experiments/run_final.py` | A | | V | R |
| Validación final por categoría | `experiments/validacion_final.py`, `tests/` | | A | R | |
| Informe final y manuales | `docs/final/`, `docs/manual_tecnico.md`, `README.md` | R | A | A | A |
