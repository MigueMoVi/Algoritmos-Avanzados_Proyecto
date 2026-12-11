"""Pruebas de LS+R+BL (búsqueda local sobre LS+R)."""
import pytest

from bus_sched.algorithms import solve
from bus_sched.algorithms.bnb import branch_and_bound, schedule_value
from bus_sched.algorithms.local_search import _Evaluador, local_search, ls_retime_local
from bus_sched.algorithms.retime import ls_retime
from bus_sched.builder import manual_instance, random_instance
from bus_sched.model import Instance, Job, make_buses
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

T0, T1, T2 = (get_profile(x) for x in ("T0", "T1", "T2"))
PERFILES = {"T0": T0, "T1": T1, "T2": T2}


def no_peor(a, b, tol=1e-6):
    """True si el valor lexicográfico a no es peor que b."""
    return a[0] < b[0] or (a[0] == b[0] and a[1] <= b[1] + tol)


@pytest.mark.parametrize("nombre", ["T0", "T1", "T2"])
def test_basico_ejemplo_manual_valido_y_no_peor_que_lsr(nombre):
    prof = PERFILES[nombre]
    inst = manual_instance()
    r, bl = ls_retime(inst, prof), ls_retime_local(inst, prof)
    assert validate(bl, prof) == []
    assert no_peor(schedule_value(bl), schedule_value(r))


def test_basico_ejemplo_manual_alcanza_el_optimo_en_t1():
    # LS 291.7, LS+R 284.8, B&B 274.3: la búsqueda local cierra la brecha en T1.
    inst = manual_instance()
    bl, opt = ls_retime_local(inst, T1), branch_and_bound(inst, T1)
    assert schedule_value(bl)[1] == pytest.approx(schedule_value(opt)[1], abs=1e-6)


def test_basico_registra_movimientos_e_iteraciones():
    bl = ls_retime_local(manual_instance(), T2)
    ex = bl.extra
    assert ex["inicial"] == "LS+R" and ex["iteraciones"] == sum(ex["movimientos"].values())
    assert ex["limite_tiempo_alcanzado"] is False


def test_limite_sin_vueltas_un_bus_y_tiempo_cero():
    vacia = Instance("R", "x", [], make_buses("R", 2))
    assert ls_retime_local(vacia, T1).assignments == {}
    una = Instance("R", "x", [Job("J", "R", 90, 480, 510, 495)], make_buses("R", 1))
    s = ls_retime_local(una, T2)
    assert s.unassigned == [] and validate(s, T2) == []
    inst = manual_instance()                       # sin tiempo: devuelve la base, válida
    base = ls_retime(inst, T2)
    s0 = local_search(inst, T2, base, time_limit_s=0.0)
    assert validate(s0, T2) == [] and schedule_value(s0) == schedule_value(base)


def test_limite_vueltas_imposibles_siguen_sin_atender():
    jobs = [Job(f"J{k}", "R", 120, 480, 480, 480) for k in range(3)]   # misma hora, un bus
    inst = Instance("R", "x", jobs, make_buses("R", 1))
    s = ls_retime_local(inst, T2)
    assert len(s.unassigned) == 2 and validate(s, T2) == []


def test_adverso_instancia_saturada_sigue_valida():
    inst = random_instance(40, 4, seed=7, route="SAT")      # 10 vueltas por bus: saturada
    r, bl = ls_retime(inst, T2), ls_retime_local(inst, T2)
    assert r.unassigned                                       # hay vueltas sin atender
    assert validate(bl, T2) == []
    assert no_peor(schedule_value(bl), schedule_value(r))


def test_adverso_recupera_vueltas_con_expulsion():
    # LS deja una vuelta sin atender que cabe si otra cambia de bus.
    jobs = [Job("A", "R", 100, 400, 400, 400), Job("B", "R", 100, 520, 520, 520),
            Job("C", "R", 100, 400, 460, 430)]
    inst = Instance("R", "x", jobs, make_buses("R", 2))
    r, bl = ls_retime(inst, T0), ls_retime_local(inst, T0)
    assert len(bl.unassigned) <= len(r.unassigned)
    assert validate(bl, T0) == []


def test_unitario_evaluador_rechaza_conjuntos_imposibles_y_usa_cache():
    jobs = [Job("A", "R", 120, 480, 480, 480), Job("B", "R", 120, 490, 490, 490)]
    inst = Instance("R", "x", jobs, make_buses("R", 1))
    ev = _Evaluador(inst, T0, 1.0)
    assert ev.bus(0, ev.orden(["A", "B"])) is None           # se superponen
    carga, plan = ev.bus(0, ("A",))
    assert carga == pytest.approx(120) and plan[0][0] == "A"
    antes = ev.evaluaciones
    ev.bus(0, ("A",))
    assert ev.evaluaciones == antes                           # segunda vez: caché


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize("nombre", ["T0", "T1", "T2"])
def test_aleatorio_bl_entre_lsr_y_el_optimo(seed, nombre):
    """Propiedad: óptimo <= LS+R+BL <= LS+R (lexicográfico) y solución válida."""
    prof = PERFILES[nombre]
    inst = random_instance(9, 3, seed=seed, spread=0.3, route=f"R{seed}")
    r = ls_retime(inst, prof)
    bl = solve(inst, "lsbl", prof)
    opt = branch_and_bound(inst, prof)
    assert validate(bl, prof) == []
    assert no_peor(schedule_value(bl), schedule_value(r))
    assert no_peor(schedule_value(opt), schedule_value(bl))


@pytest.mark.parametrize("ruta", ["RTI-01", "RTU-22"])
def test_escala_ruta_real_valida_y_no_peor_que_lsr(ruta):
    from bus_sched.servicio import cargar_ruta
    inst = cargar_ruta(ruta)
    r, bl = ls_retime(inst, T2), ls_retime_local(inst, T2)
    assert validate(bl, T2) == []
    assert no_peor(schedule_value(bl), schedule_value(r))


@pytest.mark.parametrize("seed", range(10))
def test_aleatorio_bl_con_vueltas_cortas(seed):
    """Con vueltas de 30 min la condición cronológica puede fallar: la búsqueda
    local debe seguir devolviendo soluciones válidas y no peores que LS+R."""
    inst = random_instance(12, 3, seed=seed, base=30, spread=0.3, route=f"C{seed}")
    for prof in (T1, T2):
        r, bl = ls_retime(inst, prof), ls_retime_local(inst, prof)
        assert validate(bl, prof) == []
        assert no_peor(schedule_value(bl), schedule_value(r))
