"""Experimento E3: diseño experimental definitivo, piloto y experimentos preliminares.

    python -m bus_sched build                     # una vez: instancias de las 35 rutas
    python experiments/run_e3.py --piloto         # piloto: comprueba el procedimiento (unos segundos)
    python experiments/run_e3.py                  # experimentos preliminares completos
    python experiments/run_e3.py --familias escalabilidad,exacto

El diseño (preguntas, tamaños, semillas, repeticiones, escenarios) está en
experiments/config_e3.json. Por cada ejecución se registra:

    tiempo (mediana, mínimo y máximo de las repeticiones, en ms),
    memoria pico (tracemalloc, en KiB),
    evaluaciones de p_j(s) solicitadas por el algoritmo (operación dominante),
    nodos de Ramificación y Poda,
    vueltas atendidas, L_max, cota inferior, brecha, desbalance,
    violaciones del validador y una firma del programa (para reproducibilidad).

Salidas (results/E3/ o results/E3/piloto/):
    <familia>.csv          una fila por instancia × algoritmo × tráfico
    resumen_<familia>.csv  agregados
    metadatos.json         configuración, semillas, entorno y commit
    verificacion.json      sólo piloto: controles de validez, coherencia y reproducibilidad
    fig_E3_*.png           figuras (sólo experimento completo)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
import tracemalloc
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402

from bus_sched import __version__ as PKG_VERSION  # noqa: E402
from bus_sched.algorithms import ALGORITHMS, solve  # noqa: E402
from bus_sched.builder import random_instance  # noqa: E402
from bus_sched.metrics import compute_metrics  # noqa: E402
from bus_sched.model import Instance  # noqa: E402
from bus_sched.traffic import get_profile  # noqa: E402
from bus_sched.validator import validate  # noqa: E402

CONFIG = ROOT / "experiments" / "config_e3.json"
TOL = 1e-6


# ---------------------------------------------------------------- instrumentación
class CountingProfile:
    """Envuelve un perfil de tráfico y cuenta las evaluaciones de p_j(s)."""

    def __init__(self, profile):
        self._p = profile
        self.calls = 0

    def travel_time(self, start, base):
        self.calls += 1
        return self._p.travel_time(start, base)

    def __getattr__(self, name):
        return getattr(self._p, name)


def signature(sch) -> str:
    """Firma del programa: cambia si cambia alguna asignación (no el tiempo)."""
    items = sorted((a.job_id, a.bus_id, round(a.start, 6)) for a in sch.assignments.values())
    items.append(("NA", tuple(sorted(sch.unassigned))))
    return hashlib.sha1(repr(items).encode()).hexdigest()[:12]


def measure(inst, alg, profile, reps, extra_kw=None) -> dict:
    kw = extra_kw or {}
    times, sch = [], None
    for _ in range(max(1, reps)):
        t0 = time.perf_counter()
        sch = solve(inst, alg, profile, **kw)
        times.append((time.perf_counter() - t0) * 1000)
    counting = CountingProfile(profile)
    tracemalloc.start()
    solve(inst, alg, counting, **kw)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    errs = validate(sch, profile)
    m = compute_metrics(sch, profile)
    loads = sch.bus_loads().values()
    return {
        "algoritmo": sch.algorithm, "atendidas": len(sch.assignments),
        "no_atendidas": len(sch.unassigned), "Lmax_min": max(loads) if loads else 0.0,
        "cota_min": m["cota_inferior_h"] * 60, "brecha_pct": m["gap_vs_cota_pct"],
        "desbalance_min": m["desbalance_h"] * 60,
        "tiempo_ms_mediana": statistics.median(times), "tiempo_ms_min": min(times),
        "tiempo_ms_max": max(times), "memoria_pico_kib": peak / 1024,
        "evals_p": counting.calls, "nodos": sch.extra.get("nodos", ""),
        "optimo_probado": sch.extra.get("optimo_probado", ""),
        "violaciones": len(errs), "firma": signature(sch),
    }


# ---------------------------------------------------------------- familias
def fam_escalabilidad(c):
    rows = []
    for n in c["tamanos_n"]:
        m = max(1, round(n / c["vueltas_por_bus"]))
        for seed in c["semillas"]:
            inst = random_instance(n, m, seed=seed, base=c["duracion_base_min"],
                                   spread=c["dispersion_base"], route=f"ESC-{n}-s{seed}")
            for t in c["trafico"]:
                prof = get_profile(t)
                for alg in c["algoritmos"]:
                    r = measure(inst, alg, prof, c["repeticiones_tiempo"])
                    rows.append({"familia": "escalabilidad", "instancia": inst.route, "n": n,
                                 "m": m, "semilla": seed, "trafico": t, **r})
    return rows


def fam_exacto(c):
    rows = []
    for n in c["tamanos_n"]:
        for m in c["buses_m"]:
            for seed in c["semillas"]:
                inst = random_instance(n, m, seed=seed, base=c["duracion_base_min"],
                                       spread=c["dispersion_base"], route=f"EXA-{n}x{m}-s{seed}")
                for t in c["trafico"]:
                    prof = get_profile(t)
                    for alg in c["algoritmos"]:
                        r = measure(inst, alg, prof, c["repeticiones_tiempo"],
                                    {"time_limit_s": c.get("limite_tiempo_s", 60)})
                        rows.append({"familia": "exacto", "instancia": inst.route, "n": n, "m": m,
                                     "semilla": seed, "trafico": t, **r})
    return rows


def fam_calidad(c):
    rows = []
    n = c["n"]
    for dens in c["vueltas_por_bus"]:
        m = max(1, round(n / dens))
        for seed in c["semillas"]:
            inst = random_instance(n, m, seed=seed, base=c["duracion_base_min"],
                                   spread=c["dispersion_base"], route=f"CAL-{dens}-s{seed}")
            for t in c["trafico"]:
                prof = get_profile(t)
                for alg in c["algoritmos"]:
                    r = measure(inst, alg, prof, c["repeticiones_tiempo"])
                    rows.append({"familia": "calidad", "instancia": inst.route, "n": n, "m": m,
                                 "vueltas_por_bus": dens, "semilla": seed, "trafico": t, **r})
    return rows


def fam_rutas(c):
    rows = []
    files = sorted((ROOT / "data" / "instances").glob("RT*.json"))
    if not files:
        sys.exit("Ejecute primero: python -m bus_sched build")
    if c.get("rutas"):
        files = [f for f in files if f.stem in c["rutas"]]
    for f in files:
        inst = Instance.load(f)
        for t in c["trafico"]:
            prof = get_profile(t)
            for alg in c["algoritmos"]:
                r = measure(inst, alg, prof, c["repeticiones_tiempo"])
                rows.append({"familia": "rutas_reales", "instancia": inst.route, "n": inst.n,
                             "m": inst.m, "semilla": "", "trafico": t, **r})
    return rows


FAMILIES = {"escalabilidad": fam_escalabilidad, "exacto": fam_exacto,
            "calidad": fam_calidad, "rutas_reales": fam_rutas}
NONDET = {"tiempo_ms_mediana", "tiempo_ms_min", "tiempo_ms_max", "memoria_pico_kib"}


# ---------------------------------------------------------------- resúmenes
def summarize(name, df):
    keys = {"escalabilidad": ["algoritmo", "n"], "exacto": ["n", "m"],
            "calidad": ["trafico", "vueltas_por_bus", "algoritmo"],
            "rutas_reales": ["trafico", "algoritmo"]}[name]
    agg = {"instancias": ("instancia", "count"), "no_atendidas": ("no_atendidas", "sum"),
           "Lmax_medio_min": ("Lmax_min", "mean"), "brecha_media_pct": ("brecha_pct", "mean"),
           "tiempo_ms_mediana": ("tiempo_ms_mediana", "median"),
           "tiempo_ms_max": ("tiempo_ms_mediana", "max"),
           "memoria_pico_kib_mediana": ("memoria_pico_kib", "median"),
           "evals_p_mediana": ("evals_p", "median"), "violaciones": ("violaciones", "sum")}
    if name == "exacto":
        df = df.assign(nodos=pd.to_numeric(df["nodos"]), probado=df["optimo_probado"].astype(bool))
        agg.update(nodos_mediana=("nodos", "median"), nodos_max=("nodos", "max"),
                   optimo_probado=("probado", "sum"))
    if name == "rutas_reales":
        agg["desbalance_medio_min"] = ("desbalance_min", "mean")
    return df.groupby(keys, sort=False).agg(**agg).reset_index()


def fit_slope(df, col):
    """Pendiente de log(col) frente a log(n) usando la mediana por tamaño."""
    g = df.groupby("n")[col].median()
    xs, ys = [math.log(x) for x in g.index], [math.log(max(y, 1e-9)) for y in g.values]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)


# ---------------------------------------------------------------- piloto
def pilot_checks(first: dict, second: dict) -> list[dict]:
    checks = []
    for name, df in first.items():
        df2 = second[name]
        checks.append({"control": f"{name}: todas las soluciones son válidas",
                       "ok": bool((df["violaciones"] == 0).all())})
        cols = [c for c in df.columns if c not in NONDET]
        same = df[cols].round(6).astype(str).equals(df2[cols].round(6).astype(str))
        checks.append({"control": f"{name}: dos ejecuciones dan los mismos resultados "
                                  "(salvo tiempo y memoria)", "ok": bool(same)})
        complete = df[df["no_atendidas"] == 0]
        checks.append({"control": f"{name}: la cota inferior no supera L_max cuando se atienden todas",
                       "ok": bool((complete["cota_min"] <= complete["Lmax_min"] + TOL).all())})
        if {"LS", "LS+R"} <= set(df["algoritmo"]):
            key = [c for c in ("instancia", "trafico") if c in df]
            ls = df[df.algoritmo == "LS"].set_index(key)
            r = df[df.algoritmo == "LS+R"].set_index(key)
            ok = bool(((r["no_atendidas"] == ls["no_atendidas"]) &
                       (r["Lmax_min"] <= ls["Lmax_min"] + TOL)).all())
            checks.append({"control": f"{name}: LS+R atiende lo mismo que LS sin aumentar L_max",
                           "ok": ok})
        if name == "exacto":
            checks.append({"control": "exacto: todos los óptimos quedaron probados",
                           "ok": bool(df["optimo_probado"].astype(bool).all())})
        checks.append({"control": f"{name}: archivo con {len(df)} filas y sin valores faltantes "
                                  "en las métricas", "ok": bool(len(df) > 0 and
                       not df[["atendidas", "Lmax_min", "tiempo_ms_mediana", "evals_p"]].isna().any().any())})
    return checks


# ---------------------------------------------------------------- figuras
def figures(out: Path, frames: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"LS": "#9B1B30", "LPT": "#B8860B", "LS+R": "#1F6FB4", "BnB": "#1F6FB4"}
    ink, grid = "#222222", "#E3E3E3"
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "figure.dpi": 160})
    if "escalabilidad" in frames:
        df = frames["escalabilidad"]
        fig, axes = plt.subplots(1, 3, figsize=(11, 3.3))
        for ax, col, title in zip(axes, ("tiempo_ms_mediana", "evals_p", "memoria_pico_kib"),
                                  ("Tiempo (ms)", "Evaluaciones de p_j(s)", "Memoria pico (KiB)")):
            for alg in ("LS", "LPT", "LS+R"):
                sub = df[df.algoritmo == alg]
                g = sub.groupby("n")[col].median()
                b = fit_slope(sub, col)
                ax.plot(g.index, g.values, marker="o", ms=4, lw=2, color=colors[alg],
                        label=f"{alg} (pendiente {b:.2f})")
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlabel("vueltas n (log)")
            ax.set_title(title, loc="left", fontsize=10, color=ink)
            ax.grid(color=grid, which="both", lw=0.5)
            ax.legend(frameon=False, fontsize=7.5)
        fig.tight_layout()
        fig.savefig(out / "fig_E3_escalabilidad.png")
        plt.close(fig)
    if "exacto" in frames:
        df = frames["exacto"]
        fig, axes = plt.subplots(1, 2, figsize=(9, 3.2))
        shades = {2: "#9EC5E8", 3: "#4F8FC9", 4: "#1F4F80"}
        for m, sub in df.groupby("m"):
            g = sub.groupby("n")
            axes[0].plot(g.tiempo_ms_mediana.median().index, g.tiempo_ms_mediana.median().values,
                         marker="o", ms=4, lw=2, color=shades.get(m, "#1F6FB4"), label=f"m = {m}")
            axes[1].plot(g.nodos.median().index, pd.to_numeric(g.nodos.median()).values,
                         marker="o", ms=4, lw=2, color=shades.get(m, "#1F6FB4"), label=f"m = {m}")
        for ax, t in zip(axes, ("Tiempo de B&B (ms, log)", "Nodos explorados (log)")):
            ax.set_yscale("log")
            ax.set_xlabel("vueltas n")
            ax.set_title(t, loc="left", fontsize=10, color=ink)
            ax.grid(color=grid, which="both", lw=0.5)
            ax.legend(frameon=False, fontsize=8)
        fig.tight_layout()
        fig.savefig(out / "fig_E3_exacto.png")
        plt.close(fig)
    if "calidad" in frames:
        df = frames["calidad"]
        dens = sorted(df.vueltas_por_bus.unique())
        fig, axes = plt.subplots(1, 2, figsize=(10, 3.3))
        labels = [f"{t}\n{d:g} v/bus" for t in ("T0", "T1", "T2") for d in dens]
        x = range(len(labels))
        w = 0.27
        for k, alg in enumerate(("LS", "LPT", "LS+R")):
            sub = df[df.algoritmo == alg]
            na = [sub[(sub.trafico == t) & (sub.vueltas_por_bus == d)].no_atendidas.mean()
                  for t in ("T0", "T1", "T2") for d in dens]
            gp = [sub[(sub.trafico == t) & (sub.vueltas_por_bus == d)].brecha_pct.mean()
                  for t in ("T0", "T1", "T2") for d in dens]
            xs = [i + (k - 1) * w for i in x]
            axes[0].bar(xs, na, w - 0.02, color=colors[alg], label=alg)
            axes[1].bar(xs, gp, w - 0.02, color=colors[alg], label=alg)
        for ax, t in zip(axes, ("Vueltas no atendidas (media por instancia)",
                                "Brecha de L_max frente a la cota inferior (%)")):
            ax.set_xticks(list(x))
            ax.set_xticklabels(labels, fontsize=7.5)
            ax.set_title(t, loc="left", fontsize=10, color=ink)
            ax.grid(axis="y", color=grid)
            ax.set_axisbelow(True)
        handles, names = axes[0].get_legend_handles_labels()
        fig.legend(handles, names, loc="upper center", ncol=3, frameon=False, fontsize=8.5)
        fig.tight_layout(rect=(0, 0, 1, 0.93))
        fig.savefig(out / "fig_E3_calidad.png")
        plt.close(fig)


# ---------------------------------------------------------------- principal
def git_commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or "?"
    except (OSError, subprocess.SubprocessError):
        return "?"


def run_all(cfg: dict, names: list[str]) -> dict:
    frames = {}
    for name in names:
        t0 = time.time()
        frames[name] = pd.DataFrame(FAMILIES[name](cfg[name]))
        print(f"  {name}: {len(frames[name])} filas en {time.time() - t0:.0f} s", flush=True)
    return frames


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--piloto", action="store_true", help="ejecutar el experimento piloto")
    ap.add_argument("--familias", default="escalabilidad,exacto,calidad,rutas_reales")
    ap.add_argument("--config", default=str(CONFIG))
    args = ap.parse_args(argv)
    full = json.loads(Path(args.config).read_text(encoding="utf-8"))
    names = [x.strip() for x in args.familias.split(",") if x.strip()]
    unknown = [x for x in names if x not in FAMILIES]
    if unknown:
        sys.exit(f"Familias desconocidas: {unknown}. Opciones: {list(FAMILIES)}")
    cfg = {k: dict(v) for k, v in full["familias"].items()}
    if args.piloto:
        for k, over in full["piloto"].items():
            cfg[k].update(over)
    out = ROOT / "results" / "E3" / ("piloto" if args.piloto else "")
    out.mkdir(parents=True, exist_ok=True)
    meta = {
        "experimento": "E3 piloto" if args.piloto else "E3 completo",
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "commit": git_commit(), "version_paquete": PKG_VERSION,
        "python": platform.python_version(), "sistema": platform.platform(),
        "procesador": platform.processor() or platform.machine(),
        "algoritmos": {k: ALGORITHMS[k].name for k in ALGORITHMS},
        "familias": {k: cfg[k] for k in names},
    }
    print(f"{meta['experimento']} · commit {meta['commit']} · Python {meta['python']}")
    t0 = time.time()
    frames = run_all(cfg, names)
    for name, df in frames.items():
        df.to_csv(out / f"{name}.csv", index=False, float_format="%.4f")
        summarize(name, df).to_csv(out / f"resumen_{name}.csv", index=False, float_format="%.3f")
    if "escalabilidad" in frames:
        df = frames["escalabilidad"]
        meta["pendientes_loglog"] = {
            alg: {col: round(fit_slope(df[df.algoritmo == alg], col), 3)
                  for col in ("tiempo_ms_mediana", "evals_p", "memoria_pico_kib")}
            for alg in df.algoritmo.unique()}
    meta["duracion_s"] = round(time.time() - t0, 1)
    if args.piloto:
        print("  segunda ejecución para comprobar reproducibilidad ...", flush=True)
        again = run_all(cfg, names)
        checks = pilot_checks(frames, again)
        meta["verificacion"] = {"controles": checks, "todos_ok": all(c["ok"] for c in checks)}
        (out / "verificacion.json").write_text(json.dumps(meta["verificacion"], indent=2,
                                                          ensure_ascii=False), encoding="utf-8")
        for c in checks:
            print(f"   [{'OK' if c['ok'] else 'FALLA'}] {c['control']}")
    else:
        figures(out, frames)
    (out / "metadatos.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    print(f"Listo en {time.time() - t0:.0f} s. Resultados en {out.relative_to(ROOT)}")
    if args.piloto and not meta["verificacion"]["todos_ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
