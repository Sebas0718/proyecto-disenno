"""Convocatoria semestral de asistentes (CU-01)."""

from __future__ import annotations

from datetime import date
from enum import StrEnum

from compulab.dominio.comun.errores import DatoInvalido, TransicionInvalida
from compulab.dominio.comun.validacion import de_tipo, texto_requerido


class EstadoConvocatoria(StrEnum):
    ABIERTA = "ABIERTA"
    CERRADA = "CERRADA"


class Convocatoria:
    """Invariantes: semestre no vacío, fecha_cierre >= fecha_apertura."""

    def __init__(
        self,
        id: str,
        semestre: str,
        fecha_apertura: date,
        fecha_cierre: date,
        estado: EstadoConvocatoria = EstadoConvocatoria.ABIERTA,
    ) -> None:
        self._id = texto_requerido(id, "id")
        self._semestre = texto_requerido(semestre, "semestre")
        if fecha_cierre < fecha_apertura:
            raise DatoInvalido("La fecha de cierre no puede ser anterior a la de apertura.")
        self._apertura = fecha_apertura
        self._cierre = fecha_cierre
        self._estado = de_tipo(estado, EstadoConvocatoria, "estado")

    @property
    def id(self) -> str:
        return self._id

    @property
    def semestre(self) -> str:
        return self._semestre

    @property
    def fecha_apertura(self) -> date:
        return self._apertura

    @property
    def fecha_cierre(self) -> date:
        return self._cierre

    @property
    def estado(self) -> EstadoConvocatoria:
        return self._estado

    def esta_abierta_en(self, fecha: date) -> bool:
        return self._estado is EstadoConvocatoria.ABIERTA and fecha <= self._cierre

    def cerrar(self) -> None:
        if self._estado is EstadoConvocatoria.CERRADA:
            raise TransicionInvalida("La convocatoria ya está cerrada.")
        self._estado = EstadoConvocatoria.CERRADA

    def __eq__(self, otro: object) -> bool:
        return isinstance(otro, Convocatoria) and otro._id == self._id

    def __hash__(self) -> int:
        return hash(self._id)
