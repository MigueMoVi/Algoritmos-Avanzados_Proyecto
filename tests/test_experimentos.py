"""Pruebas del procedimiento experimental (experiments/run_e3.py):
la medición registra todas las métricas, la firma es reproducible y los
controles del piloto detectan resultados no reproducibles o inválidos."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest

from bus_sched.builder import manual_instance, random_instance
from bus_sched.traffic import get_profile

SPEC = importlib.util.spec_from_file_location(
    "run_e3", Path(__file__).resolve().parents[1] / "experiments" / "run_e3.py")
E3 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(E3)
T2 = get_profile("T2")


def test_integracion_medicion_registra_todas_las_metricas():
    r = E3.measure(manual_instance(), "ls", T2, reps=2)
    for key in ("atendidas", "Lmax_min", "cota_min", "brecha_pct", "tiempo_ms_mediana",
                "memoria_pico_kib", "evals_p", "violaciones", "firma"):
        assert key in r
    assert r["atendidas"] == 8 and r["violaciones"] == 0
    assert r["Lmax_min"] == pytest.approx(329.0, abs=0.05)
    assert r["evals_p"] > 0 and r["memoria_pico_kib"] > 0


def test_integracion_contador_de_operacion_dominante():
    counting = E3.CountingProfile(T2)
    assert counting.travel_time(400, 90) == T2.travel_time(400, 90)
    assert counting.calls == 1 and counting.name == "T2"


def test_integracion_firma_reproducible_y_sensible_al_programa():
    inst = random_instance(30, 6, seed=4, spread=0.3)
    a = E3.measure(inst, "lsr", T2, reps=1)["firma"]
    b = E3.measure(inst, "lsr", T2, reps=1)["firma"]
    c = E3.measure(inst, "lpt", T2, reps=1)["firma"]
    assert a == b and a != c


def test_integracion_controles_del_piloto():
    inst = random_instance(20, 4, seed=1)
    rows = [{"familia": "calidad", "instancia": inst.route, "trafico": "T2",
             **E3.measure(inst, alg, T2, reps=1)} for alg in ("ls", "lsr")]
    df = pd.DataFrame(rows)
    assert all(c["ok"] for c in E3.pilot_checks({"calidad": df}, {"calidad": df.copy()}))
    altered = df.copy()
    altered.loc[0, "firma"] = "distinta"                     # resultado no reproducible
    checks = E3.pilot_checks({"calidad": df}, {"calidad": altered})
    assert not all(c["ok"] for c in checks)


def test_integracion_pendiente_loglog():
    df = pd.DataFrame({"n": [10, 20, 40, 80], "t": [1.0, 4.0, 16.0, 64.0]})
    assert E3.fit_slope(df, "t") == pytest.approx(2.0)
