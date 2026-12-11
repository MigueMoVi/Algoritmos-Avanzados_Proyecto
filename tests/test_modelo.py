"""Correspondencia entre el modelo computacional y la implementación."""
import dataclasses
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from bus_sched.algorithms import solve
from bus_sched.algorithms.bnb import schedule_value
from bus_sched.builder import manual_instance, random_instance
from bus_sched.model import Assignment, Bus, Instance, Job, Schedule
from bus_sched.modelo import MODELO, alteraciones, correspondencia, evaluar_restricciones
from bus_sched.traffic import get_profile

ROOT = Path(__file__).resolve().parents[1]
RESTRICCIONES = ["R1", "R2", "R3", "R4", "R5", "R6", "R7"]


def test_unitario_el_modelo_declara_todos_los_componentes():
    tipos = {c.tipo for c in MODELO}
    assert {"conjunto", "parámetro", "variable", "restricción", "objetivo", "cota"} <= tipos
    assert [c.clave for c in MODELO if c.tipo == "restricción"] == RESTRICCIONES
    assert len({c.clave for c in MODELO}) == len(MODELO)


def test_unitario_las_referencias_al_codigo_existen():
    for c in MODELO:
        assert c.refs, f"{c.clave} no indica dónde se implementa"
        for ref in c.refs:
            mod, _, attr = ref.partition(":")
            obj = importlib.import_module(f"bus_sched.{mod}")
            for parte in attr.split("."):
                obj = getattr(obj, parte)            # falla si el nombre no existe


def test_unitario_los_parametros_y_variables_son_campos_reales():
    campos = {cls: {f.name for f in dataclasses.fields(cls)}
              for cls in (Job, Bus, Instance, Assignment, Schedule)}
    assert {"base", "r", "d"} <= campos[Job]
    assert {"lunch_r", "lunch_d", "lunch_dur"} <= campos[Bus]
    assert {"jobs", "buses", "day_start", "day_end"} <= campos[Instance]
    assert {"bus_id", "start", "end"} <= campos[Assignment]
    assert {"assignments", "unassigned", "lunches"} <= campos[Schedule]


@pytest.mark.parametrize("alg", ["ls", "lpt", "lsr", "lsbl", "bnb"])
@pytest.mark.parametrize("trafico", ["T0", "T1", "T2"])
def test_basico_instancia_manual_satisface_el_modelo(alg, trafico):
    prof = get_profile(trafico)
    sch = solve(manual_instance(), alg, prof)
    rep = correspondencia(sch, prof)
    assert rep["modelo_satisfecho"] and rep["validador_sin_violaciones"]
    assert rep["objetivo"]["coincide_con_schedule_value"]
    assert rep["objetivo"]["L_max_min"] == pytest.approx(schedule_value(sch)[1], abs=1e-3)
    assert rep["todas_las_alteraciones_detectadas"]
    assert [a["restriccion"] for a in rep["alteraciones"]] == RESTRICCIONES


@pytest.mark.parametrize("seed", range(5))
def test_adverso_cada_alteracion_viola_su_restriccion(seed):
    prof = get_profile("T2")
    sch = solve(random_instance(12, 3, seed=seed, route=f"A{seed}"), "lsr", prof)
    for r, _, alterada in alteraciones(sch, prof):
        ev = evaluar_restricciones(alterada, prof)
        assert ev[r]["violaciones"], f"la alteración de {r} no viola {r}"


def test_adverso_modelo_y_validador_coinciden_en_soluciones_invalidas():
    prof = get_profile("T1")
    sch = solve(manual_instance(), "ls", prof)
    sch.unassigned.append(next(iter(sch.assignments)))       # duplicada: viola R1
    assert evaluar_restricciones(sch, prof)["R1"]["violaciones"]
    assert not correspondencia(sch, prof)["validador_sin_violaciones"]


def test_limite_con_vueltas_no_atendidas():
    jobs = [Job(f"J{k}", "R", 120, 480, 480, 480) for k in range(3)]
    inst = Instance("R", "x", jobs, [Bus("R-B1", "R", 600, 660)])
    prof = get_profile("T0")
    rep = correspondencia(solve(inst, "ls", prof), prof)
    assert rep["objetivo"]["U"] == 2 and rep["modelo_satisfecho"]


def test_integracion_comando_modelo(tmp_path):
    out = tmp_path / "m.json"
    r = subprocess.run([sys.executable, "-m", "bus_sched", "modelo", "--route", "DEMO",
                        "--traffic", "T2", "--alg", "ls", "--out", str(out)],
                       capture_output=True, text=True, cwd=ROOT,
                       env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 0, r.stderr
    assert "CORRESPONDENCIA VERIFICADA" in r.stdout and "L_max = 329.0" in r.stdout
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["objetivo"]["L_max_min"] == pytest.approx(329.0, abs=0.05)
