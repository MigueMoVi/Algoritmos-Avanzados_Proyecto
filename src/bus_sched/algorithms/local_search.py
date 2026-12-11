"""LS+R+BL: búsqueda local sobre la solución de LS+R.

Tercera etapa de la mejora del grupo. LS+R conserva la ASIGNACIÓN de LS y
sólo reprograma las salidas; la brecha que queda frente al óptimo y las
vueltas no atendidas vienen de esa asignación. La búsqueda local la cambia:

    solución inicial: LS+R
    repetir mientras haya una mejora y no se agote el tiempo:
        (A) INSERTAR una vuelta no atendida en algún bus;
        (B) INSERTAR con EXPULSIÓN: la vuelta no atendida entra a un bus del
            que sale una vuelta k, y k se reubica en otro bus;
        (C) REUBICAR una vuelta del bus más cargado en otro bus;
        (D) INTERCAMBIAR una vuelta del bus más cargado con una de otro bus;
        aceptar el primer movimiento que mejora la clave
            (vueltas no atendidas, L_max, suma de cargas al cuadrado).

Cada vez que cambia el conjunto de vueltas de un bus, sus horas de salida se
recalculan de forma ÓPTIMA con el mismo frente de Pareto de Ramificación y
Poda (BusFront): la búsqueda local decide QUÉ hace cada bus y el frente
decide CUÁNDO. Las evaluaciones de un bus se guardan en una caché por
conjunto de vueltas, porque los mismos conjuntos se vuelven a probar.

Propiedades (comprobadas en las pruebas)
    * Nunca empeora a LS+R: parte de ella y sólo acepta mejoras de la clave
      lexicográfica, así que atiende al menos las mismas vueltas y, si atiende
      las mismas, su L_max no es mayor.
    * Toda solución que devuelve es factible: cada bus se programa con el
      frente, que respeta ventanas, jornada, almuerzo y no superposición, y el
      resultado pasa por el validador independiente.
    * Termina: la clave decrece estrictamente en cada movimiento aceptado y
      hay un límite de tiempo (time_limit_s) y de iteraciones.

Supuesto: las vueltas de un bus se programan en orden cronológico de
ventana, la misma condición de Ramificación y Poda, que se cumple en las 35
rutas con T0, T1 y T2.
"""

from __future__ import annotations

import time

from ..model import Assignment, BusTimeline, Instance, Job, Schedule
from ..traffic import TrafficProfile
from .bnb import BusFront, State
from .retime import ls_retime

EPS = 1e-6


class _Evaluador:
    """Programa óptimo de un bus para un conjunto de vueltas, con caché."""

    def __init__(self, inst: Instance, profile: TrafficProfile, step: float):
        self.inst, self.profile, self.step = inst, profile, step
        self.jobs = {j.id: j for j in inst.jobs}
        self.cache: dict[tuple[int, tuple[str, ...]], tuple | None] = {}
        self.evaluaciones = 0

    def orden(self, ids) -> tuple[str, ...]:
        return tuple(sorted(ids, key=lambda j: (self.jobs[j].r, self.jobs[j].d, j)))

    def bus(self, i: int, ids: tuple[str, ...]):
        """(carga, [(id, inicio, fin)]) o None si el conjunto no cabe en el bus i."""
        key = (i, ids)
        if key in self.cache:
            return self.cache[key]
        self.evaluaciones += 1
        front = BusFront(self.inst, i, [State(self.inst.day_start, 0.0, None, None)])
        for k, jid in enumerate(ids):
            job: Job = self.jobs[jid]
            front = front.add(k, job, lambda s, b=job.base: self.profile.travel_time(s, b),
                              self.step)
            if front is None:
                break
        if front is None:
            out = None
        else:
            st = front.best_state()
            out = (st.load, [(ids[k], s, e) for k, s, e in front.plan(st)])
        self.cache[key] = out
        return out


def local_search(inst: Instance, profile: TrafficProfile, base: Schedule | None = None,
                 step: float = 1.0, time_limit_s: float = 20.0,
                 max_iter: int = 100_000) -> Schedule:
    """Búsqueda local sobre `base` (por defecto, LS+R)."""
    t0 = time.perf_counter()
    if base is None:
        base = ls_retime(inst, profile, step)
    ev = _Evaluador(inst, profile, step)
    index = {b.id: k for k, b in enumerate(inst.buses)}
    m = inst.m

    por_bus: list[list] = [[] for _ in range(m)]
    for a in base.assignments.values():
        por_bus[index[a.bus_id]].append(a)
    conj: list[tuple[str, ...]] = []
    carga: list[float] = []
    for i in range(m):
        ids = ev.orden(a.job_id for a in por_bus[i])
        r = ev.bus(i, ids)
        if r is None:                        # orden de la base si no es cronológico
            ids = tuple(a.job_id for a in sorted(por_bus[i], key=lambda a: a.start))
            r = ev.bus(i, ids)
        if r is None:
            raise RuntimeError(f"el bus {inst.buses[i].id} de la solución base no es "
                               "reproducible con el frente de Pareto")
        conj.append(ids)
        carga.append(r[0])
    pendientes = sorted(base.unassigned, key=lambda j: (ev.jobs[j].r, j))

    def clave(cargas, n_pend):
        return (n_pend, round(max(cargas, default=0.0), 6), round(sum(c * c for c in cargas), 3))

    actual = clave(carga, len(pendientes))
    movs = {"insertar": 0, "insertar_con_expulsion": 0, "reubicar": 0, "intercambiar": 0}
    iteraciones, agotado = 0, False

    def tiempo() -> bool:
        nonlocal agotado
        if time.perf_counter() - t0 > time_limit_s:
            agotado = True
        return agotado

    def aplicar(cambios: dict[int, tuple[tuple[str, ...], float]], nuevos_pend) -> bool:
        """Acepta los cambios si mejoran la clave."""
        nonlocal actual, pendientes
        cargas = list(carga)
        for i, (_, c) in cambios.items():
            cargas[i] = c
        k = clave(cargas, len(nuevos_pend))
        if k < actual:
            for i, (ids, c) in cambios.items():
                conj[i], carga[i] = ids, c
            pendientes, actual = nuevos_pend, k
            return True
        return False

    def probar(i: int, ids) -> tuple[tuple[str, ...], float] | None:
        ids = ev.orden(ids)
        r = ev.bus(i, ids)
        return None if r is None else (ids, r[0])

    def movimiento() -> bool:
        # (A) insertar no atendidas en el bus que quede con menor carga
        for j in list(pendientes):
            mejor = None
            for i in sorted(range(m), key=lambda x: (carga[x], x)):
                r = probar(i, conj[i] + (j,))
                if r is not None and (mejor is None or r[1] < mejor[1][1]):
                    mejor = (i, r)
            if mejor is not None:
                if aplicar({mejor[0]: mejor[1]}, [p for p in pendientes if p != j]):
                    movs["insertar"] += 1
                    return True
            if tiempo():
                return False
        # (B) insertar con expulsión: j entra a i, k sale de i y va a otro bus
        for j in list(pendientes):
            for i in sorted(range(m), key=lambda x: (carga[x], x)):
                for k in conj[i]:
                    r1 = probar(i, tuple(x for x in conj[i] if x != k) + (j,))
                    if r1 is None:
                        continue
                    for i2 in sorted(range(m), key=lambda x: (carga[x], x)):
                        if i2 == i:
                            continue
                        r2 = probar(i2, conj[i2] + (k,))
                        if r2 is not None and aplicar({i: r1, i2: r2},
                                                      [p for p in pendientes if p != j]):
                            movs["insertar_con_expulsion"] += 1
                            return True
                    if tiempo():
                        return False
        # (C) reubicar y (D) intercambiar desde los buses más cargados
        lmax = max(carga, default=0.0)
        criticos = [c for c in range(m) if carga[c] >= lmax - EPS]
        otros = sorted(range(m), key=lambda x: (carga[x], x))
        for c in criticos:
            for j in conj[c]:
                sin_j = tuple(x for x in conj[c] if x != j)
                rc = probar(c, sin_j)
                if rc is None:
                    continue
                for i in otros:
                    if i == c:
                        continue
                    r = probar(i, conj[i] + (j,))
                    if r is not None and aplicar({c: rc, i: r}, pendientes):
                        movs["reubicar"] += 1
                        return True
                if tiempo():
                    return False
            for j in conj[c]:
                sin_j = tuple(x for x in conj[c] if x != j)
                for i in otros:
                    if i == c:
                        continue
                    for k in conj[i]:
                        rc = probar(c, sin_j + (k,))
                        if rc is None or rc[1] >= carga[c] - EPS:
                            continue                    # no alivia al bus crítico
                        r = probar(i, tuple(x for x in conj[i] if x != k) + (j,))
                        if r is not None and aplicar({c: rc, i: r}, pendientes):
                            movs["intercambiar"] += 1
                            return True
                    if tiempo():
                        return False
        return False

    while iteraciones < max_iter and not tiempo():
        if not movimiento():
            break
        iteraciones += 1

    sch = Schedule(inst, "LS+R+BL", profile.name)
    for i, ids in enumerate(conj):
        _, plan = ev.bus(i, ids)
        for jid, s, e in plan:
            sch.assignments[jid] = Assignment(jid, inst.buses[i].id, s, e)
    sch.unassigned = sorted(pendientes, key=lambda j: (ev.jobs[j].r, j))
    timelines = [BusTimeline(b, inst.day_start, inst.day_end) for b in inst.buses]
    for a in sch.assignments.values():
        timelines[index[a.bus_id]].insert(a.start, a.end, a.job_id)
    for tl in timelines:
        sch.lunches[tl.bus.id] = tl.finalize_lunch()
    sch.runtime_s = time.perf_counter() - t0
    sch.extra = {"iteraciones": iteraciones, "movimientos": movs,
                 "evaluaciones_bus": ev.evaluaciones, "limite_tiempo_alcanzado": agotado,
                 "inicial": base.algorithm}
    return sch


def ls_retime_local(inst: Instance, profile: TrafficProfile, step: float = 1.0,
                    time_limit_s: float = 20.0) -> Schedule:
    """LS+R+BL: LS, reprogramación óptima y búsqueda local (tiempo total incluido)."""
    t0 = time.perf_counter()
    base = ls_retime(inst, profile, step)
    sch = local_search(inst, profile, base, step, time_limit_s)
    sch.runtime_s = time.perf_counter() - t0
    return sch
