"""Instancias aleatorias reproducibles (semillas fijas).

Para cada semilla se genera una instancia con la política de ventanas del
proyecto y duraciones base variables, y se comprueban propiedades que deben
cumplirse SIEMPRE, sin conocer de antemano la solución:

* toda solución pasa el validador independiente;
* cada vuelta queda asignada una sola vez o como no atendida;
* el resultado es determinista (misma semilla -> mismo programa);
* LS+R atiende las mismas vueltas que LS sin aumentar L_max;
* si se atienden todas las vueltas, la cota inferior no supera L_max;
* en instancias pequeñas, B&B nunca es peor que las heurísticas y coincide
  con la fuerza bruta;
* el modelo de tráfico es FIFO y la duración mínima exacta es una cota válida.
"""
import random

import pytest

from bus_sched.algorithms import solve
from bus_sched.algorithms.bnb import schedule_value
from bus_sched.algorithms.reference import brute_force
from bus_sched.builder import random_instance
from bus_sched.metrics import lower_bound
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

PROFILES = [get_profile(x) for x in ("T0", "T1", "T2")]
SEEDS = range(20)


def case(seed):
    rng = random.Random(1000 + seed)
    n, m = rng.randint(5, 40), rng.randint(1, 6)
    return random_instance(n, m, seed=seed, spread=0.3, route=f"ALE{seed:02d}")


def signature(s):
    return sorted((a.job_id, a.bus_id, round(a.start, 6)) for a in s.assignments.values())


@pytest.mark.parametrize("prof", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("seed", SEEDS)
def test_aleatorio_soluciones_validas_completas_y_deterministas(seed, prof):
    inst = case(seed)
    for alg in ("ls", "lpt", "lsr"):
        s = solve(inst, alg, prof)
        assert validate(s, prof) == [], (alg, seed)
        assert len(s.assignments) + len(s.unassigned) == inst.n
        assert signature(s) == signature(solve(inst, alg, prof))      # determinista


@pytest.mark.parametrize("prof", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("seed", SEEDS)
def test_aleatorio_lsr_no_empeora_a_ls_y_cota_valida(seed, prof):
    inst = case(seed)
    ls, r = solve(inst, "ls", prof), solve(inst, "lsr", prof)
    assert sorted(r.unassigned) == sorted(ls.unassigned)
    assert schedule_value(r)[1] <= schedule_value(ls)[1] + 1e-9
    if not ls.unassigned:
        assert lower_bound(inst, prof) <= schedule_value(ls)[1] + 1e-9


@pytest.mark.parametrize("prof", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("seed", range(6))
def test_aleatorio_bnb_optimo_frente_a_heuristicas(seed, prof):
    inst = random_instance(8, 3, seed=100 + seed, spread=0.3)
    b = solve(inst, "bnb", prof)
    assert validate(b, prof) == [] and b.extra["optimo_probado"]
    for alg in ("ls", "lpt", "lsr"):
        assert schedule_value(b) <= schedule_value(solve(inst, alg, prof))


@pytest.mark.parametrize("prof", PROFILES, ids=lambda p: p.name)
@pytest.mark.parametrize("seed", range(4))
def test_aleatorio_bnb_igual_a_fuerza_bruta(seed, prof):
    inst = random_instance(4, 2, seed=200 + seed, base=140, spread=0.2)
    b, f = solve(inst, "bnb", prof, step=5), brute_force(inst, prof, step=5)
    (ub, lb_), (uf, lf) = schedule_value(b), schedule_value(f)
    assert ub == uf and lb_ == pytest.approx(lf, abs=1e-6)


@pytest.mark.parametrize("seed", range(5))
def test_aleatorio_trafico_fifo_y_cota_exacta(seed):
    rng = random.Random(seed)
    for prof in PROFILES[1:]:
        for _ in range(200):
            base = rng.uniform(60, 220)
            s1 = rng.uniform(360, 1200)
            s2 = s1 + rng.uniform(0, 60)
            assert s1 + prof.travel_time(s1, base) <= s2 + prof.travel_time(s2, base) + 1e-9
            pmin = prof.min_travel_time_exact(base, s1, s2)
            assert pmin <= min(prof.travel_time(s1, base), prof.travel_time(s2, base)) + 1e-9
