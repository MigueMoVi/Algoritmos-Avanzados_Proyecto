"""Pruebas de escala: instancias grandes y las 35 rutas reales completas.

Se ejecutan con el resto de la batería; para omitirlas:
    python -m pytest -m "not escala"
"""
from pathlib import Path

import pytest

from bus_sched.algorithms import solve
from bus_sched.algorithms.bnb import schedule_value
from bus_sched.builder import random_instance
from bus_sched.model import Instance
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

ROUTES = sorted((Path(__file__).resolve().parents[1] / "data" / "instances").glob("RT*.json"))
T1 = get_profile("T1")


def test_escala_hay_35_rutas_reales():
    assert len(ROUTES) == 35


@pytest.mark.parametrize("alg", ["ls", "lpt", "lsr"])
def test_escala_instancia_sintetica_grande(alg):
    inst = random_instance(1500, 220, seed=7, spread=0.3)
    s = solve(inst, alg, T1)
    assert validate(s, T1) == []
    assert len(s.assignments) + len(s.unassigned) == 1500
    assert s.runtime_s < 60


def test_escala_35_rutas_reales_ls_y_lsr():
    total_ls = total_lsr = 0
    for path in ROUTES:
        inst = Instance.load(path)
        ls, r = solve(inst, "ls", T1), solve(inst, "lsr", T1)
        assert validate(ls, T1) == [] and validate(r, T1) == [], inst.route
        assert sorted(r.unassigned) == sorted(ls.unassigned)
        assert schedule_value(r)[1] <= schedule_value(ls)[1] + 1e-9
        total_ls += len(ls.unassigned)
        total_lsr += len(r.unassigned)
    assert total_ls == total_lsr == 155          # valor del experimento E1 (T1)
