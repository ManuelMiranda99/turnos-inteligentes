"""Utilidades de hora del día: todo se maneja en minutos desde medianoche."""

from __future__ import annotations


def a_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def a_hhmm(minutos: float) -> str:
    m = int(round(minutos)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def candidatos(inicio: str, fin: str, paso_min: int) -> list[str]:
    a, b = a_min(inicio), a_min(fin)
    if b < a:
        a, b = b, a
    return [a_hhmm(t) for t in range(a, b + 1, paso_min)]
