"""Interfaz de línea de comandos.

Instancias y datos:
    python -m bus_sched build                        # Excel -> data/instances/*.json (35 rutas)
    python -m bus_sched profiles                     # perfiles de tráfico T0/T1/T2
    python -m bus_sched generate --n 8 --m 3 --seed 7 --out nueva.json
    python -m bus_sched generate --from-route RTI-01 --first 10 --every 10 --buses 3 --out frag.json

Resolver (misma entrada, misma salida para todos los algoritmos):
    python -m bus_sched run --route RTI-01 --alg ls --traffic T1 [--gantt]
    python -m bus_sched run --instance nueva.json --alg bnb --traffic T2
    python -m bus_sched compare --instance nueva.json --algs ls,lpt,lsr,bnb --traffic T2
    python -m bus_sched demo --traffic T2            # ejemplo manual con LS, LPT, LS+R y B&B
    python -m bus_sched algorithms                   # algoritmos disponibles
    python -m bus_sched modelo --route DEMO --traffic T2 --alg ls   # modelo y correspondencia

Interfaz gráfica (OpenGL + Dear ImGui, opcional: pip install -e ".[gl]"):
    python -m bus_sched gui [--ruta DEMO --trafico T2 --algs ls,lpt,lsr,bnb]

Algoritmos: ls (List Scheduling), lpt (LPT), lsr (LS + reprogramación de salidas),
lsbl (LS+R + búsqueda local),
bnb (Ramificación y Poda, exacto, hasta 14 vueltas), fb (fuerza bruta, referencia
para hasta 6 vueltas), cpsat (referencia opcional, requiere ortools).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

from .algorithms import ALGORITHMS, InstanceTooLarge, solve
from .algorithms.bnb import schedule_value
from .builder import from_excel, manual_instance, random_instance, subinstance
from .metrics import compute_metrics, lower_bound
from .model import Instance, InstanceError, Schedule
from .timeutil import min_to_hhmm
from .traffic import PROFILES, get_profile
from .validator import validate

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RESULTS = ROOT / "results"
TOL = 1e-6


class UserError(Exception):
    """Error de uso: se informa con un mensaje claro y código de salida 2."""


def _show(path: Path) -> str:
    """Ruta relativa al directorio actual cuando es posible (salida más legible)."""
    try:
        return os.path.relpath(path)
    except ValueError:            # otra unidad en Windows
        return str(path)


def _load_instance(args) -> Instance:
    if getattr(args, "instance", None):
        return Instance.load(args.instance)
    route = args.route.strip()
    if route.upper() == "DEMO":
        return manual_instance()
    p = DATA / "instances" / f"{route}.json"
    if not p.exists():
        known = sorted(x.stem for x in (DATA / "instances").glob("*.json"))
        if not known:
            raise UserError(f"No existe {_show(p)}. Ejecute primero: python -m bus_sched build")
        raise UserError(f"Ruta desconocida '{route}'. Rutas disponibles: "
                        f"{', '.join(known[:8])}{' ...' if len(known) > 8 else ''}")
    return Instance.load(p)


def _parse_algs(text: str) -> list[str]:
    algs = [a.strip().lower() for a in text.split(",") if a.strip()]
    unknown = [a for a in algs if a not in ALGORITHMS]
    if not algs or unknown:
        raise UserError(f"Algoritmo(s) desconocido(s): {', '.join(unknown) or text!r}. "
                        f"Opciones: {', '.join(ALGORITHMS)}")
    return algs


def _write_csv(rows, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _print_metrics(m: dict) -> None:
    print(f"  L_max = {m['Lmax_h']:.3f} h | L_min = {m['Lmin_h']:.3f} h | "
          f"desbalance = {m['desbalance_h']:.3f} h | cota inf. = {m['cota_inferior_h']:.3f} h | "
          f"gap = {m['gap_vs_cota_pct']:.1f} %")
    print(f"  asignados = {m['asignados']}/{m['trabajos']} | utilización = "
          f"{m['utilizacion_media_pct']:.1f} % | sobrecosto tráfico = "
          f"{m['sobrecosto_trafico_pct']:.1f} % | tiempo = {m['tiempo_ejecucion_ms']:.1f} ms")


def _print_search(sch: Schedule) -> None:
    x = sch.extra
    if "nodos" in x:
        print(f"  búsqueda: {x['nodos']} nodos, {x['podas_cota']} podas por cota | "
              f"óptimo probado: {'sí' if x['optimo_probado'] else 'NO'} | {x['mejor_solucion']}")
        if x.get("timeout"):
            print("  AVISO: se alcanzó el límite de tiempo; se informa la mejor solución encontrada")
        if not x.get("orden_cronologico_garantizado", True):
            print("  AVISO: hay vueltas que podrían invertir su orden en un bus; el resultado es "
                  "óptimo sólo entre programas cronológicos")


# ---------------------------------------------------------------- comandos
def cmd_build(args) -> None:
    out = DATA / "instances"
    out.mkdir(parents=True, exist_ok=True)
    if not Path(args.excel).is_file():
        raise UserError(f"No existe el Excel {args.excel}")
    insts = from_excel(args.excel)
    for inst in insts:
        inst.save(out / f"{inst.route}.json")
    manual_instance().save(out / "DEMO.json")
    tdir = DATA / "traffic"
    tdir.mkdir(parents=True, exist_ok=True)
    for name in PROFILES:
        get_profile(name).save(tdir / f"perfil_{name}.json")
    print(f"{len(insts)} instancias + DEMO escritas en {_show(out)}; perfiles en {_show(tdir)}")


def cmd_run(args) -> None:
    inst = _load_instance(args)
    profile = get_profile(args.traffic)
    sch = solve(inst, args.alg, profile, time_limit_s=args.time_limit, step=args.step)
    errors = validate(sch, profile)
    m = compute_metrics(sch, profile)
    print(f"{inst.route} ({inst.company}) · {inst.m} buses · {inst.n} vueltas · "
          f"algoritmo {sch.algorithm} · tráfico {profile.name}")
    _print_metrics(m)
    _print_search(sch)
    print("  VALIDACIÓN:", "OK (0 violaciones)" if not errors else f"{len(errors)} violaciones")
    for e in errors[:10]:
        print("   -", e)
    out = Path(args.out) if args.out else RESULTS / f"{inst.route}_{sch.algorithm}_{profile.name}.csv"
    _write_csv(sch.to_rows(), out)
    print("  asignaciones ->", _show(out))
    if args.gantt:
        from .viz import gantt
        g = out.with_suffix(".png")
        gantt(sch, profile, g)
        print("  Gantt ->", _show(g))
    if errors:
        sys.exit(1)


def compare(inst: Instance, profile, algs: list[str], time_limit_s: float | None = None,
            step: float = 1.0):
    """Resuelve la misma instancia con varios algoritmos y verifica los resultados.

    Devuelve (filas, programas, verificaciones). Cada verificación es
    (estado, mensaje) con estado 'OK', 'DIFERENCIA ESPERADA' o 'ERROR'.
    """
    lb = lower_bound(inst, profile)
    rows, schedules = [], {}
    for alg in algs:
        sch = solve(inst, alg, profile, time_limit_s=time_limit_s, step=step)
        errs = validate(sch, profile)
        m = compute_metrics(sch, profile)
        schedules[alg] = sch
        rows.append({
            "ruta": inst.route, "trafico": profile.name, "algoritmo": sch.algorithm,
            "tipo": ALGORITHMS[alg].kind, "atendidas": m["asignados"], "vueltas": m["trabajos"],
            "Lmax_min": round(m["Lmax_h"] * 60, 3), "cota_inferior_min": round(lb, 3),
            "desbalance_min": round(m["desbalance_h"] * 60, 3),
            "tiempo_ms": round(m["tiempo_ejecucion_ms"], 2),
            "optimo_probado": sch.extra.get("optimo_probado", ""),
            "violaciones": len(errs),
        })
    checks: list[tuple[str, str]] = []
    for r in rows:
        if r["violaciones"]:
            checks.append(("ERROR", f"{r['algoritmo']}: {r['violaciones']} violaciones"))
    val = {a: schedule_value(s) for a, s in schedules.items()}
    name = {a: schedules[a].algorithm for a in schedules}

    def same(a, b):
        return val[a][0] == val[b][0] and abs(val[a][1] - val[b][1]) <= 1e-6

    exact = [a for a in ("bnb", "fb") if a in val]
    if len(exact) == 2:
        if same("bnb", "fb"):
            checks.append(("OK", "B&B y fuerza bruta obtienen el mismo óptimo (deben coincidir)"))
        else:
            checks.append(("ERROR", f"B&B {val['bnb']} distinto de fuerza bruta {val['fb']}"))
    if "ls" in val and "lpt" in val:
        if same("ls", "lpt"):
            checks.append(("OK", "LS y LPT obtienen el mismo valor"))
        else:
            checks.append(("DIFERENCIA ESPERADA",
                           "LS y LPT difieren: ordenan las vueltas con criterios distintos "
                           "(inicio de ventana frente a duración con tráfico)"))
    if "ls" in val and "lsr" in val:
        (ub, lb_), (ur, lr) = val["ls"], val["lsr"]
        if ur != ub or lr > lb_ + TOL:
            checks.append(("ERROR", "LS+R debe atender las mismas vueltas que LS sin aumentar L_max"))
        elif same("ls", "lsr"):
            checks.append(("OK", "LS+R conserva el valor de LS (no hay retrasos que acorten el viaje)"))
        else:
            checks.append(("DIFERENCIA ESPERADA",
                           f"LS+R reduce L_max en {lb_ - lr:.1f} min ({100 * (lb_ - lr) / lb_:.1f} %) "
                           "respecto de LS con las mismas vueltas: reprograma las salidas de cada bus"))
    if "lsr" in val and "lsbl" in val:
        if val["lsbl"][0] > val["lsr"][0] or (val["lsbl"][0] == val["lsr"][0]
                                              and val["lsbl"][1] > val["lsr"][1] + TOL):
            checks.append(("ERROR", "LS+R+BL no puede ser peor que LS+R: parte de ella y sólo "
                                    "acepta mejoras"))
        elif same("lsr", "lsbl"):
            checks.append(("OK", "LS+R+BL no encontró movimientos que mejoren a LS+R"))
        elif val["lsbl"][0] < val["lsr"][0]:
            checks.append(("DIFERENCIA ESPERADA",
                           f"LS+R+BL atiende {val['lsr'][0] - val['lsbl'][0]} vuelta(s) más que LS+R: "
                           "reinserta vueltas no atendidas expulsando y reubicando otras"))
        else:
            d = val["lsr"][1] - val["lsbl"][1]
            checks.append(("DIFERENCIA ESPERADA",
                           f"LS+R+BL reduce L_max en {d:.1f} min ({100 * d / val['lsr'][1]:.1f} %) "
                           "respecto de LS+R: reubica e intercambia vueltas entre buses"))
    for e in exact[:1]:                 # B&B (o la fuerza bruta si es el único exacto)
        for h in ("ls", "lpt", "lsr", "lsbl"):
            if h not in val:
                continue
            (ue, le), (uh, lh) = val[e], val[h]
            if (ue, le) > (uh, lh + TOL):
                checks.append(("ERROR", f"{name[e]} es peor que {name[h]}: un método exacto "
                                        "nunca puede ser peor que una heurística"))
            elif same(e, h):
                checks.append(("OK", f"{name[h]} alcanza el óptimo de {name[e]}"))
            elif ue < uh:
                checks.append(("DIFERENCIA ESPERADA",
                               f"{name[e]} atiende {uh - ue} vuelta(s) más que {name[h]}"))
            else:
                checks.append(("DIFERENCIA ESPERADA",
                               f"{name[e]} reduce L_max en {lh - le:.1f} min "
                               f"({100 * (lh - le) / lh:.1f} %) respecto de {name[h]}: la heurística "
                               "fija la asignación sin revisarla; el método exacto explora todas "
                               "las asignaciones y los retrasos que acortan el viaje"))
    return rows, schedules, checks


def cmd_compare(args) -> None:
    inst = _load_instance(args)
    profile = get_profile(args.traffic)
    algs = _parse_algs(args.algs)
    big = [a for a in algs if ALGORITHMS[a].max_jobs and inst.n > ALGORITHMS[a].max_jobs]
    if big:
        raise UserError(f"La instancia tiene {inst.n} vueltas; "
                        + ", ".join(f"{ALGORITHMS[a].name} admite hasta {ALGORITHMS[a].max_jobs}"
                                    for a in big)
                        + ". Quite esos algoritmos o use un fragmento (generate --from-route).")
    rows, schedules, checks = compare(inst, profile, algs, args.time_limit, args.step)
    print(f"{inst.route} · {inst.m} buses · {inst.n} vueltas · tráfico {profile.name} · "
          f"LB (si se atienden todas) = {rows[0]['cota_inferior_min']:.1f} min")
    print(f"  {'algoritmo':<10}{'tipo':<12}{'atendidas':>10}{'L_max (min)':>13}"
          f"{'desbal. (min)':>15}{'tiempo (ms)':>13}  validación")
    for r in rows:
        print(f"  {r['algoritmo']:<10}{r['tipo']:<12}{str(r['atendidas']) + '/' + str(r['vueltas']):>10}"
              f"{r['Lmax_min']:>13.1f}{r['desbalance_min']:>15.1f}{r['tiempo_ms']:>13.1f}  "
              f"{'OK' if not r['violaciones'] else str(r['violaciones']) + ' violaciones'}")
    print("  Verificación de resultados:")
    for state, msg in checks:
        print(f"   [{state}] {msg}")
    if args.detail:
        for alg, sch in schedules.items():
            print(f"\n  [{sch.algorithm}]")
            for bus, items in sch.by_bus().items():
                seq = "  ".join(f"{a.job_id} {min_to_hhmm(a.start)}–{min_to_hhmm(a.end)} "
                                f"({a.duration:.1f})" for a in items)
                print(f"   {bus}: {seq or '—'}  | carga {sum(a.duration for a in items):.1f} min")
            if sch.unassigned:
                print(f"   no atendidas: {', '.join(sch.unassigned)}")
    out = Path(args.out) if args.out else RESULTS / f"comparacion_{inst.route}_{profile.name}.csv"
    _write_csv(rows, out)
    for alg, sch in schedules.items():
        _write_csv(sch.to_rows(), out.with_name(f"{inst.route}_{sch.algorithm}_{profile.name}.csv"))
    print("  resumen ->", _show(out))
    if any(state == "ERROR" for state, _ in checks):
        sys.exit(1)


def cmd_generate(args) -> None:
    if args.from_route:
        args.route, args.instance = args.from_route, None
        inst = subinstance(_load_instance(args), args.first, args.buses, args.start, args.every)
    else:
        if args.n <= 0 or args.m <= 0:
            raise UserError("--n y --m deben ser enteros positivos")
        if args.base <= 0:
            raise UserError("--base debe ser positivo")
        inst = random_instance(args.n, args.m, seed=args.seed, base=args.base,
                               route=args.name or f"GEN-{args.n}x{args.m}-s{args.seed}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    inst.save(out)
    Instance.load(out)                        # comprueba que el archivo se relee y es válido
    print(f"Instancia {inst.route}: {inst.n} vueltas, {inst.m} buses -> {_show(out)}")
    for j in sorted(inst.jobs, key=lambda j: j.r):
        print(f"   {j.id}: base {j.base:.1f} min, ventana {min_to_hhmm(j.r)}–{min_to_hhmm(j.d)}")


def cmd_demo(args) -> None:
    inst = manual_instance()
    profile = get_profile(args.traffic)
    print(f"Instancia manual: {inst.m} buses, {inst.n} vueltas, base 90 min, tráfico {profile.name}")
    print("Ventanas:", ", ".join(f"{j.id}[{min_to_hhmm(j.r)}–{min_to_hhmm(j.d)}]" for j in inst.jobs))
    print(f"Cota inferior LB = {lower_bound(inst, profile):.1f} min")
    algs = _parse_algs(args.algs)
    if args.referencia and "bnb" not in algs:
        algs.append("bnb")
    for alg in algs:
        sch = solve(inst, alg, profile)
        m = compute_metrics(sch, profile)
        errs = validate(sch, profile)
        print(f"\n[{sch.algorithm}] atendidas = {m['asignados']}/{m['trabajos']}  "
              f"L_max = {m['Lmax_h'] * 60:.1f} min  "
              f"(validación: {'OK' if not errs else errs})")
        for bus, items in sch.by_bus().items():
            load = sum(a.duration for a in items)
            seq = "  ".join(f"{a.job_id} {min_to_hhmm(a.start)}–{min_to_hhmm(a.end)} ({a.duration:.1f})"
                            for a in items)
            print(f"   {bus.split('-')[-1]}: {seq}  | carga {load:.1f} min")


def cmd_algorithms(args) -> None:
    for a in ALGORITHMS.values():
        lim = f"hasta {a.max_jobs} vueltas" if a.max_jobs else "sin límite de tamaño"
        print(f"  {a.key:<6} {a.name:<7} {a.kind:<11} {lim:<22} {a.description}")


def cmd_simulate(args) -> None:
    from .simulation import simulate
    inst = _load_instance(args)
    profile = get_profile(args.traffic)
    sch = solve(inst, args.alg, profile)
    if args.sigma < 0 or args.sigma_dia < 0 or args.reps <= 0:
        raise UserError("--sigma y --sigma-dia deben ser >= 0 y --reps > 0")
    res = simulate(sch, profile, args.sigma, args.reps, args.seed, args.sigma_dia)
    print(json.dumps(res, indent=2, ensure_ascii=False))


def cmd_modelo(args) -> None:
    """Modelo computacional explícito y su correspondencia con el código (Avance 8)."""
    from .modelo import MODELO, correspondencia
    inst = _load_instance(args)
    profile = get_profile(args.traffic)
    sch = solve(inst, args.alg, profile, time_limit_s=args.time_limit, step=args.step)
    rep = correspondencia(sch, profile)
    print(f"MODELO COMPUTACIONAL · {inst.route} · tráfico {profile.name} · solución de {sch.algorithm}")
    print("\n1. Conjuntos y parámetros")
    print(f"   I = {{{', '.join(b.id for b in inst.buses[:6])}{', ...' if inst.m > 6 else ''}}}  (m = {inst.m})"
          f"   J: n = {inst.n} vueltas   jornada [{min_to_hhmm(inst.day_start)}, {min_to_hhmm(inst.day_end)}]")
    if inst.n <= 20:
        print(f"   {'j':<10}{'p̄_j':>7}  {'[r_j, d_j]':<15}")
        for j in sorted(inst.jobs, key=lambda j: (j.r, j.id)):
            print(f"   {j.id:<10}{j.base:>7.1f}  [{min_to_hhmm(j.r)}, {min_to_hhmm(j.d)}]")
        for b in inst.buses[:6]:
            print(f"   almuerzo {b.id}: inicio en [{min_to_hhmm(b.lunch_r)}, {min_to_hhmm(b.lunch_d)}], "
                  f"λ = {b.lunch_dur:.0f} min")
    print("\n2. Variables de decisión (valores de la solución)")
    if inst.n <= 20:
        print(f"   {'j':<10}{'x_ij=1':<10}{'s_j':>7}{'p_j(s_j)':>10}{'C_j':>7}")
        for a in sorted(sch.assignments.values(), key=lambda a: (a.bus_id, a.start)):
            print(f"   {a.job_id:<10}{a.bus_id:<10}{min_to_hhmm(a.start):>7}{a.duration:>10.1f}"
                  f"{min_to_hhmm(a.end):>7}")
        for b in inst.buses[:6]:
            ls_, le_ = sch.lunches[b.id]
            print(f"   ℓ_{b.id} = {min_to_hhmm(ls_)}  (almuerzo {min_to_hhmm(ls_)}–{min_to_hhmm(le_)})")
    print(f"   u_j = 1 para: {', '.join(sch.unassigned) if sch.unassigned else 'ninguna (U = 0)'}")
    print("\n3. Restricciones (fórmula evaluada sobre la solución)")
    formulas = {c.clave: c for c in MODELO}
    for r, v in rep["restricciones"].items():
        c = formulas[r]
        estado = "OK" if v["violaciones"] == 0 else f"{v['violaciones']} VIOLACIONES"
        print(f"   {r} {c.simbolo:<44} {v['comprobaciones']:>4} comprob.  {estado}")
    o = rep["objetivo"]
    print("\n4. Función objetivo  lex min (U, L_max)")
    cargas = ", ".join(f"{k}={v:.1f}" for k, v in list(o["cargas_min"].items())[:6])
    print(f"   L_i: {cargas}{' ...' if inst.m > 6 else ''}")
    print(f"   U = {o['U']}   L_max = {o['L_max_min']:.1f} min   LB = {o['LB_min']:.1f} min   "
          f"coincide con el valor que usan los algoritmos: {'sí' if o['coincide_con_schedule_value'] else 'NO'}")
    print("\n5. Correspondencia modelo → código")
    for c in MODELO:
        print(f"   {c.clave:<9}{c.tipo:<12}{c.simbolo:<44} {c.codigo}")
    print("\n6. Alteraciones de la solución (una restricción por vez)")
    for a in rep["alteraciones"]:
        print(f"   {a['restriccion']}: {a['alteracion']:<48} modelo: "
              f"{'detecta' if a['detectada_por_el_modelo'] else 'NO detecta'}   validador: "
              f"{'detecta' if a['detectada_por_el_validador'] else 'NO detecta'}")
    ok = rep["modelo_satisfecho"] and rep["validador_sin_violaciones"] and rep["todas_las_alteraciones_detectadas"]
    print(f"\nResultado: modelo {'satisfecho' if rep['modelo_satisfecho'] else 'NO satisfecho'} · validador "
          f"{'sin violaciones' if rep['validador_sin_violaciones'] else 'con violaciones'} · alteraciones "
          f"detectadas {sum(a['detectada_por_el_modelo'] and a['detectada_por_el_validador'] for a in rep['alteraciones'])}"
          f"/{len(rep['alteraciones'])} -> {'CORRESPONDENCIA VERIFICADA' if ok else 'REVISAR'}")
    out = Path(args.out) if args.out else RESULTS / f"modelo_{inst.route}_{profile.name}_{sch.algorithm}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("  json ->", _show(out))
    if not ok:
        sys.exit(1)


def cmd_gui(args) -> None:
    try:
        from .ui_gl.app import main as gui_main
    except ImportError as exc:
        raise UserError("La interfaz gráfica necesita el paquete opcional imgui-bundle: "
                        "pip install -e \".[gl]\"  (o: pip install imgui-bundle)") from exc
    gui_main(args.resto)


def cmd_profiles(args) -> None:
    for name in PROFILES:
        p = get_profile(name)
        print(f"{p.name}: {p.description}")
        for b in p.bands:
            print(f"   {min_to_hhmm(b.start)}–{min_to_hhmm(b.end)}  factor {b.factor:.3f}  {b.label}")
        print(f"   media ponderada en la jornada = {p.mean_factor():.3f}")


# ---------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="bus_sched", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="Excel -> instancias JSON")
    b.add_argument("--excel", default=str(DATA / "raw" / "tabla_proyecto_35_rutas.xlsx"))
    b.set_defaults(func=cmd_build)

    def source(p):
        g = p.add_mutually_exclusive_group()
        g.add_argument("--route", default="DEMO", help="código de ruta (p. ej. RTI-01) o DEMO")
        g.add_argument("--instance", help="ruta a un archivo JSON de instancia")
        p.add_argument("--traffic", default="T1", help="T0 | T1 | T2 | archivo.json")
        p.add_argument("--time-limit", type=float, default=None,
                       help="límite de tiempo (s) para Ramificación y Poda (por defecto 60)")
        p.add_argument("--step", type=float, default=1.0,
                       help="malla (min) de salidas retrasadas para bnb y fb (por defecto 1)")

    r = sub.add_parser("run", help="resolver una instancia con un algoritmo")
    source(r)
    r.add_argument("--alg", choices=list(ALGORITHMS), default="ls")
    r.add_argument("--out", help="CSV de salida (por defecto results/<ruta>_<alg>_<tráfico>.csv)")
    r.add_argument("--gantt", action="store_true", help="guardar también el diagrama de Gantt")
    r.set_defaults(func=cmd_run)

    c = sub.add_parser("compare", help="resolver la misma instancia con varios algoritmos")
    source(c)
    c.add_argument("--algs", default="ls,lpt,lsr,lsbl,bnb", help="lista separada por comas")
    c.add_argument("--detail", action="store_true", help="mostrar la asignación de cada algoritmo")
    c.add_argument("--out", help="CSV de resumen (por defecto results/comparacion_<ruta>_<tráfico>.csv)")
    c.set_defaults(func=cmd_compare)

    g = sub.add_parser("generate", help="generar una instancia nueva (JSON)")
    g.add_argument("--n", type=int, default=8, help="número de vueltas")
    g.add_argument("--m", type=int, default=3, help="número de buses")
    g.add_argument("--seed", type=int, default=2026)
    g.add_argument("--base", type=float, default=120.0, help="duración base de la vuelta (min)")
    g.add_argument("--name", help="código de la ruta generada")
    g.add_argument("--from-route", help="tomar un fragmento de esta ruta real (p. ej. RTI-01)")
    g.add_argument("--first", type=int, default=10, help="vueltas del fragmento")
    g.add_argument("--start", type=int, default=1, help="número de la primera vuelta del fragmento")
    g.add_argument("--every", type=int, default=1, help="tomar una de cada k vueltas")
    g.add_argument("--buses", type=int, default=3, help="buses del fragmento")
    g.add_argument("--out", required=True, help="archivo JSON de salida")
    g.set_defaults(func=cmd_generate)

    d = sub.add_parser("demo", help="ejemplo manual")
    d.add_argument("--traffic", default="T2")
    d.add_argument("--algs", default="ls,lpt,lsr,lsbl,bnb")
    d.add_argument("--referencia", action="store_true", help=argparse.SUPPRESS)
    d.set_defaults(func=cmd_demo)

    a = sub.add_parser("algorithms", help="listar los algoritmos disponibles")
    a.set_defaults(func=cmd_algorithms)

    s = sub.add_parser("simulate", help="robustez del plan por Monte Carlo")
    source(s)
    s.add_argument("--alg", choices=list(ALGORITHMS), default="ls")
    s.add_argument("--sigma", type=float, default=0.10, help="variación propia de cada vuelta")
    s.add_argument("--sigma-dia", type=float, default=0.0,
                   help="variación común de todas las vueltas de un día (correlación)")
    s.add_argument("--reps", type=int, default=200)
    s.add_argument("--seed", type=int, default=2026)
    s.set_defaults(func=cmd_simulate)

    mo = sub.add_parser("modelo", help="modelo computacional y su correspondencia con el código")
    source(mo)
    mo.add_argument("--alg", choices=list(ALGORITHMS), default="ls")
    mo.add_argument("--out", help="JSON de salida (por defecto results/modelo_<ruta>_<tráfico>_<alg>.json)")
    mo.set_defaults(func=cmd_modelo)

    gp = sub.add_parser("gui", help="interfaz gráfica OpenGL + Dear ImGui (requiere: pip install -e \".[gl]\")",
                        add_help=False)
    gp.add_argument("resto", nargs=argparse.REMAINDER)
    gp.set_defaults(func=cmd_gui)

    p = sub.add_parser("profiles", help="mostrar perfiles de tráfico")
    p.set_defaults(func=cmd_profiles)
    return ap


def main(argv=None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["gui"]:               # las opciones de la interfaz las procesa ui_gl.app
        args = argparse.Namespace(func=cmd_gui, resto=argv[1:])
    else:
        args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except InstanceError as exc:
        print("ERROR: instancia inválida", file=sys.stderr)
        for prob in exc.problems[:15]:
            print(f"  - {prob}", file=sys.stderr)
        if len(exc.problems) > 15:
            print(f"  ... y {len(exc.problems) - 15} problemas más", file=sys.stderr)
        sys.exit(2)
    except (UserError, InstanceTooLarge, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
