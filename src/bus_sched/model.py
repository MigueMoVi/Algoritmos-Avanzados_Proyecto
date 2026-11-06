"""Entidades del problema: trabajos (vueltas), buses (máquinas), instancia,
línea de tiempo por bus y programa (schedule)."""

from __future__ import annotations

import bisect
import math
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .timeutil import hhmm_to_min, min_to_hhmm
from .traffic import DAY_END, DAY_START

LUNCH_MINUTES = 120.0
# Almuerzo escalonado en 3 turnos; cada turno es una VENTANA de inicio de
# ±30 min alrededor de 11:00, 12:30 y 14:00 (el bus k usa el turno k mod 3).
LUNCH_TURNS = (("10:30", "11:30"), ("12:00", "13:00"), ("13:30", "14:30"))
EPS = 1e-6


@dataclass(frozen=True)
class Job:
    """Una vuelta completa origen -> destino -> origen."""
    id: str
    route: str
    base: float        # duración base en minutos (tabla 2020)
    r: float           # inicio mínimo (min desde 00:00)
    d: float           # inicio máximo
    nominal: float     # inicio nominal (centro de la ventana antes de recortes)


@dataclass(frozen=True)
class Bus:
    """Máquina. El almuerzo es un bloque de `lunch_dur` minutos que debe
    iniciar dentro de [lunch_r, lunch_d] (si lunch_r == lunch_d es fijo)."""
    id: str
    route: str
    lunch_r: float
    lunch_d: float
    lunch_dur: float = LUNCH_MINUTES


@dataclass
class Instance:
    route: str
    company: str
    jobs: list[Job]
    buses: list[Bus]
    day_start: float = DAY_START
    day_end: float = DAY_END
    meta: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.jobs)

    @property
    def m(self) -> int:
        return len(self.buses)

    def job(self, job_id: str) -> Job:
        return self._index()[job_id]

    def _index(self) -> dict[str, Job]:
        if not hasattr(self, "_idx"):
            self._idx = {j.id: j for j in self.jobs}  # type: ignore[attr-defined]
        return self._idx  # type: ignore[attr-defined]

    # ---------------------------------------------------------------- JSON
    def to_dict(self) -> dict:
        return {
            "route": self.route,
            "company": self.company,
            "day_start": min_to_hhmm(self.day_start),
            "day_end": min_to_hhmm(self.day_end),
            "meta": self.meta,
            "buses": [
                {"id": b.id, "lunch_r": min_to_hhmm(b.lunch_r),
                 "lunch_d": min_to_hhmm(b.lunch_d), "lunch_min": b.lunch_dur}
                for b in self.buses
            ],
            "jobs": [
                {"id": j.id, "base_min": round(j.base, 4), "r": min_to_hhmm(j.r),
                 "d": min_to_hhmm(j.d), "nominal": min_to_hhmm(j.nominal)}
                for j in self.jobs
            ],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Instance":
        """Construye la instancia validando el formato y los datos.

        Lanza InstanceError con la lista de problemas encontrados (campos
        faltantes, horas mal escritas, ventanas o almuerzos inválidos,
        identificadores repetidos, vueltas que no caben en la jornada...).
        """
        if not isinstance(d, dict):
            raise InstanceError(["el archivo debe contener un objeto JSON {...}"])
        errors: list[str] = []

        def need(obj, key, where):
            if not isinstance(obj, dict) or key not in obj:
                errors.append(f"{where}: falta el campo '{key}'")
                return None
            if obj[key] is None or (isinstance(obj[key], str) and not obj[key].strip()):
                errors.append(f"{where}: el campo '{key}' está vacío")
                return None
            return obj[key]

        def hhmm(value, where):
            try:
                return hhmm_to_min(value)
            except ValueError as exc:
                errors.append(f"{where}: {exc}")
                return None

        def number(value, where):
            try:
                x = float(value)
            except (TypeError, ValueError):
                errors.append(f"{where}: '{value}' no es un número")
                return None
            if not math.isfinite(x):
                errors.append(f"{where}: '{value}' no es un número finito")
                return None
            return x

        route = need(d, "route", "instancia")
        route = str(route) if route is not None else "?"
        day_start = hhmm(d.get("day_start", "06:00"), "day_start")
        day_end = hhmm(d.get("day_end", "22:00"), "day_end")
        raw_buses = need(d, "buses", "instancia")
        raw_jobs = need(d, "jobs", "instancia")
        if raw_buses is not None and not isinstance(raw_buses, list):
            errors.append("'buses' debe ser una lista")
            raw_buses = None
        if raw_jobs is not None and not isinstance(raw_jobs, list):
            errors.append("'jobs' debe ser una lista")
            raw_jobs = None

        buses: list[Bus] = []
        for k, b in enumerate(raw_buses or []):
            where = f"bus #{k + 1}"
            bid, lr, ld = need(b, "id", where), need(b, "lunch_r", where), need(b, "lunch_d", where)
            if None in (bid, lr, ld):
                continue
            where = f"bus {bid}"
            lr, ld = hhmm(lr, f"{where}.lunch_r"), hhmm(ld, f"{where}.lunch_d")
            dur = number(b.get("lunch_min", LUNCH_MINUTES), f"{where}.lunch_min")
            if None in (lr, ld, dur):
                continue
            buses.append(Bus(str(bid), route, lr, ld, dur))

        jobs: list[Job] = []
        for k, j in enumerate(raw_jobs or []):
            where = f"vuelta #{k + 1}"
            jid, base, r, dd = (need(j, "id", where), need(j, "base_min", where),
                                need(j, "r", where), need(j, "d", where))
            if None in (jid, base, r, dd):
                continue
            where = f"vuelta {jid}"
            base = number(base, f"{where}.base_min")
            r, dd = hhmm(r, f"{where}.r"), hhmm(dd, f"{where}.d")
            nominal = hhmm(j["nominal"], f"{where}.nominal") if "nominal" in j else r
            if None in (base, r, dd, nominal):
                continue
            jobs.append(Job(str(jid), route, base, r, dd, nominal))

        if errors:
            raise InstanceError(errors)
        inst = cls(route=route, company=str(d.get("company", "")), jobs=jobs, buses=buses,
                   day_start=day_start, day_end=day_end, meta=d.get("meta", {}) or {})
        issues = instance_issues(inst)
        if issues:
            raise InstanceError(issues)
        return inst

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=1, ensure_ascii=False),
                              encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Instance":
        p = Path(path)
        if not p.is_file():
            raise InstanceError([f"no existe el archivo de instancia {p}"])
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            raise InstanceError([f"{p.name}: el archivo no está en UTF-8"]) from None
        except json.JSONDecodeError as exc:
            raise InstanceError([f"{p.name}: JSON mal formado (línea {exc.lineno}, "
                                 f"columna {exc.colno}: {exc.msg})"]) from None
        return cls.from_dict(data)


class InstanceError(ValueError):
    """Instancia con formato o datos inválidos. `problems` lista cada problema."""

    def __init__(self, problems: list[str]):
        self.problems = list(problems)
        shown = "; ".join(self.problems[:6])
        more = f" (y {len(self.problems) - 6} más)" if len(self.problems) > 6 else ""
        super().__init__(f"Instancia inválida: {shown}{more}")


def instance_issues(inst: "Instance", tolerance: float = 1.0) -> list[str]:
    """Validación de datos de una instancia ya construida.

    Ventanas válidas, duraciones positivas, vueltas que pueden terminar dentro
    de la jornada (tolerancia de 1 min por el redondeo de HH:MM), almuerzos
    que caben, identificadores únicos y flota no vacía.
    """
    issues = []
    if inst.day_end <= inst.day_start:
        issues.append("la jornada debe terminar después de empezar")
    if inst.m <= 0:
        issues.append(f"{inst.route}: flota vacía (se necesita al menos un bus)")
    if len({b.id for b in inst.buses}) != inst.m:
        issues.append(f"{inst.route}: identificadores de bus repetidos")
    if len({j.id for j in inst.jobs}) != inst.n:
        issues.append(f"{inst.route}: identificadores de vuelta repetidos")
    for b in inst.buses:
        if b.lunch_dur <= 0:
            issues.append(f"{b.id}: el almuerzo debe durar más de 0 min")
        if b.lunch_r > b.lunch_d:
            issues.append(f"{b.id}: ventana de almuerzo inválida (lunch_r > lunch_d)")
        elif b.lunch_r < inst.day_start or b.lunch_r + b.lunch_dur > inst.day_end:
            issues.append(f"{b.id}: el almuerzo no cabe en la jornada")
    for j in inst.jobs:
        if j.base <= 0:
            issues.append(f"{j.id}: duración base no positiva")
        if j.r > j.d:
            issues.append(f"{j.id}: ventana inválida (r > d)")
        elif j.r < inst.day_start or j.d + j.base > inst.day_end + tolerance:
            issues.append(f"{j.id}: la vuelta no cabe en la jornada")
    return issues


def make_buses(route: str, m: int, turns=LUNCH_TURNS, lunch=LUNCH_MINUTES) -> list[Bus]:
    """Crea m buses; el bus k almuerza en el turno k mod len(turns).
    Cada turno es (inicio_min, inicio_max) o una sola hora (almuerzo fijo)."""
    out = []
    for k in range(m):
        t = turns[k % len(turns)]
        lr, ld = (t, t) if isinstance(t, str) else t
        out.append(Bus(f"{route}-B{k + 1}", route, hhmm_to_min(lr), hhmm_to_min(ld), lunch))
    return out


# ====================================================================== #
@dataclass
class Assignment:
    job_id: str
    bus_id: str
    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


class BusTimeline:
    """Intervalos ocupados de un bus, ordenados por inicio (listas + bisect).

    El almuerzo NO se fija al inicio: es un bloque de duración fija con
    ventana de inicio [lunch_r, lunch_d]. Toda inserción debe dejar al menos
    un hueco donde el almuerzo todavía quepa (invariante de factibilidad).
    finalize_lunch() lo ubica al final en el inicio factible más temprano.

    find_slot recorre los huecos en orden; por la propiedad FIFO del modelo
    de tráfico, dentro de un hueco el inicio más temprano también es el que
    termina antes.
    """

    __slots__ = ("bus", "starts", "ends", "tags", "load", "day_start", "day_end", "lunch")

    def __init__(self, bus: Bus, day_start: float, day_end: float):
        self.bus = bus
        self.day_start = day_start
        self.day_end = day_end
        self.starts: list[float] = []
        self.ends: list[float] = []
        self.tags: list[str] = []
        self.load = 0.0          # minutos de conducción asignados
        self.lunch: tuple[float, float] | None = None

    @staticmethod
    def _gaps(starts, ends, lo, hi):
        prev = lo
        for s, e in zip(starts, ends):
            if s > prev:
                yield prev, s
            prev = max(prev, e)
        if hi > prev:
            yield prev, hi

    def gaps(self):
        return self._gaps(self.starts, self.ends, self.day_start, self.day_end)

    def _lunch_fits(self, extra: tuple[float, float] | None = None):
        """Inicio más temprano del almuerzo si cabe (con el intervalo extra
        hipotético), o None."""
        b = self.bus
        if extra is None:
            starts, ends = self.starts, self.ends
        else:
            i = bisect.bisect_left(self.starts, extra[0])
            starts = self.starts[:i] + [extra[0]] + self.starts[i:]
            ends = self.ends[:i] + [extra[1]] + self.ends[i:]
        for g0, g1 in self._gaps(starts, ends, self.day_start, self.day_end):
            ls = max(g0, b.lunch_r)
            if ls > b.lunch_d + EPS:
                return None
            if ls + b.lunch_dur <= g1 + EPS:
                return ls
        return None

    def find_slot(self, job: Job, duration: Callable[[float], float]):
        """Devuelve (inicio, fin) con el inicio factible más temprano, o None.

        En cada hueco se prueban dos candidatos: salir lo antes posible, o
        salir justo después de ubicar el almuerzo en ese mismo hueco. Un
        candidato se acepta sólo si respeta ventana y jornada y si el almuerzo
        todavía cabe (invariante de factibilidad).
        """
        b = self.bus
        for g0, g1 in self.gaps():
            s0 = max(job.r, g0)
            if s0 > job.d + EPS:
                return None                 # los huecos siguientes son más tardíos
            cands = [s0]
            ls = max(g0, b.lunch_r)
            if ls <= b.lunch_d + EPS:
                cands.append(max(s0, ls + b.lunch_dur))
            for s in cands:
                if s > job.d + EPS:
                    break
                e = s + duration(s)
                if e > g1 + EPS:
                    break                   # FIFO: más tarde tampoco cabe
                if self._lunch_fits((s, e)) is not None:
                    return s, e
        return None

    def candidate_slots(self, job: Job, duration: Callable[[float], float],
                        exhaustive: bool = False, step: float = 1.0):
        """Salidas candidatas de `job` en este bus, como lista de (inicio, fin).

        Además de la salida más temprana (la única que usa find_slot), se
        consideran salidas retrasadas dentro de la ventana, en una malla de
        `step` minutos. En cada hueco hay dos puntos de partida: salir lo antes
        posible o salir después de ubicar el almuerzo en ese hueco.

        * exhaustive=False (Ramificación y Poda): una salida retrasada sólo se
          conserva si su duración es estrictamente menor que la de todas las
          salidas anteriores factibles desde el mismo punto de partida. Una
          salida más tardía y no más corta termina después (FIFO) y suma más
          carga, por lo que queda dominada.
        * exhaustive=True (referencia por fuerza bruta): todas las salidas
          factibles de la malla, sin reglas de dominancia.
        """
        b = self.bus
        out: list[tuple[float, float]] = []
        seen: set[float] = set()
        for g0, g1 in self.gaps():
            s0 = max(job.r, g0)
            if s0 > job.d + EPS:
                break                       # los huecos siguientes son más tardíos
            bases = [s0]
            ls = max(g0, b.lunch_r)
            if ls <= b.lunch_d + EPS and ls + b.lunch_dur > s0:
                bases.append(max(s0, ls + b.lunch_dur))
            for sb in bases:
                if sb > job.d + EPS:
                    continue
                first = math.floor(sb / step + 1e-9) * step + step
                pts = [sb] + [first + k * step
                              for k in range(int((job.d + EPS - first) // step) + 1)]
                best = math.inf
                for s in pts:
                    p = duration(s)
                    e = s + p
                    if e > g1 + EPS:
                        break               # FIFO: más tarde tampoco cabe en el hueco
                    if not exhaustive and p >= best - 1e-9:
                        continue            # dominada por una salida anterior
                    if self._lunch_fits((s, e)) is None:
                        continue
                    best = min(best, p)
                    key = round(s, 6)
                    if key not in seen:
                        seen.add(key)
                        out.append((s, e))
        return out

    def insert(self, start: float, end: float, tag: str) -> None:
        i = bisect.bisect_left(self.starts, start)
        self.starts.insert(i, start)
        self.ends.insert(i, end)
        self.tags.insert(i, tag)
        self.load += end - start

    def remove(self, tag: str) -> None:
        i = self.tags.index(tag)
        self.load -= self.ends[i] - self.starts[i]
        del self.starts[i], self.ends[i], self.tags[i]

    def finalize_lunch(self) -> tuple[float, float]:
        ls = self._lunch_fits()
        if ls is None:                      # no debería ocurrir (invariante)
            raise RuntimeError(f"Almuerzo infactible en {self.bus.id}")
        self.lunch = (ls, ls + self.bus.lunch_dur)
        return self.lunch


@dataclass
class Schedule:
    instance: Instance
    algorithm: str
    traffic: str
    assignments: dict[str, Assignment] = field(default_factory=dict)
    unassigned: list[str] = field(default_factory=list)
    runtime_s: float = 0.0
    extra: dict = field(default_factory=dict)
    lunches: dict[str, tuple[float, float]] = field(default_factory=dict)

    def bus_loads(self) -> dict[str, float]:
        loads = {b.id: 0.0 for b in self.instance.buses}
        for a in self.assignments.values():
            loads[a.bus_id] = loads.get(a.bus_id, 0.0) + a.duration
        return loads

    def by_bus(self) -> dict[str, list[Assignment]]:
        out: dict[str, list[Assignment]] = {b.id: [] for b in self.instance.buses}
        for a in self.assignments.values():
            out.setdefault(a.bus_id, []).append(a)      # un bus ajeno se informa, no falla
        for v in out.values():
            v.sort(key=lambda a: a.start)
        return out

    def to_rows(self) -> list[dict]:
        rows = []
        for a in sorted(self.assignments.values(), key=lambda a: (a.bus_id, a.start)):
            j = self.instance.job(a.job_id)
            rows.append({
                "ruta": self.instance.route, "trabajo": a.job_id, "bus": a.bus_id,
                "ventana_min": min_to_hhmm(j.r), "ventana_max": min_to_hhmm(j.d),
                "inicio": min_to_hhmm(a.start), "fin": min_to_hhmm(a.end),
                "inicio_min": round(a.start, 3), "fin_min": round(a.end, 3),
                "duracion_min": round(a.duration, 3), "duracion_base_min": round(j.base, 3),
            })
        for jid in self.unassigned:
            j = self.instance.job(jid)
            rows.append({"ruta": self.instance.route, "trabajo": jid, "bus": "NO_ASIGNADO",
                         "ventana_min": min_to_hhmm(j.r), "ventana_max": min_to_hhmm(j.d),
                         "inicio": "", "fin": "", "inicio_min": None, "fin_min": None,
                         "duracion_min": None, "duracion_base_min": round(j.base, 3)})
        return rows
