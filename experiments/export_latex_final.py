"""Tablas LaTeX y figuras de la entrega final a partir de los resultados.

    python experiments/run_final.py
    python experiments/export_latex_final.py

Escribe docs/final/tablas/*.tex y copia results/FINAL/fig_F_*.png a docs/final/figuras/.
La tabla de correspondencia modelo–código se genera desde src/bus_sched/modelo.py.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from bus_sched.modelo import MODELO  # noqa: E402

RES = ROOT / "results" / "FINAL"
DOC = ROOT / "docs" / "final"
TAB = DOC / "tablas"
FIG = DOC / "figuras"

SIMBOLO = {
    "I": r"$I = \{1,\dots,m\}$", "J": r"$J = \{1,\dots,n\}$", "pbar": r"$\bar p_j$",
    "ventana": r"$[r_j, d_j]$", "almuerzo": r"$[a_i, b_i]$, $\lambda = 120$",
    "jornada": r"$[T_{\text{ini}}, T_{\text{fin}}]$", "f": r"$f(t)$",
    "p": r"$p_j(s)$: $\int_s^{s+p} dt/f = \bar p_j$",
    "x": r"$x_{ij} \in \{0,1\}$", "u": r"$u_j \in \{0,1\}$", "s": r"$s_j$",
    "C": r"$C_j = s_j + p_j(s_j)$", "l": r"$\ell_i$",
    "R1": r"$\sum_i x_{ij} + u_j = 1$", "R2": r"$x_{ij}=1 \Rightarrow \text{ruta}(i)=\text{ruta}(j)$",
    "R3": r"$r_j \le s_j \le d_j$", "R4": r"$C_j = s_j + p_j(s_j)$",
    "R5": r"$s_j \ge T_{\text{ini}},\ C_j \le T_{\text{fin}}$", "R6": r"$a_i \le \ell_i \le b_i$, duración $\lambda$",
    "R7": r"$[s_j, C_j)$ y $[\ell_i, \ell_i+\lambda)$ disjuntos por bus",
    "L": r"$L_i = \sum_j x_{ij} p_j(s_j)$, $L_{\max} = \max_i L_i$",
    "obj": r"$\operatorname{lex\,min}(U, L_{\max})$", "LB": r"$L_{\max} \ge \max(\max_j p^{\min}_j, \sum_j p^{\min}_j/m)$",
}


def tt(s: str) -> str:
    return r"\texttt{" + s.replace("_", r"\_") + "}"


def modelo_codigo() -> None:
    falt = {c.clave for c in MODELO} - set(SIMBOLO)
    if falt:
        sys.exit(f"faltan símbolos LaTeX para {sorted(falt)}")
    lineas = []
    for c in MODELO:
        refs = ", ".join(tt(r.replace(":", ".")) for r in c.refs)
        lineas.append(f"{c.clave} & {c.tipo} & {SIMBOLO[c.clave]} & {refs} \\\\")
    (TAB / "modelo_codigo.tex").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def f1(x, d=1):
    return "--" if pd.isna(x) else f"{x:.{d}f}"


def optimo() -> None:
    r = pd.read_csv(RES / "resumen_optimo.csv")
    filas = []
    for t in ("T0", "T1", "T2"):
        g = r[r.trafico == t].set_index("algoritmo")
        for a in ("LS", "LPT", "LS+R", "LS+R+BL", "BnB"):
            x = g.loc[a]
            filas.append(f"{t if a == 'LS' else ''} & {a} & {int(x.alcanza_optimo)}/{int(x.instancias)} & "
                         f"{int(x.instancias_con_perdida)} & {int(x.vueltas_perdidas)} & "
                         f"{f1(x.brecha_media_pct, 2)} & {f1(x.brecha_max_pct, 2)} & {f1(x.tiempo_medio_ms, 1)} \\\\")
        if t != "T2":
            filas.append(r"\midrule")
    (TAB / "f_optimo.tex").write_text(r"""\begin{table}[H]
\centering\small
\caption{E4a: heurísticas frente al óptimo de B\&B (46 instancias por escenario: la manual, 35 fragmentos de rutas y 10 aleatorias de 12 vueltas). Brecha: $(\Lmax - \Lmax^*)/\Lmax^*$ cuando se atienden las mismas vueltas que el óptimo.}\label{tab:f-optimo}
\begin{tabular}{llcccccc}
\toprule
Tráfico & Alternativa & \makecell{Alcanza el\\óptimo} & \makecell{Instancias\\con pérdida} & \makecell{Vueltas\\perdidas} & \makecell{Brecha\\media (\%)} & \makecell{Brecha\\máx. (\%)} & \makecell{Tiempo\\medio (ms)} \\
\midrule
""" + "\n".join(filas) + "\n" + r"""\bottomrule
\end{tabular}
\end{table}
""", encoding="utf-8")


def optimo_comun() -> None:
    """Brecha sobre el conjunto común: instancias en que las cuatro heurísticas atienden lo mismo que el óptimo."""
    d = pd.read_csv(RES / "optimo.csv")
    filas = []
    for t, g in d.groupby("trafico"):
        piv = g.pivot_table(index="instancia", columns="algoritmo", values="vueltas_perdidas")
        comun = piv[(piv[["LS", "LPT", "LS+R", "LS+R+BL"]] == 0).all(axis=1)].index
        gg = g[g.instancia.isin(comun)].groupby("algoritmo").brecha_vs_optimo_pct
        media, maxi = gg.mean(), gg.max()
        filas.append(f"{t} & {len(comun)} & " + " & ".join(
            f"{media[a]:.2f} / {maxi[a]:.2f}" for a in ("LS", "LPT", "LS+R", "LS+R+BL")) + r" \\")
    (TAB / "f_optimo_comun.tex").write_text(r"""\begin{table}[H]
\centering\small
\caption{E4a: brecha frente al óptimo (media / máxima, \%) sobre el conjunto común de instancias en que las cuatro heurísticas atienden las mismas vueltas que el óptimo.}\label{tab:f-optimo-comun}
\begin{tabular}{lccccc}
\toprule
Tráfico & Instancias & LS & LPT & LS+R & LS+R+BL \\
\midrule
""" + "\n".join(filas) + "\n" + r"""\bottomrule
\end{tabular}
\end{table}
""", encoding="utf-8")


def rutas() -> None:
    r = pd.read_csv(RES / "resumen_rutas.csv")
    filas = []
    for t in ("T0", "T1", "T2"):
        g = r[r.trafico == t].set_index("algoritmo")
        for a in ("LS", "LPT", "LS+R", "LS+R+BL"):
            x = g.loc[a]
            filas.append(f"{t if a == 'LS' else ''} & {a} & {int(x.no_atendidas)} & {x.Lmax_medio_min / 60:.3f} & "
                         f"{f1(x.brecha_media_pct, 1)} & {x.tiempo_medio_ms / 1000:.2f} & {x.tiempo_max_ms / 1000:.2f} \\\\")
        if t != "T2":
            filas.append(r"\midrule")
    c = pd.read_csv(RES / "comparacion_bl_vs_lsr.csv").set_index("trafico")
    comp = []
    for t in ("T0", "T1", "T2"):
        x = c.loc[t]
        comp.append(f"{t} & {int(x.rutas_que_recuperan)} & {int(x.vueltas_recuperadas)} & "
                    f"{int(x.rutas_mismo_U_menor_Lmax)} & {f1(x.mejora_Lmax_media_mismo_U_min, 1)} & "
                    f"{f1(x.mejora_Lmax_max_min, 1)} & {int(x.limite_alcanzado)} \\\\")
    (TAB / "f_rutas.tex").write_text(r"""\begin{table}[H]
\centering\small
\caption{E4b: las cuatro heurísticas en las 35 rutas reales (4\,733 vueltas). $\Lmax$ medio por ruta; brecha frente a la cota de las vueltas atendidas; tiempo por ruta.}\label{tab:f-rutas}
\begin{tabular}{llccccc}
\toprule
Tráfico & Alternativa & \makecell{No\\atendidas} & \makecell{$\Lmax$ medio\\(h)} & \makecell{Brecha media\\vs. cota (\%)} & \makecell{Tiempo\\medio (s)} & \makecell{Tiempo\\máx. (s)} \\
\midrule
""" + "\n".join(filas) + "\n" + r"""\bottomrule
\end{tabular}
\end{table}

\begin{table}[H]
\centering\small
\caption{E4b: aporte de la búsqueda local respecto de LS+R en las 35 rutas. Las reducciones de $\Lmax$ se calculan sobre las rutas en que ambas atienden las mismas vueltas.}\label{tab:f-bl}
\begin{tabular}{lcccccc}
\toprule
Tráfico & \makecell{Rutas que\\recuperan\\vueltas} & \makecell{Vueltas\\recupe-\\radas} & \makecell{Rutas con\\igual $U$ y\\menor $\Lmax$} & \makecell{Reducción\\media de\\$\Lmax$ (min)} & \makecell{Reducción\\máxima\\(min)} & \makecell{Límite\\de tiempo\\alcanzado} \\
\midrule
""" + "\n".join(comp) + "\n" + r"""\bottomrule
\end{tabular}
\end{table}
""", encoding="utf-8")


def escalabilidad() -> None:
    d = pd.read_csv(RES / "escalabilidad_bl.csv")
    d["lim"] = d.bl_limite_alcanzado.astype(str).str.lower().eq("true")
    s = pd.read_csv(RES / "pendientes_escalabilidad_bl.csv").set_index("algoritmo")
    filas = []
    for n, g in d.groupby("n"):
        a, b = g[g.algoritmo == "LS+R"], g[g.algoritmo == "LS+R+BL"]
        ta, tb = a.tiempo_ms.median(), b.tiempo_ms.median()
        marca = r"$^{*}$" if b.lim.any() else ""
        filas.append(f"{n}{marca} & {int(a.m.iloc[0])} & {ta:.1f} & {tb / 1000:.1f} & {tb / ta:.0f} & "
                     f"{int(a.evals_p.median()):,} & {int(b.evals_p.median()):,} & "
                     f"{int(pd.to_numeric(b.bl_iteraciones).median())} & "
                     f"{a.no_atendidas.mean():.1f} & {b.no_atendidas.mean():.1f} \\\\".replace(",", "\\,"))
    bl, lsr = s.loc["LS+R+BL"], s.loc["LS+R"]
    (TAB / "f_escalabilidad.tex").write_text(r"""\begin{table}[H]
\centering\footnotesize\setlength{\tabcolsep}{4pt}
\caption{E4c: costo de la búsqueda local según $n$ (4.4 vueltas por bus, T1; mediana de 3 semillas, y media de las vueltas no atendidas). $^{*}$Las tres ejecuciones de LS+R+BL alcanzaron el límite de 600\,s; ese tamaño se excluye de las pendientes. BL: LS+R+BL.}\label{tab:f-esc}
\begin{tabular}{rrrrrrrrrr}
\toprule
& & \multicolumn{3}{c}{Tiempo (mediana)} & \multicolumn{2}{c}{Evaluaciones de $p_j(s)$} & & \multicolumn{2}{c}{No atendidas} \\
\cmidrule(lr){3-5}\cmidrule(lr){6-7}\cmidrule(lr){9-10}
$n$ & $m$ & LS+R (ms) & BL (s) & Razón & LS+R & BL & Iter. & LS+R & BL \\
\midrule
""" + "\n".join(filas) + "\n" + r"""\midrule
\multicolumn{10}{l}{\makecell[l]{Pendiente log-log ($n$ = """ + f"{int(bl.n_min)}--{int(bl.n_max)}" + r"""): tiempo """
        + f"{lsr.pendiente_tiempo:.2f} (LS+R) y {bl.pendiente_tiempo:.2f} (LS+R+BL);" + r"\\" + " evaluaciones de $p_j(s)$: "
        f"{lsr.pendiente_evals_p:.2f} y {bl.pendiente_evals_p:.2f}; iteraciones de LS+R+BL: {bl.pendiente_iteraciones:.2f}." + r"""}} \\
\bottomrule
\end{tabular}
\end{table}
""", encoding="utf-8")


def robustez() -> None:
    r = pd.read_csv(RES / "resumen_robustez.csv")
    filas = []
    for (t, sg, sd), g in r.groupby(["trafico", "sigma", "sigma_dia"], sort=False):
        g = g.set_index("algoritmo")
        for k, a in enumerate(("LS", "LS+R", "LS+R+BL")):
            x = g.loc[a]
            esc = (f"\\makecell[l]{{{t}, $\\sigma={sg:.2f}$" + (f"\\\\$\\sigma_d={sd:.2f}$" if sd else "") + "}") if k == 0 else ""
            filas.append(f"{esc} & {a} & {x.vueltas_fuera_ventana_pct:.2f} & {x.retraso_medio_min:.2f} & "
                         f"{x.retraso_max_min:.1f} & {x.almuerzos_fuera_pct:.2f} & {x.buses_horas_extra_pct:.2f} & "
                         f"{x.Lmax_plan_h:.2f} & {x.Lmax_real_h:.2f} \\\\")
        filas.append(r"\midrule")
    filas = filas[:-1]
    (TAB / "f_robustez.tex").write_text(r"""\begin{table}[H]
\centering\footnotesize\setlength{\tabcolsep}{3.5pt}
\caption{E5: robustez de los planes en las 35 rutas (media de las rutas; 200 réplicas por ruta, semilla 2026).}\label{tab:f-robustez}
\begin{tabular}{llrrrrrrr}
\toprule
Escenario & Plan & \makecell{Salen\\tarde (\%)} & \makecell{Retraso\\medio (min)} & \makecell{Retraso\\máx. (min)} & \makecell{Almuerzo\\tarde (\%)} & \makecell{Horas\\extra (\%)} & \makecell{$\Lmax$\\plan (h)} & \makecell{$\Lmax$\\real (h)} \\
\midrule
""" + "\n".join(filas) + "\n" + r"""\bottomrule
\end{tabular}
\end{table}
""", encoding="utf-8")


def anexo_rutas() -> None:
    j = pd.read_csv(RES / "rutas_bl_vs_lsr.csv")
    filas = []
    for ruta, g in j.groupby("ruta"):
        g = g.set_index("trafico")
        cel = []
        for t in ("T1", "T2"):
            x = g.loc[t]
            cel.append(f"{int(x.no_atendidas_ls)} & {x.Lmax_min_ls / 60:.2f} & {x.Lmax_min_r / 60:.2f} & "
                       f"{int(x.no_atendidas_bl)} & {x.Lmax_min_bl / 60:.2f}")
        filas.append(f"{ruta} & " + " & ".join(cel) + r" \\")
    (TAB / "anexo_rutas_final.tex").write_text(r"""{\footnotesize\setlength{\tabcolsep}{3.5pt}
\begin{longtable}{l*{10}{c}}
\caption{Resultados por ruta: vueltas no atendidas (NA) y $\Lmax$ (h). LS+R atiende las mismas vueltas que LS.}\label{tab:anexo-rutas-final}\\
\toprule
& \multicolumn{5}{c}{T1} & \multicolumn{5}{c}{T2} \\
\cmidrule(lr){2-6}\cmidrule(lr){7-11}
Ruta & NA LS & LS & LS+R & NA BL & BL & NA LS & LS & LS+R & NA BL & BL \\
\midrule
\endhead
""" + "\n".join(filas) + "\n" + r"""\bottomrule
\end{longtable}}
""", encoding="utf-8")


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    modelo_codigo()
    hechos = ["modelo_codigo"]
    for nombre, f, req in (("optimo", optimo, "resumen_optimo.csv"), ("optimo_comun", optimo_comun, "optimo.csv"), ("rutas", rutas, "comparacion_bl_vs_lsr.csv"),
                           ("escalabilidad", escalabilidad, "resumen_escalabilidad_bl.csv"),
                           ("robustez", robustez, "resumen_robustez.csv"),
                           ("anexo_rutas", anexo_rutas, "rutas_bl_vs_lsr.csv")):
        if (RES / req).exists():
            f()
            hechos.append(nombre)
    for png in RES.glob("fig_F_*.png"):
        shutil.copy2(png, FIG / png.name)
    print("tablas:", ", ".join(hechos))


if __name__ == "__main__":
    main()
