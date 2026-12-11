"""Simulación Monte Carlo de la ejecución de un plan (robustez)."""
import pytest

from bus_sched.algorithms import solve
from bus_sched.builder import manual_instance
from bus_sched.servicio import cargar_ruta
from bus_sched.simulation import METRICAS, simulate
from bus_sched.traffic import get_profile

T1, T2 = get_profile("T1"), get_profile("T2")


def test_basico_sin_ruido_reproduce_el_plan_exactamente():
    s = solve(manual_instance(), "lsr", T2)
    r = simulate(s, T2, sigma=0.0, reps=5)
    for k in ("vueltas_fuera_ventana_pct", "retraso_medio_min", "retraso_max_min",
              "almuerzos_fuera_pct", "buses_horas_extra_pct"):
        assert r[k] == pytest.approx(0.0) and r[k + "_p95"] == pytest.approx(0.0)
    assert r["Lmax_real_h"] * 60 == pytest.approx(max(s.bus_loads().values()))


def test_basico_reproducible_con_la_misma_semilla():
    s = solve(manual_instance(), "ls", T1)
    assert simulate(s, T1, 0.1, 50, seed=7) == simulate(s, T1, 0.1, 50, seed=7)
    assert simulate(s, T1, 0.1, 50, seed=7) != simulate(s, T1, 0.1, 50, seed=8)


def test_basico_informa_todas_las_metricas():
    r = simulate(solve(manual_instance(), "ls", T1), T1, 0.1, 10)
    for k in METRICAS:
        assert k in r and k + "_p95" in r
    assert r["sigma_dia"] == 0.0 and r["semilla"] == 2026


@pytest.mark.parametrize("sigma, reps, sigma_dia", [(-0.1, 10, 0.0), (0.1, 0, 0.0), (0.1, 10, -1.0)])
def test_adverso_parametros_invalidos(sigma, reps, sigma_dia):
    with pytest.raises(ValueError):
        simulate(solve(manual_instance(), "ls", T1), T1, sigma, reps, sigma_dia=sigma_dia)


def test_limite_mas_variabilidad_mas_retrasos():
    s = solve(cargar_ruta("RTI-01"), "ls", T1)
    bajo = simulate(s, T1, 0.02, 100)
    alto = simulate(s, T1, 0.20, 100)
    assert alto["retraso_medio_min"] > bajo["retraso_medio_min"]
    assert alto["vueltas_fuera_ventana_pct"] >= bajo["vueltas_fuera_ventana_pct"]


def test_limite_el_factor_del_dia_aumenta_la_dispersion_de_la_carga():
    s = solve(cargar_ruta("RTI-01"), "ls", T1)
    ind = simulate(s, T1, 0.05, 300)
    cor = simulate(s, T1, 0.05, 300, sigma_dia=0.10)
    assert cor["Lmax_real_h_p95"] > ind["Lmax_real_h_p95"]
