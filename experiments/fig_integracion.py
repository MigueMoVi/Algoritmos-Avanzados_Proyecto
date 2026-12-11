"""Diagrama de integración del sistema: entradas, interfaz común,
alternativas de solución y módulos reutilizados."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "results" / "fig_integracion.png"
G, D, B, INK, LIGHT, BLUE_L = "#6E0F1D", "#B8860B", "#1F6FB4", "#222222", "#F6EFE3", "#E8F0F8"
W, H = 2.15, 1.0
boxes = {
    "in":     (0.1, 3.4, "Entradas\nExcel · JSON · generate\nperfil T0 · T1 · T2 (traffic.py)", LIGHT, G),
    "load":   (2.65, 3.4, "Lectura y validación\nInstance.load · instance_issues", "white", G),
    "solve":  (5.2, 3.4, "Interfaz común\nsolve(instancia, alg, tráfico)", "white", G),
    "valid":  (7.75, 3.4, "validator.py · modelo.py\n7 restricciones", "white", G),
    "out":    (10.3, 3.4, "Salidas\nmétricas · CSV · Gantt · compare", LIGHT, G),
    "ls":     (0.1, 1.5, "greedy.py\nLS · LPT (heurísticas)", "white", G),
    "lsr":    (2.65, 1.5, "retime.py\nLS+R (reprogramación)", "white", G),
    "lsbl":   (5.2, 1.5, "local_search.py\nLS+R+BL (búsqueda local)", "white", G),
    "bnb":    (7.75, 1.5, "bnb.py\nRamificación y Poda (exacto)", BLUE_L, B),
    "fb":     (10.3, 1.5, "reference.py\nfuerza bruta (verificación)", "#F2F2F2", "#888888"),
}
fig, ax = plt.subplots(figsize=(11.5, 3.6))
for k, (x, y, t, fc, ec) in boxes.items():
    ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.4, ls="--" if k == "fb" else "-"))
    ax.text(x + W / 2, y + H / 2, t, ha="center", va="center", fontsize=8.2, color=INK)


def pt(k, side):
    x, y = boxes[k][:2]
    return {"r": (x + W, y + H / 2), "l": (x, y + H / 2), "t": (x + W / 2, y + H),
            "b": (x + W / 2, y)}[side]


def arrow(a, sa, b, sb, color=G, style="-|>"):
    ax.add_patch(FancyArrowPatch(pt(a, sa), pt(b, sb), arrowstyle=style, mutation_scale=12,
                                 color=color, lw=1.3))


arrow("in", "r", "load", "l"); arrow("load", "r", "solve", "l")
arrow("solve", "r", "valid", "l"); arrow("valid", "r", "out", "l")
for k, c in (("ls", G), ("lsr", G), ("lsbl", G), ("bnb", B), ("fb", "#888888")):
    ax.add_patch(FancyArrowPatch(pt("solve", "b"), pt(k, "t"), arrowstyle="<|-|>",
                                 mutation_scale=11, color=c, lw=1.2))
ax.add_patch(FancyArrowPatch(pt("lsr", "l"), pt("ls", "r"), arrowstyle="-|>", mutation_scale=11,
                             color=G, lw=1.2, ls="--"))
ax.add_patch(FancyArrowPatch(pt("lsbl", "l"), pt("lsr", "r"), arrowstyle="-|>", mutation_scale=11,
                             color=G, lw=1.2, ls="--"))
ax.add_patch(FancyArrowPatch(pt("lsbl", "r"), pt("bnb", "l"), arrowstyle="-|>", mutation_scale=11,
                             color=B, lw=1.2, ls="--"))
ax.text(6.27, 1.4, "Flechas punteadas: «parte de» o «reutiliza». LS+R parte de LS; LS+R+BL parte de LS+R; "
        "ambas reprograman cada bus con el frente de Pareto de bnb.py; B&B usa LS y LPT como cota superior inicial",
        fontsize=7.2, color="#444444", ha="center", va="top")
ax.text(0.1, 0.95, "Todas las alternativas reciben la misma instancia y el mismo perfil, y devuelven un Schedule "
        "que pasa por el mismo validador, las mismas métricas y el mismo formato CSV.",
        fontsize=8, color="#555555")
ax.set_xlim(0, 12.6); ax.set_ylim(0.75, 4.55); ax.axis("off")
fig.tight_layout(); fig.savefig(OUT, dpi=170); print(OUT)
