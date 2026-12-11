"""Capa de servicio sin interfaz: lo que necesita una interfaz gráfica.

La interfaz OpenGL (`bus_sched.ui_gl`) sólo dibuja; todo el trabajo pasa por
estas funciones, que reutilizan exactamente el mismo código que la línea de
comandos (`solve`, `validate`, `compute_metrics`, `compare`, `simulate`).
Por eso la interfaz y la CLI dan siempre los mismos resultados y esta capa se
puede probar con pytest sin abrir ventanas.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from .algorithms import ALGORITHMS
from .builder import manual_instance, random_instance, subinstance
from .model import Instance, Schedule
from .traffic import PROFILES, TrafficProfile, get_profile

ROOT = Path(__file__).resolve().parents[2]
INSTANCES = ROOT / "data" / "instances"
RESULTS = ROOT / "results"

FUENTES = ("Ruta real", "Instancia manual (DEMO)", "Fragmento de ruta", "Aleatoria", "Archivo JSON")
ALGS_INTERFAZ = ("ls", "lpt", "lsr", "lsbl", "bnb", "fb")


# ------------------------------------------------------------------ entradas
def rutas_disponibles() -> list[str]:
    """Códigos de las rutas con instancia en data/instances (sin DEMO)."""
    if not INSTANCES.is_dir():
        return []
    return sorted(p.stem for p in INSTANCES.glob("*.json") if p.stem != "DEMO")


def perfiles() -> list[str]:
    return list(PROFILES)


def cargar_ruta(codigo: str) -> Instance:
    codigo = codigo.strip()
    if codigo.upper() == "DEMO":
        return manual_instance()
    p = INSTANCES / f"{codigo}.json"
    if not p.is_file():
        raise ValueError(f"No existe la instancia de la ruta '{codigo}'. "
                         "Ejecute primero: python -m bus_sched build")
    return Instance.load(p)


def cargar_instancia(fuente: str, *, ruta: str = "", n: int = 10, m: int = 3, semilla: int = 0,
                     primera: int = 1, cada: int = 10, vueltas: int = 10, buses: int = 3,
                     archivo: str = "") -> Instance:
    """Construye la instancia pedida desde la interfaz.

    Los errores de datos se informan como ValueError (o InstanceError, que
    hereda de ValueError) con un mensaje legible.
    """
    if fuente == "Ruta real":
        return cargar_ruta(ruta)
    if fuente == "Instancia manual (DEMO)":
        return manual_instance()
    if fuente == "Fragmento de ruta":
        return subinstance(cargar_ruta(ruta), vueltas, buses, primera, cada)
    if fuente == "Aleatoria":
        if n <= 0 or m <= 0:
            raise ValueError("El número de vueltas y de buses debe ser positivo")
        return random_instance(n, m, seed=semilla, route=f"GEN-{n}x{m}-s{semilla}")
    if fuente == "Archivo JSON":
        if not archivo.strip():
            raise ValueError("Indique la ruta del archivo JSON")
        if not Path(archivo).expanduser().is_file():
            raise ValueError(f"No existe el archivo {archivo}")
        return Instance.load(Path(archivo).expanduser())
    raise ValueError(f"Fuente desconocida: {fuente}")


def algoritmos_aplicables(inst: Instance) -> dict[str, str]:
    """Para cada algoritmo de la interfaz: '' si se puede usar o el motivo si no."""
    out = {}
    for key in ALGS_INTERFAZ:
        info = ALGORITHMS[key]
        if info.max_jobs and inst.n > info.max_jobs:
            out[key] = f"{info.name} admite hasta {info.max_jobs} vueltas (la instancia tiene {inst.n})"
        else:
            out[key] = ""
    return out


# ---------------------------------------------------------------- resolución
@dataclass
class Resultado:
    instancia: Instance
    perfil: TrafficProfile
    filas: list[dict]
    programas: dict[str, Schedule]
    verificaciones: list[tuple[str, str]]
    cota_inferior: float
    errores: dict[str, list[str]] = field(default_factory=dict)


def resolver(inst: Instance, trafico: str, algs: list[str], limite_s: float | None = None,
             paso: float = 1.0) -> Resultado:
    """Misma lógica que `python -m bus_sched compare`."""
    from .cli import compare
    from .validator import validate

    if not algs:
        raise ValueError("Elija al menos un algoritmo")
    motivos = algoritmos_aplicables(inst)
    malos = [motivos[a] for a in algs if motivos.get(a)]
    if malos:
        raise ValueError("; ".join(malos))
    perfil = get_profile(trafico)
    filas, programas, checks = compare(inst, perfil, list(algs), limite_s, paso)
    errores = {a: validate(s, perfil) for a, s in programas.items()}
    return Resultado(inst, perfil, filas, programas, checks,
                     filas[0]["cota_inferior_min"] if filas else 0.0, errores)


def simular(sch: Schedule, perfil: TrafficProfile, sigma: float, replicas: int,
            semilla: int = 2026, sigma_dia: float = 0.0) -> dict:
    from .simulation import simulate
    return simulate(sch, perfil, sigma, replicas, semilla, sigma_dia)


# -------------------------------------------------------------- para dibujar
@dataclass(frozen=True)
class Barra:
    fila: int            # índice del bus (0 = primero)
    inicio: float        # minutos desde 00:00
    fin: float
    tipo: str            # "vuelta" | "almuerzo"
    etiqueta: str
    detalle: str


def barras_gantt(sch: Schedule) -> tuple[list[str], list[Barra]]:
    """Etiquetas de los buses y barras (vueltas y almuerzos) para el Gantt."""
    from .timeutil import min_to_hhmm

    inst = sch.instance
    por_bus = sch.by_bus()
    etiquetas, barras = [], []
    for i, bus in enumerate(inst.buses):
        etiquetas.append(bus.id.split("-")[-1])
        if bus.id in sch.lunches:
            a, b = sch.lunches[bus.id]
            barras.append(Barra(i, a, b, "almuerzo", "alm.",
                                f"{bus.id}: almuerzo {min_to_hhmm(a)}–{min_to_hhmm(b)}"))
        for asg in por_bus.get(bus.id, []):
            job = inst.job(asg.job_id)
            barras.append(Barra(
                i, asg.start, asg.end, "vuelta", asg.job_id.split("-")[-1],
                f"{asg.job_id} en {bus.id}\n"
                f"salida {min_to_hhmm(asg.start)} · llegada {min_to_hhmm(asg.end)}\n"
                f"duración {asg.duration:.1f} min (base {job.base:.1f})\n"
                f"ventana {min_to_hhmm(job.r)}–{min_to_hhmm(job.d)}"))
    return etiquetas, barras


def franjas_trafico(perfil: TrafficProfile) -> list[tuple[float, float, float, str]]:
    """(inicio, fin, factor, nombre) de cada franja con congestión (factor > 1)."""
    return [(b.start, b.end, b.factor, b.label) for b in perfil.bands if b.factor > 1.0 + 1e-9]


def exportar_csv(res: Resultado, carpeta: Path | None = None) -> list[Path]:
    """Guarda el resumen y las asignaciones de cada algoritmo, como `compare`."""
    carpeta = Path(carpeta) if carpeta else RESULTS
    carpeta.mkdir(parents=True, exist_ok=True)
    inst, perfil = res.instancia, res.perfil
    rutas = [carpeta / f"comparacion_{inst.route}_{perfil.name}.csv"]
    _csv(res.filas, rutas[0])
    for sch in res.programas.values():
        p = carpeta / f"{inst.route}_{sch.algorithm}_{perfil.name}.csv"
        _csv(sch.to_rows(), p)
        rutas.append(p)
    return rutas


def _csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
