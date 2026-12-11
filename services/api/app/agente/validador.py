"""Validador de cifras de la respuesta del agente (F4, tarea 5).

Ninguna cifra de la respuesta puede salir sin fuente en las salidas de las herramientas de la
conversación. Se extraen los números (acepta `Q12,345.60`, `12.3 %`, `45 min`, `1,200`), se
normalizan a float y se busca cada uno recorriendo el JSON de las herramientas, con tolerancia
de redondeo (±0.5 en la última cifra mostrada). Sin fuente quedan permitidos los triviales:
las horas del día (`7:00`), el número del día de la semana (`día 3`), las etiquetas numéricas
de la propia fuente (`p25`, "Cuartil 4") y las cantidades que ya venían en la pregunta del
usuario o en sus restricciones interpretadas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

COINCIDENCIA = re.compile(
    r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?"          # 12,345.60  (miles con coma, decimal con punto)
    r"|-?\d{1,3}(?:\.\d{3})+,\d+"                # 12.345,60  (miles con punto, decimal con coma)
    r"|-?\d+(?:[.,]\d+)?"                        # 45 · 12.3 · 12,5
)
HORA = re.compile(r"\b([01]?\d|2[0-3]):[0-5]\d\b")


@dataclass(frozen=True)
class CifraExtraida:
    texto: str
    valor: float
    decimales: int
    es_porcentaje: bool
    inicio: int

    @property
    def tolerancia(self) -> float:
        """±0.5 en la última cifra mostrada: 12.3 tolera ±0.05; 1,200 tolera ±0.5."""
        return 0.5 * (10 ** -self.decimales)


@dataclass(frozen=True)
class CifraSoportada:
    texto: str
    valor: float
    herramienta: str
    campo: str


@dataclass
class ResultadoValidacion:
    verificada: bool
    soportadas: list[CifraSoportada] = field(default_factory=list)
    sin_fuente: list[CifraExtraida] = field(default_factory=list)


def _normalizar(texto: str) -> tuple[float, int]:
    """'12,345.60' → (12345.6, 2); '12.345,60' → (12345.6, 2); '1,200' → (1200.0, 0); '12,5' → (12.5, 1)."""
    t = texto.strip()
    if "," in t and "." in t:
        if t.rfind(".") > t.rfind(","):
            decimales = len(t.rsplit(".", 1)[1])
            return float(t.replace(",", "")), decimales
        decimales = len(t.rsplit(",", 1)[1])
        return float(t.replace(".", "").replace(",", ".")), decimales
    if "," in t:
        cuerpo = t[1:] if t.startswith("-") else t
        if re.fullmatch(r"\d{1,3}(,\d{3})+", cuerpo):       # coma de miles: 1,200
            return float(t.replace(",", "")), 0
        decimales = len(t.rsplit(",", 1)[1])                # coma decimal: 12,5
        return float(t.replace(",", ".")), decimales
    if "." in t:
        return float(t), len(t.rsplit(".", 1)[1])
    return float(t), 0


def extraer_cifras(texto: str) -> list[CifraExtraida]:
    """Todos los números del texto, salvo las horas `HH:MM` (triviales, tarea 5.4)."""
    horas = [(m.start(), m.end()) for m in HORA.finditer(texto)]
    salida = []
    for m in COINCIDENCIA.finditer(texto):
        if any(inicio <= m.start() < fin for inicio, fin in horas):
            continue                                   # parte de una hora: 7:00 no es cifra a verificar
        valor, decimales = _normalizar(m.group())
        salida.append(CifraExtraida(
            texto=m.group(), valor=valor, decimales=decimales,
            es_porcentaje=bool(re.match(r"\s?%", texto[m.end():])), inicio=m.start()))
    return salida


def _recorrer(valor, herramienta: str, ruta: str, acumulador: list[tuple[float, str, str]],
              etiquetas: list[CifraExtraida]) -> None:
    if isinstance(valor, bool):
        return
    if isinstance(valor, (int, float)):
        acumulador.append((float(valor), herramienta, ruta or "valor"))
    elif isinstance(valor, str):
        # etiquetas de la propia fuente ("Cuartil 4 (Q…)"): sus números no son cifras nuevas
        for m in COINCIDENCIA.finditer(valor):
            numero, decimales = _normalizar(m.group())
            etiquetas.append(CifraExtraida(m.group(), numero, decimales, False, 0))
    elif isinstance(valor, dict):
        for clave, sub in valor.items():
            for m in re.finditer(r"\d+", str(clave)):      # p25, p75…: la etiqueta, no una cifra
                etiquetas.append(CifraExtraida(m.group(), float(m.group()), 0, False, 0))
            _recorrer(sub, herramienta, f"{ruta}.{clave}" if ruta else str(clave), acumulador, etiquetas)
    elif isinstance(valor, (list, tuple)):
        for i, sub in enumerate(valor):
            _recorrer(sub, herramienta, f"{ruta}[{i}]", acumulador, etiquetas)


def _fuentes_numericas(fuentes: list[tuple[str, object]]
                       ) -> tuple[list[tuple[float, str, str]], list[CifraExtraida]]:
    acumulador: list[tuple[float, str, str]] = []
    etiquetas: list[CifraExtraida] = []
    for nombre, salida in fuentes:
        if hasattr(salida, "model_dump"):
            datos = salida.model_dump()
        elif isinstance(salida, list):       # p. ej. listar_empresas / escenarios_predefinidos
            datos = [s.model_dump() if hasattr(s, "model_dump") else s for s in salida]
        else:
            datos = salida
        _recorrer(datos, nombre, "", acumulador, etiquetas)
    return acumulador, etiquetas


def _es_trivial(cifra: CifraExtraida, respuesta: str, permitidas: list[CifraExtraida]) -> bool:
    # número del día de la semana ("el día 3") — trivial según la tarea 5.4
    antes = respuesta[max(0, cifra.inicio - 6):cifra.inicio]
    if 0 <= cifra.valor <= 6 and re.search(r"d[ií]a\s*$", antes):
        return True
    # cantidad que ya venía en la pregunta o en las restricciones interpretadas
    return any(abs(cifra.valor - p.valor) <= max(cifra.tolerancia, p.tolerancia) for p in permitidas)


def validar(respuesta: str, fuentes: list[tuple[str, object]],
            textos_permitidos: list[str] | None = None) -> ResultadoValidacion:
    """True si toda cifra de `respuesta` está en `fuentes` o es trivial (ver docstring)."""
    numericas, permitidas = _fuentes_numericas(fuentes)
    permitidas = list(permitidas)
    for texto in textos_permitidos or []:
        permitidas += extraer_cifras(texto)
    resultado = ResultadoValidacion(verificada=True)
    vistos: set[tuple[float, str, str]] = set()
    for cifra in extraer_cifras(respuesta):
        # un entero chico que ya es trivial (día de la semana, número de la pregunta o de los textos de las
        # herramientas, como el "3" de "escalonar en 3 turnos") no se busca en las salidas: si no, se le pega
        # una fuente casual (p. ej. el 3 % de otro trabajador) y la tabla "de dónde sale" engaña
        pequeno = cifra.decimales == 0 and not cifra.es_porcentaje and 0 < abs(cifra.valor) <= 10 \
            and not respuesta[max(0, cifra.inicio - 1):cifra.inicio] == "Q"
        if pequeno and _es_trivial(cifra, respuesta, permitidas):
            continue
        encontrada = None
        for valor_fuente, herramienta, campo in numericas:
            candidatos = [valor_fuente, valor_fuente * 100] if cifra.es_porcentaje else [valor_fuente]
            if any(abs(cifra.valor - c) <= cifra.tolerancia + 1e-9 for c in candidatos):
                encontrada = CifraSoportada(cifra.texto, cifra.valor, herramienta, campo)
                break
        if encontrada is not None:
            clave = (encontrada.valor, encontrada.herramienta, encontrada.campo)
            if clave not in vistos:
                vistos.add(clave)
                resultado.soportadas.append(encontrada)
        elif not _es_trivial(cifra, respuesta, permitidas):
            resultado.sin_fuente.append(cifra)
    resultado.verificada = not resultado.sin_fuente
    return resultado
