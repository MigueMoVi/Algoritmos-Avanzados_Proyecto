"""Ramificación y Poda (Branch and Bound) exacta para instancias pequeñas.

Segunda alternativa de solución del proyecto. Usa las mismas entradas
(Instance + perfil de tráfico), el mismo formato de salida (Schedule) y los
mismos criterios (validador y métricas) que List Scheduling y LPT.

Idea
    Se ramifica sobre la ASIGNACIÓN: las vueltas se recorren en orden
    cronológico de ventana (r_j) y cada una se envía a un bus de la ruta o
    queda sin atender. La HORA DE SALIDA no se ramifica: cada bus guarda un
    frente de Pareto de estados parciales

        (fin de la última vuelta, carga acumulada, almuerzo ya tomado o no)

    que resume todas las formas no dominadas de programar en ese bus las
    vueltas que se le asignaron. Agregar una vuelta a un bus expande su
    frente probando, desde cada estado, (a) salir lo antes posible, (b) tomar
    antes el almuerzo y salir después, y (c) retrasar la salida minuto a
    minuto dentro de la ventana mientras eso acorte el viaje por tráfico.

Reglas de dominancia (no pierden el óptimo)
    * Una salida más tardía y no más corta termina después (FIFO) y suma más
      carga: se descarta.
    * Un estado con fin <= y carga <= que otro (y con el almuerzo resuelto si
      el otro lo tiene) lo domina: se descarta el dominado.
    * El almuerzo, si se toma antes de una vuelta, se ubica en su inicio
      factible más temprano.

Orden cronológico por bus
    Dos vueltas a y b (r_a <= r_b) sólo podrían aparecer invertidas en un bus
    si b cupiera completa antes de la salida más tardía de a
    (r_b + pmin_b <= d_a). Como las vueltas duran más que el ancho de las
    ventanas, esto no ocurre en las 35 rutas del proyecto con T0, T1 ni T2,
    y el orden cronológico no pierde soluciones. La condición se comprueba
    para cada instancia (extra["orden_cronologico_garantizado"]); si falla,
    el resultado se informa como óptimo sólo entre programas cronológicos.

Exactitud
    Con lo anterior, el resultado es el óptimo lexicográfico (máximo de
    vueltas atendidas y, entre ellas, mínimo L_max) para salidas en minutos
    enteros más la salida más temprana exacta. La implementación de
    referencia por fuerza bruta (reference.py) recorre el mismo modelo sin
    dominancia ni cotas y sirve para comprobarlo.

Poda
    * cota superior inicial: la mejor solución entre LS y LPT;
    * cota inferior: LB = max( max_i C_i , (sum_i C_i + sum_{j pendiente}
      pmin_j) / m ), con C_i = menor carga del frente del bus i y pmin_j la
      duración mínima exacta de j dentro de su ventana; se poda si
      (no atendidas, LB) no mejora lexicográficamente a la mejor solución;
    * simetría: entre buses con el mismo frente y la misma ventana de
      almuerzo sólo se prueba el primero.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from ..model import Assignment, BusTimeline, Instance, Job, Schedule
from ..traffic import TrafficProfile
from .greedy import list_scheduling, lpt

MAX_JOBS = 14            # tamaño máximo admitido por el método exacto
EPS = 1e-6


class InstanceTooLarge(ValueError):
    """La instancia excede el tamaño admitido por el método exacto."""


def schedule_value(sch: Schedule) -> tuple[int, float]:
    """Valor lexicográfico de un programa: (vueltas no atendidas, L_max)."""
    loads = sch.bus_loads().values()
    return len(sch.unassigned), (max(loads) if loads else 0.0)


def chronological_order_safe(inst: Instance, profile: TrafficProfile) -> bool:
    """True si ninguna vuelta puede ubicarse completa antes de otra de ventana
    anterior en el mismo bus (condición de orden cronológico por bus)."""
    jobs = sorted(inst.jobs, key=lambda j: (j.r, j.d))
    pmin = {j.id: profile.min_travel_time_exact(j.base, j.r, j.d) for j in jobs}
    for a_i, a in enumerate(jobs):
        for b in jobs[a_i + 1:]:
            if b.r + pmin[b.id] <= a.d + EPS:
                return False
    return True


def build_schedule(inst: Instance, jobs, plan, name: str, traffic: str) -> Schedule:
    """Convierte un plan [(bus, inicio, fin) | None] en un Schedule con almuerzos."""
    sch = Schedule(inst, name, traffic)
    for job, p in zip(jobs, plan):
        if p is None:
            sch.unassigned.append(job.id)
        else:
            i, s, e = p
            sch.assignments[job.id] = Assignment(job.id, inst.buses[i].id, s, e)
    final = [BusTimeline(bus, inst.day_start, inst.day_end) for bus in inst.buses]
    index = {b.id: k for k, b in enumerate(inst.buses)}
    for a in sch.assignments.values():
        final[index[a.bus_id]].insert(a.start, a.end, a.job_id)
    for tl in final:
        sch.lunches[tl.bus.id] = tl.finalize_lunch()
    return sch


# ---------------------------------------------------------------- frentes
@dataclass(frozen=True)
class State:
    """Estado parcial de un bus."""
    end: float                 # fin de la última vuelta (o del almuerzo)
    load: float                # minutos de conducción acumulados
    lunch: float | None        # inicio del almuerzo si ya se tomó
    path: tuple | None         # (path_anterior, (k, inicio, fin)) para reconstruir


class BusFront:
    """Frente de Pareto de estados de un bus."""

    def __init__(self, inst: Instance, bus_index: int, states: list[State]):
        self.inst = inst
        self.i = bus_index
        self.bus = inst.buses[bus_index]
        self.states = states

    # -- almuerzo
    def _lunch_after(self, end: float) -> float | None:
        """Inicio más temprano del almuerzo si se toma después de `end`."""
        b = self.bus
        ls = max(end, b.lunch_r)
        if ls <= b.lunch_d + EPS and ls + b.lunch_dur <= self.inst.day_end + EPS:
            return ls
        return None

    def completable(self, st: State) -> bool:
        return st.lunch is not None or self._lunch_after(st.end) is not None

    def min_load(self) -> float:
        return min(st.load for st in self.states)

    def best_state(self) -> State:
        return min(self.states, key=lambda st: (st.load, st.end))

    def signature(self):
        b = self.bus
        return (b.lunch_r, b.lunch_d, b.lunch_dur,
                tuple(sorted((round(s.end, 6), round(s.load, 6), s.lunch is None)
                             for s in self.states)))

    # -- expansión
    def add(self, k: int, job: Job, ptime, step: float = 1.0) -> "BusFront | None":
        """Nuevo frente al agregar la vuelta k, o None si no cabe."""
        b = self.bus
        cand: list[State] = []
        for st in self.states:
            pres = [st]
            if st.lunch is None:
                ls = self._lunch_after(st.end)
                if ls is not None:
                    pres.append(State(ls + b.lunch_dur, st.load, ls, st.path))
            for pre in pres:
                sb = max(job.r, pre.end)
                if sb > job.d + EPS:
                    continue
                first = math.floor(sb / step + 1e-9) * step + step
                pts = [sb] + [first + q * step
                              for q in range(int((job.d + EPS - first) // step) + 1)]
                best = math.inf
                for s in pts:
                    p = ptime(s)
                    if p >= best - 1e-9:
                        continue                         # salida dominada
                    e = s + p
                    if e > self.inst.day_end + EPS:
                        break                            # FIFO: más tarde, peor
                    nxt = State(e, pre.load + p, pre.lunch, (pre.path, (k, s, e)))
                    if not self.completable(nxt):
                        break                            # el almuerzo ya no cabe
                    best = p
                    cand.append(nxt)
        if not cand:
            return None
        return BusFront(self.inst, self.i, _pareto(cand))

    def plan(self, st: State) -> list[tuple[int, float, float]]:
        out, node = [], st.path
        while node is not None:
            node, item = node
            out.append(item)
        return out[::-1]


def _pareto(states: list[State]) -> list[State]:
    """Elimina estados dominados.

    t domina a s si t.end <= s.end, t.load <= s.load y t ya tomó el almuerzo
    o s todavía no lo tomó (un almuerzo pendiente es una obligación futura).
    """
    states.sort(key=lambda s: (s.end, s.load, s.lunch is None))
    kept: list[State] = []
    best_taken = math.inf      # menor carga entre los conservados con almuerzo tomado
    best_any = math.inf        # menor carga entre todos los conservados
    for s in states:
        taken = s.lunch is not None
        bound = best_taken if taken else best_any
        if s.load >= bound - 1e-9:
            continue
        kept.append(s)
        best_any = min(best_any, s.load)
        if taken:
            best_taken = min(best_taken, s.load)
    return kept


# ---------------------------------------------------------------- B&B
def branch_and_bound(inst: Instance, profile: TrafficProfile, max_jobs: int = MAX_JOBS,
                     time_limit_s: float = 60.0, step: float = 1.0) -> Schedule:
    if inst.n > max_jobs:
        raise InstanceTooLarge(
            f"Ramificación y Poda admite hasta {max_jobs} vueltas por instancia "
            f"(esta tiene {inst.n}); use --alg lsr o --alg lsbl para instancias grandes")
    t0 = time.perf_counter()
    jobs = sorted(inst.jobs, key=lambda j: (j.r, j.nominal, j.id))
    caches = [dict() for _ in jobs]

    def ptime_for(k: int):
        cache, base = caches[k], jobs[k].base

        def f(s: float) -> float:
            v = cache.get(s)
            if v is None:
                v = cache[s] = profile.travel_time(s, base)
            return v
        return f

    ptimes = [ptime_for(k) for k in range(len(jobs))]
    pmin = [profile.min_travel_time_exact(j.base, j.r, j.d) for j in jobs]
    suffix = [0.0] * (len(jobs) + 1)
    for k in range(len(jobs) - 1, -1, -1):
        suffix[k] = suffix[k + 1] + pmin[k]

    # cota superior inicial: mejor heurística (reutiliza LS y LPT)
    incumbent = min((list_scheduling(inst, profile), lpt(inst, profile)), key=schedule_value)
    best_val = schedule_value(incumbent)
    best_fronts: list[BusFront] | None = None
    best_unassigned: list[int] = []

    m = inst.m
    fronts = [BusFront(inst, i, [State(inst.day_start, 0.0, None, None)]) for i in range(m)]
    unassigned: list[int] = []
    stats = {"nodos": 0, "podas_cota": 0, "timeout": False}

    def rec(k: int) -> None:
        nonlocal best_val, best_fronts, best_unassigned
        stats["nodos"] += 1
        if stats["nodos"] % 512 == 0 and time.perf_counter() - t0 > time_limit_s:
            stats["timeout"] = True
        if stats["timeout"]:
            return
        mins = [f.min_load() for f in fronts]
        lb = max(max(mins), (sum(mins) + suffix[k]) / m)
        nu = len(unassigned)
        if (nu, lb) >= (best_val[0], best_val[1] - 1e-9):
            stats["podas_cota"] += 1
            return
        if k == len(jobs):
            best_val = (nu, max(mins))
            best_fronts = list(fronts)
            best_unassigned = list(unassigned)
            return
        options, seen = [], set()
        for i, fr in enumerate(fronts):
            sig = fr.signature()
            if sig in seen:
                continue                                  # bus simétrico
            seen.add(sig)
            nf = fr.add(k, jobs[k], ptimes[k], step)
            if nf is not None:
                options.append((nf.min_load(), i, nf))
        options.sort(key=lambda o: (o[0], o[1]))
        for _, i, nf in options:
            old = fronts[i]
            fronts[i] = nf
            rec(k + 1)
            fronts[i] = old
        if nu + 1 <= best_val[0]:                         # rama "no atender"
            unassigned.append(k)
            rec(k + 1)
            unassigned.pop()

    rec(0)

    if best_fronts is None:            # ninguna rama mejoró a la heurística
        sch = Schedule(inst, "BnB", profile.name)
        sch.assignments = dict(incumbent.assignments)
        sch.unassigned = list(incumbent.unassigned)
        sch.lunches = dict(incumbent.lunches)
        stats["mejor_solucion"] = f"heurística {incumbent.algorithm}"
    else:
        plan: list = [None] * len(jobs)
        for fr in best_fronts:
            for k, s, e in fr.plan(fr.best_state()):
                plan[k] = (fr.i, s, e)
        sch = build_schedule(inst, jobs, plan, "BnB", profile.name)
        stats["mejor_solucion"] = "encontrada por B&B"
    stats["orden_cronologico_garantizado"] = chronological_order_safe(inst, profile)
    stats["optimo_probado"] = (not stats["timeout"]) and stats["orden_cronologico_garantizado"]
    stats["cota_superior_inicial_min"] = round(schedule_value(incumbent)[1], 3)
    sch.runtime_s = time.perf_counter() - t0
    sch.extra = stats
    return sch
