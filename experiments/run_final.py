"""Experimentos definitivos de la entrega final: E4 (calidad y costo) y E5 (robustez).

    python -m bus_sched build                       # una vez: instancias de las 35 rutas
    python experiments/run_final.py --piloto        # piloto: comprueba el procedimiento
    python experiments/run_final.py                 # experimentos definitivos
    python experiments/run_final.py --familias optimo,rutas

El diseño está en experiments/config_final.json:

    E4a optimo            LS, LPT, LS+R, LS+R+BL frente al óptimo de B&B (46 instancias × 3 tráficos)
    E4b rutas             las cuatro heurísticas en las 35 rutas reales × 3 tráficos
    E4c escalabilidad_bl  tiempo y evaluaciones de LS+R y LS+R+BL según n (log-log)
    E5  robustez          simulación Monte Carlo de los planes de LS, LS+R y LS+R+BL

Salidas (results/FINAL/ o results/FINAL/piloto/): <familia>.csv, resumen_<familia>.csv,
metadatos.json, verificacion.json y figuras fig_F_*.png (sólo experimento completo).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from bus_sched import __version__ as PKG_VERSION  # noqa: E402
from bus_sched.algorithms import solve  # noqa: E402
from bus_sched.algorithms.bnb import schedule_value  # noqa: E402
from bus_sched.builder import random_instance  # noqa: E402
from bus_sched.metrics import compute_metrics  # noqa: E402
from bus_sched.model import Instance  # noqa: E402
from bus_sched.simulation import METRICAS, simulate  # noqa: E402
from bus_sched.traffic import get_profile  # noqa: E402
from bus_sched.validator import validate  # noqa: E402


def _importar(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ROOT / "experiments" / f"{nombre}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E2 = _importar("run_e2")             # mismas instancias pequeñas que E2
E3 = _importar("run_e3")             # CountingProfile, signature, fit_slope
CONFIG = ROOT / "experiments" / "config_final.json"
TOL = 1e-6
NOMBRES = {"ls": "LS", "lpt": "LPT", "lsr": "LS+R", "lsbl": "LS+R+BL", "bnb": "BnB"}


def resolver(inst, alg, prof, c):
    kw = {}
    if alg == "bnb":
        kw["time_limit_s"] = c.get("limite_bnb_s", 60)
    if alg == "lsbl":
        kw["time_limit_s"] = c.get("limite_bl_s", 60)
    t0 = time.perf_counter()
    s = solve(inst, alg, prof, **kw)
    return s, (time.perf_counter() - t0) * 1000


def extra_bl(s) -> dict:
    ex = s.extra if s.algorithm == "LS+R+BL" else {}
    mv = ex.get("movimientos", {})
    return {"bl_iteraciones": ex.get("iteraciones", ""), "bl_insertar": mv.get("insertar", ""),
            "bl_expulsion": mv.get("insertar_con_expulsion", ""), "bl_reubicar": mv.get("reubicar", ""),
            "bl_intercambiar": mv.get("intercambiar", ""), "bl_evaluaciones_bus": ex.get("evaluaciones_bus", ""),
            "bl_limite_alcanzado": ex.get("limite_tiempo_alcanzado", "")}


# ---------------------------------------------------------------- E4a
def instancias_optimo(c, piloto):
    todas = E2.small_instances()
    if piloto:
        keep = set(c["solo_manual_y_rutas"])
        todas = [(o, i) for o, i in todas if o == "manual" or any(i.route.startswith(r) for r in keep)]
    for seed in c["aleatorias_semillas"]:
        todas.append(("aleatoria", random_instance(c["aleatorias_n"], c["aleatorias_m"], seed=seed,
                                                   base=c["duracion_base_min"], spread=c["dispersion_base"],
                                                   route=f"ALE-{c['aleatorias_n']}x{c['aleatorias_m']}-s{seed}")))
    return todas


def fam_optimo(c, piloto):
    rows = []
    for origen, inst in instancias_optimo(c, piloto):
        for t in c["trafico"]:
            prof = get_profile(t)
            res = {a: resolver(inst, a, prof, c) for a in c["algoritmos"]}
            opt_s = res["bnb"][0]
            opt = schedule_value(opt_s)
            for a, (s, ms) in res.items():
                u, lm = schedule_value(s)
                misma = u == opt[0]
                rows.append({"instancia": inst.route, "origen": origen, "vueltas": inst.n, "buses": inst.m,
                             "trafico": t, "algoritmo": s.algorithm, "no_atendidas": u, "Lmax_min": lm,
                             "opt_no_atendidas": opt[0], "opt_Lmax_min": opt[1],
                             "optimo_probado": opt_s.extra.get("optimo_probado"),
                             "alcanza_optimo": misma and abs(lm - opt[1]) <= TOL,
                             "vueltas_perdidas": u - opt[0],
                             "brecha_vs_optimo_pct": 100 * (lm - opt[1]) / opt[1] if misma and opt[1] else None,
                             "tiempo_ms": ms, "violaciones": len(validate(s, prof)), **extra_bl(s)})
    df = pd.DataFrame(rows)
    res = (df.groupby(["trafico", "algoritmo"], sort=False)
             .agg(instancias=("instancia", "count"), alcanza_optimo=("alcanza_optimo", "sum"),
                  vueltas_perdidas=("vueltas_perdidas", "sum"),
                  instancias_con_perdida=("vueltas_perdidas", lambda x: int((x > 0).sum())),
                  brecha_media_pct=("brecha_vs_optimo_pct", "mean"),
                  brecha_max_pct=("brecha_vs_optimo_pct", "max"),
                  tiempo_medio_ms=("tiempo_ms", "mean"), tiempo_max_ms=("tiempo_ms", "max"),
                  violaciones=("violaciones", "sum"))
             .reset_index())
    res["alcanza_optimo"] = res["alcanza_optimo"].astype(int)
    return df, res


# ---------------------------------------------------------------- E4b
PROGRAMAS: dict = {}          # (ruta, tráfico, alg) -> Schedule, reutilizado por E5


def rutas_reales(c):
    files = sorted((ROOT / "data" / "instances").glob("RT*.json"))
    if len(files) != 35:
        sys.exit("Ejecute primero: python -m bus_sched build")
    insts = [Instance.load(f) for f in files]
    if c.get("rutas"):
        insts = [i for i in insts if i.route in c["rutas"]]
    return insts


def fam_rutas(c, piloto):
    rows = []
    for inst in rutas_reales(c):
        for t in c["trafico"]:
            prof = get_profile(t)
            for a in c["algoritmos"]:
                s, ms = resolver(inst, a, prof, c)
                PROGRAMAS[(inst.route, t, a)] = s
                m = compute_metrics(s, prof)
                rows.append({"ruta": inst.route, "buses": inst.m, "vueltas": inst.n, "trafico": t,
                             "algoritmo": s.algorithm, "no_atendidas": len(s.unassigned),
                             "Lmax_min": schedule_value(s)[1], "cota_min": m["cota_inferior_h"] * 60,
                             "brecha_pct": m["gap_vs_cota_pct"], "desbalance_min": m["desbalance_h"] * 60,
                             "tiempo_ms": ms, "violaciones": len(validate(s, prof)),
                             "firma": E3.signature(s), **extra_bl(s)})
    df = pd.DataFrame(rows)
    base = df[df.algoritmo == "LS+R"].set_index(["ruta", "trafico"])
    bl = df[df.algoritmo == "LS+R+BL"].set_index(["ruta", "trafico"])
    ls = df[df.algoritmo == "LS"].set_index(["ruta", "trafico"])
    res = (df.groupby(["trafico", "algoritmo"], sort=False)
             .agg(rutas=("ruta", "count"), no_atendidas=("no_atendidas", "sum"),
                  Lmax_medio_min=("Lmax_min", "mean"), brecha_media_pct=("brecha_pct", "mean"),
                  tiempo_total_s=("tiempo_ms", lambda x: x.sum() / 1000),
                  tiempo_medio_ms=("tiempo_ms", "mean"), tiempo_max_ms=("tiempo_ms", "max"),
                  violaciones=("violaciones", "sum"))
             .reset_index())
    if len(bl) and len(base):
        j = base.merge(bl, how="left", left_index=True, right_index=True, suffixes=("_r", "_bl")).join(ls[["no_atendidas", "Lmax_min"]]
                                                            .rename(columns=lambda x: x + "_ls"))
        j["recupera"] = j["no_atendidas_r"] - j["no_atendidas_bl"]
        j["mejora_Lmax_min"] = j["Lmax_min_r"] - j["Lmax_min_bl"]
        j["mejora_vs_ls_min"] = j["Lmax_min_ls"] - j["Lmax_min_bl"]
        comp = (j.reset_index().groupby("trafico")
                 .agg(rutas=("ruta", "count"),
                      rutas_que_recuperan=("recupera", lambda x: int((x > 0).sum())),
                      vueltas_recuperadas=("recupera", "sum"),
                      mejora_Lmax_media_min=("mejora_Lmax_min", "mean"),
                      mejora_Lmax_max_min=("mejora_Lmax_min", "max"),
                      limite_alcanzado=("bl_limite_alcanzado_bl", lambda x: int((x == True).sum())))  # noqa: E712
                 .reset_index())
        jj = j.reset_index()
        comp["rutas_mismo_U_menor_Lmax"] = [int(((jj.trafico == t) & (jj.recupera == 0)
                                                 & (jj.mejora_Lmax_min > TOL)).sum()) for t in comp.trafico]
        comp["mejora_Lmax_media_mismo_U_min"] = [
            jj[(jj.trafico == t) & (jj.recupera == 0)].mejora_Lmax_min.mean() for t in comp.trafico]
        comp.to_csv(OUT / "comparacion_bl_vs_lsr.csv", index=False, float_format="%.4f")
        j.reset_index().to_csv(OUT / "rutas_bl_vs_lsr.csv", index=False, float_format="%.4f")
    return df, res


# ---------------------------------------------------------------- E4c
def fam_escalabilidad_bl(c, piloto):
    rows = []
    for n in c["tamanos_n"]:
        m = max(1, round(n / c["vueltas_por_bus"]))
        for seed in c["semillas"]:
            inst = random_instance(n, m, seed=seed, base=c["duracion_base_min"],
                                   spread=c["dispersion_base"], route=f"ESCBL-{n}-s{seed}")
            for t in c["trafico"]:
                prof = get_profile(t)
                for a in c["algoritmos"]:
                    cont = E3.CountingProfile(prof)
                    kw = {"time_limit_s": c["limite_bl_s"]} if a == "lsbl" else {}
                    t0 = time.perf_counter()
                    s = solve(inst, a, cont, **kw)
                    ms = (time.perf_counter() - t0) * 1000
                    rows.append({"n": n, "m": m, "semilla": seed, "trafico": t, "algoritmo": s.algorithm,
                                 "tiempo_ms": ms, "evals_p": cont.calls,
                                 "no_atendidas": len(s.unassigned), "Lmax_min": schedule_value(s)[1],
                                 "violaciones": len(validate(s, prof)), **extra_bl(s)})
    df = pd.DataFrame(rows)
    res = (df.groupby(["algoritmo", "n"], sort=False)
             .agg(m=("m", "first"), tiempo_ms_mediana=("tiempo_ms", "median"),
                  evals_p_mediana=("evals_p", "median"),
                  bl_iteraciones_mediana=("bl_iteraciones", lambda x: pd.to_numeric(x, errors="coerce").median()),
                  bl_evaluaciones_bus_mediana=("bl_evaluaciones_bus",
                                               lambda x: pd.to_numeric(x, errors="coerce").median()))
             .reset_index())
    pendientes_escalabilidad(df).to_csv(OUT / "pendientes_escalabilidad_bl.csv", index=False, float_format="%.3f")
    return df, res


def pendientes_escalabilidad(df: pd.DataFrame) -> pd.DataFrame:
    """Pendientes log-log por algoritmo. Los tamaños en que alguna ejecución de la búsqueda local
    alcanzó el límite de tiempo se excluyen: ahí el tiempo mide el límite, no el algoritmo."""
    lim = df.bl_limite_alcanzado.astype(str).str.lower().eq("true")
    cortados = set(df.loc[lim, "n"])
    filas = []
    for a, g in df.groupby("algoritmo", sort=False):
        g = g[~g.n.isin(cortados)]
        if g.n.nunique() < 2:
            continue
        fila = {"algoritmo": a, "n_min": int(g.n.min()), "n_max": int(g.n.max()),
                "pendiente_tiempo": E3.fit_slope(g, "tiempo_ms"), "pendiente_evals_p": E3.fit_slope(g, "evals_p")}
        it = pd.to_numeric(g.bl_iteraciones, errors="coerce")
        if it.notna().all():
            g = g.assign(bl_iteraciones=it, bl_evaluaciones_bus=pd.to_numeric(g.bl_evaluaciones_bus, errors="coerce"))
            fila["pendiente_iteraciones"] = E3.fit_slope(g, "bl_iteraciones")
            fila["pendiente_evaluaciones_bus"] = E3.fit_slope(g, "bl_evaluaciones_bus")
        filas.append(fila)
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- E5
def fam_robustez(c, piloto):
    rows = []
    for inst in rutas_reales(c):
        for t in c["trafico"]:
            prof = get_profile(t)
            for a in c["algoritmos"]:
                s = PROGRAMAS.get((inst.route, t, a))
                if s is None:
                    s, _ = resolver(inst, a, prof, {"limite_bl_s": 60})
                    PROGRAMAS[(inst.route, t, a)] = s
                for e in c["escenarios"]:
                    r = simulate(s, prof, e["sigma"], c["replicas"], c["semilla"], e["sigma_dia"])
                    rows.append({"ruta": inst.route, "trafico": t, "algoritmo": s.algorithm,
                                 "sigma": e["sigma"], "sigma_dia": e["sigma_dia"],
                                 "Lmax_plan_h": schedule_value(s)[1] / 60,
                                 **{k: r[k] for k in METRICAS}, **{k + "_p95": r[k + "_p95"] for k in METRICAS}})
    df = pd.DataFrame(rows)
    res = (df.groupby(["trafico", "sigma", "sigma_dia", "algoritmo"], sort=False)
             .agg(rutas=("ruta", "count"), **{k: (k, "mean") for k in METRICAS},
                  Lmax_plan_h=("Lmax_plan_h", "mean"))
             .reset_index())
    res["aumento_Lmax_pct"] = 100 * (res.Lmax_real_h - res.Lmax_plan_h) / res.Lmax_plan_h
    return df, res


FAMILIAS = {"optimo": fam_optimo, "rutas": fam_rutas, "escalabilidad_bl": fam_escalabilidad_bl,
            "robustez": fam_robustez}


# ---------------------------------------------------------------- controles
def controles(dfs) -> list[dict]:
    ch = []

    def add(nombre, ok, detalle=""):
        ch.append({"control": nombre, "resultado": "OK" if ok else "FALLA", "detalle": detalle})

    for fam, df in dfs.items():
        if "violaciones" in df:
            add(f"{fam}: todas las soluciones pasan el validador", int(df.violaciones.sum()) == 0,
                f"{int(df.violaciones.sum())} violaciones")
    if "optimo" in dfs:
        d = dfs["optimo"]
        peor = d[(d.no_atendidas < d.opt_no_atendidas) |
                 ((d.no_atendidas == d.opt_no_atendidas) & (d.Lmax_min < d.opt_Lmax_min - 1e-6))]
        add("optimo: ninguna heurística supera al óptimo de B&B", peor.empty, f"{len(peor)} casos")
        add("optimo: B&B prueba el óptimo en todas las instancias",
            bool(d[d.algoritmo == "BnB"].optimo_probado.all()))
    for fam in ("optimo", "rutas"):
        if fam not in dfs:
            continue
        d = dfs[fam]
        key = ["instancia", "trafico"] if fam == "optimo" else ["ruta", "trafico"]
        r = d[d.algoritmo == "LS+R"].set_index(key)
        b = d[d.algoritmo == "LS+R+BL"].set_index(key)
        jj = r.merge(b, how="left", left_index=True, right_index=True, suffixes=("_r", "_b"))
        malos = jj[(jj.no_atendidas_b > jj.no_atendidas_r) |
                   ((jj.no_atendidas_b == jj.no_atendidas_r) & (jj.Lmax_min_b > jj.Lmax_min_r + 1e-6))]
        add(f"{fam}: LS+R+BL nunca es peor que LS+R", malos.empty, f"{len(malos)} casos")
        lim = pd.to_numeric(b.bl_limite_alcanzado.replace({True: 1, False: 0, "": 0}), errors="coerce").sum()
        add(f"{fam}: la búsqueda local termina antes del límite de tiempo", lim == 0, f"{int(lim)} casos")
    if "rutas" in dfs and PROGRAMAS:                       # reproducibilidad
        d = dfs["rutas"]
        for (ruta, t, a), s in list(PROGRAMAS.items())[:6]:
            if a not in ("ls", "lsr", "lsbl"):
                continue
            inst = s.instance
            s2, _ = resolver(inst, a, get_profile(t), {"limite_bl_s": 60})
            add(f"reproducible: {ruta} {t} {s.algorithm} da el mismo programa al repetir",
                E3.signature(s2) == E3.signature(s))
    if "robustez" in dfs:
        d = dfs["robustez"]
        add("robustez: métricas finitas y no negativas",
            bool((d[list(METRICAS)] >= 0).all().all() and d[list(METRICAS)].notna().all().all()))
    return ch


# ---------------------------------------------------------------- figuras
COLORES = {"LS": "#9B1B30", "LPT": "#B8860B", "LS+R": "#1F6FB4", "LS+R+BL": "#2A9D5C"}   # validada
INK, MUTED, GRID = "#222222", "#666666", "#E3E3E3"


def figuras(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                         "axes.spines.right": False, "figure.dpi": 160})
    algs4 = ["LS", "LPT", "LS+R", "LS+R+BL"]

    if "optimo" in res and (OUT / "optimo.csv").exists():
        d = pd.read_csv(OUT / "optimo.csv")
        fig, ax = plt.subplots(figsize=(6.4, 2.9))
        traf = list(dict.fromkeys(d.trafico))
        medias, etiquetas = {}, []
        for t in traf:
            g = d[d.trafico == t]
            piv = g.pivot_table(index="instancia", columns="algoritmo", values="vueltas_perdidas")
            comun = piv[(piv[algs4] == 0).all(axis=1)].index
            medias[t] = g[g.instancia.isin(comun)].groupby("algoritmo").brecha_vs_optimo_pct.mean()
            etiquetas.append(f"{t}\n({len(comun)} instancias)")
        w = 0.19
        for k, a in enumerate(algs4):
            vals = [float(medias[t][a]) for t in traf]
            xs = [i + (k - 1.5) * w for i in range(len(traf))]
            ax.bar(xs, vals, w * 0.9, color=COLORES[a], label=a)
            for x, v in zip(xs, vals):
                ax.text(x, v + 0.08, f"{v:.1f}", ha="center", va="bottom", fontsize=6.5, color=INK)
        ax.set_xticks(range(len(traf)), etiquetas)
        ax.set_ylabel("Brecha media frente al óptimo (%)\nconjunto común")
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
        ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.16), fontsize=8)
        fig.tight_layout()
        fig.savefig(OUT / "fig_F_optimo.png", bbox_inches="tight")
        plt.close(fig)

    if "rutas" in res and (OUT / "rutas_bl_vs_lsr.csv").exists():
        j = pd.read_csv(OUT / "rutas_bl_vs_lsr.csv")
        traf = [t for t in ("T1", "T2") if t in set(j.trafico)]
        fig, axes = plt.subplots(1, len(traf), figsize=(6.4, 2.9), sharey=True, squeeze=False)
        for ax, t in zip(axes[0], traf):
            g = j[j.trafico == t].sort_values("Lmax_min_ls")
            y = range(len(g))
            ax.scatter(g.Lmax_min_ls / 60, y, s=10, color=COLORES["LS"], label="LS", zorder=3)
            ax.scatter(g.Lmax_min_r / 60, y, s=10, color=COLORES["LS+R"], label="LS+R", zorder=3)
            ax.scatter(g.Lmax_min_bl / 60, y, s=10, color=COLORES["LS+R+BL"], label="LS+R+BL", zorder=3)
            for yy, (_, row) in zip(y, g.iterrows()):
                ax.plot([row.Lmax_min_bl / 60, row.Lmax_min_ls / 60], [yy, yy], color=GRID, lw=1, zorder=1)
            ax.set_title(f"Tráfico {t}", fontsize=9, color=INK)
            ax.set_xlabel("$L_{max}$ (h)")
            ax.set_yticks([])
            ax.xaxis.grid(True, color=GRID)
            ax.set_axisbelow(True)
        axes[0][0].set_ylabel("35 rutas (ordenadas por $L_{max}$ de LS)")
        axes[0][0].legend(frameon=False, fontsize=7.5, loc="lower right")
        fig.tight_layout()
        fig.savefig(OUT / "fig_F_rutas.png", bbox_inches="tight")
        plt.close(fig)

    if "escalabilidad_bl" in res:
        r = res["escalabilidad_bl"]
        from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator
        crudo = pd.read_csv(OUT / "escalabilidad_bl.csv")
        cortados = set(crudo.loc[crudo.bl_limite_alcanzado.astype(str).str.lower().eq("true"), "n"])
        fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.7))
        for a, g in r.groupby("algoritmo", sort=False):
            for ax, col in zip(axes, ("tiempo_ms_mediana", "evals_p_mediana")):
                ax.loglog(g.n, g[col], "o-", color=COLORES[a], label=a, ms=4, lw=1.5)
                cut = g[g.n.isin(cortados)] if a == "LS+R+BL" else g.iloc[0:0]
                ax.plot(cut.n, cut[col], "o", ms=8, mfc="white", mec=COLORES[a], mew=1.5, zorder=4,
                        label="límite de 600 s alcanzado" if (a == "LS+R+BL" and len(cut)) else None)
        axes[0].set_ylabel("Tiempo (ms, mediana)")
        axes[1].set_ylabel("Evaluaciones de $p_j(s)$")
        ns = sorted(r.n.unique())
        for ax in axes:
            ax.set_xlabel("Vueltas $n$")
            ax.xaxis.set_major_locator(FixedLocator(ns))
            ax.xaxis.set_minor_locator(NullLocator())
            ax.xaxis.set_minor_formatter(NullFormatter())
            ax.set_xticklabels([str(n) for n in ns])
            ax.grid(True, which="major", color=GRID)
        h, l = axes[0].get_legend_handles_labels()
        fig.legend(h, l, frameon=False, fontsize=7.5, ncol=3, loc="upper center")
        fig.tight_layout(rect=(0, 0, 1, 0.9))
        fig.savefig(OUT / "fig_F_escalabilidad_bl.png", bbox_inches="tight")
        plt.close(fig)

    if "robustez" in res:
        r = res["robustez"]
        r0 = r[r.sigma_dia == 0]
        traf = list(dict.fromkeys(r0.trafico))
        fig, axes = plt.subplots(1, len(traf), figsize=(6.4, 2.7), sharey=True, squeeze=False)
        for ax, t in zip(axes[0], traf):
            for a, g in r0[r0.trafico == t].groupby("algoritmo", sort=False):
                ax.plot(g.sigma, g.vueltas_fuera_ventana_pct, "o-", color=COLORES[a], label=a, ms=4, lw=1.5)
            ax.set_title(f"Tráfico {t}", fontsize=9, color=INK)
            ax.set_xlabel("$\\sigma$ (variación por vuelta)")
            ax.yaxis.grid(True, color=GRID)
            ax.set_axisbelow(True)
        axes[0][0].set_ylabel("Vueltas que salen tarde (%)")
        axes[0][0].legend(frameon=False, fontsize=8)
        fig.tight_layout()
        fig.savefig(OUT / "fig_F_robustez.png", bbox_inches="tight")
        plt.close(fig)


# ---------------------------------------------------------------- principal
def metadatos(cfg, familias, piloto, inicio, fin) -> dict:
    def git(*a):
        try:
            return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        except OSError:
            return ""
    import os
    return {"experimento": "FINAL (E4, E5)", "piloto": piloto, "familias": familias,
            "configuracion": cfg, "inicio": inicio, "fin": fin,
            "commit": git("rev-parse", "--short", "HEAD"),
            "cambios_sin_commit": bool(git("status", "--porcelain", "--", "src", "experiments")),
            "bus_sched": PKG_VERSION, "python": platform.python_version(),
            "sistema": f"{platform.system()} {platform.release()}", "procesador": platform.machine(),
            "nucleos": os.cpu_count(), "pandas": pd.__version__}


def main(argv=None) -> None:
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--piloto", action="store_true")
    ap.add_argument("--familias", default=",".join(FAMILIAS))
    args = ap.parse_args(argv)
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    OUT = ROOT / "results" / "FINAL" / ("piloto" if args.piloto else "")
    OUT.mkdir(parents=True, exist_ok=True)
    fams = [f.strip() for f in args.familias.split(",") if f.strip()]
    inicio = datetime.now().isoformat(timespec="seconds")
    dfs, res = {}, {}
    for f in fams:
        c = dict(cfg["familias"][f])
        if args.piloto:
            c.update(cfg["piloto"].get(f, {}))
        t0 = time.perf_counter()
        df, r = FAMILIAS[f](c, args.piloto)
        df.to_csv(OUT / f"{f}.csv", index=False, float_format="%.4f")
        r.to_csv(OUT / f"resumen_{f}.csv", index=False, float_format="%.4f")
        dfs[f], res[f] = df, r
        print(f"{f}: {len(df)} filas en {time.perf_counter() - t0:.1f} s")
    ch = controles(dfs)
    (OUT / "verificacion.json").write_text(json.dumps(ch, ensure_ascii=False, indent=2), encoding="utf-8")
    fin = datetime.now().isoformat(timespec="seconds")
    (OUT / "metadatos.json").write_text(json.dumps(metadatos(cfg, fams, args.piloto, inicio, fin),
                                                   ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.piloto:
        figuras(res)
    ok = sum(c["resultado"] == "OK" for c in ch)
    print(f"controles: {ok}/{len(ch)} OK")
    for c in ch:
        if c["resultado"] != "OK":
            print("  FALLA:", c["control"], c["detalle"])
    if ok != len(ch):
        sys.exit(1)


OUT = ROOT / "results" / "FINAL"

if __name__ == "__main__":
    main()
