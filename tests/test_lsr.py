"""Pruebas de LS+R (List Scheduling + reprogramación óptima de salidas por bus)."""
import pytest

from bus_sched.algorithms import solve
from bus_sched.algorithms.bnb import branch_and_bound, schedule_value
from bus_sched.algorithms.greedy import list_scheduling
from bus_sched.algorithms.retime import ls_retime, retime_schedule
from bus_sched.builder import manual_instance, random_instance
from bus_sched.model import Instance, Job, make_buses
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

T0, T1, T2 = (get_profile(x) for x in ("T0", "T1", "T2"))


def lmax(s):
    return max(s.bus_loads().values())


@pytest.mark.parametrize("prof", [T0, T1, T2])
def test_basico_lsr_valido_y_con_las_mismas_vueltas_que_ls(prof):
    inst = manual_instance()
    ls, r = list_scheduling(inst, prof), ls_retime(inst, prof)
    assert validate(r, prof) == []
    assert sorted(r.unassigned) == sorted(ls.unassigned)
    for a in r.assignments.values():                      # misma asignación
        assert ls.assignments[a.job_id].bus_id == a.bus_id
    assert lmax(r) <= lmax(ls) + 1e-9


def test_basico_valores_del_ejemplo_manual():
    inst = manual_instance()
    assert lmax(ls_retime(inst, T0)) == pytest.approx(270.0)        # sin tráfico no cambia
    assert lmax(ls_retime(inst, T2)) == pytest.approx(322.1, abs=0.05)  # LS: 329.0


def test_basico_lsr_retrasa_la_vuelta_de_la_punta():
    # En T2, LS hace salir J4 a las 08:00 (103.8 min); LS+R la retrasa y dura menos.
    inst = manual_instance()
    a_ls = list_scheduling(inst, T2).assignments["J4"]
    a_r = ls_retime(inst, T2).assignments["J4"]
    assert a_r.start > a_ls.start and a_r.duration < a_ls.duration


def test_limite_sin_vueltas_y_un_solo_bus():
    empty = Instance("R", "x", [], make_buses("R", 2))
    assert ls_retime(empty, T1).assignments == {}
    one = Instance("R", "x", [Job("J", "R", 90, 480, 510, 495)], make_buses("R", 1))
    s = ls_retime(one, T2)
    assert s.unassigned == [] and validate(s, T2) == []


def test_limite_vueltas_no_atendidas_se_conservan():
    jobs = [Job(f"J{k}", "R", 120, 480, 480, 480) for k in range(3)]
    inst = Instance("R", "x", jobs, make_buses("R", 1))
    assert len(ls_retime(inst, T2).unassigned) == 2


def test_adverso_reprogramar_otro_programa_valido():
    # retime_schedule acepta cualquier programa válido (aquí, el de LPT)
    inst = random_instance(30, 5, seed=3, spread=0.3)
    base = solve(inst, "lpt", T2)
    r = retime_schedule(inst, T2, base)
    assert validate(r, T2) == [] and lmax(r) <= lmax(base) + 1e-9
    assert sorted(r.unassigned) == sorted(base.unassigned)


@pytest.mark.parametrize("prof", [T1, T2])
@pytest.mark.parametrize("seed", range(4))
def test_referencia_lsr_entre_ls_y_el_optimo(prof, seed):
    inst = random_instance(8, 3, seed=seed, spread=0.25)
    ls, r, opt = list_scheduling(inst, prof), ls_retime(inst, prof), branch_and_bound(inst, prof)
    assert schedule_value(opt) <= schedule_value(r) <= schedule_value(ls)
