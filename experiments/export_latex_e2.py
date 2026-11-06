"""Tablas y figuras de la monografía de la Entrega 2 a partir de los resultados.

    python experiments/export_latex_e2.py

Lee results/E2_*.csv y results/E3/*.csv y escribe docs/entrega2/tablas/*.tex;
copia las figuras a docs/entrega2/figuras/. Ningún número de estas tablas se
escribe a mano.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from bus_sched.model import Instance  # noqa: E402

RES, E3 = ROOT / "results", ROOT / "results" / "E3"
OUT = ROOT / "docs" / "entrega2" / "tablas"
FIG = ROOT / "docs" / "entrega2" / "figuras"


def pct(x):
    return "--" if pd.isna(x) else f"{x:.1f}\\,\\%"


def write(name, text):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(text, encoding="utf-8")
    print("  ", OUT.relative_to(ROOT) / name)


def e2_resumen():
    df = pd.read_csv(RES / "E2_resumen.csv")
    order = {"LS": 0, "LPT": 1, "LS+R": 2, "BnB": 3}
    df = df.assign(o=df.algoritmo.map(order)).sort_values(["trafico", "o"])
    rows = []
    for t, g in df.groupby("trafico", sort=False):
        for _, r in g.iterrows():
            alg = "B\\&B" if r.algoritmo == "BnB" else r.algoritmo
            exact = r.algoritmo == "BnB"
            rows.append(f"{t} & {alg} & {int(r.alcanza_optimo)}/{int(r.instancias)} & "
                        f"{int(r.no_atendidas)} & {'--' if exact else int(r.instancias_con_perdida)} & "
                        f"{'--' if exact else pct(r.brecha_media_pct)} & "
                        f"{'--' if exact else pct(r.brecha_max_pct)} \\\\")
        rows.append("\\midrule")
    body = "\n".join(rows[:-1])
    write("e2_resumen.tex", r"""\begin{table}[H]
\centering\small
\caption{E2: alternativas frente al óptimo de B\&B en 36 instancias pequeñas por escenario. La brecha se promedia sobre las instancias en que la heurística atiende tantas vueltas como el óptimo.}\label{tab:e2}
\begin{tabular}{llrrrrr}
\toprule
Tráfico & Alternativa & \makecell{Alcanza el\\óptimo} & \makecell{Vueltas no\\atendidas} & \makecell{Instancias con\\vueltas perdidas} & \makecell{Brecha media\\de $\Lmax$} & \makecell{Brecha\\máxima} \\
\midrule
""" + body + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n")


def e2_tiempos():
    df = pd.read_csv(RES / "E2_escalabilidad.csv")
    g = df.groupby("vueltas").agg(med=("tiempo_s", "median"), mx=("tiempo_s", "max"),
                                  nod=("nodos", "max"), ok=("optimo_probado", "sum"),
                                  k=("semilla", "count")).reset_index()
    rows = [f"{r.vueltas} & {r.med:.2f} & {r.mx:.2f} & {r.nod:,.0f} & {int(r.ok)}/{int(r.k)} \\\\".replace(",", "\\,")
            for r in g.itertuples()]
    write("e2_tiempos.tex", r"""\begin{table}[H]
\centering\small
\caption{E2: tiempo de Ramificación y Poda según el tamaño (4 buses, tráfico T1, 5 instancias por tamaño).}\label{tab:e2c}
\begin{tabular}{rrrrr}
\toprule
Vueltas & Mediana (s) & Máximo (s) & Nodos (máx.) & Óptimo probado \\
\midrule
""" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n")


def e3_escalabilidad(meta):
    df = pd.read_csv(E3 / "escalabilidad.csv")
    g = df.groupby(["n", "algoritmo"]).agg(m=("m", "first"), t=("tiempo_ms_mediana", "median"),
                                           ev=("evals_p", "median"),
                                           mem=("memoria_pico_kib", "median")).reset_index()
    rows = []
    for n, sub in g.groupby("n"):
        cells = []
        for alg in ("LS", "LPT", "LS+R"):
            r = sub[sub.algoritmo == alg].iloc[0]
            cells.append(f"{r.t:,.1f} & {r.ev:,.0f}".replace(",", "\\,"))
        mem = sub[sub.algoritmo == "LS"].iloc[0].mem
        rows.append(f"{n} & {int(sub.m.iloc[0])} & " + " & ".join(cells) + f" & {mem:,.0f} \\\\".replace(",", "\\,"))
    sl = meta["pendientes_loglog"]
    slope = " & ".join(f"{sl[a]['tiempo_ms_mediana']:.2f} & {sl[a]['evals_p']:.2f}" for a in ("LS", "LPT", "LS+R"))
    write("e3_escalabilidad.tex", r"""\begin{table}[H]
\centering\small
\caption{E3, escalabilidad: mediana de 5 instancias por tamaño (4.4 vueltas por bus, T1). Tiempo en ms; ev.\ = evaluaciones de $p_j(s)$; memoria pico de LS en KiB.}\label{tab:e3-esc}
\setlength{\tabcolsep}{4pt}
\begin{tabular}{rrrrrrrrr}
\toprule
& & \multicolumn{2}{c}{LS} & \multicolumn{2}{c}{LPT} & \multicolumn{2}{c}{LS+R} & \\
\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}
$n$ & $m$ & tiempo & ev. & tiempo & ev. & tiempo & ev. & memoria \\
\midrule
""" + "\n".join(rows) + r"""
\midrule
\multicolumn{2}{l}{Pendiente log-log} & """ + slope + f" & {sl['LS']['memoria_pico_kib']:.2f} \\\\" + r"""
\bottomrule
\end{tabular}
\end{table}
""")


def e3_exacto():
    df = pd.read_csv(E3 / "exacto.csv")
    g = df.groupby(["n", "m"]).agg(t=("tiempo_ms_mediana", "median"), tmax=("tiempo_ms_mediana", "max"),
                                   nod=("nodos", "median"), nodmax=("nodos", "max"),
                                   mem=("memoria_pico_kib", "median"),
                                   ok=("optimo_probado", "sum"), k=("instancia", "count")).reset_index()
    rows = [f"{r.n} & {r.m} & {r.t:,.1f} & {r.tmax:,.1f} & {r.nod:,.0f} & {r.nodmax:,.0f} & {r.mem:,.0f} & {int(r.ok)}/{int(r.k)} \\\\".replace(",", "\\,")
            for r in g.itertuples()]
    write("e3_exacto.tex", r"""{\small
\begin{longtable}{rrrrrrrr}
\caption{E3, método exacto: Ramificación y Poda (3 instancias por combinación, T1). Tiempo en ms; memoria pico en KiB.}\label{tab:e3-exacto}\\
\toprule
$n$ & $m$ & \makecell{Tiempo\\(mediana)} & \makecell{Tiempo\\(máximo)} & \makecell{Nodos\\(mediana)} & \makecell{Nodos\\(máximo)} & Memoria & \makecell{Óptimo\\probado} \\
\midrule
\endfirsthead
\toprule
$n$ & $m$ & \makecell{Tiempo\\(mediana)} & \makecell{Tiempo\\(máximo)} & \makecell{Nodos\\(mediana)} & \makecell{Nodos\\(máximo)} & Memoria & \makecell{Óptimo\\probado} \\
\midrule
\endhead
\bottomrule
\endfoot
""" + "\n".join(rows) + "\n\\end{longtable}}\n")


def e3_calidad():
    df = pd.read_csv(E3 / "calidad.csv")
    g = df.groupby(["trafico", "vueltas_por_bus", "algoritmo"]).agg(
        na=("no_atendidas", "mean"), gap=("brecha_pct", "mean"), m=("m", "first")).reset_index()
    rows = []
    for (t, d), sub in g.groupby(["trafico", "vueltas_por_bus"]):
        cells = []
        for alg in ("LS", "LPT", "LS+R"):
            r = sub[sub.algoritmo == alg].iloc[0]
            cells.append(f"{r.na:.1f} & {r.gap:.1f}")
        rows.append(f"{t} & {d:g} ({int(sub.m.iloc[0])}) & " + " & ".join(cells) + " \\\\")
    write("e3_calidad.tex", r"""\begin{table}[H]
\centering\small
\caption{E3, calidad: media de 10 instancias de 100 vueltas por condición. NA = vueltas no atendidas; brecha de $\Lmax$ frente a la cota inferior (\%).}\label{tab:e3-calidad}
\begin{tabular}{llrrrrrr}
\toprule
& & \multicolumn{2}{c}{LS} & \multicolumn{2}{c}{LPT} & \multicolumn{2}{c}{LS+R} \\
\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}
Tráfico & Vueltas/bus ($m$) & NA & brecha & NA & brecha & NA & brecha \\
\midrule
""" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n")


def e3_rutas():
    df = pd.read_csv(E3 / "rutas_reales.csv")
    g = df.groupby(["trafico", "algoritmo"]).agg(na=("no_atendidas", "sum"), v=("n", "sum"),
                                                 l=("Lmax_min", "mean"), gap=("brecha_pct", "mean"),
                                                 des=("desbalance_min", "mean"),
                                                 t=("tiempo_ms_mediana", "sum"),
                                                 viol=("violaciones", "sum")).reset_index()
    order = {"LS": 0, "LPT": 1, "LS+R": 2}
    g = g.assign(o=g.algoritmo.map(order)).sort_values(["trafico", "o"])
    rows, last = [], None
    for r in g.itertuples():
        if last and r.trafico != last:
            rows.append("\\midrule")
        last = r.trafico
        rows.append(f"{r.trafico} & {r.algoritmo} & {int(r.na)} ({100 * r.na / r.v:.1f}\\,\\%) & {r.l / 60:.3f} & "
                    f"{r.gap:.1f}\\,\\% & {r.des / 60:.2f} & {r.t / 1000:.2f} & {int(r.viol)} \\\\")
    write("e3_rutas.tex", r"""\begin{table}[H]
\centering\small
\caption{E3, rutas reales: 35 rutas (4\,733 vueltas, 1\,080 buses). $\Lmax$ y desbalance medios por ruta, en horas; tiempo total de las 35 rutas, en segundos.}\label{tab:e3-rutas}
\begin{tabular}{llrrrrrr}
\toprule
Tráfico & Alternativa & \makecell{No atendidas} & \makecell{$\Lmax$\\medio (h)} & \makecell{Brecha\\media} & \makecell{Desbalance\\medio (h)} & \makecell{Tiempo\\total (s)} & Violaciones \\
\midrule
""" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n")
    # anexo por ruta
    rho = {}
    for f in sorted((ROOT / "data" / "instances").glob("RT*.json")):
        inst = Instance.load(f)
        rho[inst.route] = (inst.m, inst.n, sum(j.base for j in inst.jobs) / (inst.m * 14 * 60))
    p = df.pivot_table(index="instancia", columns=["trafico", "algoritmo"],
                       values=["no_atendidas", "Lmax_min"], aggfunc="first")
    lines = []
    for route in sorted(p.index):
        m, n, rh = rho[route]
        v = lambda col, t, a: p.loc[route, (col, t, a)]
        hl = "\\rowcolor{dorado!20}" if rh >= 0.85 else ""
        lines.append(f"{hl}{route} & {m} & {n} & {rh:.2f} & {int(v('no_atendidas', 'T0', 'LS'))} & "
                     f"{int(v('no_atendidas', 'T1', 'LS'))} & {v('Lmax_min', 'T1', 'LS') / 60:.2f} & "
                     f"{v('Lmax_min', 'T1', 'LS+R') / 60:.2f} & {int(v('no_atendidas', 'T1', 'LPT'))} & "
                     f"{int(v('no_atendidas', 'T2', 'LS'))} & {v('Lmax_min', 'T2', 'LS') / 60:.2f} & "
                     f"{v('Lmax_min', 'T2', 'LS+R') / 60:.2f} & {int(v('no_atendidas', 'T2', 'LPT'))} \\\\")
    head = (r"Ruta & $m$ & $n$ & $\rho$ & \makecell{NA\\T0} & \makecell{LS\\NA T1} & \makecell{LS\\$\Lmax$ T1} & "
            r"\makecell{LS+R\\$\Lmax$ T1} & \makecell{LPT\\NA T1} & \makecell{LS\\NA T2} & \makecell{LS\\$\Lmax$ T2} & "
            r"\makecell{LS+R\\$\Lmax$ T2} & \makecell{LPT\\NA T2} \\")
    write("anexo_rutas_e3.tex", r"""{\footnotesize\setlength{\tabcolsep}{3.5pt}
\begin{longtable}{lrrrrrrrrrrrr}
\caption{Resultados por ruta (resaltadas: rutas con $\rho \geq 0.85$). LS+R atiende las mismas vueltas que LS.}\label{tab:rutas}\\
\toprule
""" + head + r"""
\midrule\endfirsthead
\toprule
""" + head + r"""
\midrule\endhead
\bottomrule\endfoot
""" + "\n".join(lines) + "\n\\end{longtable}}\n")


def main():
    meta = json.loads((E3 / "metadatos.json").read_text(encoding="utf-8"))
    e2_resumen()
    e2_tiempos()
    e3_escalabilidad(meta)
    e3_exacto()
    e3_calidad()
    e3_rutas()
    FIG.mkdir(parents=True, exist_ok=True)
    for f in list(RES.glob("fig_*.png")) + list(E3.glob("fig_*.png")):
        shutil.copy(f, FIG / f.name)
    print("Figuras copiadas a", FIG.relative_to(ROOT))


if __name__ == "__main__":
    main()
