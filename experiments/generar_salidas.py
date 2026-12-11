"""Regenera las salidas de consola que el informe final incluye (docs/final/salidas/).

    python experiments/generar_salidas.py

Cada archivo empieza con el comando ejecutado («$ ...») seguido de su salida.
Los archivos de prueba (instancias generadas, instancias inválidas) se crean en
una carpeta temporal; los CSV que producen los comandos van a results/.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAL = ROOT / "docs" / "final" / "salidas"
ENV = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"}


def ejecutar(cmd: str, cwd: Path, codigo: bool = False) -> str:
    args = shlex.split(cmd)
    if args[0] == "python":
        args[0] = sys.executable
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=ENV)
    out = f"$ {cmd}\n" + r.stdout + r.stderr
    if codigo:
        out += f"(código de salida: {r.returncode})\n"
    return out


def guardar(nombre: str, texto: str) -> None:
    (SAL / nombre).write_text(texto.replace(str(ROOT) + os.sep, "").rstrip() + "\n", encoding="utf-8")
    print("  ->", nombre)


def main() -> None:
    SAL.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ROOT.joinpath("results").mkdir(exist_ok=True)
        guardar("algorithms.txt", ejecutar("python -m bus_sched algorithms", ROOT))
        guardar("demo_t0.txt", ejecutar("python -m bus_sched compare --route DEMO --traffic T0", ROOT))
        guardar("demo_t1.txt", ejecutar("python -m bus_sched compare --route DEMO --traffic T1", ROOT))
        guardar("demo_t2.txt", ejecutar("python -m bus_sched compare --route DEMO --traffic T2 --detail", ROOT))
        guardar("modelo_demo.txt", ejecutar("python -m bus_sched modelo --route DEMO --traffic T2 --alg ls", ROOT))
        frag = tmp / "frag_rti08.json"
        guardar("frag.txt", ejecutar(f"python -m bus_sched generate --from-route RTI-08 --first 10 --every 10 "
                                     f"--buses 3 --out {frag}", ROOT).replace(str(frag), "frag_rti08.json"))
        guardar("frag_cmp.txt", ejecutar(f"python -m bus_sched compare --instance {frag} --traffic T1", ROOT)
                .replace(str(frag), "frag_rti08.json"))
        nueva = tmp / "nueva.json"
        guardar("gen.txt", ejecutar(f"python -m bus_sched generate --n 6 --m 2 --seed 7 --out {nueva}", ROOT)
                .replace(str(nueva), "nueva.json"))
        guardar("gen_cmp.txt", ejecutar(f"python -m bus_sched compare --instance {nueva} --traffic T2 "
                                        f"--algs ls,lpt,lsr,lsbl,bnb,fb --step 5", ROOT).replace(str(nueva), "nueva.json"))
        mala = {"route": "R", "company": "x",
                "buses": [{"id": "B1", "lunch_r": "13:00", "lunch_d": "11:00"}],
                "jobs": [{"id": "J1", "base_min": 90, "r": "09:00", "d": "08:00"},
                         {"id": "J2", "base_min": 0, "r": "09:00", "d": "09:30"},
                         {"id": "J3", "base_min": 200, "r": "20:00", "d": "20:30"}]}
        (tmp / "mala.json").write_text(json.dumps(mala), encoding="utf-8")
        (tmp / "rota.json").write_text("{\n,", encoding="utf-8")
        txt = ""
        for c in ("python -m bus_sched run --instance mala.json --alg ls",
                  "python -m bus_sched run --instance rota.json",
                  "python -m bus_sched run --route RTU-99",
                  "python -m bus_sched run --route DEMO --traffic T5",
                  "python -m bus_sched run --route RTI-01 --alg bnb",
                  "python -m bus_sched compare --route DEMO --algs ls,greedy",
                  "python -m bus_sched simulate --route DEMO --sigma -1"):
            txt += ejecutar(c.replace("mala.json", str(tmp / "mala.json")).replace("rota.json", str(tmp / "rota.json")),
                            ROOT, codigo=True).replace(str(tmp) + os.sep, "")
        guardar("invalidas.txt", txt)
        guardar("rti01_lsr.txt", ejecutar("python -m bus_sched run --route RTI-01 --alg lsr --traffic T1", ROOT))
        guardar("rti01_lsbl.txt", ejecutar("python -m bus_sched run --route RTI-01 --alg lsbl --traffic T2", ROOT))
        guardar("pytest.txt", ejecutar("python -m pytest -q -p no:cacheprovider", ROOT))
        guardar("validacion_final.txt", ejecutar("python experiments/validacion_final.py", ROOT))


if __name__ == "__main__":
    main()
