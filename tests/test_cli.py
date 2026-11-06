"""Integración: la interfaz de línea de comandos carga, resuelve, compara,
genera instancias y rechaza entradas inválidas con mensajes claros."""
import json

import pytest

from bus_sched.cli import main
from bus_sched.model import Instance


def run(capsys, *argv):
    """Ejecuta la CLI y devuelve (código de salida, stdout, stderr)."""
    code = 0
    try:
        main(list(argv))
    except SystemExit as exc:
        code = exc.code or 0
    out, err = capsys.readouterr()
    return code, out, err


def test_run_ls_produce_salida_verificable(capsys, tmp_path):
    out_csv = tmp_path / "demo.csv"
    code, out, _ = run(capsys, "run", "--route", "DEMO", "--alg", "ls", "--traffic", "T2",
                       "--out", str(out_csv))
    assert code == 0 and "VALIDACIÓN: OK" in out and "asignados = 8/8" in out
    assert len(out_csv.read_text(encoding="utf-8").splitlines()) == 9   # cabecera + 8


def test_run_bnb_informa_la_busqueda(capsys, tmp_path):
    code, out, _ = run(capsys, "run", "--route", "DEMO", "--alg", "bnb", "--traffic", "T2",
                       "--out", str(tmp_path / "b.csv"))
    assert code == 0 and "óptimo probado: sí" in out and "L_max = 5.193 h" in out


def test_compare_misma_instancia_con_las_dos_alternativas(capsys, tmp_path):
    code, out, _ = run(capsys, "compare", "--route", "DEMO", "--traffic", "T0",
                       "--out", str(tmp_path / "c.csv"))
    assert code == 0
    assert "[OK] LS alcanza el óptimo de BnB" in out
    code, out, _ = run(capsys, "compare", "--route", "DEMO", "--traffic", "T2",
                       "--out", str(tmp_path / "c.csv"))
    assert code == 0 and "[DIFERENCIA ESPERADA] BnB reduce L_max" in out
    assert "ERROR" not in out


def test_generar_y_resolver_instancia_nueva(capsys, tmp_path):
    path = tmp_path / "nueva.json"
    code, out, _ = run(capsys, "generate", "--n", "5", "--m", "2", "--seed", "4",
                       "--base", "150", "--out", str(path))
    assert code == 0 and Instance.load(path).n == 5
    code, out, _ = run(capsys, "compare", "--instance", str(path), "--traffic", "T2",
                       "--algs", "ls,lpt,bnb,fb", "--step", "5", "--out", str(tmp_path / "c.csv"))
    assert code == 0 and "[OK] B&B y fuerza bruta obtienen el mismo óptimo" in out


def test_generar_fragmento_de_ruta_real(capsys, tmp_path):
    path = tmp_path / "frag.json"
    code, out, _ = run(capsys, "generate", "--from-route", "RTI-08", "--first", "8",
                       "--every", "12", "--buses", "3", "--out", str(path))
    inst = Instance.load(path)
    assert code == 0 and inst.n == 8 and inst.m == 3


@pytest.mark.parametrize("argv,msg", [
    (("run", "--route", "NO-EXISTE"), "Ruta desconocida"),
    (("run", "--route", "DEMO", "--traffic", "T7"), "Perfil de tráfico desconocido"),
    (("run", "--route", "RTI-01", "--alg", "bnb"), "admite hasta 14 vueltas"),
    (("compare", "--route", "DEMO", "--algs", "ls,xyz"), "Algoritmo(s) desconocido(s)"),
    (("compare", "--route", "RTI-01"), "BnB admite hasta 14"),
    (("generate", "--n", "0", "--out", "x.json"), "--n y --m deben ser enteros positivos"),
    (("run", "--route", "DEMO", "--alg", "bnb", "--step", "0"), "malla"),
])
def test_entradas_invalidas_terminan_con_mensaje_y_codigo_2(capsys, argv, msg):
    code, out, err = run(capsys, *argv)
    assert code == 2 and msg in err and "Traceback" not in err


def test_instancia_invalida_lista_todos_los_problemas(capsys, tmp_path):
    bad = tmp_path / "mala.json"
    bad.write_text(json.dumps({"route": "X", "buses": [],
                               "jobs": [{"id": "J1", "base_min": -5, "r": "08:00", "d": "07:00"}]}),
                   encoding="utf-8")
    code, _, err = run(capsys, "run", "--instance", str(bad))
    assert code == 2
    for msg in ("flota vacía", "duración base no positiva", "ventana inválida"):
        assert msg in err
