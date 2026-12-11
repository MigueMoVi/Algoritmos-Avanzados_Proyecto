"""Modelo computacional explícito y su correspondencia con el código.

Este módulo escribe el modelo matemático del problema (conjuntos,
parámetros, variables, restricciones y función objetivo) como datos, indica
qué parte del código implementa cada componente y lo COMPRUEBA sobre una
solución concreta:

    * evalúa cada restricción R1–R7 directamente con su fórmula, sin usar el
      validador ni las estructuras internas de los algoritmos;
    * recalcula la función objetivo lex min (U, L_max) y la cota inferior;
    * altera la solución a propósito, una restricción por vez, y verifica que
      tanto la fórmula del modelo como el validador detectan la alteración.

Si las tres comprobaciones coinciden, el modelo, la implementación y el
validador dicen lo mismo sobre la instancia. Se usa con

    python -m bus_sched modelo --route DEMO --traffic T2 --alg ls
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from .algorithms.bnb import schedule_value
from .metrics import lower_bound
from .model import Assignment, Schedule
from .traffic import TrafficProfile
from .validator import validate

TOL = 1e-6


@dataclass(frozen=True)
class Componente:
    clave: str
    tipo: str            # conjunto | parámetro | variable | restricción | objetivo | cota
    simbolo: str
    significado: str
    codigo: str          # dónde se implementa (texto)
    refs: tuple = ()     # referencias exactas "módulo:objeto.atributo" (comprobadas en las pruebas)


MODELO: list[Componente] = [
    Componente("I", "conjunto", "I = {1..m}", "buses de la ruta (máquinas idénticas)",
               "model.Instance.buses, model.Bus", ("model:Instance", "model:Bus")),
    Componente("J", "conjunto", "J = {1..n}", "vueltas de la ruta (trabajos)",
               "model.Instance.jobs, model.Job", ("model:Job",)),
    Componente("pbar", "parámetro", "p̄_j", "duración base de la vuelta j (min)", "model.Job.base", ("model:Job",)),
    Componente("ventana", "parámetro", "[r_j, d_j]", "ventana de inicio de la vuelta j",
               "model.Job.r, model.Job.d", ("model:Job",)),
    Componente("almuerzo", "parámetro", "[a_i, b_i], λ = 120", "ventana de inicio y duración del almuerzo",
               "model.Bus.lunch_r, lunch_d, lunch_dur", ("model:Bus",)),
    Componente("jornada", "parámetro", "[T_ini, T_fin] = [06:00, 22:00]", "jornada de servicio",
               "model.Instance.day_start, day_end", ("model:Instance",)),
    Componente("f", "parámetro", "f(t)", "factor de congestión por franja (T0, T1, T2)",
               "traffic.TrafficProfile.bands, factor_at", ("traffic:TrafficProfile.factor_at",)),
    Componente("p", "parámetro", "p_j(s): ∫_s^{s+p} dt/f(t) = p̄_j", "tiempo de viaje según la hora de salida",
               "traffic.TrafficProfile.travel_time", ("traffic:TrafficProfile.travel_time",)),
    Componente("x", "variable", "x_ij ∈ {0,1}", "la vuelta j se asigna al bus i",
               "model.Assignment.bus_id en Schedule.assignments", ("model:Assignment", "model:Schedule")),
    Componente("u", "variable", "u_j ∈ {0,1}", "la vuelta j no se atiende", "model.Schedule.unassigned", ("model:Schedule",)),
    Componente("s", "variable", "s_j", "hora de salida de la vuelta j", "model.Assignment.start", ("model:Assignment",)),
    Componente("C", "variable", "C_j = s_j + p_j(s_j)", "hora de llegada de la vuelta j", "model.Assignment.end", ("model:Assignment",)),
    Componente("l", "variable", "ℓ_i", "inicio del almuerzo del bus i", "model.Schedule.lunches", ("model:Schedule",)),
    Componente("R1", "restricción", "Σ_i x_ij + u_j = 1", "cada vuelta se asigna una vez o queda sin atender",
               "validator: cobertura (1)", ("validator:validate",)),
    Componente("R2", "restricción", "x_ij = 1 ⇒ ruta(i) = ruta(j)", "un bus sólo atiende vueltas de su ruta",
               "validator: ruta (2)", ("validator:validate",)),
    Componente("R3", "restricción", "r_j ≤ s_j ≤ d_j", "la vuelta sale dentro de su ventana",
               "validator: ventana (3); BusTimeline.find_slot, BusFront.add", ("validator:validate", "model:BusTimeline.find_slot", "algorithms.bnb:BusFront.add")),
    Componente("R4", "restricción", "C_j = s_j + p_j(s_j)", "la duración es la del modelo de tráfico",
               "validator: duración (5); traffic.travel_time", ("validator:validate", "traffic:TrafficProfile.travel_time")),
    Componente("R5", "restricción", "s_j ≥ T_ini, C_j ≤ T_fin", "la vuelta ocurre dentro de la jornada",
               "validator: jornada (4)", ("validator:validate",)),
    Componente("R6", "restricción", "a_i ≤ ℓ_i ≤ b_i, duración λ", "un almuerzo de 2 h por bus en su ventana",
               "validator: almuerzo (6); BusTimeline.finalize_lunch", ("validator:validate", "model:BusTimeline.finalize_lunch")),
    Componente("R7", "restricción", "[s_j, C_j) y [ℓ_i, ℓ_i+λ) disjuntos por bus",
               "un bus no hace dos cosas a la vez", "validator: solapamiento (7); BusTimeline", ("validator:validate", "model:BusTimeline.insert")),
    Componente("L", "objetivo", "L_i = Σ_j x_ij p_j(s_j); L_max = max_i L_i", "carga de conducción por bus",
               "model.Schedule.bus_loads", ("model:Schedule.bus_loads",)),
    Componente("obj", "objetivo", "lex min (U, L_max), U = Σ_j u_j",
               "primero atender más vueltas, luego equilibrar la conducción",
               "algorithms.bnb.schedule_value", ("algorithms.bnb:schedule_value",)),
    Componente("LB", "cota", "L_max ≥ max(max_j p_j^min, Σ_j p_j^min / m)", "cota inferior de L_max",
               "metrics.lower_bound", ("metrics:lower_bound",)),
]


# ---------------------------------------------------------------- restricciones
def evaluar_restricciones(sch: Schedule, profile: TrafficProfile) -> dict[str, dict]:
    """Evalúa R1–R7 con su fórmula. Devuelve, por restricción, cuántas
    comprobaciones se hicieron y cuáles fallaron."""
    inst = sch.instance
    jobs = {j.id: j for j in inst.jobs}
    buses = {b.id: b for b in inst.buses}
    res = {r: {"comprobaciones": 0, "violaciones": []} for r in
           ("R1", "R2", "R3", "R4", "R5", "R6", "R7")}

    def chk(r: str, ok: bool, msg: str) -> None:
        res[r]["comprobaciones"] += 1
        if not ok:
            res[r]["violaciones"].append(msg)

    asignadas = list(sch.assignments)
    for jid in jobs:                                           # R1
        n = asignadas.count(jid) + sch.unassigned.count(jid)
        chk("R1", n == 1, f"{jid}: aparece {n} veces entre x y u")
    for jid in set(asignadas + sch.unassigned) - set(jobs):
        chk("R1", False, f"{jid}: vuelta desconocida")
    for a in sch.assignments.values():
        j = jobs.get(a.job_id)
        if j is None:
            continue
        b = buses.get(a.bus_id)
        chk("R2", b is not None and b.route == j.route, f"{a.job_id}: bus {a.bus_id} ajeno a la ruta")
        chk("R3", j.r - TOL <= a.start <= j.d + TOL, f"{a.job_id}: s={a.start:.1f} ∉ [{j.r}, {j.d}]")
        p = profile.travel_time(a.start, j.base)
        chk("R4", abs(a.end - (a.start + p)) <= 1e-3, f"{a.job_id}: C={a.end:.2f} ≠ s+p={a.start + p:.2f}")
        chk("R5", a.start >= inst.day_start - TOL and a.end <= inst.day_end + TOL,
            f"{a.job_id}: [{a.start:.1f}, {a.end:.1f}] fuera de la jornada")
    for b in inst.buses:                                       # R6
        lun = sch.lunches.get(b.id)
        chk("R6", lun is not None and b.lunch_r - TOL <= lun[0] <= b.lunch_d + TOL
            and abs(lun[1] - lun[0] - b.lunch_dur) <= TOL,
            f"{b.id}: almuerzo {lun} fuera de [{b.lunch_r}, {b.lunch_d}] o sin {b.lunch_dur} min")
    for bid in buses:                                          # R7
        ivs = sorted([(a.start, a.end, a.job_id) for a in sch.assignments.values() if a.bus_id == bid]
                     + ([(*sch.lunches[bid], "ALMUERZO")] if bid in sch.lunches else []))
        for (s1, e1, n1), (s2, e2, n2) in zip(ivs, ivs[1:]):
            chk("R7", s2 >= e1 - TOL, f"{bid}: {n1} y {n2} se superponen")
    return res


def objetivo(sch: Schedule, profile: TrafficProfile) -> dict:
    """Recalcula L_i, L_max, U y la cota inferior a partir de las variables."""
    inst = sch.instance
    cargas = {b.id: 0.0 for b in inst.buses}
    for a in sch.assignments.values():
        cargas[a.bus_id] = cargas.get(a.bus_id, 0.0) + (a.end - a.start)
    U = len(sch.unassigned)
    lmax = max(cargas.values(), default=0.0)
    atendidas = list(sch.assignments)
    return {"U": U, "L_max": lmax, "cargas": cargas,
            "LB": lower_bound(inst, profile, atendidas if U else None),
            "coincide_con_schedule_value": (U, round(lmax, 6)) ==
            (schedule_value(sch)[0], round(schedule_value(sch)[1], 6))}


# ---------------------------------------------------------------- alteraciones
def _copia(sch: Schedule) -> Schedule:
    return copy.deepcopy(sch)


def alteraciones(sch: Schedule, profile: TrafficProfile) -> list[tuple[str, str, Schedule]]:
    """Copias de la solución que violan, cada una, una restricción concreta."""
    inst = sch.instance
    if not sch.assignments:
        return []
    out = []
    a0 = sorted(sch.assignments.values(), key=lambda a: (a.bus_id, a.start))[0]
    j0 = inst.job(a0.job_id)

    s = _copia(sch)
    del s.assignments[a0.job_id]
    out.append(("R1", f"se quita {a0.job_id} sin marcarla como no atendida", s))

    s = _copia(sch)
    s.assignments[a0.job_id] = Assignment(a0.job_id, "OTRA-RUTA-B1", a0.start, a0.end)
    out.append(("R2", f"{a0.job_id} se asigna a un bus de otra ruta", s))

    s = _copia(sch)
    st = j0.d + 10
    s.assignments[a0.job_id] = Assignment(a0.job_id, a0.bus_id, st, st + profile.travel_time(st, j0.base))
    out.append(("R3", f"{a0.job_id} sale 10 min después de d_j", s))

    s = _copia(sch)
    s.assignments[a0.job_id] = Assignment(a0.job_id, a0.bus_id, a0.start, a0.end - 5)
    out.append(("R4", f"{a0.job_id} dura 5 min menos que p_j(s_j)", s))

    s = _copia(sch)
    st = inst.day_start - 30
    s.assignments[a0.job_id] = Assignment(a0.job_id, a0.bus_id, st, st + profile.travel_time(st, j0.base))
    out.append(("R5", f"{a0.job_id} sale 30 min antes de la jornada", s))

    s = _copia(sch)
    b0 = inst.buses[0]
    s.lunches[b0.id] = (b0.lunch_d + 60, b0.lunch_d + 60 + b0.lunch_dur)
    out.append(("R6", f"almuerzo de {b0.id} 60 min después de b_i", s))

    por_bus: dict[str, list[Assignment]] = {}
    for a in sch.assignments.values():
        por_bus.setdefault(a.bus_id, []).append(a)
    con_dos = [v for v in por_bus.values() if len(v) >= 2]
    if con_dos:
        x, y = sorted(con_dos[0], key=lambda a: a.start)[:2]
        s = _copia(sch)
        s.assignments[y.job_id] = Assignment(y.job_id, y.bus_id, x.start, x.start + y.duration)
        out.append(("R7", f"{y.job_id} se superpone con {x.job_id} en {x.bus_id}", s))
    return out


def correspondencia(sch: Schedule, profile: TrafficProfile) -> dict:
    """Resumen completo: restricciones, objetivo, validador y alteraciones."""
    rest = evaluar_restricciones(sch, profile)
    obj = objetivo(sch, profile)
    val = validate(sch, profile)
    alts = []
    for r, desc, s in alteraciones(sch, profile):
        ev = evaluar_restricciones(s, profile)
        alts.append({"restriccion": r, "alteracion": desc,
                     "detectada_por_el_modelo": bool(ev[r]["violaciones"]),
                     "restricciones_del_modelo_violadas": [k for k, v in ev.items() if v["violaciones"]],
                     "detectada_por_el_validador": bool(validate(s, profile))})
    return {
        "instancia": sch.instance.route, "trafico": profile.name, "algoritmo": sch.algorithm,
        "restricciones": {k: {"comprobaciones": v["comprobaciones"],
                              "violaciones": len(v["violaciones"]),
                              "detalle": v["violaciones"][:5]} for k, v in rest.items()},
        "modelo_satisfecho": all(not v["violaciones"] for v in rest.values()),
        "validador_sin_violaciones": not val,
        "objetivo": {"U": obj["U"], "L_max_min": round(obj["L_max"], 3),
                     "LB_min": round(obj["LB"], 3),
                     "cargas_min": {k: round(v, 3) for k, v in obj["cargas"].items()},
                     "coincide_con_schedule_value": obj["coincide_con_schedule_value"]},
        "alteraciones": alts,
        "todas_las_alteraciones_detectadas": all(a["detectada_por_el_modelo"] and
                                                 a["detectada_por_el_validador"] for a in alts),
    }
