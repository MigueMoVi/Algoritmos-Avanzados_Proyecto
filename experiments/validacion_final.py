"""Validación final del sistema por categoría de prueba (Avances 9 y 11).

    python experiments/validacion_final.py

Ejecuta pytest una vez por categoría (básico, límite, adverso, aleatorio,
referencia, entradas, integración, escala, unitario), registra cuántas pruebas
pasan, fallan u se omiten y el tiempo, y guarda results/FINAL/validacion_final.csv.
Termina con código 1 si alguna prueba falla.
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIAS = ["basico", "limite", "adverso", "aleatorio", "referencia", "entradas",
              "integracion", "escala", "unitario"]


def contar(texto: str, palabra: str) -> int:
    m = re.search(rf"(\d+) {palabra}", texto)
    return int(m.group(1)) if m else 0


def main() -> None:
    filas = []
    print(f"{'categoría':<13}{'pasan':>7}{'fallan':>8}{'omitidas':>10}{'tiempo (s)':>12}")
    for c in CATEGORIAS:
        t0 = time.perf_counter()
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-m", c, "-p", "no:cacheprovider"],
                           cwd=ROOT, capture_output=True, text=True)
        dt = time.perf_counter() - t0
        ultima = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
        fila = {"categoria": c, "pasan": contar(ultima, "passed"), "fallan": contar(ultima, "failed"),
                "omitidas": contar(ultima, "skipped"), "tiempo_s": round(dt, 1)}
        filas.append(fila)
        print(f"{c:<13}{fila['pasan']:>7}{fila['fallan']:>8}{fila['omitidas']:>10}{fila['tiempo_s']:>12.1f}")
    tot = {k: sum(f[k] for f in filas) for k in ("pasan", "fallan", "omitidas")}
    print(f"{'total':<13}{tot['pasan']:>7}{tot['fallan']:>8}{tot['omitidas']:>10}")
    out = ROOT / "results" / "FINAL" / "validacion_final.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    print("resultado:", "VALIDACIÓN FINAL CORRECTA" if tot["fallan"] == 0 else "HAY PRUEBAS QUE FALLAN")
    print("  csv ->", out.relative_to(ROOT))
    if tot["fallan"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
