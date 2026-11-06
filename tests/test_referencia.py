"""Pruebas de los prototipos opcionales: CP-SAT (requiere ortools) y la
simulación de robustez. No forman parte de las alternativas evaluadas."""
import pytest

from bus_sched.algorithms import branch_and_bound, list_scheduling
from bus_sched.builder import manual_instance
from bus_sched.simulation import simulate
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

T1, T2 = get_profile("T1"), get_profile("T2")


def lmax(s):
    return max(s.bus_loads().values())


def test_cpsat_valido_y_coherente_con_bnb():
    pytest.importorskip("ortools")
    from bus_sched.algorithms.cpsat import cpsat_solve
    inst = manual_instance()
    c = cpsat_solve(inst, T2, time_limit_s=20)
    assert validate(c, T2) == [] and c.extra["status"] == "OPTIMAL"
    # CP-SAT usa salidas en minutos enteros (subconjunto del espacio del B&B):
    # el óptimo del B&B nunca puede ser peor que la solución de CP-SAT.
    assert lmax(branch_and_bound(inst, T2)) <= lmax(c) + 1e-6


def test_simulacion_sin_ruido_reproduce_el_plan():
    s = list_scheduling(manual_instance(), T1)
    r = simulate(s, T1, sigma=0.0, reps=3)
    assert r["vueltas_fuera_ventana_pct"] == 0 and r["retraso_medio_min"] == pytest.approx(0.0)
