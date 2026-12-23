# Bitácora individual de aprendizaje — Huacani de la Cruz, Dany (081561)

Necesidades asignadas en el plan: **N5, N6** (ver `docs/plan_aprendizaje.md`).

Registrar **una fila por sesión de trabajo**, en el momento en que ocurre. La rúbrica evalúa
esta evidencia de forma individual (AG-C06.01 y AG-C06.02).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-10-02 | aprender las garantías teóricas de LS y LPT | revisión de Graham y Pinedo y prueba de un caso desfavorable de LPT. |  | LS y LPT tienen garantías de aproximación en máquinas paralelas idénticas | análisis y comparación de LS y LPT; algorithms/greedy.py y pruebas de LPT | analizar su desempeño con ventanas y tráfico | — |
| 2026-10-02 | aprender las garantías teóricas de LS y LPT | revisión de Graham y Pinedo y prueba de un caso desfavorable de LPT. |  | LS y LPT tienen garantías de aproximación en máquinas paralelas idénticas | análisis y comparación de LS y LPT; model.py | analizar su desempeño con ventanas y tráfico | — |

## Reflexión al cierre de la entrega

* ¿Qué sabía antes y qué sé ahora?
* ¿Qué fuente me resultó más confiable y por qué?
* ¿Qué necesito aprender para la siguiente entrega?

---

## Entrega 2 (segundo periodo)

Necesidades del plan para esta entrega: ver `docs/plan_aprendizaje.md` (N9–N14).

| Fecha | Necesidad | Actividad realizada | Fuente consultada | Qué aprendí | Cómo lo apliqué (archivo/commit) | Dificultad y solución | Horas |
|---|---|---|---|---|---|---|---|
| 2026-10-23 | Aprender a verificar un método exacto (Ramificación y Poda) contra una implementación de fuerza bruta independiente. | Implementación de la enumeración completa de asignaciones y salidas, y comparación automática con B&B en instancias pequeñas con los tres perfiles de tráfico. | Land y Doig (1960); Brucker (2007), Scheduling algorithms. | Una referencia independiente detecta errores de poda o de dominancia: si B&B descarta una solución óptima, los dos valores difieren. | Equivalencia B&B = fuerza bruta en 90 de 90 casos (experimento E2) y en las pruebas automáticas; Módulo algorithms/reference, prueba tests/test_bnb y results/E2_equivalencia.csv. | La fuerza bruta solo alcanza unas 6 vueltas; para instancias mayores no hay una referencia exacta independiente. | — |
| 2026-11-05 | Aprender a organizar las pruebas por categorías con marcadores de pytest y a usar instancias aleatorias con semilla fija. | Estudio de markers y parametrize de pytest; asignación automática de categorías según el nombre de la prueba; 20 semillas fijas para comprobar propiedades. | Documentación oficial de pytest (markers, parametrize, fixtures). | Las propiedades sobre instancias aleatorias con semilla encuentran errores que los casos escritos a mano no cubren, y se pueden repetir exactamente. | Batería organizada en 9 categorías; detectó que el validador fallaba con un bus ajeno a la ruta, que se corrigió; tests/conftest y tests/test_aleatorias; python -m pytest -m aleatorio (155 pruebas). | Añadir pruebas de robustez cuando se implemente el experimento de simulación. | — |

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
| 2026-12-10 | N17 | Revisión del modelo y del validador; diseño de una alteración que viola cada restricción y de pruebas que comprueban que las referencias al código existen. | Formulación del proyecto (informe §5 y §6); documentación de pytest. | Una comprobación solo es útil si puede fallar: cada restricción se prueba con una solución alterada que la viola. | `src/bus_sched/modelo.py`, `tests/test_modelo.py` (commit 2a539e8); comando `modelo`: 51 comprobaciones y 7/7 alteraciones detectadas. | La tabla modelo–código podía desactualizarse; el modelo se declara como datos y una prueba verifica las referencias. | — |

### Reflexión al cierre del proyecto

* ¿Qué parte del sistema puedo explicar y defender por mi cuenta?
* ¿Qué aprendí en el semestre que no sabía al empezar?
* ¿Qué haría distinto en un proyecto similar?
