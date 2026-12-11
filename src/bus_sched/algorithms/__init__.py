"""Interfaz común de algoritmos.

Todos los algoritmos reciben (Instance, TrafficProfile) y devuelven un
Schedule; así comparten lectura de instancias, validador, métricas, formato
CSV y diagramas de Gantt. `solve` es el único punto de entrada que usan la
línea de comandos, los experimentos y las pruebas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..model import Instance, Schedule
from ..traffic import TrafficProfile
from .bnb import MAX_JOBS, InstanceTooLarge, branch_and_bound
from .greedy import list_scheduling, lpt
from .reference import MAX_JOBS_REF, brute_force
from .local_search import local_search, ls_retime_local
from .retime import ls_retime, retime_schedule


@dataclass(frozen=True)
class AlgorithmInfo:
    key: str
    name: str
    kind: str                 # "heurística" | "exacto" | "referencia"
    func: Callable[[Instance, TrafficProfile], Schedule]
    max_jobs: int | None      # None = sin límite
    description: str


def _cpsat(inst: Instance, profile: TrafficProfile) -> Schedule:
    try:
        from .cpsat import cpsat_solve
    except ImportError as exc:  # pragma: no cover - depende de ortools
        raise RuntimeError("CP-SAT requiere el paquete opcional ortools "
                           "(pip install ortools)") from exc
    return cpsat_solve(inst, profile)


ALGORITHMS: dict[str, AlgorithmInfo] = {
    "ls": AlgorithmInfo("ls", "LS", "heurística", list_scheduling, None,
                        "List Scheduling: orden por inicio de ventana, bus factible de menor carga"),
    "lpt": AlgorithmInfo("lpt", "LPT", "heurística", lpt, None,
                         "Longest Processing Time: orden por duración con tráfico, de mayor a menor"),
    "lsr": AlgorithmInfo("lsr", "LS+R", "heurística", ls_retime, None,
                         "LS + reprogramación óptima de salidas por bus (misma asignación, menor carga)"),
    "lsbl": AlgorithmInfo("lsbl", "LS+R+BL", "heurística", ls_retime_local, None,
                          "LS+R + búsqueda local (insertar, expulsar, reubicar, intercambiar vueltas)"),
    "bnb": AlgorithmInfo("bnb", "BnB", "exacto", branch_and_bound, MAX_JOBS,
                         "Ramificación y Poda: óptimo lexicográfico para instancias pequeñas"),
    "fb": AlgorithmInfo("fb", "FB", "referencia", brute_force, MAX_JOBS_REF,
                        "Fuerza bruta: enumeración completa, sólo para verificar (con más de 4 vueltas use --step 5)"),
    "cpsat": AlgorithmInfo("cpsat", "CP-SAT", "referencia", _cpsat, 20,
                           "Modelo CP-SAT (opcional, requiere ortools)"),
}


def solve(inst: Instance, alg: str, profile: TrafficProfile,
          time_limit_s: float | None = None, step: float = 1.0) -> Schedule:
    """Resuelve `inst` con el algoritmo `alg` (clave de ALGORITHMS).

    time_limit_s se aplica a Ramificación y Poda y a la búsqueda local; step
    (malla de salidas retrasadas, en minutos) a todos los métodos que
    reprograman salidas (LS+R, LS+R+BL, Ramificación y Poda, fuerza bruta).
    """
    key = alg.strip().lower()
    if key not in ALGORITHMS:
        raise ValueError(f"Algoritmo desconocido: '{alg}'. Opciones: {', '.join(ALGORITHMS)}")
    if step <= 0:
        raise ValueError("la malla --step debe ser positiva")
    if key == "bnb":
        kw = {"step": step}
        if time_limit_s is not None:
            kw["time_limit_s"] = time_limit_s
        return branch_and_bound(inst, profile, **kw)
    if key == "fb":
        return brute_force(inst, profile, step=step)
    if key == "lsr":
        return ls_retime(inst, profile, step=step)
    if key == "lsbl":
        kw = {"step": step}
        if time_limit_s is not None:
            kw["time_limit_s"] = time_limit_s
        return ls_retime_local(inst, profile, **kw)
    return ALGORITHMS[key].func(inst, profile)


__all__ = ["ALGORITHMS", "AlgorithmInfo", "InstanceTooLarge", "solve",
           "list_scheduling", "lpt", "ls_retime", "retime_schedule",
           "local_search", "ls_retime_local",
           "branch_and_bound", "brute_force"]
