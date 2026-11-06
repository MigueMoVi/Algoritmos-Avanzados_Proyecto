"""Manejo de entradas inválidas: instancias JSON, perfiles de tráfico y horas."""
import json

import pytest

from bus_sched.model import Instance, InstanceError
from bus_sched.timeutil import hhmm_to_min
from bus_sched.traffic import get_profile


def base_dict():
    return {
        "route": "MINI", "company": "Ejemplo",
        "buses": [{"id": "B1", "lunch_r": "10:30", "lunch_d": "11:30", "lunch_min": 120}],
        "jobs": [{"id": "J1", "base_min": 90, "r": "06:00", "d": "06:30"}],
    }


def problems(d):
    with pytest.raises(InstanceError) as exc:
        Instance.from_dict(d)
    return " | ".join(exc.value.problems)


def test_instancia_minima_valida():
    inst = Instance.from_dict(base_dict())
    assert inst.n == 1 and inst.m == 1 and inst.jobs[0].nominal == 360


@pytest.mark.parametrize("key", ["route", "buses", "jobs"])
def test_falta_campo_obligatorio(key):
    d = base_dict()
    del d[key]
    assert f"falta el campo '{key}'" in problems(d)


def test_campo_faltante_en_una_vuelta():
    d = base_dict()
    del d["jobs"][0]["base_min"]
    assert "vuelta #1: falta el campo 'base_min'" in problems(d)


@pytest.mark.parametrize("value", ["8h", "25:00", "07:75", "", "abc"])
def test_hora_mal_escrita(value):
    d = base_dict()
    d["jobs"][0]["r"] = value
    p = problems(d)
    assert "vuelta J1.r" in p or "el campo 'r' está vacío" in p


@pytest.mark.parametrize("value", ["noventa", None, "nan"])
def test_duracion_no_numerica(value):
    d = base_dict()
    d["jobs"][0]["base_min"] = value
    assert "base_min" in problems(d)


def test_duracion_no_positiva_y_ventana_invertida():
    d = base_dict()
    d["jobs"][0].update(base_min=-5, r="07:00", d="06:00")
    p = problems(d)
    assert "duración base no positiva" in p and "ventana inválida" in p


def test_vuelta_que_no_cabe_en_la_jornada():
    d = base_dict()
    d["jobs"][0].update(base_min=120, r="21:00", d="21:00")
    assert "no cabe en la jornada" in problems(d)


def test_identificadores_repetidos():
    d = base_dict()
    d["jobs"].append(dict(d["jobs"][0]))
    d["buses"].append(dict(d["buses"][0]))
    p = problems(d)
    assert "vuelta repetidos" in p and "bus repetidos" in p


def test_flota_vacia():
    d = base_dict()
    d["buses"] = []
    assert "flota vacía" in problems(d)


def test_almuerzo_invalido():
    d = base_dict()
    d["buses"][0].update(lunch_r="12:00", lunch_d="11:00")
    assert "ventana de almuerzo inválida" in problems(d)


def test_tipos_incorrectos():
    with pytest.raises(InstanceError):
        Instance.from_dict([1, 2, 3])
    d = base_dict()
    d["jobs"] = "J1"
    assert "'jobs' debe ser una lista" in problems(d)


def test_archivo_inexistente_y_json_mal_formado(tmp_path):
    with pytest.raises(InstanceError, match="no existe"):
        Instance.load(tmp_path / "no_hay.json")
    bad = tmp_path / "roto.json"
    bad.write_text('{"route": "X", ', encoding="utf-8")
    with pytest.raises(InstanceError, match="JSON mal formado"):
        Instance.load(bad)


def test_perfil_desconocido_y_perfil_propio_en_archivo(tmp_path):
    with pytest.raises(ValueError, match="desconocido"):
        get_profile("T9")
    path = tmp_path / "mi_perfil.json"           # nombre en minúsculas
    get_profile("T2").save(path)
    assert get_profile(str(path)).name == "T2"
    bad = tmp_path / "perfil_malo.json"
    bad.write_text(json.dumps({"name": "X", "bands": [{"start": "08:00", "end": "07:00",
                                                       "factor": 1.2}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="inválido"):
        get_profile(str(bad))


def test_horas_validas_e_invalidas():
    assert hhmm_to_min("06:15") == 375 and hhmm_to_min("24:00") == 1440
    for bad in ("6", "06:60", "-1:00", "24:01", "a:b"):
        with pytest.raises(ValueError):
            hhmm_to_min(bad)
