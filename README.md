# Asignación de vueltas a buses con ventanas y tráfico — Transporte urbano de Cusco

Proyecto semestral de **Algoritmos Avanzados** (UNSAAC, 2026-II) — **Grupo 4**.

**Tema:** Optimización de asignación de trabajos en máquinas idénticas.

**Docente:** Héctor Eduardo Ugarte Rojas.

| Integrante | Código |
|---|---|
| Aguilar Quispe, Yon | 111276 |
| Choque Mamani, Brayan Isau | 215719 |
| Huacani de la Cruz, Dany | 081561 |
| Moreano Villena, Miguel Angel | 211859 |

---

## Objetivo

Para cada empresa/ruta, se busca asignar cada **vuelta** (origen → destino → origen) a un **bus** de su propia flota, considerando los buses como máquinas idénticas.

Cada vuelta debe iniciar dentro de una **ventana temporal**, respetando:

- jornada de operación de 06:00 a 22:00;
- período de almuerzo de cada bus;
- ausencia de solapamientos entre vueltas;
- pertenencia del bus a la misma ruta;
- tiempo de viaje dependiente de la hora de salida debido al perfil de tráfico.

El objetivo se formula de manera lexicográfica:

1. **Maximizar el número de vueltas atendidas.**
2. **Minimizar la carga máxima de conducción por bus**, representada por \(L_{max}\).

### Entrega 1 (primer periodo)

- Modelo del problema con tiempos de viaje dependientes de la hora (perfiles T0, T1 y T2) y objetivo
  lexicográfico.
- **List Scheduling (LS)** y **LPT (Longest Processing Time)**, con validador independiente de restricciones.
- Instancia manual (DEMO), 35 instancias generadas desde el Excel de rutas y experimento E1
  (35 rutas × 2 algoritmos × 3 perfiles = 210 ejecuciones).
- **Informe:** `docs/informe/` (LaTeX). Instalación y uso: secciones 1 a 20.

### Entrega 2 (segundo periodo: avances 4 a 7)

- **Avance 4 – primer algoritmo:** List Scheduling (y LPT como variante de orden) integrado en el sistema,
  con generación de instancias, validación de entradas, pruebas básicas, límite y adversas, y validación con
  la instancia manual y con una implementación de referencia por fuerza bruta. Informe: `docs/avance4/`.
- **Avance 5 – segunda alternativa e integración:** Ramificación y Poda **exacta** para instancias pequeñas
  (hasta 14 vueltas), interfaz común (`solve`, `compare`), manejo de entradas inválidas, verificación de
  equivalencia (B&B = fuerza bruta en 90/90 casos) y experimento E2. Informe: `docs/avance5/`.
- **Avances 6 y 7 – mejora, pruebas y experimentos:** **LS+R** (`lsr`: LS + reprogramación óptima de
  salidas por bus), batería de pruebas por categorías (`basico`, `limite`, `adverso`, `aleatorio`,
  `referencia`, `entradas`, `integracion`, `escala`, `unitario`), análisis de complejidad, diseño
  experimental definitivo (`experiments/config_e3.json`), piloto con 20 controles y experimentos E3.
- **Entrega:** cuatro alternativas con interfaz común (`ls`, `lpt`, `lsr`, `bnb`, más `fb` como referencia),
  **348 pruebas**, **interfaz gráfica** con OpenGL y Dear ImGui (sección 22),
  **manual técnico** ([`docs/manual_tecnico.md`](docs/manual_tecnico.md)) y **monografía** en `docs/entrega2/`.
- Comandos: sección 21.

### Entrega final (tercer periodo: avances 8 a 11)

- **Avance 8 – modelo computacional explícito** (`src/bus_sched/modelo.py`): conjuntos, parámetros,
  variables, restricciones R1–R7 y función objetivo, con su ubicación en el código.
  `python -m bus_sched modelo --route DEMO --traffic T2 --alg ls` evalúa cada restricción con su fórmula,
  recalcula el objetivo y comprueba que el modelo y el validador detectan 7 alteraciones de la solución.
- **Avance 9 – técnica especializada y pruebas finales:** **LS+R+BL** (`lsbl`), búsqueda local que inserta,
  expulsa, reubica e intercambia vueltas entre buses y reprograma cada bus con el frente de Pareto; nunca es
  peor que LS+R y recupera vueltas que LS no atiende. **434 pruebas** en 16 archivos y validación final por
  categoría (`python experiments/validacion_final.py`).
- **Avance 10 – experimentos definitivos E4 y E5** (`experiments/config_final.json`): calidad frente al
  óptimo, rutas reales, escalabilidad y robustez por simulación Monte Carlo con variación por vuelta y factor
  común del día. `python experiments/run_final.py --piloto` y `python experiments/run_final.py` → `results/FINAL/`.
- **Avance 11 – predefensa:** demostración completa e **informe final** en `docs/final/` (LaTeX, 15 secciones
  según las guías AG_C06 y AG_C07).
- Comandos: sección 23.

---

## Estructura del proyecto

```text
Algoritmos-Avanzados_Proyecto/
├── src/bus_sched/
│   ├── traffic.py          Perfiles de tráfico T0/T1/T2 y tiempo de viaje p_j(s) (FIFO).
│   ├── model.py            Job, Bus, Instance, BusTimeline (bisect) y Schedule.
│   ├── builder.py          Instancias desde el Excel de rutas, con validación de datos.
│   ├── modelo.py           Modelo computacional explícito: R1–R7, objetivo y alteraciones.
│   ├── validator.py        Verificación independiente de las restricciones.
│   ├── metrics.py          Métricas (U, L_max, cota inferior, desbalance).
│   ├── simulation.py       Simulación de Monte Carlo (variación por vuelta y del día).
│   ├── servicio.py         Capa de servicio común para la CLI y la interfaz gráfica.
│   ├── viz.py              Diagramas de Gantt.
│   ├── cli.py              Comandos: run, compare, demo, modelo, simulate, generate, gui...
│   ├── ui_gl/app.py        Interfaz gráfica OpenGL + Dear ImGui.
│   └── algorithms/
│       ├── __init__.py     Interfaz común: registro ALGORITHMS y solve().
│       ├── greedy.py       List Scheduling (ls) y LPT (lpt).
│       ├── retime.py       LS+R (lsr): reprogramación óptima de salidas por bus.
│       ├── local_search.py LS+R+BL (lsbl): búsqueda local sobre la asignación.
│       ├── bnb.py          Ramificación y Poda exacta (bnb) y frentes de Pareto (BusFront).
│       ├── reference.py    Fuerza bruta (fb), referencia para verificar.
│       └── cpsat.py        Prototipo CP-SAT (opcional, requiere ortools).
├── tests/                  434 pruebas en 16 archivos y 9 categorías.
├── experiments/
│   ├── run_experiments.py, run_e2.py, run_e3.py   Experimentos E1, E2 y E3.
│   ├── config_final.json, run_final.py             Experimentos definitivos E4 y E5.
│   ├── validacion_final.py                         Pruebas por categoría.
│   ├── export_latex_final.py, generar_salidas.py   Tablas, figuras y salidas del informe.
│   └── build_excel.py, fig_*.py                    Excel de resultados y figuras.
├── data/                   raw/ (Excel base), instances/ (JSON), traffic/ (perfiles).
├── results/                E1 (CSV en la raíz), E3/ y FINAL/ (CSV, figuras, metadatos y controles).
├── docs/
│   ├── final/              Informe final (LaTeX y main.pdf).
│   ├── entrega2/, informe/, avance4/, avance5/   Informes de entregas anteriores.
│   ├── manual_tecnico.md, plan_aprendizaje.md, matriz_contribuciones.md
│   └── bitacora/
├── pyproject.toml
├── requirements.txt
└── README.md
```

## 1. Modelo y alternativas

El proyecto modela la asignación de vueltas de buses a los buses de su propia ruta como un problema de asignación de trabajos en máquinas idénticas.

- **Máquina:** un bus de la flota de una ruta.
- **Trabajo:** una vuelta completa (origen → destino → origen).
- **Tiempo de procesamiento:** duración de la vuelta, dependiente de la hora de salida mediante un perfil de tráfico.
- **Ventana:** intervalo permitido para iniciar una vuelta.
- **Jornada:** 06:00–22:00.
- **Almuerzo:** período de 2 horas asociado a cada bus.
- **Objetivo lexicográfico:** primero maximizar las vueltas atendidas y después minimizar la carga máxima por bus, `L_max`.

Alternativas implementadas: **List Scheduling (LS)** y **LPT** (Entrega 1), **Ramificación y Poda** exacta y
fuerza bruta de referencia y **LS+R** (Entrega 2), y **LS+R+BL** (entrega final). La simulación de
robustez por Monte Carlo forma parte de la entrega final; CP-SAT se mantiene como prototipo opcional.

## 2. Requisitos

- Ubuntu 22.04 o 24.04 (también Ubuntu en WSL 2 sobre Windows).
- Python 3.10 o superior, con `python3-venv` y `python3-pip`.
- Git, si el proyecto se obtiene desde el repositorio.
- Opcional: OpenGL ≥ 3.3 para la interfaz gráfica (sección 22) y TeX Live para compilar los informes (sección 15).

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
python3 --version
```

La Entrega 1 se validó en Windows con Python 3.11.9; la versión final se validó en Ubuntu con Python 3.13.

## 3. Instalación completa en Ubuntu

### 3.1 Obtener el proyecto y entrar a la carpeta

```bash
git clone https://github.com/MigueMoVi/Algoritmos-Avanzados_Proyecto.git
cd Algoritmos-Avanzados_Proyecto
```

Si el proyecto ya está en Windows y se usa WSL, se puede trabajar desde la misma carpeta
(por ejemplo `cd /mnt/c/Users/<usuario>/.../Algoritmos-Avanzados_Proyecto`), aunque es más rápido copiarlo a
la carpeta personal de Ubuntu (`~`).

Comprobar:

```bash
pwd
ls
```

La carpeta raíz debe contener, entre otros:

```text
data
docs
experiments
results
src
tests
pyproject.toml
requirements.txt
README.md
```

### 3.2 Crear el entorno virtual

```bash
python3 -m venv .venv
```

Si la carpeta trae una `.venv` creada desde Windows, no sirve en Ubuntu: borrarla (`rm -rf .venv`) y crearla de nuevo.

### 3.3 Activar el entorno virtual

```bash
source .venv/bin/activate
```

La consola debe mostrar:

```text
(.venv) usuario@equipo:~/Algoritmos-Avanzados_Proyecto$
```

Con el entorno activado, `python` y `pip` apuntan a los del entorno. Para salir: `deactivate`.

### 3.4 Instalar dependencias

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

## 4. Verificar la instalación

```bash
python -c "import bus_sched; print(bus_sched.__file__)"
```

Debe mostrar una ruta similar a:

```text
.../Algoritmos-Avanzados_Proyecto/src/bus_sched/__init__.py
```

Comprobar la ayuda:

```bash
python -m bus_sched -h
```

## 5. Generar las instancias

Ejecutar:

```bash
python -m bus_sched build
```

Esto genera las instancias de las **35 rutas** y la instancia **DEMO**.

Las instancias quedan en `data/instances/` y los perfiles de tráfico en `data/traffic/`.

Comprobar la cantidad:

```bash
ls data/instances/*.json | wc -l
```

Resultado esperado:

```text
36
```

Es decir, 35 rutas + DEMO. Para listar las instancias:

```bash
ls data/instances/*.json | xargs -n1 basename | sed 's/\.json$//'
```

## 6. Consultar los perfiles de tráfico

```bash
python -m bus_sched profiles
```

Se utilizan:

- **T0:** escenario base.
- **T1:** escenario de tráfico normal.
- **T2:** escenario de tráfico elevado.

Los factores son supuestos experimentales del proyecto y no mediciones oficiales de tráfico.

## 7. Ejecutar la instancia manual

```bash
python -m bus_sched demo
```

La DEMO permite comprobar los algoritmos sobre un caso pequeño de 3 buses y 8 vueltas.
Por defecto usa el perfil T2. Se puede elegir el perfil y los algoritmos:

```bash
python -m bus_sched demo --traffic T0
python -m bus_sched demo --traffic T2 --algs ls,lpt
```

## 8. Ejecutar List Scheduling (LS)

```bash
python -m bus_sched run --route RTI-01 --alg ls --traffic T0
python -m bus_sched run --route RTI-01 --alg ls --traffic T1
python -m bus_sched run --route RTI-01 --alg ls --traffic T2
```

Para generar un Gantt:

```bash
python -m bus_sched run --route RTI-01 --alg ls --traffic T1 --gantt
```

## 9. Ejecutar LPT

```bash
python -m bus_sched run --route RTI-01 --alg lpt --traffic T0
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1
python -m bus_sched run --route RTI-01 --alg lpt --traffic T2
```

Para generar un Gantt:

```bash
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1 --gantt
```

## 10. Resultados de cada ejecución

Los resultados individuales se guardan en `results/`, por ejemplo:

```text
results/RTI-01_LS_T1.csv
results/RTI-01_LPT_T1.csv
```

Con `--gantt` también se genera el PNG correspondiente (`results/RTI-01_LS_T1.png`).

Cada ejecución muestra métricas y valida las restricciones. Una solución válida muestra:

```text
VALIDACIÓN: OK (0 violaciones)
```

## 11. Ejecutar el experimento completo de la Entrega 1

```bash
python experiments/run_experiments.py
```

El experimento procesa 35 rutas × 2 algoritmos (LS y LPT) × 3 perfiles de tráfico (T0, T1 y T2)
= 210 ejecuciones, en unos segundos. Los resultados principales son:

```text
results/E1_35_rutas.csv
results/E1_resumen.csv
```

## 12. Consultar el resumen

```bash
python -c "import pandas as pd; print(pd.read_csv('results/E1_resumen.csv').to_string())"
```

El resumen contiene: tráfico, algoritmo, rutas, vueltas, vueltas no asignadas, rutas completas,
carga máxima media, gap medio, desbalance medio y sobrecosto por tráfico.

Comprobar los archivos:

```bash
ls results/E1*
```

## 13. Generar el Excel

Después del experimento:

```bash
python experiments/build_excel.py
```

Se genera `results/Tabla_35_Rutas_Entrega1.xlsx`. Comprobar:

```bash
ls results/*.xlsx
```

## 14. Ejecutar las pruebas

```bash
python -m pytest -q
```

Resultado esperado (sin el paquete opcional `ortools`):

```text
432 passed, 2 skipped
```

Esto significa:

```text
432 pruebas aprobadas
2 pruebas omitidas: prototipo CP-SAT (requiere ortools) y captura de la interfaz
gráfica (se activa con BUS_SCHED_GUI=1)
0 pruebas fallidas
```

Por categoría: `python -m pytest -v -m basico` (también `limite`, `adverso`, `aleatorio`,
`referencia`, `entradas`, `integracion`, `escala`, `unitario`). Sin las pruebas de escala:
`python -m pytest -m "not escala"`.

## 15. Compilar los informes

Instalar LaTeX una sola vez:

```bash
sudo apt install -y latexmk texlive-latex-extra texlive-lang-spanish texlive-science
```

Informe final:

```bash
cd docs/final
latexmk -pdf main.tex
cd ../..
```

Los informes anteriores se compilan igual desde `docs/informe/` (Entrega 1), `docs/avance4/`,
`docs/avance5/` y `docs/entrega2/`. Las salidas de consola que incluyen están en `salidas/` y las
figuras en `figuras/`.

## 16. Secuencia completa desde cero

En una terminal de Ubuntu, en la carpeta raíz del proyecto:

```bash
# instalación
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .

# verificación
python -c "import bus_sched; print(bus_sched.__file__)"
python -m bus_sched -h

# instancias (resultado esperado: 36)
python -m bus_sched build
ls data/instances/*.json | wc -l

# tráfico, DEMO, LS y LPT
python -m bus_sched profiles
python -m bus_sched demo
python -m bus_sched run --route RTI-01 --alg ls --traffic T1 --gantt
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1 --gantt

# 35 rutas, resumen y Excel
python experiments/run_experiments.py
python -c "import pandas as pd; print(pd.read_csv('results/E1_resumen.csv').to_string())"
python experiments/build_excel.py

# pruebas (resultado esperado: 432 passed, 2 skipped)
python -m pytest -q
```

Cada vez que se abra una terminal nueva, activar antes el entorno con `source .venv/bin/activate`.

## 17. Archivos principales generados

Después de completar la ejecución, los archivos principales de la Entrega 1 son:

```text
results/
├── E1_35_rutas.csv
├── E1_resumen.csv
└── Tabla_35_Rutas_Entrega1.xlsx
```

Además, las ejecuciones individuales generan sus respectivos CSV y los diagramas de Gantt cuando se utiliza `--gantt`.
Los resultados de la entrega final están en `results/FINAL/` (sección 23).

## 18. Datos de la Entrega 1

La experimentación utiliza 35 rutas, 4733 vueltas, 2 algoritmos (List Scheduling y LPT),
3 perfiles de tráfico (T0, T1 y T2) y 210 ejecuciones.

## 19. Alcance de la Entrega 1

Esta entrega comprende:

- formulación del problema;
- buses como máquinas idénticas;
- vueltas como trabajos;
- ventanas temporales;
- jornada 06:00–22:00;
- almuerzo de los buses;
- tiempos de viaje dependientes del tráfico;
- List Scheduling;
- LPT;
- instancia manual;
- validación de restricciones;
- experimento de 35 rutas;
- comparación T0/T1/T2;
- resultados CSV;
- Excel de resultados;
- pruebas automatizadas.

Lo añadido en los periodos siguientes se resume en las secciones 21 (Entrega 2), 22 (interfaz gráfica) y 23 (entrega final).

## 20. Comprobación final

Con el entorno activado:

```bash
python -m bus_sched -h
python -m bus_sched profiles
python -m bus_sched build
python -m bus_sched demo
python experiments/run_experiments.py
python experiments/build_excel.py
python -m pytest -q
```

Debe verificarse que:

```text
36 instancias = 35 rutas + DEMO
35 rutas
4733 vueltas
210 ejecuciones experimentales
432 passed, 2 skipped
```

Los archivos finales principales deben estar en:

```text
results/E1_35_rutas.csv
results/E1_resumen.csv
results/Tabla_35_Rutas_Entrega1.xlsx
```

## 21. Entrega 2 (avances 4 a 7)

### 21.1 Avance 4: primer algoritmo (List Scheduling)

```bash
# cargar una ruta real y resolverla
python -m bus_sched run --route RTI-01 --alg ls --traffic T1 --gantt

# generar una instancia nueva (reproducible) y resolverla
python -m bus_sched generate --n 6 --m 2 --seed 7 --out nueva.json
python -m bus_sched run --instance nueva.json --alg ls --traffic T2

# validar LS con la referencia por fuerza bruta (instancias de hasta 6 vueltas)
python -m bus_sched compare --instance nueva.json --traffic T2 --algs ls,lpt,fb --step 5

# pruebas del primer algoritmo
python -m pytest -q tests/test_ls_lpt.py tests/test_traffic.py tests/test_datos.py
```

### 21.2 Avance 5: segunda alternativa e integración

```bash
python -m bus_sched algorithms                                   # alternativas disponibles
python -m bus_sched compare --route DEMO --traffic T2 --detail   # LS, LPT y B&B sobre la misma instancia

# instancia adicional propuesta en la sesión
python -m bus_sched generate --n 8 --m 3 --seed 11 --out sesion.json
python -m bus_sched generate --from-route RTI-08 --first 10 --every 10 --buses 3 --out frag.json
python -m bus_sched compare --instance sesion.json --traffic T1
python -m bus_sched compare --instance nueva.json --traffic T2 --algs ls,lpt,bnb,fb --step 5

# experimento E2 (unos 3-4 minutos)
python experiments/run_e2.py
```

`compare` informa cada verificación como `OK`, `DIFERENCIA ESPERADA` o `ERROR`:

- B&B y la fuerza bruta deben dar el mismo óptimo.
- B&B nunca puede ser peor que LS ni que LPT.
- Si B&B es mejor, se explica la diferencia: LS sale lo antes posible y no revisa decisiones; B&B explora
  todas las asignaciones y los retrasos de salida que acortan el viaje.

Las entradas inválidas (JSON mal formado, campos faltantes, horas o ventanas inválidas, rutas, perfiles o
algoritmos desconocidos, instancias demasiado grandes para B&B) terminan con un mensaje claro y código 2.

Una instancia también puede escribirse a mano:

```json
{"route": "MINI", "company": "Ejemplo", "day_start": "06:00", "day_end": "22:00",
 "buses": [{"id": "MINI-B1", "lunch_r": "10:30", "lunch_d": "11:30", "lunch_min": 120},
           {"id": "MINI-B2", "lunch_r": "12:00", "lunch_d": "13:00", "lunch_min": 120}],
 "jobs":  [{"id": "J1", "base_min": 90, "r": "06:00", "d": "06:30", "nominal": "06:15"},
           {"id": "J2", "base_min": 90, "r": "06:30", "d": "07:00", "nominal": "06:45"},
           {"id": "J3", "base_min": 90, "r": "08:00", "d": "08:30", "nominal": "08:15"}]}
```

### 21.3 Avances 6 y 7: LS+R, pruebas y experimentos E3

```bash
python -m bus_sched compare --route DEMO --traffic T2 --detail    # LS, LPT, LS+R y B&B
python -m bus_sched run --route RTI-01 --alg lsr --traffic T1     # LS+R en una ruta real
python experiments/run_e3.py --piloto      # piloto: 20 controles (unos segundos)
python experiments/run_e3.py               # E3: escalabilidad, exacto, calidad, rutas (~15 min)
python experiments/export_latex_e2.py      # tablas y figuras de la monografía
cd docs/entrega2 && latexmk -pdf main.tex    # monografía de la Entrega 2
```

Los resultados de E3 quedan en `results/E3/` (un CSV por familia, resúmenes, figuras y
`metadatos.json` con la configuración, el commit y el entorno). El detalle de módulos, parámetros
y formatos está en [`docs/manual_tecnico.md`](docs/manual_tecnico.md).

## 22. Interfaz gráfica (OpenGL + Dear ImGui)

Ventana de escritorio para resolver, comparar y ver el Gantt de cada algoritmo sin escribir
comandos. Usa `imgui-bundle` (Dear ImGui + ImPlot + GLFW sobre OpenGL 3) y la misma capa de
servicio que la línea de comandos (`src/bus_sched/servicio.py`), por lo que da los mismos
resultados. Es opcional: sin el paquete, el resto del sistema funciona igual.

```bash
pip install -e ".[gl]"                     # una vez (Linux, Windows o macOS)
python -m bus_sched gui                    # o: bus-sched-gui
python -m bus_sched gui --ruta RTI-01 --trafico T1 --algs ls,lpt,lsr
python -m bus_sched gui --ruta DEMO --trafico T2 --algs ls,lpt,lsr,bnb --pestana Gantt --gantt ls,bnb
python -m bus_sched gui --ruta DEMO --captura gantt.png --pestana Gantt   # guarda una imagen y sale
```

* Panel izquierdo: instancia (ruta real, DEMO, fragmento de ruta, aleatoria o JSON), perfil de
  tráfico y algoritmos (los que no admiten el tamaño se desactivan con el motivo).
* Pestañas: **Comparación** (tabla y verificaciones de `compare`, gráfico de L_max frente a la
  cota inferior), **Gantt** (zoom con la rueda, arrastrar para mover, doble clic para ajustar,
  detalle de cada vuelta al pasar el mouse, dos algoritmos uno sobre otro), **Asignaciones**
  (tabla por bus y exportación CSV a `results/`), **Robustez** (simulación Monte Carlo) e
  **Instancia** (vueltas, ventanas y almuerzos).
* En Linux la ventana necesita OpenGL ≥ 3.3 (`glxinfo | grep "OpenGL version"`). En un servidor
  sin pantalla, las capturas se obtienen con `xvfb-run -a python -m bus_sched gui ... --captura x.png`.
* Prueba que abre la ventana: `BUS_SCHED_GUI=1 python -m pytest tests/test_servicio.py`.

## 23. Entrega final (avances 8 a 11)

```bash
# Avance 8: modelo computacional
python -m bus_sched modelo --route DEMO --traffic T2 --alg ls                     # modelo ↔ código

# Avance 9: búsqueda local y pruebas finales
python -m bus_sched compare --route DEMO --traffic T1 --algs ls,lpt,lsr,lsbl,bnb   # cinco alternativas
python -m bus_sched run --route RTI-01 --alg lsbl --traffic T2 --gantt            # búsqueda local
python experiments/validacion_final.py          # pruebas por categoría

# Avance 10: robustez y experimentos definitivos
python -m bus_sched simulate --route RTI-01 --alg lsbl --traffic T1 --sigma 0.10 --sigma-dia 0.05
python experiments/run_final.py --piloto        # 14 controles del procedimiento
python experiments/run_final.py                 # E4 (calidad y costo) y E5 (robustez)
python experiments/export_latex_final.py        # tablas y figuras del informe final

# Avance 11: informe final
cd docs/final && latexmk -pdf main.tex          # informe final
```

Instalación en Linux o WSL (Ubuntu):

```bash
sudo apt install -y python3-venv python3-pip libgl1 libegl1      # OpenGL para la interfaz
python3 -m venv .venv && source .venv/bin/activate              # crear el entorno en Linux, no reutilizar uno de Windows
pip install -e ".[gl,dev]"
python -m bus_sched build && python -m pytest -q                # 432 passed, 2 skipped
sudo apt install -y latexmk texlive-latex-extra texlive-lang-spanish texlive-science   # para compilar docs/final
```

Resultados en `results/FINAL/`: un CSV por familia (`optimo`, `rutas`, `escalabilidad_bl`, `robustez`),
sus resúmenes, `metadatos.json` (configuración, commit y entorno), `verificacion.json` (controles)
y las figuras `fig_F_*.png`.
