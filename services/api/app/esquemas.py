"""Esquemas de entrada y salida de la API (Pydantic)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class EmpresaIn(BaseModel):
    nombre: str
    lat: float = Field(ge=13.5, le=15.0)
    lon: float = Field(ge=-91.5, le=-89.5)


class EmpresaOut(EmpresaIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    n_trabajadores: int = 0
    publica: bool = False            # F8: empresa de demo, legible sin cuenta y no modificable
    creado_en: datetime | None = None


class TrabajadorIn(BaseModel):
    codigo: str
    zona: str
    lat: float = Field(ge=13.5, le=15.0)
    lon: float = Field(ge=-91.5, le=-89.5)
    salario_mensual: float = Field(gt=0)
    hora_entrada: str = Field(pattern=HHMM)
    ventana_inicio: str | None = Field(default=None, pattern=HHMM)
    ventana_fin: str | None = Field(default=None, pattern=HHMM)
    puede_teletrabajar: bool = False
    dias_teletrabajo_max: int = Field(default=0, ge=0, le=5)
    dias_teletrabajo_actuales: int = Field(default=0, ge=0, le=5)   # los que ya teletrabaja hoy (línea base)
    area: str = "General"

    @field_validator("ventana_inicio", "ventana_fin", mode="before")
    @classmethod
    def _vacio_a_none(cls, v):
        return v or None

    @field_validator("dias_teletrabajo_actuales", mode="before")
    @classmethod
    def _vacio_a_cero(cls, v):
        return v or 0          # columna opcional en el CSV


class TrabajadorOut(TrabajadorIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    empresa_id: int
    ventana_inicio: str
    ventana_fin: str
    ubicacion_aproximada: bool = False   # F8: la planilla no traía lat/lon (punto dentro del radio de la zona)


class TramoOut(BaseModel):
    route_id: str
    fraccion: float


class DiagnosticoTrabajador(BaseModel):
    trabajador_id: int
    codigo: str
    zona: str
    area: str
    hora_entrada: str
    dias_teletrabajo: int
    dias_en_casa: list[int] = []     # qué días teletrabaja (0 = lunes): los de más retraso para la persona
    tramos_ida: list[TramoOut]
    tramos_vuelta: list[TramoOut]
    cobertura: str                  # "cubierto" | "parcial" | "sin_cobertura"
    retraso_ida_min: float | None
    retraso_vuelta_min: float | None
    horas_mes: float | None
    costo_mes_q: float | None
    colchon_min: float | None = None       # p75 − media de la ida: salir antes para llegar 3 de cada 4 días
    minutos_libres: float | None = None    # duración de la ida sin tráfico
    horas_viaje_mes: float | None = None   # horas de viaje sin tráfico al mes en los días presenciales
    ruta_aproximada: bool


class ResumenDiagnostico(BaseModel):
    empresa_id: int
    n_trabajadores: int
    n_con_cobertura: int                             # cubiertos + parciales: n_con + n_sin = n_trabajadores
    n_parcial: int = 0                               # subconjunto de n_con_cobertura (no se suma aparte)
    n_sin_dato: int = 0
    horas_mes_total: float
    costo_mes_total_q: float
    # rango con el p25 y el p75 del pronóstico (días buenos / días malos), F2
    horas_mes_total_p25: float | None = None
    horas_mes_total_p75: float | None = None
    costo_mes_total_q_p25: float | None = None
    costo_mes_total_q_p75: float | None = None
    colchon_medio_min: float | None = None            # D-12: promedio del colchón de quien tiene cobertura
    horas_por_persona_cubierta: float | None = None   # horas_mes_total / n_con_cobertura
    horas_viaje_mes_total: float | None = None        # viaje sin tráfico (todos, con o sin cobertura)
    fuente_pronostico: str
    advertencias: list[str]


class Diagnostico(BaseModel):
    resumen: ResumenDiagnostico
    trabajadores: list[DiagnosticoTrabajador]


class RestriccionCobertura(BaseModel):
    area: str | None = None          # None = toda la empresa
    hora: str = Field(default="09:00", pattern=HHMM)
    minimo: float = Field(default=0.8, ge=0, le=1)  # fracción que debe haber entrado a esa hora


class OptimizarIn(BaseModel):
    paso_min: int = Field(default=30, ge=10, le=60)
    usar_teletrabajo: bool = False
    # D-16/D-20: no mover a nadie que ahorre menos de estos minutos al mes (antes `ahorro_minimo_q`)
    ahorro_minimo_min: float = Field(default=30.0, ge=0)
    restricciones: list[RestriccionCobertura] = []
    # F3: restricciones de la empresa. "Nadie empeora" se aplica siempre
    cambio_max_min: int | None = Field(default=None, ge=0, le=600)   # nadie se mueve más que esto
    max_por_franja: int | None = Field(default=None, ge=1)           # máx. de personas entrando a la misma hora
    areas_fijas: list[str] = []                                      # áreas que conservan su horario


class CambioEscenario(BaseModel):
    zona: str | None = None
    area: str | None = None
    hora_entrada: str | None = Field(default=None, pattern=HHMM)
    dias_teletrabajo: int | None = Field(default=None, ge=0, le=5)
    # el cambio aplica solo a quien tiene teletrabajo permitido, y nunca le baja los días que ya teletrabaja
    solo_si_puede_teletrabajar: bool = False


class EscenarioIn(BaseModel):
    nombre: str
    cambios: list[CambioEscenario]


class GrupoEquidad(BaseModel):
    grupo: str                       # "Cuartil 1 (Q3,000–Q4,500)" o el nombre de la zona
    n: int
    ahorro_horas_mes: float
    ahorro_horas_por_persona: float
    fraccion_del_ahorro: float | None = None   # parte del ahorro total de horas que se lleva el grupo


class Equidad(BaseModel):
    por_cuartil_salario: list[GrupoEquidad]    # cuartil 1 = salarios más bajos
    por_zona: list[GrupoEquidad]
    concentrado_en_cuartil_alto: bool          # el cuartil 4 se lleva más del 40 % del ahorro: la UI advierte


class EscenarioPredefinido(BaseModel):
    """Escenario con nombre (config/escenarios_demo.yaml) que la UI y el agente pueden pedir."""
    nombre: str
    titulo: str
    descripcion: str = ""
    cambios: list[CambioEscenario] = []
    turnos: list[str] = []                       # horas de entrada permitidas (cada quien toma la mejor)
    restricciones: list[RestriccionCobertura] = []

    @field_validator("turnos")
    @classmethod
    def _turnos_hhmm(cls, v):
        import re
        for h in v:
            if not re.match(HHMM, h):
                raise ValueError(f"turno inválido: {h}")
        return v


class Comparacion(BaseModel):
    nombre: str
    base_costo_mes_q: float
    escenario_costo_mes_q: float
    ahorro_mes_q: float
    base_horas_mes: float
    escenario_horas_mes: float
    ahorro_horas_mes: float | None = None    # titular (D-12): horas al mes devueltas a la planilla
    # rango del ahorro (F2; F3 lo muestra): cota baja (`_p25`) y alta (`_p75`) entre el ahorro con el
    # tráfico p25, con el p75 y el central; siempre ordenado y conteniendo el central (servicio._rango_ahorro)
    ahorro_horas_mes_p25: float | None = None
    ahorro_horas_mes_p75: float | None = None
    ahorro_mes_q_p25: float | None = None
    ahorro_mes_q_p75: float | None = None
    # D-12: colchón de salida medio (p75 − media de la ida) antes y después
    colchon_base_min: float | None = None
    colchon_escenario_min: float | None = None
    # F3: el ahorro de horas de tráfico separado en lo que da mover la hora y lo que da el teletrabajo
    # (escalonar se mide con los días de casa de la base; suman ahorro_horas_mes)
    ahorro_por_escalonar_horas: float | None = None
    ahorro_por_teletrabajo_horas: float | None = None
    # horas de viaje (tiempo sin tráfico) que se evitan al teletrabajar: aparte, no son horas de tráfico
    horas_viaje_evitadas_mes: float | None = None
    n_cambios: int = 0
    asignacion: dict[int, dict] = {}
    equidad: Equidad | None = None
    advertencias: list[str] = []     # restricciones que no se pudieron cumplir sin empeorar a nadie


class TurnoChat(BaseModel):
    rol: str                     # "usuario" | "asistente"
    contenido: str


class ChatIn(BaseModel):
    empresa_id: int
    mensaje: str
    historial: list[TurnoChat] = []


class Cifra(BaseModel):
    """Cifra de la respuesta con su fuente en la salida de una herramienta (validador, F4)."""
    valor: float
    herramienta: str
    campo: str


class ChatOut(BaseModel):
    respuesta: str
    restricciones_interpretadas: str = ""
    cifras: list[Cifra] = []
    verificada: bool
    modelo: str
    latencia_ms: float
    costo_usd: float | None = None
    herramientas_usadas: list[str] = []   # para la evaluación del agente (F4, tarea 6)


# --- Herramientas del agente y MCP (F4): salidas pensadas para que el LLM no haga aritmética ---

class EmpresaResumen(BaseModel):
    id: int
    nombre: str
    n_trabajadores: int
    publica: bool | None = None      # None hasta que F8 agregue la columna (ver herramientas.py)


class TopTrabajador(BaseModel):
    trabajador_id: int
    codigo: str
    zona: str
    area: str
    hora_entrada: str
    horas_mes: float | None
    costo_mes_q: float | None
    colchon_min: float | None = None
    cobertura: str
    porcentaje_horas_del_total: float | None = None
    porcentaje_costo_del_total: float | None = None


class DiagnosticoHerramienta(BaseModel):
    resumen: ResumenDiagnostico
    cobertura_pct: float                       # % de trabajadores con algún corredor medido
    n_sin_cobertura: int                       # calculado aquí: el LLM no resta cubiertos del total
    top_trabajadores: list[TopTrabajador] = []  # 10 con más horas de tráfico (D-12)


class PronosticoHerramienta(BaseModel):
    corredor_id: str
    corredor_nombre: str
    sentido: str                               # "entrada" | "salida"
    dow: int                                   # 0 = lunes
    hora: str
    retraso_medio_min: float
    p25_min: float
    p75_min: float
    retraso_medio_s: float
    p25_s: float
    p75_s: float
    fuente: str


# --- Cuentas (F8, D-19) ---

class RegistroIn(BaseModel):
    correo: EmailStr
    contrasena: str = Field(min_length=10, max_length=72)   # 72: límite de bcrypt (en bytes)
    nombre_organizacion: str = Field(min_length=1, max_length=120)

    @field_validator("correo")
    @classmethod
    def _minusculas(cls, v: str) -> str:
        return v.strip().lower()


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UsuarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    correo: str
    nombre_organizacion: str
    creado_en: datetime


class RegistroOut(TokenOut):
    usuario: UsuarioOut


# --- Planilla por CSV (F8, tarea 3) ---

class ErrorFila(BaseModel):
    fila: int            # número de línea del CSV (1 = encabezados, 2 = primer trabajador)
    campo: str
    mensaje: str


class ResultadoCSV(BaseModel):
    importados: int
    errores: list[ErrorFila] = []
