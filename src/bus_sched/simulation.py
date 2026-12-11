"""Robustez de un plan: simulación Monte Carlo de su ejecución.

Un plan se calcula con los tiempos de viaje del perfil de tráfico; en la
operación real cada vuelta dura más o menos. La simulación ejecuta el plan
FIJO (sin reprogramar) muchas veces con tiempos aleatorios y mide cuánto se
deteriora.

Cada bus ejecuta sus vueltas y su almuerzo en el orden planificado:
  inicio_real   = max(inicio_planificado, fin_real_anterior)
                  (un bus no sale antes de su hora; si llega tarde, sale tarde)
  duración_real = p_j(inicio_real) · ε_día · ε_j
      ε_j   ~ LogNormal(−σ²/2, σ)          variación propia de cada vuelta
      ε_día ~ LogNormal(−σ_d²/2, σ_d)       factor común de la réplica (un día
                                            más o menos congestionado para
                                            todas las vueltas: correlación)
  Ambos factores tienen media 1: el ruido no alarga los viajes en promedio.
  El almuerzo (120 min) también se corre si el bus llega tarde.

Métricas por réplica (se informan la media y el percentil 95):
  vueltas_fuera_ventana_pct  vueltas que salen después de d_j
  retraso_medio_min          retraso medio de salida respecto del plan
  retraso_max_min            mayor retraso de salida
  almuerzos_fuera_pct        buses cuyo almuerzo empieza después de b_i
  buses_horas_extra_pct      buses que terminan después de las 22:00
  Lmax_real_h                carga máxima realizada
Las semillas fijas hacen el resultado reproducible.
"""

from __future__ import annotations

import math
import random
import statistics

from .model import Schedule
from .traffic import TrafficProfile

METRICAS = ("vueltas_fuera_ventana_pct", "retraso_medio_min", "retraso_max_min",
            "almuerzos_fuera_pct", "buses_horas_extra_pct", "Lmax_real_h")


def simulate(sch: Schedule, profile: TrafficProfile, sigma: float, reps: int = 200,
             seed: int = 2026, sigma_dia: float = 0.0) -> dict:
    if sigma < 0 or sigma_dia < 0 or reps <= 0:
        raise ValueError("sigma y sigma_dia deben ser >= 0 y reps > 0")
    inst = sch.instance
    rng = random.Random(seed)
    mu, mu_d = -sigma * sigma / 2, -sigma_dia * sigma_dia / 2
    plans = []
    por_bus = sch.by_bus()
    for b in inst.buses:
        items = [(a.start, "J", inst.job(a.job_id)) for a in por_bus.get(b.id, [])]
        items.append((sch.lunches[b.id][0], "L", b))
        items.sort(key=lambda x: (x[0], x[1] == "J"))
        plans.append(items)

    n_jobs = max(1, len(sch.assignments))
    series = {k: [] for k in METRICAS}
    for _ in range(reps):
        dia = math.exp(rng.gauss(mu_d, sigma_dia)) if sigma_dia > 0 else 1.0
        late = overtime = lunch_late = 0
        delays, loads = [], []
        for items in plans:
            t = inst.day_start
            load = 0.0
            for planned, kind, obj in items:
                start = max(planned, t)
                if kind == "L":
                    if start > obj.lunch_d + 1e-6:
                        lunch_late += 1
                    t = start + obj.lunch_dur
                    continue
                delays.append(start - planned)
                if start > obj.d + 1e-6:
                    late += 1
                eps = math.exp(rng.gauss(mu, sigma)) if sigma > 0 else 1.0
                dur = profile.travel_time(start, obj.base) * dia * eps
                load += dur
                t = start + dur
            if t > inst.day_end + 1e-6:
                overtime += 1
            loads.append(load)
        series["vueltas_fuera_ventana_pct"].append(100 * late / n_jobs)
        series["retraso_medio_min"].append(statistics.fmean(delays) if delays else 0.0)
        series["retraso_max_min"].append(max(delays) if delays else 0.0)
        series["almuerzos_fuera_pct"].append(100 * lunch_late / max(1, inst.m))
        series["buses_horas_extra_pct"].append(100 * overtime / max(1, inst.m))
        series["Lmax_real_h"].append(max(loads, default=0.0) / 60)

    out = {"ruta": inst.route, "algoritmo": sch.algorithm, "trafico": sch.traffic,
           "sigma": sigma, "sigma_dia": sigma_dia, "replicas": reps, "semilla": seed}
    for name in METRICAS:
        xs = sorted(series[name])
        out[name] = statistics.fmean(xs)
        out[name + "_p95"] = xs[int(0.95 * (len(xs) - 1))]
    return out
