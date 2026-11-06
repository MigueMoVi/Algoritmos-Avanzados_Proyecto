"""LS+R: List Scheduling seguido de reprogramación óptima de salidas por bus.

Mejora propuesta a partir de los resultados del experimento E2: LS pierde
calidad con tráfico porque siempre sale lo antes posible. LS+R conserva la
ASIGNACIÓN de LS (qué vueltas hace cada bus y en qué orden) y vuelve a
calcular las HORAS DE SALIDA de cada bus de forma exacta, con el mismo
frente de Pareto que usa Ramificación y Poda (BusFront):

    1. resolver con LS;
    2. para cada bus, recorrer sus vueltas en orden y expandir el frente de
       estados (fin, carga, almuerzo) probando la salida más temprana, la
       salida después del almuerzo y los retrasos que acortan el viaje;
    3. quedarse con el estado de menor carga y reconstruir las salidas.

Propiedades
    * Atiende exactamente las mismas vueltas que LS (la asignación no cambia).
    * La carga de cada bus no aumenta: el programa de LS es uno de los
      programas posibles para esa secuencia y el frente conserva uno que lo
      domina. Por eso L_max(LS+R) <= L_max(LS).
    * Si en algún bus el frente quedara vacío (no ocurre en las instancias del
      proyecto), ese bus conserva las salidas de LS.

Costo: O(LS) + sum_i O(k_i · |F| · w), con k_i vueltas del bus i, |F| el
tamaño del frente y w <= 61 salidas por ventana; en la práctica decenas de
milisegundos por ruta.
"""

from __future__ import annotations

import time

from ..model import Assignment, BusTimeline, Instance, Schedule
from ..traffic import TrafficProfile
from .bnb import BusFront, State
from .greedy import list_scheduling


def retime_schedule(inst: Instance, profile: TrafficProfile, base: Schedule,
                    name: str | None = None, step: float = 1.0) -> Schedule:
    """Reprograma las salidas de `base` bus por bus sin cambiar la asignación."""
    t0 = time.perf_counter()
    jobs = {j.id: j for j in inst.jobs}
    sch = Schedule(inst, name or f"{base.algorithm}+R", profile.name)
    sch.unassigned = list(base.unassigned)
    kept = 0
    for i, bus in enumerate(inst.buses):
        seq = sorted((a for a in base.assignments.values() if a.bus_id == bus.id),
                     key=lambda a: a.start)
        front = BusFront(inst, i, [State(inst.day_start, 0.0, None, None)])
        for k, a in enumerate(seq):
            job = jobs[a.job_id]
            front = front.add(k, job, lambda s, b=job.base: profile.travel_time(s, b), step)
            if front is None:
                break
        if front is None:                    # respaldo: conservar las salidas de LS
            kept += 1
            for a in seq:
                sch.assignments[a.job_id] = a
            continue
        for k, s, e in front.plan(front.best_state()):
            sch.assignments[seq[k].job_id] = Assignment(seq[k].job_id, bus.id, s, e)
    final = [BusTimeline(b, inst.day_start, inst.day_end) for b in inst.buses]
    index = {b.id: k for k, b in enumerate(inst.buses)}
    for a in sch.assignments.values():
        final[index[a.bus_id]].insert(a.start, a.end, a.job_id)
    for tl in final:
        sch.lunches[tl.bus.id] = tl.finalize_lunch()
    sch.extra = {"buses_sin_reprogramar": kept}
    sch.runtime_s = time.perf_counter() - t0
    return sch


def ls_retime(inst: Instance, profile: TrafficProfile, step: float = 1.0) -> Schedule:
    """LS+R: List Scheduling + reprogramación óptima de salidas por bus."""
    t0 = time.perf_counter()
    base = list_scheduling(inst, profile)
    sch = retime_schedule(inst, profile, base, "LS+R", step)
    sch.runtime_s = time.perf_counter() - t0          # incluye LS
    return sch
