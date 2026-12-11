"""Interfaz gráfica de escritorio: OpenGL + Dear ImGui (imgui-bundle).

Ventana nativa (GLFW + OpenGL 3) que usa la misma capa de servicio que la
línea de comandos (`bus_sched.servicio`): elegir instancia y tráfico, resolver
con LS, LPT, LS+R, B&B o fuerza bruta, comparar resultados, ver el Gantt de
cada algoritmo (con zoom y detalle al pasar el mouse), revisar las
asignaciones, exportar CSV y evaluar la robustez por Monte Carlo.

    python -m bus_sched gui
    python -m bus_sched gui --ruta DEMO --trafico T2 --algs ls,lpt,lsr,bnb
    python -m bus_sched gui --ruta DEMO --captura gantt.png --pestana Gantt   # imagen y salir
"""

from __future__ import annotations

import argparse
import threading
from pathlib import Path

import numpy as np
from imgui_bundle import ImVec2, ImVec4, hello_imgui, imgui, immapp, implot

from .. import servicio as sv
from ..algorithms import ALGORITHMS
from ..timeutil import min_to_hhmm

GUINDA = ImVec4(0.43, 0.06, 0.11, 1.0)
GUINDA_CLARO = ImVec4(0.62, 0.20, 0.25, 1.0)
DORADO = ImVec4(0.79, 0.64, 0.15, 1.0)
GRIS = ImVec4(0.55, 0.55, 0.55, 1.0)
VERDE = ImVec4(0.10, 0.55, 0.20, 1.0)
AMBAR = ImVec4(0.75, 0.50, 0.00, 1.0)
ROJO = ImVec4(0.80, 0.10, 0.10, 1.0)
COLOR_ESTADO = {"OK": VERDE, "DIFERENCIA ESPERADA": AMBAR, "ERROR": ROJO}
PESTANAS = ("Comparación", "Gantt", "Asignaciones", "Robustez", "Instancia")
ANCHO_PANEL = 360


def u32(c: ImVec4, alpha: float | None = None) -> int:
    return imgui.color_convert_float4_to_u32(ImVec4(c.x, c.y, c.z, c.w if alpha is None else alpha))


def texto(s: str) -> str:
    """La fuente por defecto sólo trae Latin-1: reemplaza los pocos símbolos que faltan."""
    return s.replace("–", "-").replace("—", "-").replace("≤", "<=").replace("≥", ">=")


class Estado:
    def __init__(self, args: argparse.Namespace):
        self.rutas = sv.rutas_disponibles()
        self.perfiles = sv.perfiles()
        self.fuente = 1 if not self.rutas else 0          # sin rutas construidas: DEMO
        self.ruta = 0
        self.n, self.m, self.semilla = 10, 3, 0
        self.primera, self.cada, self.vueltas, self.buses = 1, 10, 10, 3
        self.archivo = ""
        self.trafico = self.perfiles.index("T1") if "T1" in self.perfiles else 0
        self.algs = {"ls": True, "lpt": True, "lsr": True, "lsbl": True, "bnb": False, "fb": False}
        self.limite, self.paso = 60.0, 1.0
        self.inst = None
        self.inst_error = ""
        self.resultado: sv.Resultado | None = None
        self.error = ""
        self.trabajando = False
        self.gantt_a, self.gantt_b = 0, -1
        self.tabla_alg = 0
        self.sigma, self.sigma_dia, self.replicas = 0.10, 0.0, 200
        self.simulaciones: dict[str, dict] = {}
        self.sim_alg = 0
        self.mensaje = ""
        self.pestana = args.pestana
        self.captura = args.captura
        self.frames_tras_resultado = 0
        self.gantt_inicial = [a.strip().lower() for a in (args.gantt or "").split(",") if a.strip()]
        self.simular_al_inicio = args.simular
        self._aplicar_argumentos(args)
        self.cargar()

    def _aplicar_argumentos(self, args) -> None:
        if args.ruta:
            if args.ruta.upper() == "DEMO":
                self.fuente = 1
            elif args.ruta in self.rutas:
                self.fuente, self.ruta = 0, self.rutas.index(args.ruta)
        if args.instancia:
            self.fuente, self.archivo = 4, args.instancia
        if args.trafico in self.perfiles:
            self.trafico = self.perfiles.index(args.trafico)
        if args.algs:
            pedidos = [a.strip().lower() for a in args.algs.split(",")]
            self.algs = {a: a in pedidos for a in self.algs}

    # ---------------------------------------------------------------- acciones
    def cargar(self) -> None:
        try:
            self.inst = sv.cargar_instancia(
                sv.FUENTES[self.fuente], ruta=self.rutas[self.ruta] if self.rutas else "",
                n=self.n, m=self.m, semilla=self.semilla, primera=self.primera, cada=self.cada,
                vueltas=self.vueltas, buses=self.buses, archivo=self.archivo)
            self.inst_error = ""
        except ValueError as exc:
            self.inst, self.inst_error = None, str(exc)
        motivos = sv.algoritmos_aplicables(self.inst) if self.inst else {}
        for a, motivo in motivos.items():
            if motivo:
                self.algs[a] = False

    def resolver(self) -> None:
        if self.trabajando or self.inst is None:
            return
        algs = [a for a in sv.ALGS_INTERFAZ if self.algs[a]]
        self.trabajando, self.error, self.mensaje = True, "", ""
        inst, trafico = self.inst, self.perfiles[self.trafico]

        def tarea():
            try:
                self.resultado = sv.resolver(inst, trafico, algs, self.limite, self.paso)
                self.simulaciones = {}
                self.gantt_a, self.gantt_b, self.tabla_alg, self.sim_alg = 0, -1, 0, 0
                claves = list(self.resultado.programas)
                pedidos = [claves.index(a) for a in self.gantt_inicial if a in claves]
                if pedidos:
                    self.gantt_a = pedidos[0]
                    self.gantt_b = pedidos[1] if len(pedidos) > 1 else -1
                if self.simular_al_inicio:
                    for a in claves:
                        self.simular(a)
            except Exception as exc:              # se muestra en la interfaz, no se pierde
                self.error = str(exc)
            finally:
                self.trabajando = False

        threading.Thread(target=tarea, daemon=True).start()

    def simular(self, alg: str) -> None:
        r = self.resultado
        self.simulaciones[alg] = sv.simular(r.programas[alg], r.perfil, self.sigma, self.replicas,
                                              sigma_dia=self.sigma_dia)


# ------------------------------------------------------------------- paneles
def panel_entrada(e: Estado) -> None:
    imgui.push_item_width(-135)
    imgui.begin_disabled(e.trabajando)
    imgui.separator_text("Instancia")
    cambio = False
    c, e.fuente = imgui.combo("Fuente", e.fuente, list(sv.FUENTES))
    cambio |= c
    fuente = sv.FUENTES[e.fuente]
    if fuente in ("Ruta real", "Fragmento de ruta"):
        if e.rutas:
            c, e.ruta = imgui.combo("Ruta", e.ruta, e.rutas, 12)
            cambio |= c
        else:
            imgui.text_colored(ROJO, "No hay rutas: ejecute python -m bus_sched build")
    if fuente == "Fragmento de ruta":
        for etiqueta, attr in (("Vueltas", "vueltas"), ("Buses", "buses"),
                               ("Desde la vuelta", "primera"), ("Una de cada", "cada")):
            c, v = imgui.input_int(etiqueta, getattr(e, attr))
            if c:
                setattr(e, attr, max(1, v))
            cambio |= c
    if fuente == "Aleatoria":
        for etiqueta, attr in (("Vueltas", "n"), ("Buses", "m"), ("Semilla", "semilla")):
            c, v = imgui.input_int(etiqueta, getattr(e, attr))
            if c:
                setattr(e, attr, max(0 if attr == "semilla" else 1, v))
            cambio |= c
    if fuente == "Archivo JSON":
        c, e.archivo = imgui.input_text("Archivo", e.archivo)
        cambio |= c
    if cambio:
        e.cargar()
    if e.inst is not None:
        imgui.text_disabled(f"{e.inst.route}: {e.inst.n} vueltas, {e.inst.m} buses")
    if e.inst_error:
        imgui.push_text_wrap_pos(0)
        imgui.text_colored(ROJO, texto(e.inst_error))
        imgui.pop_text_wrap_pos()

    imgui.separator_text("Tráfico")
    _, e.trafico = imgui.combo("Perfil", e.trafico, e.perfiles)
    grafico_trafico(sv.get_profile(e.perfiles[e.trafico]))

    imgui.separator_text("Algoritmos")
    motivos = sv.algoritmos_aplicables(e.inst) if e.inst else {}
    for a in sv.ALGS_INTERFAZ:
        info = ALGORITHMS[a]
        bloqueado = bool(motivos.get(a))
        imgui.begin_disabled(bloqueado)
        _, e.algs[a] = imgui.checkbox(f"{info.name}  ({info.kind})##{a}", e.algs[a])
        imgui.end_disabled()
        if imgui.is_item_hovered(imgui.HoveredFlags_.allow_when_disabled):
            imgui.set_tooltip(texto(motivos.get(a) or info.description))
    if e.algs["bnb"] or e.algs["fb"]:
        _, e.limite = imgui.slider_float("Límite B&B (s)", e.limite, 1.0, 120.0, "%.0f")
        _, e.paso = imgui.slider_float("Malla de salidas (min)", e.paso, 1.0, 10.0, "%.0f")
    imgui.end_disabled()
    imgui.pop_item_width()

    imgui.spacing()
    listo = e.inst is not None and any(e.algs.values()) and not e.trabajando
    imgui.begin_disabled(not listo)
    if imgui.button("Resolver", ImVec2(-1, 34)):
        e.resolver()
    imgui.end_disabled()
    if e.trabajando:
        imgui.text_colored(AMBAR, "Resolviendo..." + "." * (int(imgui.get_time() * 3) % 3))
    if e.error:
        imgui.push_text_wrap_pos(0)
        imgui.text_colored(ROJO, texto(e.error))
        imgui.pop_text_wrap_pos()
    if e.mensaje:
        imgui.push_text_wrap_pos(0)
        imgui.text_colored(VERDE, texto(e.mensaje))
        imgui.pop_text_wrap_pos()


def grafico_trafico(perfil) -> None:
    xs = np.arange(6.0, 22.0 + 1e-9, 1 / 12)
    ys = np.array([perfil.factor_at(x * 60) for x in xs])
    if implot.begin_plot("##trafico", ImVec2(-1, 110), implot.Flags_.no_legend | implot.Flags_.no_menus):
        implot.setup_axes("", "factor", implot.AxisFlags_.none, implot.AxisFlags_.none)
        implot.setup_axis_limits(implot.ImAxis_.x1, 6, 22, implot.Cond_.always)
        implot.setup_axis_limits(implot.ImAxis_.y1, 0.8, max(1.6, ys.max() + 0.1), implot.Cond_.always)
        implot.setup_axis_ticks(implot.ImAxis_.x1, [6.0, 10.0, 14.0, 18.0, 22.0],
                                ["06h", "10h", "14h", "18h", "22h"])
        implot.plot_line(perfil.name, xs, ys, implot.Spec(line_color=GUINDA, line_weight=2.0))
        implot.end_plot()


def pestana_comparacion(r: sv.Resultado) -> None:
    inst = r.instancia
    imgui.text(f"{inst.route} · {inst.m} buses · {inst.n} vueltas · tráfico {r.perfil.name} · "
               f"cota inferior (si se atienden todas) = {r.cota_inferior:.1f} min")
    flags = imgui.TableFlags_.borders | imgui.TableFlags_.row_bg | imgui.TableFlags_.sizing_stretch_prop
    cols = ("Algoritmo", "Tipo", "Atendidas", "L_max (min)", "Desbalance (min)", "Tiempo (ms)",
            "Óptimo probado", "Validación")
    if imgui.begin_table("comparacion", len(cols), flags):
        for c in cols:
            imgui.table_setup_column(c)
        imgui.table_headers_row()
        for f in r.filas:
            imgui.table_next_row()
            valores = (f["algoritmo"], f["tipo"], f"{f['atendidas']}/{f['vueltas']}",
                       f"{f['Lmax_min']:.1f}", f"{f['desbalance_min']:.1f}", f"{f['tiempo_ms']:.1f}",
                       {True: "sí", False: "no"}.get(f["optimo_probado"], "-"))
            for v in valores:
                imgui.table_next_column()
                imgui.text(str(v))
            imgui.table_next_column()
            if f["violaciones"]:
                imgui.text_colored(ROJO, f"{f['violaciones']} violaciones")
            else:
                imgui.text_colored(VERDE, "OK")
        imgui.end_table()

    imgui.separator_text("Verificación de resultados")
    imgui.push_text_wrap_pos(0)
    for estado, msg in r.verificaciones:
        imgui.text_colored(COLOR_ESTADO.get(estado, GRIS), f"[{estado}]")
        imgui.same_line()
        imgui.text(texto(msg))
    imgui.pop_text_wrap_pos()

    imgui.separator_text("L_max por algoritmo")
    valores = np.array([f["Lmax_min"] for f in r.filas], dtype=float)
    nombres = [f["algoritmo"] for f in r.filas]
    if implot.begin_plot("##lmax", ImVec2(-1, -1), implot.Flags_.no_legend):
        implot.setup_axes("", "L_max (min)", implot.AxisFlags_.none, implot.AxisFlags_.auto_fit)
        implot.setup_axis_ticks(implot.ImAxis_.x1, [float(i) for i in range(len(nombres))], nombres)
        implot.setup_axis_limits(implot.ImAxis_.x1, -0.6, len(nombres) - 0.4, implot.Cond_.always)
        lb = np.array([r.cota_inferior, r.cota_inferior])
        implot.plot_bars("L_max", valores, 0.5, 0, implot.Spec(line_color=GUINDA, fill_color=GUINDA))
        implot.plot_line("cota inferior", np.array([-0.6, len(nombres) - 0.4]), lb,
                         implot.Spec(line_color=DORADO, line_weight=2.5))
        implot.end_plot()


def gantt(id_: str, sch, perfil, alto: float) -> None:
    etiquetas, barras = sv.barras_gantt(sch)
    nb = len(etiquetas)
    titulo = (f"{sch.algorithm}: L_max = {max(sch.bus_loads().values(), default=0):.1f} min, "
              f"no atendidas = {len(sch.unassigned)}")
    if not implot.begin_plot(f"{titulo}##{id_}", ImVec2(-1, alto), implot.Flags_.no_legend):
        return
    implot.setup_axes("Hora del día", "", implot.AxisFlags_.none, implot.AxisFlags_.invert)
    implot.setup_axis_limits(implot.ImAxis_.x1, 6, 22, implot.Cond_.once)
    implot.setup_axis_limits(implot.ImAxis_.y1, -0.7, nb - 0.3, implot.Cond_.once)
    horas = [float(h) for h in range(6, 23)]
    implot.setup_axis_ticks(implot.ImAxis_.x1, horas, [f"{int(h):02d}:00" for h in horas])
    if nb <= 45:
        implot.setup_axis_ticks(implot.ImAxis_.y1, [float(i) for i in range(nb)], etiquetas)
    implot.plot_dummy("##barras")
    dl = implot.get_plot_draw_list()
    lim = implot.get_plot_limits()
    implot.push_plot_clip_rect()
    for a, b, f, _ in sv.franjas_trafico(perfil):
        p0 = implot.plot_to_pixels(a / 60, lim.y.min)
        p1 = implot.plot_to_pixels(b / 60, lim.y.max)
        dl.add_rect_filled(ImVec2(min(p0.x, p1.x), min(p0.y, p1.y)),
                           ImVec2(max(p0.x, p1.x), max(p0.y, p1.y)),
                           u32(DORADO, min(0.35, 0.8 * (f - 1.0))))
    for br in barras:
        p0 = implot.plot_to_pixels(br.inicio / 60, br.fila - 0.32)
        p1 = implot.plot_to_pixels(br.fin / 60, br.fila + 0.32)
        a = ImVec2(min(p0.x, p1.x), min(p0.y, p1.y))
        b = ImVec2(max(p0.x, p1.x), max(p0.y, p1.y))
        if br.tipo == "almuerzo":
            dl.add_rect_filled(a, b, u32(ImVec4(0.9, 0.9, 0.9, 1)))
            dl.add_rect(a, b, u32(GRIS))
        else:
            dl.add_rect_filled(a, b, u32(GUINDA), 2.0)
            dl.add_rect(a, b, u32(ImVec4(1, 1, 1, 1)), 2.0)
        tam = imgui.calc_text_size(br.etiqueta)
        if b.x - a.x > tam.x + 4 and b.y - a.y > tam.y:
            color = ImVec4(1, 1, 1, 1) if br.tipo == "vuelta" else GRIS
            dl.add_text(ImVec2((a.x + b.x - tam.x) / 2, (a.y + b.y - tam.y) / 2), u32(color), br.etiqueta)
    implot.pop_plot_clip_rect()
    if implot.is_plot_hovered():
        mp = implot.get_plot_mouse_pos()
        fila, t = int(round(mp.y)), mp.x * 60
        for br in sorted(barras, key=lambda x: x.tipo != "vuelta"):
            if br.fila == fila and br.inicio <= t <= br.fin:
                imgui.set_tooltip(texto(br.detalle))
                break
    implot.end_plot()


def pestana_gantt(r: sv.Resultado) -> None:
    algs = list(r.programas)
    nombres = [r.programas[a].algorithm for a in algs]
    imgui.set_next_item_width(160)
    _, e_a = imgui.combo("Algoritmo", ESTADO.gantt_a, nombres)
    ESTADO.gantt_a = e_a
    imgui.same_line()
    imgui.set_next_item_width(160)
    opciones = ["(ninguno)"] + nombres
    _, idx = imgui.combo("Comparar con", ESTADO.gantt_b + 1, opciones)
    ESTADO.gantt_b = idx - 1
    imgui.same_line()
    imgui.text_disabled("rueda: zoom · arrastrar: mover · doble clic: ajustar")
    alto = imgui.get_content_region_avail().y
    if ESTADO.gantt_b >= 0:
        gantt("a", r.programas[algs[ESTADO.gantt_a]], r.perfil, alto / 2 - 4)
        gantt("b", r.programas[algs[ESTADO.gantt_b]], r.perfil, alto / 2 - 4)
    else:
        gantt("a", r.programas[algs[ESTADO.gantt_a]], r.perfil, alto)


def pestana_asignaciones(r: sv.Resultado) -> None:
    algs = list(r.programas)
    nombres = [r.programas[a].algorithm for a in algs]
    imgui.set_next_item_width(160)
    _, ESTADO.tabla_alg = imgui.combo("Algoritmo##tabla", ESTADO.tabla_alg, nombres)
    imgui.same_line()
    if imgui.button("Exportar CSV"):
        rutas = sv.exportar_csv(r)
        ESTADO.mensaje = f"{len(rutas)} archivos CSV guardados en {rutas[0].parent}"
    sch = r.programas[algs[ESTADO.tabla_alg]]
    inst = sch.instance
    if sch.unassigned:
        imgui.text_colored(ROJO, "No atendidas: " + ", ".join(sch.unassigned))
    flags = (imgui.TableFlags_.borders | imgui.TableFlags_.row_bg | imgui.TableFlags_.scroll_y
             | imgui.TableFlags_.resizable)
    cols = ("Bus", "Vuelta", "Salida", "Llegada", "Duración (min)", "Ventana de inicio", "Carga del bus (min)")
    if imgui.begin_table("asignaciones", len(cols), flags, ImVec2(0, -1)):
        imgui.table_setup_scroll_freeze(0, 1)
        for c in cols:
            imgui.table_setup_column(c)
        imgui.table_headers_row()
        cargas = sch.bus_loads()
        for bus, items in sch.by_bus().items():
            for k, a in enumerate(items):
                job = inst.job(a.job_id)
                imgui.table_next_row()
                for v in (bus if k == 0 else "", a.job_id, min_to_hhmm(a.start), min_to_hhmm(a.end),
                          f"{a.duration:.1f}", f"{min_to_hhmm(job.r)} - {min_to_hhmm(job.d)}",
                          f"{cargas[bus]:.1f}" if k == 0 else ""):
                    imgui.table_next_column()
                    imgui.text(v)
        imgui.end_table()


def pestana_robustez(r: sv.Resultado) -> None:
    imgui.push_text_wrap_pos(0)
    imgui.text_disabled("Ejecuta el plan fijo con tiempos de viaje aleatorios: duración = p_j(s) x e_dia x e_j, "
                        "factores LogNormal con media 1 (e_dia es común a todas las vueltas del día). "
                        "Un bus no sale antes de su hora; si llega tarde, sale tarde.")
    imgui.pop_text_wrap_pos()
    algs = list(r.programas)
    nombres = [r.programas[a].algorithm for a in algs]
    imgui.set_next_item_width(160)
    _, ESTADO.sim_alg = imgui.combo("Algoritmo##sim", ESTADO.sim_alg, nombres)
    imgui.set_next_item_width(220)
    _, ESTADO.sigma = imgui.slider_float("sigma (por vuelta)", ESTADO.sigma, 0.0, 0.5, "%.2f")
    imgui.set_next_item_width(220)
    _, ESTADO.sigma_dia = imgui.slider_float("sigma del día (común)", ESTADO.sigma_dia, 0.0, 0.3, "%.2f")
    imgui.set_next_item_width(220)
    _, ESTADO.replicas = imgui.slider_int("Réplicas", ESTADO.replicas, 20, 1000)
    if imgui.button("Simular"):
        ESTADO.simular(algs[ESTADO.sim_alg])
    imgui.same_line()
    if imgui.button("Simular todos"):
        for a in algs:
            ESTADO.simular(a)
    if not ESTADO.simulaciones:
        return
    filas = (("Vueltas fuera de ventana (%)", "vueltas_fuera_ventana_pct"),
             ("Retraso medio de salida (min)", "retraso_medio_min"),
             ("Retraso máximo de salida (min)", "retraso_max_min"),
             ("Almuerzos fuera de ventana (%)", "almuerzos_fuera_pct"),
             ("Buses con horas extra (%)", "buses_horas_extra_pct"),
             ("L_max realizado (h)", "Lmax_real_h"))
    sims = ESTADO.simulaciones
    flags = imgui.TableFlags_.borders | imgui.TableFlags_.row_bg
    if imgui.begin_table("robustez", 1 + 2 * len(sims), flags):
        imgui.table_setup_column("Métrica")
        for a, s in sims.items():
            imgui.table_setup_column(f"{r.programas[a].algorithm} media")
            imgui.table_setup_column(f"{r.programas[a].algorithm} p95")
        imgui.table_headers_row()
        for etiqueta, clave in filas:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(etiqueta)
            for s in sims.values():
                imgui.table_next_column()
                imgui.text(f"{s[clave]:.2f}")
                imgui.table_next_column()
                imgui.text(f"{s[clave + '_p95']:.2f}")
        imgui.end_table()
    s0 = next(iter(sims.values()))
    imgui.text_disabled(f"sigma = {s0['sigma']:.2f} · sigma del día = {s0['sigma_dia']:.2f} · "
                        f"{s0['replicas']} réplicas · semilla fija {s0['semilla']}")


def pestana_instancia(e: Estado) -> None:
    inst = e.inst
    if inst is None:
        imgui.text_colored(ROJO, texto(e.inst_error or "Sin instancia"))
        return
    imgui.text(f"{inst.route} ({inst.company}) · {inst.n} vueltas · {inst.m} buses · jornada "
               f"{min_to_hhmm(inst.day_start)} - {min_to_hhmm(inst.day_end)}")
    flags = imgui.TableFlags_.borders | imgui.TableFlags_.row_bg | imgui.TableFlags_.scroll_y
    avail = imgui.get_content_region_avail()
    if imgui.begin_table("vueltas", 4, flags, ImVec2(avail.x * 0.58, -1)):
        imgui.table_setup_scroll_freeze(0, 1)
        for c in ("Vuelta", "Duración base (min)", "Ventana de inicio", "Salida nominal"):
            imgui.table_setup_column(c)
        imgui.table_headers_row()
        for j in sorted(inst.jobs, key=lambda j: (j.r, j.id)):
            imgui.table_next_row()
            for v in (j.id, f"{j.base:.1f}", f"{min_to_hhmm(j.r)} - {min_to_hhmm(j.d)}",
                      min_to_hhmm(j.nominal)):
                imgui.table_next_column()
                imgui.text(v)
        imgui.end_table()
    imgui.same_line()
    if imgui.begin_table("buses", 2, flags, ImVec2(0, -1)):
        imgui.table_setup_scroll_freeze(0, 1)
        imgui.table_setup_column("Bus")
        imgui.table_setup_column("Ventana de almuerzo (2 h)")
        imgui.table_headers_row()
        for b in inst.buses:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text(b.id)
            imgui.table_next_column()
            imgui.text(f"inicio entre {min_to_hhmm(b.lunch_r)} y {min_to_hhmm(b.lunch_d)}")
        imgui.end_table()


# ---------------------------------------------------------------- ventana
ESTADO: Estado


def gui() -> None:
    e = ESTADO
    imgui.begin_child("entrada", ImVec2(ANCHO_PANEL, 0), imgui.ChildFlags_.borders)
    panel_entrada(e)
    imgui.end_child()
    imgui.same_line()
    imgui.begin_child("resultados", ImVec2(0, 0))
    if imgui.begin_tab_bar("pestanas"):
        for nombre in PESTANAS:
            flags = imgui.TabItemFlags_.set_selected if e.pestana == nombre else 0
            abierta, _ = imgui.begin_tab_item(nombre, None, flags)
            if abierta:
                if nombre == "Instancia":
                    pestana_instancia(e)
                elif e.resultado is None:
                    imgui.text_disabled("Elija la instancia, el tráfico y los algoritmos, y pulse Resolver.")
                else:
                    {"Comparación": pestana_comparacion, "Gantt": pestana_gantt,
                     "Asignaciones": pestana_asignaciones,
                     "Robustez": pestana_robustez}[nombre](e.resultado)
                imgui.end_tab_item()
        imgui.end_tab_bar()
    if e.pestana and imgui.get_frame_count() > 2:
        e.pestana = None if not e.captura else e.pestana
    imgui.end_child()

    if e.captura:                      # modo captura: resolver, dibujar unos cuadros y salir
        if e.resultado is None and not e.trabajando and not e.error and imgui.get_frame_count() > 1:
            e.resolver()
        if e.resultado is not None or e.error:
            e.frames_tras_resultado += 1
            if e.frames_tras_resultado > 8:
                hello_imgui.get_runner_params().app_shall_exit = True


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="bus-sched-gui", description="Interfaz OpenGL + Dear ImGui")
    ap.add_argument("--ruta", help="ruta inicial (código o DEMO)")
    ap.add_argument("--instancia", help="archivo JSON de instancia")
    ap.add_argument("--trafico", default="T1", help="T0 | T1 | T2")
    ap.add_argument("--algs", help="algoritmos marcados al inicio, p. ej. ls,lpt,lsr,bnb")
    ap.add_argument("--pestana", choices=PESTANAS, help="pestaña inicial")
    ap.add_argument("--gantt", help="algoritmos del Gantt al inicio, p. ej. ls,bnb (dos = comparados)")
    ap.add_argument("--simular", action="store_true", help="simular la robustez al resolver")
    ap.add_argument("--captura", help="resolver, guardar una imagen PNG de la ventana y salir")
    ap.add_argument("--ancho", type=int, default=1360)
    ap.add_argument("--alto", type=int, default=820)
    return ap


def main(argv=None) -> None:
    global ESTADO
    args = parser().parse_args(argv)
    ESTADO = Estado(args)
    p = hello_imgui.RunnerParams()
    p.app_window_params.window_title = "Asignación de vueltas a buses · Grupo 4 · Algoritmos Avanzados"
    p.app_window_params.window_geometry.size = (args.ancho, args.alto)
    p.imgui_window_params.default_imgui_window_type = \
        hello_imgui.DefaultImGuiWindowType.provide_full_screen_window
    p.imgui_window_params.tweaked_theme.theme = hello_imgui.ImGuiTheme_.white_is_white
    p.callbacks.show_gui = gui
    p.fps_idling.enable_idling = not args.captura
    p.ini_folder_type = hello_imgui.IniFolderType.temp_folder
    immapp.run(p, add_ons_params=immapp.AddOnsParams(with_implot=True))
    if args.captura:
        img = hello_imgui.final_app_window_screenshot()
        import matplotlib.pyplot as plt
        Path(args.captura).parent.mkdir(parents=True, exist_ok=True)
        plt.imsave(args.captura, np.ascontiguousarray(img))
        print(f"captura -> {args.captura}")
        if ESTADO.error:
            print("error:", ESTADO.error)


if __name__ == "__main__":
    main()
