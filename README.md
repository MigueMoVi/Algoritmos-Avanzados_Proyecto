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

### Entrega 1

En esta entrega se implementan y comparan:

- **List Scheduling (LS)**
- **LPT (Longest Processing Time)**

El repositorio incluye además prototipos de:

- Ramificación y Poda;
- CP-SAT;
- simulación de robustez.

Estos mecanismos se mantienen como referencia para etapas posteriores y **no forman parte de la evaluación principal de la Entrega 1**.

### Entrega 2 (segundo periodo)

- **Cuatro alternativas** con una interfaz común: List Scheduling (`ls`), LPT (`lpt`),
  **LS+R** (`lsr`: LS + reprogramación óptima de salidas por bus, nueva en esta entrega) y
  Ramificación y Poda exacta (`bnb`), más la fuerza bruta como referencia (`fb`).
- **Interfaz gráfica** de escritorio con OpenGL y Dear ImGui (opcional):
  `pip install -e ".[gl]"` y `python -m bus_sched gui` (sección 24).
- **348 pruebas** organizadas por categorías (`basico`, `limite`, `adverso`, `aleatorio`,
  `referencia`, `entradas`, `integracion`, `escala`, `unitario`): `python -m pytest -m aleatorio`.
- **Diseño experimental definitivo** (`experiments/config_e3.json`), piloto con 20 controles de
  validez y reproducibilidad (`python experiments/run_e3.py --piloto`) y experimentos E3.
- **Manual técnico:** [`docs/manual_tecnico.md`](docs/manual_tecnico.md).
- **Monografía:** `docs/entrega2/` (LaTeX).

### Entrega final (tercer periodo)

- **Cinco alternativas:** a las anteriores se agrega **LS+R+BL** (`lsbl`): búsqueda local que inserta,
  expulsa, reubica e intercambia vueltas entre buses y reprograma cada bus con el frente de Pareto.
  Nunca es peor que LS+R y recupera vueltas que LS no atiende.
- **Modelo computacional explícito** (`src/bus_sched/modelo.py`): conjuntos, parámetros, variables,
  restricciones R1–R7 y función objetivo, con su ubicación en el código.
  `python -m bus_sched modelo --route DEMO --traffic T2 --alg ls` evalúa cada restricción con su fórmula,
  recalcula el objetivo y comprueba que el modelo y el validador detectan 7 alteraciones de la solución.
- **Robustez:** simulación Monte Carlo con variación por vuelta y factor común del día
  (`python -m bus_sched simulate ... --sigma 0.1 --sigma-dia 0.05`).
- **434 pruebas** en 16 archivos; validación final por categoría: `python experiments/validacion_final.py`.
- **Experimentos definitivos E4 y E5** (`experiments/config_final.json`):
  `python experiments/run_final.py --piloto` y `python experiments/run_final.py` → `results/FINAL/`.
- **Informe final:** `docs/final/` (LaTeX, 15 secciones según las guías AG_C06 y AG_C07).

### Avances 4 y 5

- **Avance 4 – primer algoritmo:** List Scheduling (y LPT como variante de orden) integrado en el sistema,
  con generación de instancias, validación de entradas, pruebas básicas/límite/adversas y validación con la
  instancia manual y con una implementación de referencia por fuerza bruta. Informe: `docs/avance4/`.
- **Avance 5 – segunda alternativa e integración:** Ramificación y Poda **exacta** para instancias pequeñas
  (hasta 14 vueltas), interfaz común (`solve`, `compare`), manejo de entradas inválidas, verificación de
  equivalencia (B&B = fuerza bruta en 90/90 casos) y experimento E2. Informe: `docs/avance5/`.

---

## Estructura del proyecto

```text
transporte-cusco-scheduling/
│
├── src/
│   └── bus_sched/
│       ├── traffic.py
│       │   Perfiles de tráfico T0/T1/T2 y cálculo del tiempo de viaje.
│       │
│       ├── model.py
│       │   Job, Bus, Instance, BusTimeline y Schedule.
│       │
│       ├── builder.py
│       │   Construcción de instancias a partir del Excel y validación
│       │   de los datos.
│       │
│       ├── algorithms/
│       │   ├── greedy.py
│       │   │   List Scheduling y LPT.
│       │   │
│       │   ├── __init__.py
│       │   │   Interfaz común: registro ALGORITHMS y solve().
│       │   │
│       │   ├── bnb.py
│       │   │   Ramificación y Poda exacta (segunda alternativa, Avance 5).
│       │   │
│       │   ├── reference.py
│       │   │   Fuerza bruta: implementación de referencia para verificar.
│       │   │
│       │   └── cpsat.py
│       │       Modelo CP-SAT (prototipo opcional, requiere ortools).
│       │
│       ├── simulation.py
│       │   Simulación de robustez por Monte Carlo (etapa posterior).
│       │
│       ├── validator.py
│       │   Verificación independiente de las restricciones.
│       │
│       ├── metrics.py
│       │   Métricas de evaluación.
│       │
│       ├── viz.py
│       │   Generación de diagramas de Gantt y visualizaciones.
│       │
│       └── cli.py
│           Interfaz de línea de comandos.
│
├── tests/
│   Pruebas automatizadas con pytest.
│
├── experiments/
│   ├── run_experiments.py
│   │   Ejecución del experimento E1.
│   │
│   ├── build_excel.py
│   │   Generación del Excel de resultados.
│   │
│   ├── export_latex.py
│   │   Generación de tablas y figuras para el informe.
│   │
│   ├── run_e2.py
│   │   Experimento E2: LS y LPT frente al óptimo de B&B (Avance 5).
│   │
│   ├── fig_arquitectura.py
│   │   Generación de la figura de arquitectura.
│   │
│   └── fig_integracion.py
│       Figura de integración del sistema (Avance 5).
│
├── data/
│   ├── raw/
│   │   Excel base del proyecto.
│   │
│   ├── instances/
│   │   Instancias JSON generadas por el sistema.
│   │
│   └── traffic/
│       Perfiles de tráfico T0, T1 y T2.
│
├── results/
│   Resultados experimentales, CSV, figuras y Excel.
│
├── docs/
│   informe/ (Entrega 1), avance4/, avance5/, bitácoras y contribuciones.
│
├── pyproject.toml
├── requirements.txt
├── README.md
└── .gitignore

## 1. Objetivo

El proyecto modela la asignación de vueltas de buses a los buses de su propia ruta como un problema de asignación de trabajos en máquinas idénticas.

- **Máquina:** un bus de la flota de una ruta.
- **Trabajo:** una vuelta completa (origen → destino → origen).
- **Tiempo de procesamiento:** duración de la vuelta, dependiente de la hora de salida mediante un perfil de tráfico.
- **Ventana:** intervalo permitido para iniciar una vuelta.
- **Jornada:** 06:00–22:00.
- **Almuerzo:** período de 2 horas asociado a cada bus.
- **Objetivo lexicográfico:** primero maximizar las vueltas atendidas y después minimizar la carga máxima por bus, `L_max`.

La **Entrega 1** implementa y compara **List Scheduling (LS)** y **LPT (Longest Processing Time)**. Ramificación y Poda se implementó después como segunda alternativa (Avance 5). CP-SAT y la simulación de
robustez se mantienen como prototipos.

## 2. Requisitos

- Windows 10/11.
- PowerShell.
- Python 3.10 o superior.
- Git, si el proyecto se obtiene desde un repositorio.

Versión utilizada para validar esta entrega:

```text
Python 3.11.9
```

## 3. Instalación completa en Windows PowerShell

### 3.1 Entrar a la carpeta del proyecto

```powershell
cd "C:\ruta\al\proyecto\transporte-cusco-scheduling"
```

Comprobar:

```powershell
Get-Location
Get-ChildItem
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

### 3.2 Comprobar Python

```powershell
python --version
```

### 3.3 Crear el entorno virtual

```powershell
python -m venv .venv
```

### 3.4 Activar el entorno virtual

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

La consola debe mostrar:

```text
(.venv) PS C:\...\transporte-cusco-scheduling>
```

### 3.5 Instalar dependencias

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

## 4. Verificar la instalación

```powershell
python -c "import bus_sched; print(bus_sched.__file__)"
```

Debe mostrar una ruta similar a:

```text
...\transporte-cusco-scheduling\src\bus_sched\__init__.py
```

Comprobar la ayuda:

```powershell
python -m bus_sched -h
```

## 5. Generar las instancias

Ejecutar:

```powershell
python -m bus_sched build
```

Esto genera las instancias de las **35 rutas** y la instancia **DEMO**.

Las instancias quedan en:

```text
data\instances\
```

Los perfiles de tráfico quedan en:

```text
data\traffic\
```

Comprobar la cantidad:

```powershell
(Get-ChildItem data\instances -Filter *.json).Count
```

Resultado esperado:

```text
36
```

Es decir:

```text
35 rutas + DEMO
```

Para listar las instancias:

```powershell
Get-ChildItem data\instances -Filter *.json | Select-Object -ExpandProperty BaseName
```

## 6. Consultar los perfiles de tráfico

```powershell
python -m bus_sched profiles
```

Se utilizan:

- **T0:** escenario base.
- **T1:** escenario de tráfico normal.
- **T2:** escenario de tráfico elevado.

Los factores son supuestos experimentales del proyecto y no mediciones oficiales de tráfico.

## 7. Ejecutar la instancia manual

```powershell
python -m bus_sched demo
```

La DEMO permite comprobar LS, LPT y B&B sobre un caso pequeño de:

```text
3 buses
8 vueltas
```

Por defecto usa el perfil T2. Se puede elegir el perfil y los algoritmos:

```powershell
python -m bus_sched demo --traffic T0
python -m bus_sched demo --traffic T2 --algs ls,lpt
```

## 8. Ejecutar List Scheduling (LS)

### T0

```powershell
python -m bus_sched run --route RTI-01 --alg ls --traffic T0
```

### T1

```powershell
python -m bus_sched run --route RTI-01 --alg ls --traffic T1
```

### T2

```powershell
python -m bus_sched run --route RTI-01 --alg ls --traffic T2
```

Para generar un Gantt:

```powershell
python -m bus_sched run --route RTI-01 --alg ls --traffic T1 --gantt
```

## 9. Ejecutar LPT

### T0

```powershell
python -m bus_sched run --route RTI-01 --alg lpt --traffic T0
```

### T1

```powershell
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1
```

### T2

```powershell
python -m bus_sched run --route RTI-01 --alg lpt --traffic T2
```

Para generar un Gantt:

```powershell
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1 --gantt
```

## 10. Ejecutar las seis combinaciones sobre RTI-01

```powershell
python -m bus_sched run --route RTI-01 --alg ls --traffic T0
python -m bus_sched run --route RTI-01 --alg ls --traffic T1
python -m bus_sched run --route RTI-01 --alg ls --traffic T2

python -m bus_sched run --route RTI-01 --alg lpt --traffic T0
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1
python -m bus_sched run --route RTI-01 --alg lpt --traffic T2
```

Los resultados individuales se guardan en:

```text
results\
```

Por ejemplo:

```text
results\RTI-01_LS_T1.csv
results\RTI-01_LPT_T1.csv
```

Con `--gantt` también se genera el PNG correspondiente.

Cada ejecución muestra métricas y valida las restricciones. Una solución válida muestra:

```text
VALIDACIÓN: OK (0 violaciones)
```

## 11. Ejecutar el experimento completo de la Entrega 1

Ejecutar:

```powershell
python experiments\run_experiments.py
```

El experimento procesa:

```text
35 rutas × 2 algoritmos × 3 perfiles de tráfico = 210 ejecuciones
```

Los algoritmos son:

```text
LS
LPT
```

Los perfiles son:

```text
T0
T1
T2
```

Los resultados principales son:

```text
results\E1_35_rutas.csv
results\E1_resumen.csv
```

## 12. Consultar el resumen

```powershell
Import-Csv results\E1_resumen.csv | Format-Table -AutoSize
```

El resumen contiene:

- tráfico;
- algoritmo;
- rutas;
- vueltas;
- vueltas no asignadas;
- rutas completas;
- carga máxima media;
- gap medio;
- desbalance medio;
- sobrecosto por tráfico.

Comprobar los archivos:

```powershell
Get-ChildItem results -Filter "E1*"
```

## 13. Generar el Excel

Después del experimento:

```powershell
python experiments\build_excel.py
```

Se genera:

```text
results\Tabla_35_Rutas_Entrega1.xlsx
```

Comprobar:

```powershell
Get-ChildItem results -Filter "*.xlsx"
```

## 14. Ejecutar las pruebas

```powershell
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

## 15. Generar el informe

El informe se encuentra en:

```text
docs\informe\
```

Entrar:

```powershell
cd docs\informe
```

Con `latexmk`:

```powershell
latexmk -pdf main.tex
```

Alternativamente:

```powershell
pdflatex main.tex
pdflatex main.tex
```

Los informes de los avances se compilan igual desde `docs\avance4\` y `docs\avance5\`. Las salidas de
consola que incluyen están en `salidas\` y las figuras en `figuras\`.

## 16. Secuencia completa desde cero

Después de abrir PowerShell en la carpeta raíz, ejecutar en este orden:

### Instalación

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

### Verificación

```powershell
python -c "import bus_sched; print(bus_sched.__file__)"
python -m bus_sched -h
```

### Generar instancias

```powershell
python -m bus_sched build
```

### Comprobar instancias

```powershell
(Get-ChildItem data\instances -Filter *.json).Count
```

Resultado esperado:

```text
36
```

### Consultar tráfico

```powershell
python -m bus_sched profiles
```

### Ejecutar DEMO

```powershell
python -m bus_sched demo
```

### Probar LS

```powershell
python -m bus_sched run --route RTI-01 --alg ls --traffic T1 --gantt
```

### Probar LPT

```powershell
python -m bus_sched run --route RTI-01 --alg lpt --traffic T1 --gantt
```

### Ejecutar las 35 rutas

```powershell
python experiments\run_experiments.py
```

### Consultar resultados

```powershell
Import-Csv results\E1_resumen.csv | Format-Table -AutoSize
```

### Generar Excel

```powershell
python experiments\build_excel.py
```

### Ejecutar pruebas

```powershell
python -m pytest -q
```

Resultado esperado:

```text
35 passed, 1 skipped
```

## 17. Archivos principales generados

Después de completar la ejecución, los archivos principales son:

```text
results\
├── E1_35_rutas.csv
├── E1_resumen.csv
└── Tabla_35_Rutas_Entrega1.xlsx
```

Además, las ejecuciones individuales generan sus respectivos CSV y los diagramas de Gantt cuando se utiliza `--gantt`.

## 18. Datos de la Entrega 1

La experimentación utiliza:

```text
35 rutas
4733 vueltas
2 algoritmos
3 perfiles de tráfico
210 ejecuciones
```

Los algoritmos comparados son:

```text
List Scheduling (LS)
LPT
```

Los escenarios son:

```text
T0
T1
T2
```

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

Ramificación y Poda se implementó después como segunda alternativa (Avance 5). CP-SAT y la simulación de
robustez se mantienen como prototipos.

## 20. Comprobación final

Antes de presentar la Entrega 1, ejecutar:

```powershell
python -m bus_sched -h
python -m bus_sched profiles
python -m bus_sched build
python -m bus_sched demo
python experiments\run_experiments.py
python experiments\build_excel.py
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
results\E1_35_rutas.csv
results\E1_resumen.csv
results\Tabla_35_Rutas_Entrega1.xlsx
```

Con estos pasos se puede instalar, ejecutar, probar y reproducir la **Entrega 1 del proyecto del Grupo 4**.

## 21. Avance 4: primer algoritmo (List Scheduling)

```powershell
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

## 22. Avance 5: segunda alternativa e integración

```powershell
python -m bus_sched algorithms                                   # alternativas disponibles
python -m bus_sched compare --route DEMO --traffic T2 --detail   # LS, LPT y B&B sobre la misma instancia

# instancia adicional propuesta en la sesión
python -m bus_sched generate --n 8 --m 3 --seed 11 --out sesion.json
python -m bus_sched generate --from-route RTI-08 --first 10 --every 10 --buses 3 --out frag.json
python -m bus_sched compare --instance sesion.json --traffic T1
python -m bus_sched compare --instance nueva.json --traffic T2 --algs ls,lpt,bnb,fb --step 5

# experimento E2 (unos 3-4 minutos)
python experiments\run_e2.py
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

## 23. Entrega 2: experimentos y documentación

```powershell
python -m bus_sched compare --route DEMO --traffic T2 --detail    # LS, LPT, LS+R y B&B
python -m bus_sched run --route RTI-01 --alg lsr --traffic T1     # LS+R en una ruta real
python experiments\run_e2.py               # E2: alternativas frente al óptimo (~3 min)
python experiments\run_e3.py --piloto      # piloto: 20 controles (unos segundos)
python experiments\run_e3.py               # E3: escalabilidad, exacto, calidad, rutas (~15 min)
python experiments\export_latex_e2.py      # tablas y figuras de la monografía
cd docs\entrega2; latexmk -pdf main.tex     # monografía de la Entrega 2
```

Los resultados de E3 quedan en `results\E3\` (un CSV por familia, resúmenes, figuras y
`metadatos.json` con la configuración, el commit y el entorno). El detalle de módulos, parámetros
y formatos está en [`docs/manual_tecnico.md`](docs/manual_tecnico.md).

## 24. Interfaz gráfica (OpenGL + Dear ImGui)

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
  (tabla por bus y exportación CSV a `results/`), **Robustez** (prototipo Monte Carlo) e
  **Instancia** (vueltas, ventanas y almuerzos).
* En Linux la ventana necesita OpenGL ≥ 3.3 (`glxinfo | grep "OpenGL version"`). En un servidor
  sin pantalla, las capturas se obtienen con `xvfb-run -a python -m bus_sched gui ... --captura x.png`.
* Prueba que abre la ventana: `BUS_SCHED_GUI=1 python -m pytest tests/test_servicio.py`.

## 25. Entrega final: modelo, búsqueda local y experimentos definitivos

```bash
python -m bus_sched compare --route DEMO --traffic T1 --algs ls,lpt,lsr,lsbl,bnb   # cinco alternativas
python -m bus_sched run --route RTI-01 --alg lsbl --traffic T2 --gantt            # búsqueda local
python -m bus_sched modelo --route DEMO --traffic T2 --alg ls                     # modelo ↔ código
python -m bus_sched simulate --route RTI-01 --alg lsbl --traffic T1 --sigma 0.10 --sigma-dia 0.05
python experiments/run_final.py --piloto        # 14 controles del procedimiento
python experiments/run_final.py                 # E4 (calidad y costo) y E5 (robustez)
python experiments/export_latex_final.py        # tablas y figuras del informe final
python experiments/validacion_final.py          # pruebas por categoría
cd docs/final && latexmk -pdf main.tex          # informe final
```

Resultados en `results/FINAL/`: un CSV por familia (`optimo`, `rutas`, `escalabilidad_bl`, `robustez`),
sus resúmenes, `metadatos.json` (configuración, commit y entorno), `verificacion.json` (controles)
y las figuras `fig_F_*.png`.
