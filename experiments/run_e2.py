"""Experimento E2: heurísticas frente al óptimo en instancias pequeñas (reproducible).

    python -m bus_sched build
    python experiments/run_e2.py

E2a  36 instancias pequeñas × {T0, T1, T2} × {LS, LPT, LS+R, B&B}:
     la instancia manual y un fragmento de cada una de las 35 rutas
     (10 vueltas repartidas en la jornada: una de cada ⌊n/10⌋, 3 buses).
E2b  equivalencia B&B = fuerza bruta en 30 instancias diminutas × 3 tráficos
     (malla de 5 min, la misma para ambos).
E2c  tiempo de B&B según el tamaño (6 a 14 vueltas, 4 buses, tráfico T1, 5 semillas).

Salidas: results/E2_pequenas.csv, E2_resumen.csv, E2_equivalencia.csv,
E2_escalabilidad.csv y figuras fig_E2_*.png, fig_gantt_manual_BnB_T2.png.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from bus_sched.algorithms import solve  # noqa: E402
from bus_sched.algorithms.bnb import schedule_value  # noqa: E402
from bus_sched.algorithms.reference import brute_force  # noqa: E402
from bus_sched.builder import manual_instance, random_instance, subinstance  # noqa: E402
from bus_sched.model import Instance  # noqa: E402
from bus_sched.traffic import get_profile  # noqa: E402
from bus_sched.validator import validate  # noqa: E402
from bus_sched.viz import gantt  # noqa: E402

RES = ROOT / "results"
RES.mkdir(exist_ok=True)
COLORS = {"LS": "#9B1B30", "LPT": "#B8860B", "LS+R": "#1F6FB4", "BnB": "#1F6FB4"}   # paleta validada
INK, MUTED, GRID = "#222222", "#666666", "#E3E3E3"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 160})
TRAFFIC = ("T0", "T1", "T2")
TOL = 1e-6


def small_instances() -> list[tuple[str, Instance]]:
    files = sorted((ROOT / "data" / "instances").glob("RT*.json"))
    if len(files) != 35:
        sys.exit("Ejecute primero: python -m bus_sched build")
    out = [("manual", manual_instance())]
    for f in files:
        inst = Instance.load(f)
        out.append(("fragmento", subinstance(inst, first=10, m=3, every=max(1, inst.n // 10))))
    return out


# ===================================================================== E2a
def e2a(insts):
    rows = []
    for tname in TRAFFIC:
        prof = get_profile(tname)
        for origin, inst in insts:
            res = {}
            for alg in ("ls", "lpt", "lsr", "bnb"):
                s = solve(inst, alg, prof)
                res[alg] = (s, len(validate(s, prof)))
            opt = schedule_value(res["bnb"][0])
            for alg, (s, nviol) in res.items():
                u, lm = schedule_value(s)
                same_att = u == opt[0]
                rows.append({
                    "instancia": inst.route, "origen": origin, "vueltas": inst.n, "buses": inst.m,
                    "trafico": tname, "algoritmo": s.algorithm,
                    "atendidas": inst.n - u, "no_atendidas": u, "Lmax_min": lm,
                    "opt_no_atendidas": opt[0], "opt_Lmax_min": opt[1],
                    "alcanza_optimo": same_att and abs(lm - opt[1]) <= TOL,
                    "vueltas_perdidas": u - opt[0],
                    "brecha_vs_optimo_pct": 100 * (lm - opt[1]) / opt[1] if same_att and opt[1] else None,
                    "tiempo_ms": s.runtime_s * 1000,
                    "nodos": s.extra.get("nodos"), "optimo_probado": s.extra.get("optimo_probado"),
                    "violaciones": nviol,
                })
    df = pd.DataFrame(rows)
    df.to_csv(RES / "E2_pequenas.csv", index=False, float_format="%.4f")
    agg = (df.groupby(["trafico", "algoritmo"], sort=False)
             .agg(instancias=("instancia", "count"),
                  alcanza_optimo=("alcanza_optimo", "sum"),
                  no_atendidas=("no_atendidas", "sum"),
                  vueltas_perdidas=("vueltas_perdidas", "sum"),
                  instancias_con_perdida=("vueltas_perdidas", lambda x: int((x > 0).sum())),
                  brecha_media_pct=("brecha_vs_optimo_pct", "mean"),
                  brecha_max_pct=("brecha_vs_optimo_pct", "max"),
                  tiempo_medio_ms=("tiempo_ms", "mean"),
                  tiempo_max_ms=("tiempo_ms", "max"),
                  violaciones=("violaciones", "sum"))
             .reset_index())
    agg["alcanza_optimo"] = agg["alcanza_optimo"].astype(int)
    agg.to_csv(RES / "E2_resumen.csv", index=False, float_format="%.3f")
    return df, agg


# ===================================================================== E2b
def e2b():
    rows = []
    cases = [(n, m, seed) for n, m in ((3, 1), (3, 2), (4, 2), (5, 2), (5, 3)) for seed in range(6)]
    for tname in TRAFFIC:
        prof = get_profile(tname)
        for n, m, seed in cases:
            inst = random_instance(n, m, seed=seed, base=150, route=f"MINI-{n}x{m}-s{seed}")
            b = solve(inst, "bnb", prof, step=5)
            f = brute_force(inst, prof, step=5)
            vb, vf = schedule_value(b), schedule_value(f)
            rows.append({"instancia": inst.route, "vueltas": n, "buses": m, "trafico": tname,
                         "bnb_no_atendidas": vb[0], "bnb_Lmax_min": vb[1],
                         "fb_no_atendidas": vf[0], "fb_Lmax_min": vf[1],
                         "iguales": vb[0] == vf[0] and abs(vb[1] - vf[1]) <= TOL,
                         "bnb_ms": b.runtime_s * 1000, "fb_ms": f.runtime_s * 1000,
                         "fb_hojas": f.extra["hojas_evaluadas"],
                         "violaciones": len(validate(b, prof)) + len(validate(f, prof))})
    df = pd.DataFrame(rows)
    df.to_csv(RES / "E2_equivalencia.csv", index=False, float_format="%.4f")
    return df


# ===================================================================== E2c
def e2c():
    rows = []
    prof = get_profile("T1")
    for n in (6, 8, 10, 12, 14):
        for seed in range(5):
            inst = random_instance(n, 4, seed=seed)
            b = solve(inst, "bnb", prof)
            rows.append({"vueltas": n, "buses": 4, "semilla": seed, "tiempo_s": b.runtime_s,
                         "nodos": b.extra["nodos"], "optimo_probado": b.extra["optimo_probado"]})
    df = pd.DataFrame(rows)
    df.to_csv(RES / "E2_escalabilidad.csv", index=False, float_format="%.4f")
    return df


# ===================================================================== figuras
def fig_e2(df):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
    x = range(len(TRAFFIC))
    w = 0.27
    labels = ["T0 sin tráfico", "T1 normalizado", "T2 pesimista"]
    for k, alg in enumerate(("LS", "LPT", "LS+R")):
        sub = df[df.algoritmo == alg]
        opt = [int(sub[sub.trafico == t].alcanza_optimo.sum()) for t in TRAFFIC]
        tot = [int((sub.trafico == t).sum()) for t in TRAFFIC]
        gap = [sub[sub.trafico == t].brecha_vs_optimo_pct.mean() for t in TRAFFIC]
        xs = [i + (k - 1) * w for i in x]
        axes[0].bar(xs, [100 * a / b for a, b in zip(opt, tot)], w - 0.03, color=COLORS[alg],
                    label=alg)
        axes[1].bar(xs, gap, w - 0.03, color=COLORS[alg], label=alg)
        for xi, a, b in zip(xs, opt, tot):
            axes[0].text(xi, 100 * a / b, f"{a}/{b}", ha="center", va="bottom", fontsize=7, color=INK)
        for xi, v in zip(xs, gap):
            axes[1].text(xi, v, f"{v:.1f}", ha="center", va="bottom", fontsize=7, color=INK)
    titles = ("Instancias en que la heurística alcanza el óptimo (%)",
              "Brecha media de L_max frente al óptimo (%)")
    for ax, t in zip(axes, titles):
        ax.set_xticks(list(x))
        ax.set_xticklabels(labels)
        ax.set_title(t, loc="left", fontsize=10, color=INK)
        ax.grid(axis="y", color=GRID)
        ax.set_axisbelow(True)
    axes[0].set_ylim(0, 110)
    axes[0].legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(RES / "fig_E2_optimalidad.png")
    plt.close(fig)


def fig_e2c(df):
    fig, ax = plt.subplots(figsize=(6, 3.0))
    g = df.groupby("vueltas").tiempo_s
    ns = list(g.groups)
    ax.plot(ns, g.median(), color=COLORS["BnB"], lw=2, marker="o", ms=5, label="mediana")
    ax.plot(ns, g.max(), color=COLORS["BnB"], lw=2, ls="--", marker="s", ms=5, label="máximo")
    for n, v in zip(ns, g.max()):
        ax.annotate(f"{v:.1f} s", (n, v), xytext=(0, 7), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_yscale("log")
    ax.set_ylim(top=g.max().max() * 4)
    ax.set_xticks(ns)
    ax.set_xlabel("Vueltas de la instancia (4 buses, tráfico T1)")
    ax.set_ylabel("Tiempo de B&B (s, escala log)")
    ax.set_title("Tiempo de Ramificación y Poda según el tamaño", loc="left", fontsize=10)
    ax.grid(color=GRID)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(RES / "fig_E2_tiempos_bnb.png")
    plt.close(fig)


def fig_gantt_bnb():
    t2 = get_profile("T2")
    gantt(solve(manual_instance(), "bnb", t2), t2, RES / "fig_gantt_manual_BnB_T2.png")


def main():
    t0 = time.time()
    insts = small_instances()
    df, agg = e2a(insts)
    fig_e2(df)
    eq = e2b()
    sc = e2c()
    fig_e2c(sc)
    fig_gantt_bnb()
    print("E2a\n", agg.to_string(index=False))
    print(f"\nE2b: {int(eq.iguales.sum())}/{len(eq)} casos con B&B = fuerza bruta; "
          f"violaciones = {int(eq.violaciones.sum())}")
    print("\nE2c\n", sc.groupby("vueltas").agg(mediana_s=("tiempo_s", "median"),
                                               max_s=("tiempo_s", "max"),
                                               nodos_max=("nodos", "max"),
                                               probados=("optimo_probado", "sum")).to_string())
    print(f"\nListo en {time.time() - t0:.0f} s. Resultados en {RES}")


if __name__ == "__main__":
    main()
