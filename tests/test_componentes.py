"""Pruebas por componente: validador (cada restricción por separado),
métricas y cota inferior, generador de instancias."""
import dataclasses

import pytest

from bus_sched.algorithms import solve
from bus_sched.builder import manual_instance, random_instance
from bus_sched.metrics import compute_metrics, lower_bound
from bus_sched.traffic import get_profile
from bus_sched.validator import validate

T0, T2 = get_profile("T0"), get_profile("T2")


def base_schedule():
    inst = manual_instance()
    return inst, solve(inst, "ls", T2)


def shift(a, delta):
    return dataclasses.replace(a, start=a.start + delta, end=a.end + delta)


# ------------------------------------------------- validador, restricción por restricción
def test_basico_programa_correcto_sin_violaciones():
    _, s = base_schedule()
    assert validate(s, T2) == []


def test_adverso_validador_cobertura_vuelta_omitida_y_duplicada():
    _, s = base_schedule()
    del s.assignments["J1"]
    assert any("sin tratar" in e for e in validate(s, T2))
    _, s = base_schedule()
    s.unassigned.append("J2")
    assert any("duplicados" in e for e in validate(s, T2))


def test_adverso_validador_bus_de_otra_ruta():
    _, s = base_schedule()
    s.assignments["J1"] = dataclasses.replace(s.assignments["J1"], bus_id="OTRA-B1")
    assert any("no pertenece a la ruta" in e for e in validate(s, T2))


def test_adverso_validador_salida_fuera_de_ventana():
    _, s = base_schedule()
    s.assignments["J1"] = shift(s.assignments["J1"], -20)          # antes de r
    assert any("fuera de ventana" in e for e in validate(s, T2))


def test_adverso_validador_fuera_de_jornada():
    _, s = base_schedule()
    a = s.assignments["J8"]
    s.assignments["J8"] = dataclasses.replace(a, end=1330)          # después de 22:00
    assert any("fuera de jornada" in e for e in validate(s, T2))


def test_adverso_validador_duracion_incoherente_con_el_trafico():
    _, s = base_schedule()
    a = s.assignments["J3"]
    s.assignments["J3"] = dataclasses.replace(a, end=a.end - 5)
    assert any("esperada" in e for e in validate(s, T2))


def test_adverso_validador_almuerzo_ausente_fuera_de_ventana_o_corto():
    inst, s = base_schedule()
    bus = inst.buses[0].id
    ls, le = s.lunches[bus]
    del s.lunches[bus]
    assert any("sin almuerzo" in e for e in validate(s, T2))
    s.lunches[bus] = (ls + 120, le + 120)
    assert any("almuerzo" in e and "fuera de ventana" in e for e in validate(s, T2))
    s.lunches[bus] = (ls, ls + 60)
    assert any("debe ser" in e for e in validate(s, T2))


def test_adverso_validador_solapamiento_en_un_bus():
    _, s = base_schedule()
    by = s.by_bus()
    bus, items = next((b, it) for b, it in by.items() if len(it) >= 2)
    a, b = items[0], items[1]
    s.assignments[b.job_id] = dataclasses.replace(b, start=a.start + 10, end=a.start + 10 + b.duration)
    assert any("solapamiento" in e for e in validate(s, T2))


# ------------------------------------------------- métricas
def test_basico_metricas_del_ejemplo_manual():
    inst, s = base_schedule()
    m = compute_metrics(s, T2)
    assert m["Lmax_h"] * 60 == pytest.approx(329.0, abs=0.05)
    assert m["desbalance_h"] * 60 == pytest.approx(110.0, abs=0.05)
    assert m["asignados"] == 8 and m["no_asignados"] == 0
    assert m["cota_inferior_h"] * 60 == pytest.approx(lower_bound(inst, T2))
    assert m["gap_vs_cota_pct"] >= 0


def test_limite_cota_inferior_sin_trafico():
    inst = manual_instance()                       # 8 vueltas de 90 min, 3 buses
    assert lower_bound(inst, T0) == pytest.approx(max(90, 8 * 90 / 3))


def test_limite_cota_sobre_vueltas_atendidas_no_da_brecha_negativa():
    inst = random_instance(40, 2, seed=5)          # muy saturada: quedan vueltas sin atender
    s = solve(inst, "ls", T2)
    assert s.unassigned
    assert compute_metrics(s, T2)["gap_vs_cota_pct"] >= -1e-9


# ------------------------------------------------- generador
def test_basico_generador_reproducible_por_semilla():
    a = random_instance(20, 4, seed=11, spread=0.2).to_dict()
    b = random_instance(20, 4, seed=11, spread=0.2).to_dict()
    c = random_instance(20, 4, seed=12, spread=0.2).to_dict()
    assert a == b and a != c
