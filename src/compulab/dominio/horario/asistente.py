"""Asistente: estudiante admitido para trabajar por turnos.

Reglas del enunciado que viven aquí:
- "A un asistente que ya no está activo no se le puede asignar ningún turno".
- La categoría (dos, cada una con su tarifa) y el tope semanal de horas que
  fija Becas se registran al admitirlo; el tope se puede corregir después.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

from compulab.dominio.comun.errores import DatoInvalido, TransicionInvalida
from compulab.dominio.comun.tiempo import IntervaloTiempo
from compulab.dominio.comun.validacion import de_tipo, texto_requerido
from compulab.dominio.horario.disponibilidad import Disponibilidad

HORAS_POR_SEMANA = Decimal(168)
TOPE_MINIMO = Decimal("0.01")
CENTESIMAS = Decimal("0.01")


class Categoria(StrEnum):
    """Las dos categorías de asistente; cada una tiene su tarifa por hora."""

    A = "A"
    B = "B"


class EstadoAsistente(StrEnum):
    ACTIVO = "ACTIVO"
    RENUNCIO = "RENUNCIO"
    DADO_DE_BAJA = "DADO_DE_BAJA"
    FINALIZADO = "FINALIZADO"


def _validar_tope(tope: object) -> Decimal:
    if not isinstance(tope, Decimal) or not tope.is_finite():
        raise DatoInvalido("El tope de horas semanales debe ser un Decimal.")
    if tope != tope.quantize(CENTESIMAS):
        raise DatoInvalido("El tope semanal admite como máximo dos decimales.")
    if not TOPE_MINIMO <= tope <= HORAS_POR_SEMANA:
        raise DatoInvalido(f"El tope semanal debe estar entre 0,01 y 168 horas (llegó {tope}).")
    return tope.quantize(CENTESIMAS)


@dataclass(frozen=True, slots=True)
class CambioDeTope:
    """Registro histórico de un tope semanal vigente desde ``vigente_desde``."""

    vigente_desde: date
    tope_horas: Decimal

    def __post_init__(self) -> None:
        if not isinstance(self.vigente_desde, date) or isinstance(self.vigente_desde, datetime):
            raise DatoInvalido("vigente_desde debe ser una fecha (date).")
        object.__setattr__(self, "tope_horas", _validar_tope(self.tope_horas))


class Asistente:
    """Entidad con identidad propia (su carné / id del directorio)."""

    def __init__(
        self,
        id: str,
        nombre: str,
        categoria: Categoria,
        tope_horas_semanales: Decimal,
        disponibilidad: Disponibilidad,
        estado: EstadoAsistente = EstadoAsistente.ACTIVO,
        semestre: str | None = None,
        laboratorios_ids: Iterable[str] = (),
        historial_topes: Iterable[CambioDeTope] = (),
    ) -> None:
        self._id = texto_requerido(id, "id")
        self._nombre = texto_requerido(nombre, "nombre")
        self._categoria = de_tipo(categoria, Categoria, "categoria")
        self._tope = _validar_tope(tope_horas_semanales)
        self._disponibilidad = de_tipo(disponibilidad, Disponibilidad, "disponibilidad")
        self._estado = de_tipo(estado, EstadoAsistente, "estado")
        self._semestre = texto_requerido(semestre, "semestre") if semestre is not None else None
        self._laboratorios_ids = tuple(
            dict.fromkeys(texto_requerido(lid, "laboratorio_id") for lid in laboratorios_ids)
        )
        self._historial_topes: list[CambioDeTope] = sorted(
            (de_tipo(c, CambioDeTope, "historial_topes") for c in historial_topes),
            key=lambda c: c.vigente_desde,
        )

    # --- lectura ---------------------------------------------------------------
    @property
    def id(self) -> str:
        return self._id

    @property
    def nombre(self) -> str:
        return self._nombre

    @property
    def categoria(self) -> Categoria:
        return self._categoria

    @property
    def tope_horas_semanales(self) -> Decimal:
        return self._tope

    @property
    def tope_minutos_semanales(self) -> int:
        return int(self._tope * 60)

    @property
    def disponibilidad(self) -> Disponibilidad:
        return self._disponibilidad

    @property
    def estado(self) -> EstadoAsistente:
        return self._estado

    @property
    def esta_activo(self) -> bool:
        return self._estado is EstadoAsistente.ACTIVO

    @property
    def semestre(self) -> str | None:
        return self._semestre

    @property
    def laboratorios_ids(self) -> tuple[str, ...]:
        return self._laboratorios_ids

    @property
    def historial_topes(self) -> tuple[CambioDeTope, ...]:
        return tuple(self._historial_topes)

    def tope_minutos_en(self, fecha: date) -> int:
        """Tope semanal en minutos vigente en ``fecha`` (sin afectar semanas pasadas)."""
        vigente: Decimal | None = None
        for cambio in self._historial_topes:
            if cambio.vigente_desde <= fecha:
                vigente = cambio.tope_horas
            else:
                break
        if vigente is None:
            vigente = self._historial_topes[0].tope_horas if self._historial_topes else self._tope
        return int(vigente * 60)

    # --- comportamiento --------------------------------------------------------
    def declaro_disponible(self, intervalo: IntervaloTiempo) -> bool:
        return self._disponibilidad.incluye(intervalo)

    def declaro_laboratorio(self, laboratorio_id: str) -> bool:
        """Si el asistente declaró laboratorios al postularse, indica si eligió este."""
        return not self._laboratorios_ids or laboratorio_id in self._laboratorios_ids

    def corregir_tope(self, nuevo_tope: Decimal, vigente_desde: date | None = None) -> None:
        """Becas cambió el tope; el coordinador de soporte lo corrige."""
        validado = _validar_tope(nuevo_tope)
        if vigente_desde is not None:
            if not self._historial_topes:
                self._historial_topes.append(CambioDeTope(date(2000, 1, 1), self._tope))
            self._historial_topes = [
                c for c in self._historial_topes if c.vigente_desde != vigente_desde
            ]
            self._historial_topes.append(CambioDeTope(vigente_desde, validado))
            self._historial_topes.sort(key=lambda c: c.vigente_desde)
        self._tope = validado

    def renunciar(self) -> None:
        self._dejar_de_estar_activo(EstadoAsistente.RENUNCIO)

    def dar_de_baja(self) -> None:
        self._dejar_de_estar_activo(EstadoAsistente.DADO_DE_BAJA)

    def finalizar_semestre(self) -> None:
        """El semestre terminó: el asistente deja de estar activo."""
        self._dejar_de_estar_activo(EstadoAsistente.FINALIZADO)

    def _dejar_de_estar_activo(self, nuevo: EstadoAsistente) -> None:
        if not self.esta_activo:
            raise TransicionInvalida(f"{self._nombre} ya no está activo ({self._estado}).")
        self._estado = nuevo

    def __eq__(self, otro: object) -> bool:
        return isinstance(otro, Asistente) and otro._id == self._id

    def __hash__(self) -> int:
        return hash(self._id)

    def __repr__(self) -> str:
        return f"Asistente({self._id!r}, {self._categoria.value}, {self._estado.value})"
