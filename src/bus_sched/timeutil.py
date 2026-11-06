"""Conversión entre horas 'HH:MM' y minutos desde las 00:00."""

from __future__ import annotations


def hhmm_to_min(text: str) -> float:
    """'06:15' -> 375.0. Lanza ValueError si el texto no es una hora HH:MM válida."""
    raw = str(text).strip()
    parts = raw.split(":")
    try:
        if len(parts) != 2:
            raise ValueError
        h, m = int(parts[0]), float(parts[1])
    except ValueError:
        raise ValueError(f"hora inválida '{text}' (formato esperado HH:MM)") from None
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m > 0):
        raise ValueError(f"hora fuera de rango '{text}' (00:00–24:00)")
    return h * 60 + m


def min_to_hhmm(minutes: float) -> str:
    """375.0 -> '06:15' (redondeo al minuto más cercano)."""
    total = int(round(minutes))
    return f"{total // 60:02d}:{total % 60:02d}"


def min_to_hhmm_s(minutes: float) -> str:
    """Con décimas de minuto, útil para el ejemplo manual: 502.7 -> '08:22.7'."""
    h = int(minutes // 60)
    m = minutes - 60 * h
    return f"{h:02d}:{m:04.1f}"
