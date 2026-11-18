"""Capa de servicio de la interfaz gráfica (sin abrir ventanas).

La interfaz OpenGL sólo dibuja lo que devuelve `bus_sched.servicio`; estas
pruebas comprueban que esa capa da los mismos resultados que la línea de
comandos y que rechaza las entradas inválidas con mensajes claros.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bus_sched import servicio as sv
from bus_sched.cli import compare
from bus_sched.traffic import get_profile

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.integracion
def test_integracion_servicio_da_los_mismos_valores_que_compare():
    inst = sv.cargar_instancia("Instancia manual (DEMO)")
    res = sv.resolver(inst, "T2", ["ls", "lpt", "lsr", "bnb"])
    filas_cli, _, checks_cli = compare(inst, get_profile("T2"), ["ls", "lpt", "lsr", "bnb"])
    lmax = {f["algoritmo"]: f["Lmax_min"] for f in res.filas}
    assert lmax == {f["algoritmo"]: f["Lmax_min"] for f in filas_cli}
    assert {k: round(v, 1) for k, v in lmax.items()} == {"LS": 329.0, "LPT": 333.2,
                                                         "LS+R": 322.1, "BnB": 311.6}
    assert res.cota_inferior == pytest.approx(284.3, abs=0.05)
    assert [c[0] for c in res.verificaciones] == [c[0] for c in checks_cli]
    assert not any(e for e in res.errores.values())
    assert all(estado != "ERROR" for estado, _ in res.verificaciones)


def test_basico_barras_del_gantt_cubren_vueltas_y_almuerzos():
    inst = sv.cargar_instancia("Instancia manual (DEMO)")
    sch = sv.resolver(inst, "T1", ["ls"]).programas["ls"]
    etiquetas, barras = sv.barras_gantt(sch)
    assert etiquetas == ["B1", "B2", "B3"]
    vueltas = [b for b in barras if b.tipo == "vuelta"]
    almuerzos = [b for b in barras if b.tipo == "almuerzo"]
    assert len(vueltas) == len(sch.assignments) and len(almuerzos) == inst.m
    assert all(b.fin - b.inicio == pytest.approx(120) for b in almuerzos)
    assert all(0 <= b.fila < inst.m and b.inicio < b.fin for b in barras)
    for b in vueltas:                       # cada barra es la asignación que representa
        a = sch.assignments[b.etiqueta]
        assert (a.start, a.end) == (b.inicio, b.fin)


def test_basico_franjas_de_trafico():
    assert sv.franjas_trafico(get_profile("T0")) == []
    franjas = sv.franjas_trafico(get_profile("T2"))
    assert franjas and all(f > 1 and a < b for a, b, f, _ in franjas)


def test_limite_algoritmos_aplicables_segun_tamano():
    demo = sv.cargar_instancia("Instancia manual (DEMO)")
    assert all(m == "" for a, m in sv.algoritmos_aplicables(demo).items() if a != "fb")
    grande = sv.cargar_instancia("Aleatoria", n=30, m=6, semilla=1)
    motivos = sv.algoritmos_aplicables(grande)
    assert motivos["ls"] == motivos["lpt"] == motivos["lsr"] == ""
    assert "hasta" in motivos["bnb"] and "hasta" in motivos["fb"]
    with pytest.raises(ValueError, match="hasta"):
        sv.resolver(grande, "T1", ["ls", "bnb"])


@pytest.mark.parametrize("fuente, kwargs, mensaje", [
    ("Aleatoria", {"n": 0, "m": 3}, "positivo"),
    ("Archivo JSON", {"archivo": ""}, "Indique"),
    ("Archivo JSON", {"archivo": "no_existe.json"}, "No existe"),
    ("Ruta real", {"ruta": "XYZ-99"}, "No existe"),
    ("Otra", {}, "desconocida"),
])
def test_adverso_entradas_invalidas_dan_mensaje_claro(fuente, kwargs, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        sv.cargar_instancia(fuente, **kwargs)


def test_adverso_resolver_sin_algoritmos():
    with pytest.raises(ValueError, match="al menos un algoritmo"):
        sv.resolver(sv.cargar_instancia("Instancia manual (DEMO)"), "T1", [])


@pytest.mark.integracion
def test_integracion_archivo_json_y_exportar_csv(tmp_path):
    inst = sv.cargar_instancia("Aleatoria", n=8, m=3, semilla=4)
    p = tmp_path / "inst.json"
    inst.save(p)
    leida = sv.cargar_instancia("Archivo JSON", archivo=str(p))
    res = sv.resolver(leida, "T1", ["ls", "lsr"])
    archivos = sv.exportar_csv(res, tmp_path / "salida")
    assert [a.name for a in archivos] == [f"comparacion_{inst.route}_T1.csv",
                                          f"{inst.route}_LS_T1.csv", f"{inst.route}_LS+R_T1.csv"]
    assert all(a.stat().st_size > 0 for a in archivos)


def test_basico_simulacion_sin_ruido_desde_el_servicio():
    res = sv.resolver(sv.cargar_instancia("Instancia manual (DEMO)"), "T1", ["ls"])
    s = sv.simular(res.programas["ls"], res.perfil, sigma=0.0, replicas=3)
    assert s["vueltas_fuera_ventana_pct"] == 0 and s["retraso_medio_min"] == pytest.approx(0)


@pytest.mark.entradas
def test_entradas_comando_gui_sin_imgui_da_mensaje_claro():
    """Sin el paquete opcional, `gui` termina con código 2 y explica cómo instalarlo."""
    codigo = ("import sys, builtins; real = builtins.__import__\n"
              "def imp(n, *a, **k):\n"
              "    if n.startswith('imgui_bundle'): raise ImportError(n)\n"
              "    return real(n, *a, **k)\n"
              "builtins.__import__ = imp\n"
              "from bus_sched.cli import main; main(['gui'])")
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True,
                       env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 2 and "imgui-bundle" in r.stderr


@pytest.mark.integracion
@pytest.mark.skipif(os.environ.get("BUS_SCHED_GUI") != "1",
                    reason="abre una ventana OpenGL: activar con BUS_SCHED_GUI=1")
def test_integracion_gui_captura(tmp_path):
    pytest.importorskip("imgui_bundle")
    cmd = [sys.executable, "-m", "bus_sched", "gui", "--ruta", "DEMO", "--trafico", "T2",
           "--algs", "ls,lpt,lsr,bnb", "--pestana", "Gantt", "--captura", str(tmp_path / "g.png")]
    if not os.environ.get("DISPLAY") and shutil.which("xvfb-run") and sys.platform.startswith("linux"):
        cmd = ["xvfb-run", "-a"] + cmd
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                       env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "g.png").stat().st_size > 10_000
