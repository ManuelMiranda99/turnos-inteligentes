"""Utilidades de hora del día: todo se maneja en minutos desde medianoche."""

from __future__ import annotations

import re

_HORA = re.compile(r"([01]?[0-9]|2[0-3]):([0-5][0-9])")      # [0-9] y no \d: \d acepta dígitos árabes


def a_min(hhmm: str) -> int:
    """'07:30' → 450. Hora inválida ('abc', '07:60', '24:00', '07:00:00') → ValueError legible."""
    m = _HORA.fullmatch(str(hhmm).strip())
    if not m:
        raise ValueError(f"Hora inválida: '{hhmm}'. Usa HH:MM entre 00:00 y 23:59 (p. ej. 07:30).")
    return int(m.group(1)) * 60 + int(m.group(2))


def a_hhmm(minutos: float) -> str:
    m = int(round(minutos)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def candidatos(inicio: str, fin: str, paso_min: int) -> list[str]:
    a, b = a_min(inicio), a_min(fin)
    if b < a:
        a, b = b, a
    return [a_hhmm(t) for t in range(a, b + 1, paso_min)]
