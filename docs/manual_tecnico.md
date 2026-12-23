# Manual técnico — `bus_sched` (Entrega 2)

Asignación de vueltas a buses de una misma ruta del transporte urbano de Cusco, con ventanas de
inicio, almuerzo y tiempos de viaje dependientes del tráfico. Proyecto semestral de Algoritmos
Avanzados, UNSAAC 2026-II, Grupo 4.

Este manual describe la instalación, la ejecución, los módulos, los parámetros, los formatos de
entrada y salida, cómo reproducir las pruebas y los experimentos y cómo se organizan los resultados.

---

## 1. Requisitos e instalación

| Requisito | Versión | Uso |
|---|---|---|
| Python | ≥ 3.10 (probado con 3.11 en Windows y 3.13 en Linux) | lenguaje |
| pandas | ≥ 2.0 | lectura del Excel, tablas de resultados |
| openpyxl | ≥ 3.1 | Excel del proyecto |
| matplotlib | ≥ 3.7 | diagramas de Gantt y figuras |
| pytest | ≥ 7 | pruebas automatizadas |
| ortools | ≥ 9.8 (opcional) | prototipo CP-SAT; sin él, su prueba se omite |
| imgui-bundle | ≥ 1.6 (opcional) | interfaz gráfica OpenGL + Dear ImGui (`pip install -e ".[gl]"`) |

Ubuntu (22.04 o 24.04, también Ubuntu en WSL 2), desde la carpeta raíz del proyecto:

```bash
sudo apt install -y python3-venv python3-pip   # una vez
python3 -m venv .venv
source .venv/bin/activate         # una .venv creada desde Windows no sirve: borrarla y crearla de nuevo
pip install -r requirements.txt
pip install -e .
python -m bus_sched build         # genera data/instances/*.json y data/traffic/*.json
python -m pytest -q               # comprobación: 432 aprobadas, 2 omitidas (CP-SAT y captura de la GUI)
sudo apt install -y libgl1 libegl1 && pip install -e ".[gl]"   # opcional: interfaz gráfica (python -m bus_sched gui)
```

Windows (PowerShell): igual, creando el entorno con `python -m venv .venv` y activándolo con
`.venv\Scripts\activate` (si falla: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`).

Sin `pip install -e .`, los comandos funcionan anteponiendo la variable `PYTHONPATH=src`.
Ningún archivo usa rutas absolutas: todo se resuelve respecto de la raíz del repositorio.

---

## 2. Organización del repositorio

```text
src/bus_sched/                 paquete principal
  timeutil.py                  conversión HH:MM <-> minutos (validación estricta)
  traffic.py                   perfiles T0/T1/T2, p_j(s), duración mínima exacta
  model.py                     Job, Bus, Instance (lectura y validación), BusTimeline, Schedule
  builder.py                   Excel -> instancias; instancia manual; aleatorias; fragmentos
  algorithms/
    __init__.py                interfaz común: ALGORITHMS y solve()
    greedy.py                  List Scheduling (LS) y LPT
    retime.py                  LS+R: LS + reprogramación óptima de salidas por bus
    bnb.py                     Ramificación y Poda exacta (frentes de Pareto por bus)
    reference.py               fuerza bruta (implementación de referencia)
    cpsat.py                   prototipo CP-SAT (opcional)
  validator.py                 verificación independiente de 7 restricciones
  metrics.py                   L_max, cota inferior, brecha, desbalance, utilización
  viz.py                       diagramas de Gantt
  simulation.py                prototipo de robustez (no evaluado)
  cli.py, __main__.py          línea de comandos
tests/                         batería de pruebas (pytest)
experiments/                   E1, E2, E3, Excel, tablas y figuras de los informes
data/raw/                      Excel del proyecto (35 rutas)
data/instances/                instancias JSON (generadas por build)
data/traffic/                  perfiles de tráfico JSON
results/                       resultados (CSV, JSON, PNG, Excel)
docs/                          informes LaTeX, manual técnico, plan de aprendizaje, bitácoras
```

---

## 3. Módulos y responsabilidades

| Módulo | Entrada | Salida | Funciones principales |
|---|---|---|---|
| `traffic` | nombre de perfil o JSON | `TrafficProfile` | `get_profile`, `travel_time(s, base)`, `min_travel_time_exact` |
| `model` | dict/JSON de instancia | `Instance`, `Schedule` | `Instance.load`, `instance_issues`, `BusTimeline.find_slot`, `candidate_slots` |
| `builder` | Excel, parámetros | lista de `Instance` | `from_excel`, `manual_instance`, `random_instance`, `subinstance` |
| `algorithms` | `Instance`, `TrafficProfile` | `Schedule` | `solve(inst, alg, perfil)` |
| `validator` | `Schedule`, perfil | lista de violaciones | `validate` |
| `metrics` | `Schedule`, perfil | dict de métricas | `compute_metrics`, `lower_bound` |
| `viz` | `Schedule`, perfil | PNG | `gantt` |
| `cli` | argumentos | consola, CSV, PNG | `main` |
| `modelo` | `Schedule`, perfil | evaluación de R1–R7, objetivo, alteraciones | `MODELO`, `evaluar_restricciones`, `correspondencia` |
| `simulation` | `Schedule`, perfil, σ, σ_día | métricas de robustez (media y p95) | `simulate` |
| `servicio` | parámetros de la interfaz | `Resultado`, barras del Gantt, CSV | `cargar_instancia`, `resolver`, `simular`, `barras_gantt`, `exportar_csv` |
| `ui_gl.app` | opciones de `gui` | ventana OpenGL, PNG (`--captura`) | `main` |

Todas las alternativas de solución tienen la misma firma `función(instancia, perfil) -> Schedule`
y se registran en `ALGORITHMS`; así comparten lectura, validación, métricas y formato de salida.

| Clave | Nombre | Tipo | Tamaño admitido | Idea |
|---|---|---|---|---|
| `ls` | LS | heurística | sin límite | orden por ventana; bus factible de menor carga; salida más temprana |
| `lpt` | LPT | heurística | sin límite | orden por duración con tráfico, de mayor a menor |
| `lsr` | LS+R | heurística | sin límite | asignación de LS; salidas reprogramadas de forma óptima en cada bus |
| `lsbl` | LS+R+BL | heurística | sin límite | búsqueda local sobre LS+R: insertar, expulsar, reubicar e intercambiar vueltas; cada bus con el frente de Pareto (límite de tiempo 20 s por defecto) |
| `bnb` | BnB | exacto | hasta 14 vueltas | ramificación sobre la asignación; frente de Pareto por bus |
| `fb` | FB | referencia | hasta 6 vueltas | enumeración completa (verificación) |
| `cpsat` | CP-SAT | referencia | hasta 20 vueltas | prototipo opcional con OR-Tools |

---

## 4. Comandos y parámetros

| Comando | Parámetros | Resultado |
|---|---|---|
| `build` | `--excel` (por defecto `data/raw/tabla_proyecto_35_rutas.xlsx`) | 35 instancias + DEMO y perfiles JSON |
| `profiles` | — | factores de T0, T1, T2 |
| `algorithms` | — | lista de alternativas |
| `generate` | `--n --m --seed --base --name --out` | instancia aleatoria reproducible |
| `generate` | `--from-route --first --start --every --buses --out` | fragmento de una ruta real |
| `run` | `--route` o `--instance`, `--alg`, `--traffic`, `--out`, `--gantt`, `--time-limit`, `--step` | métricas, validación, CSV, Gantt |
| `compare` | `--route` o `--instance`, `--algs`, `--traffic`, `--detail`, `--out`, `--time-limit`, `--step` | tabla comparativa y verificaciones |
| `demo` | `--traffic`, `--algs` | ejemplo manual |
| `modelo` | `--route` o `--instance`, `--alg`, `--traffic`, `--out` | modelo, R1–R7, objetivo y alteraciones; JSON en `results/modelo_*.json` |
| `simulate` | `--route` o `--instance`, `--alg`, `--traffic`, `--sigma`, `--sigma-dia`, `--reps`, `--seed` | robustez del plan (JSON) |
| `gui` | `--ruta`, `--instancia`, `--trafico`, `--algs`, `--pestana`, `--gantt`, `--simular`, `--captura`, `--ancho`, `--alto` | interfaz gráfica (requiere `imgui-bundle`) |

* `--traffic`: `T0` (sin tráfico), `T1` (normalizado), `T2` (pesimista) o la ruta de un JSON de perfil.
* `--time-limit`: segundos para B&B (60 por defecto). Si se alcanza, se informa la mejor solución
  encontrada como «óptimo no probado».
* `--step`: malla en minutos para las salidas retrasadas (1 por defecto). Con la fuerza bruta y más
  de 4 vueltas use `--step 5`.

Códigos de salida: `0` correcto; `1` el validador o `compare` encontraron un `ERROR`; `2` entrada
inválida (el mensaje indica qué corregir).

---

## 5. Formatos de entrada y salida

### Instancia (JSON)

```json
{"route": "MINI", "company": "Ejemplo", "day_start": "06:00", "day_end": "22:00",
 "buses": [{"id": "MINI-B1", "lunch_r": "10:30", "lunch_d": "11:30", "lunch_min": 120}],
 "jobs":  [{"id": "J1", "base_min": 90, "r": "06:00", "d": "06:30", "nominal": "06:15"}]}
```

| Campo | Obligatorio | Significado |
|---|---|---|
| `route` | sí | código de la ruta |
| `buses[].id`, `lunch_r`, `lunch_d` | sí | bus y ventana de inicio del almuerzo |
| `buses[].lunch_min` | no (120) | duración del almuerzo |
| `jobs[].id`, `base_min`, `r`, `d` | sí | vuelta, duración base y ventana de salida |
| `jobs[].nominal` | no (= `r`) | salida nominal (usada por LPT) |
| `day_start`, `day_end` | no (06:00, 22:00) | jornada |

Reglas validadas: horas HH:MM entre 00:00 y 24:00, `base_min > 0`, `r ≤ d`, vuelta que cabe en la
jornada (tolerancia de 1 min), almuerzo válido, identificadores únicos y flota no vacía.

### Perfil de tráfico (JSON)

```json
{"name": "T2", "outside_factor": 0.9,
 "bands": [{"start": "06:30", "end": "09:00", "factor": 1.30, "label": "punta mañana"}]}
```

### Salidas

| Archivo | Columnas o contenido |
|---|---|
| `results/<ruta>_<alg>_<tráfico>.csv` | ruta, vuelta, bus (o `NO_ASIGNADO`), ventana, salida, llegada, duración con tráfico, duración base |
| `results/comparacion_<ruta>_<tráfico>.csv` | una fila por algoritmo: atendidas, L_max, cota, desbalance, tiempo, óptimo probado, violaciones |
| `results/<ruta>_<alg>_<tráfico>.png` | diagrama de Gantt (`--gantt`) |

---

## 6. Pruebas

```bash
python -m pytest -q                       # toda la batería
python -m pytest -v -m basico             # por categoría
python -m pytest -m "not escala"          # sin las pruebas de escala
python -m pytest -v tests/test_bnb.py     # por archivo
```

| Categoría | Qué cubre |
|---|---|
| `basico` | casos normales con resultado conocido (ejemplo manual, valores calculados a mano) |
| `limite` | ventana de ancho cero, un bus, fin exacto de jornada, instancia vacía, tamaño máximo |
| `adverso` | peor caso de LPT, más vueltas que buses, almuerzo bloqueante, soluciones corrompidas |
| `aleatorio` | instancias aleatorias con semilla fija: validez, determinismo, propiedades |
| `referencia` | comparación con fuerza bruta, B&B y resultados conocidos |
| `entradas` | entradas inválidas |
| `integracion` | línea de comandos de punta a punta, capa de servicio de la interfaz gráfica |
| `escala` | 1500 vueltas sintéticas y las 35 rutas reales |
| `unitario` | propiedades de un componente (tráfico, datos, restricciones) |

Las categorías se asignan automáticamente en `tests/conftest.py` según el nombre de la prueba.

---

## 7. Experimentos

| Script | Experimento | Salidas |
|---|---|---|
| `experiments/run_experiments.py` | E1: 35 rutas × {LS, LPT} × {T0, T1, T2} | `results/E1_*.csv` |
| `experiments/run_e2.py` | E2: heurísticas frente al óptimo en instancias pequeñas | `results/E2_*.csv`, `fig_E2_*.png` |
| `experiments/run_e3.py --piloto` | piloto del diseño definitivo (validez, coherencia, reproducibilidad) | `results/E3/piloto/` |
| `experiments/run_e3.py` | E3: escalabilidad, método exacto, calidad, rutas reales | `results/E3/` |
| `experiments/run_final.py --piloto` | piloto de los experimentos definitivos (14 controles) | `results/FINAL/piloto/` |
| `experiments/run_final.py` | E4 (óptimo, rutas, escalabilidad de la búsqueda local) y E5 (robustez) | `results/FINAL/` |
| `experiments/export_latex_final.py` | tablas y figuras del informe final desde los CSV | `docs/final/tablas/`, `docs/final/figuras/` |
| `experiments/validacion_final.py` | pruebas por categoría con conteo y tiempo | `results/FINAL/validacion_final.csv` |
| `experiments/build_excel.py` | Excel de resultados | `results/Tabla_35_Rutas_Entrega1.xlsx` |

El diseño de E3 (tamaños, semillas, repeticiones, escenarios) está en `experiments/config_e3.json`.
Cada ejecución guarda `metadatos.json` con la fecha, el commit, la versión del paquete, Python y el
sistema operativo, para que los resultados puedan rastrearse y repetirse.

Columnas de `results/E3/<familia>.csv`: familia, instancia, n, m, semilla, tráfico, algoritmo,
atendidas, no_atendidas, Lmax_min, cota_min, brecha_pct, desbalance_min, tiempo_ms_mediana,
tiempo_ms_min, tiempo_ms_max, memoria_pico_kib, evals_p, nodos, optimo_probado, violaciones, firma.

`firma` es un resumen del programa obtenido (vueltas, buses y salidas); dos ejecuciones con la
misma configuración deben producir la misma firma.

---

## 8. Reproducir todo desde cero

```bash
python -m bus_sched build
python -m pytest -q
python experiments/run_experiments.py      # ~10 s
python experiments/run_e2.py               # ~3-4 min
python experiments/run_e3.py --piloto      # ~10 s
python experiments/run_e3.py               # ~10-20 min
python experiments/run_final.py --piloto    # piloto de E4 y E5
python experiments/run_final.py             # E4 y E5
python experiments/export_latex_final.py
python experiments/validacion_final.py
python experiments/build_excel.py
```

Para compilar los informes: `cd docs/final` (o `docs/entrega2`) y `latexmk -pdf main.tex` (o `pdflatex main.tex` dos veces).

---

## 9. Problemas frecuentes

| Síntoma | Causa | Solución |
|---|---|---|
| `No module named pytest` | entorno virtual sin activar | `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`) |
| `No module named bus_sched` | paquete no instalado | `pip install -e .` o `PYTHONPATH=src` |
| `Ruta desconocida` | faltan las instancias | `python -m bus_sched build` |
| `admite hasta 14 vueltas` | instancia grande para B&B | usar `ls`/`lsr` o un fragmento con `generate --from-route` |
| la activación del entorno falla en PowerShell | política de ejecución | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| `gui`: «necesita el paquete opcional imgui-bundle» | paquete no instalado | `pip install -e ".[gl]"` |
| la ventana de `gui` no abre en Linux | sin OpenGL ≥ 3.3 o sin escritorio | `glxinfo \| grep "OpenGL version"`; sin pantalla: `xvfb-run -a` |
