"""Implementación de referencia por fuerza bruta (sólo instancias diminutas).

Enumera TODAS las combinaciones: para cada vuelta (en orden cronológico),
cada bus con cada salida factible de la malla de 1 minuto dentro de la
ventana (BusTimeline.candidate_slots con exhaustive=True), y la opción de no
atenderla. No usa cotas, ni dominancia, ni simetría: sólo descarta ramas
infactibles. Devuelve el óptimo lexicográfico (mínimo de vueltas no atendidas
y, entre ellas, mínimo L_max).

Sirve para validar List Scheduling y LPT (nunca pueden superar al óptimo) y
para comprobar que Ramificación y Poda obtiene exactamente el mismo valor.
Su costo crece como (m · ancho de ventana + 1)^n, por eso se limita a
instancias de pocas vueltas.
"""

from __future__ import annotations

import time

from ..model import BusTimeline, Instance, Schedule
from ..traffic import TrafficProfile
from .bnb import InstanceTooLarge, build_schedule
from .greedy import duration_fn

MAX_JOBS_REF = 6


def brute_force(inst: Instance, profile: TrafficProfile, max_jobs: int = MAX_JOBS_REF,
                step: float = 1.0) -> Schedule:
    if inst.n > max_jobs:
        raise InstanceTooLarge(
            f"La referencia por fuerza bruta admite hasta {max_jobs} vueltas (esta tiene {inst.n})")
    t0 = time.perf_counter()
    jobs = sorted(inst.jobs, key=lambda j: (j.r, j.nominal, j.id))
    durs = [duration_fn(profile, j.base) for j in jobs]
    tls = [BusTimeline(b, inst.day_start, inst.day_end) for b in inst.buses]
    best = {"val": (len(jobs) + 1, 0.0), "plan": None, "hojas": 0}
    plan: list = []

    def rec(k: int, unassigned: int) -> None:
        if k == len(jobs):
            best["hojas"] += 1
            lmax = max((tl.load for tl in tls), default=0.0)
            if (unassigned, lmax) < (best["val"][0], best["val"][1] - 1e-9):
                best["val"], best["plan"] = (unassigned, lmax), list(plan)
            return
        job = jobs[k]
        for i, tl in enumerate(tls):
            for s, e in tl.candidate_slots(job, durs[k], exhaustive=True, step=step):
                tl.insert(s, e, job.id)
                plan.append((i, s, e))
                rec(k + 1, unassigned)
                plan.pop()
                tl.remove(job.id)
        plan.append(None)
        rec(k + 1, unassigned + 1)
        plan.pop()

    rec(0, 0)
    sch = build_schedule(inst, jobs, best["plan"], "FB", profile.name)
    sch.runtime_s = time.perf_counter() - t0
    sch.extra = {"hojas_evaluadas": best["hojas"]}
    return sch
