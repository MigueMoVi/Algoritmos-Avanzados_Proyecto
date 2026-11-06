"""Pruebas de Ramificación y Poda (segunda alternativa) y de su equivalencia
con la implementación de referencia por fuerza bruta."""
import pytest

from bus_sched.algorithms import ALGORITHMS, InstanceTooLarge, solve
from bus_sched.algorithms.bnb import (branch_and_bound, chronological_order_safe,
                                      schedule_value)
from bus_sched.algorithms.reference import brute_force
from bus_sched.builder import manual_instance, random_instance
from bus_sched.model import Bus, BusTimeline, Instance, Job, make_buses
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

T0, T1, T2 = (get_profile(x) for x in ("T0", "T1", "T2"))
PROFILES = (T0, T1, T2)


def lmax(s):
    return max(s.bus_loads().values())


def same_value(a, b):
    (ua, la), (ub, lb) = schedule_value(a), schedule_value(b)
    return ua == ub and la == pytest.approx(lb, abs=1e-6)


# ------------------------------------------------------------------ básicos
@pytest.mark.parametrize("prof", PROFILES)
def test_basico_bnb_valido_y_optimo_probado_en_la_instancia_manual(prof):
    s = branch_and_bound(manual_instance(), prof)
    assert validate(s, prof) == []
    assert s.unassigned == []
    assert s.extra["optimo_probado"] and s.extra["orden_cronologico_garantizado"]


def test_basico_valores_optimos_del_ejemplo_manual():
    inst = manual_instance()
    assert lmax(branch_and_bound(inst, T0)) == pytest.approx(270.0)
    assert lmax(branch_and_bound(inst, T1)) == pytest.approx(274.281, abs=1e-3)
    assert lmax(branch_and_bound(inst, T2)) == pytest.approx(311.590, abs=1e-3)


def test_basico_bnb_retrasa_salidas_para_evitar_la_punta():
    # En T2 el óptimo sale a las 08:30 con J4 (fin de su ventana) y a las 07:30 con J3:
    # al retrasarse pasan menos tiempo en la punta de la mañana.
    s = branch_and_bound(manual_instance(), T2)
    assert s.assignments["J4"].start == pytest.approx(510)
    assert s.assignments["J3"].start == pytest.approx(450)


def test_basico_interfaz_comun_mismo_formato_de_salida():
    inst = manual_instance()
    cols = None
    for key in ("ls", "lpt", "bnb"):
        s = solve(inst, key, T1)
        assert s.algorithm == ALGORITHMS[key].name
        rows = s.to_rows()
        assert len(rows) == inst.n
        cols = cols or list(rows[0])
        assert list(rows[0]) == cols            # mismas columnas en el CSV


# ------------------------------------------------------------------- límite
def test_limite_un_solo_bus_y_una_vuelta():
    inst = Instance("R", "x", [Job("J", "R", 90, 600, 630, 615)], make_buses("R", 1))
    for prof in PROFILES:
        s = branch_and_bound(inst, prof)
        assert s.unassigned == [] and validate(s, prof) == []


def test_limite_instancia_sin_vueltas():
    inst = Instance("R", "x", [], make_buses("R", 2))
    s = branch_and_bound(inst, T1)
    assert s.assignments == {} and s.unassigned == [] and validate(s, T1) == []


def test_limite_ventana_de_ancho_cero_y_fin_exacto_de_jornada():
    inst = Instance("R", "x", [Job("J", "R", 120, 1200, 1200, 1200)], make_buses("R", 1))
    s = branch_and_bound(inst, T0)
    assert s.assignments["J"].end == pytest.approx(1320) and validate(s, T0) == []


def test_limite_instancia_demasiado_grande_se_rechaza_con_mensaje():
    inst = random_instance(20, 4, seed=1)
    with pytest.raises(InstanceTooLarge, match="hasta 14 vueltas"):
        branch_and_bound(inst, T1)


def test_limite_tiempo_agotado_devuelve_solucion_valida_sin_probar():
    inst = random_instance(14, 4, seed=0)
    s = branch_and_bound(inst, T1, time_limit_s=0.0)
    assert validate(s, T1) == []
    assert s.extra["timeout"] and not s.extra["optimo_probado"]
    ls = solve(inst, "ls", T1)
    assert schedule_value(s) <= schedule_value(ls)        # nunca peor que la heurística


# ------------------------------------------------------------------ adversos
def test_adverso_bnb_corrige_el_peor_caso_clasico_de_lpt():
    # Graham (m = 2, duraciones 3,3,2,2,2 h): LPT = 7 h; el óptimo es 6 h.
    jobs = [Job(f"J{k}", "R", p * 60, 360, 1320 - p * 60, 360)
            for k, p in enumerate([3, 3, 2, 2, 2])]
    inst = Instance("R", "x", jobs, [Bus(f"R-B{i}", "R", 1200, 1200) for i in (1, 2)])
    s = branch_and_bound(inst, T0)
    assert lmax(s) == pytest.approx(6 * 60) and validate(s, T0) == []
    # ventanas de 14 h: el orden cronológico por bus no está garantizado y se avisa
    assert not s.extra["orden_cronologico_garantizado"] and not s.extra["optimo_probado"]


def test_adverso_ls_deja_una_vuelta_que_el_optimo_atiende():
    # Fragmento real (RTI-01, 12 vueltas repartidas en el día, 3 buses), sin tráfico:
    # LS atiende 11 y B&B atiende las 12 (primer criterio del objetivo).
    from bus_sched.cli import DATA
    from bus_sched.builder import subinstance
    inst = subinstance(Instance.load(DATA / "instances" / "RTI-01.json"), 12, 3, every=9)
    ls, b = solve(inst, "ls", T0), branch_and_bound(inst, T0)
    assert len(ls.unassigned) == 1 and b.unassigned == [] and validate(b, T0) == []


def test_adverso_mas_vueltas_simultaneas_que_buses():
    jobs = [Job(f"J{k}", "R", 120, 480, 480, 480) for k in range(3)]
    inst = Instance("R", "x", jobs, make_buses("R", 1))
    s = branch_and_bound(inst, T2)
    assert len(s.unassigned) == 2 and validate(s, T2) == []


def test_adverso_almuerzo_fijo_obliga_a_no_atender():
    job = Job("J", "R", 120, 700, 700, 700)                   # 11:40–13:40
    inst = Instance("R", "x", [job], [Bus("R-B1", "R", 720, 720)])  # almuerzo fijo 12:00
    s = branch_and_bound(inst, T0)
    assert s.unassigned == ["J"] and validate(s, T0) == []


# --------------------------------------------------------- equivalencia
@pytest.mark.parametrize("prof", PROFILES)
@pytest.mark.parametrize("n,m,seed", [(3, 1, 0), (3, 2, 1), (4, 2, 2), (4, 2, 3),
                                      (5, 2, 4), (5, 2, 5), (5, 3, 6)])
def test_equivalencia_bnb_igual_a_fuerza_bruta(prof, n, m, seed):
    inst = random_instance(n, m, seed=seed, base=150)
    b = branch_and_bound(inst, prof, step=5)
    fb = brute_force(inst, prof, step=5)
    assert validate(b, prof) == [] and validate(fb, prof) == []
    assert same_value(b, fb)


@pytest.mark.parametrize("prof", (T1, T2))
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_equivalencia_malla_de_un_minuto(prof, seed):
    inst = random_instance(3, 2, seed=seed, base=150)
    assert same_value(branch_and_bound(inst, prof), brute_force(inst, prof))


@pytest.mark.parametrize("prof", PROFILES)
@pytest.mark.parametrize("seed", range(4))
def test_equivalencia_bnb_nunca_peor_que_ls_ni_lpt(prof, seed):
    inst = random_instance(9, 3, seed=seed, spread=0.25)
    b = branch_and_bound(inst, prof)
    assert validate(b, prof) == []
    for h in ("ls", "lpt"):
        assert schedule_value(b) <= schedule_value(solve(inst, h, prof))


def test_equivalencia_sin_trafico_y_holgura_la_heuristica_ya_es_optima():
    # Ejemplo manual sin tráfico: LS, LPT y B&B obtienen el mismo valor (270 min).
    inst = manual_instance()
    b = branch_and_bound(inst, T0)
    for h in ("ls", "lpt"):
        assert same_value(b, solve(inst, h, T0))


# ------------------------------------------------- estructuras auxiliares
def test_dominancia_candidatos_subconjunto_de_la_enumeracion_completa():
    inst = manual_instance()
    tl = BusTimeline(inst.buses[0], inst.day_start, inst.day_end)
    for job in inst.jobs:
        dur = (lambda base: (lambda s: T2.travel_time(s, base)))(job.base)
        red = set(tl.candidate_slots(job, dur))
        full = set(tl.candidate_slots(job, dur, exhaustive=True))
        assert red and red <= full
        # ninguna candidata conservada es más tardía y no más corta que otra
        for s1, e1 in red:
            for s2, e2 in red:
                if s2 > s1:
                    assert e2 - s2 < e1 - s1


def test_cota_exacta_no_supera_al_minimo_en_malla_fina():
    for base in (75, 90, 150, 200):
        for r in range(360, 1200, 37):
            d = r + 45
            exact = T2.min_travel_time_exact(base, r, d)
            fine = min(T2.travel_time(r + k * 0.05, base) for k in range(int(45 / 0.05) + 1))
            assert exact <= fine + 1e-9


def test_condicion_de_orden_cronologico():
    assert chronological_order_safe(manual_instance(), T2)
    short = [Job("A", "R", 20, 600, 700, 650), Job("B", "R", 20, 610, 620, 615)]
    assert not chronological_order_safe(Instance("R", "x", short, make_buses("R", 1)), T0)
