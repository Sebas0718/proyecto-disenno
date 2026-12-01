"""Postulación de un estudiante a asistente, entrevista y resolución (CU-02 a CU-04)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from compulab.dominio.comun.errores import DatoInvalido, TransicionInvalida
from compulab.dominio.comun.validacion import de_tipo, texto_requerido
from compulab.dominio.horario.asistente import Asistente, Categoria
from compulab.dominio.horario.disponibilidad import Disponibilidad


class EstadoPostulacion(StrEnum):
    PENDIENTE = "PENDIENTE"
    ENTREVISTADA = "ENTREVISTADA"
    ADMITIDA = "ADMITIDA"
    RECHAZADA = "RECHAZADA"


@dataclass(frozen=True, slots=True)
class Entrevista:
    entrevistador_id: str
    fecha: datetime
    resultado: str

    def __post_init__(self) -> None:
        texto_requerido(self.entrevistador_id, "entrevistador_id")
        if not isinstance(self.fecha, datetime):
            raise DatoInvalido("La fecha de la entrevista debe ser un datetime.")
        texto_requerido(self.resultado, "resultado")


class Postulacion:
    """Invariantes: al menos un laboratorio de interés y un bloque disponible."""

    def __init__(
        self,
        id: str,
        convocatoria_id: str,
        estudiante_id: str,
        nombre_estudiante: str,
        laboratorios_ids: Iterable[str],
        disponibilidad: Disponibilidad,
        estado: EstadoPostulacion = EstadoPostulacion.PENDIENTE,
        entrevista: Entrevista | None = None,
    ) -> None:
        self._id = texto_requerido(id, "id")
        self._convocatoria_id = texto_requerido(convocatoria_id, "convocatoria_id")
        self._estudiante_id = texto_requerido(estudiante_id, "estudiante_id")
        self._nombre_estudiante = texto_requerido(nombre_estudiante, "nombre_estudiante")
        labs = tuple(
            dict.fromkeys(texto_requerido(lid, "laboratorio_id") for lid in laboratorios_ids)
        )
        if not labs:
            raise DatoInvalido("Debe indicar al menos un laboratorio de interés.")
        self._laboratorios_ids = labs
        self._disponibilidad = de_tipo(disponibilidad, Disponibilidad, "disponibilidad")
        if not self._disponibilidad.bloques:
            raise DatoInvalido("Debe declarar al menos un bloque de disponibilidad.")
        self._estado = de_tipo(estado, EstadoPostulacion, "estado")
        self._entrevista = entrevista

    @property
    def id(self) -> str:
        return self._id

    @property
    def convocatoria_id(self) -> str:
        return self._convocatoria_id

    @property
    def estudiante_id(self) -> str:
        return self._estudiante_id

    @property
    def nombre_estudiante(self) -> str:
        return self._nombre_estudiante

    @property
    def laboratorios_ids(self) -> tuple[str, ...]:
        return self._laboratorios_ids

    @property
    def disponibilidad(self) -> Disponibilidad:
        return self._disponibilidad

    @property
    def estado(self) -> EstadoPostulacion:
        return self._estado

    @property
    def entrevista(self) -> Entrevista | None:
        return self._entrevista

    @property
    def resuelta(self) -> bool:
        return self._estado in (EstadoPostulacion.ADMITIDA, EstadoPostulacion.RECHAZADA)

    def registrar_entrevista(self, entrevista: Entrevista) -> None:
        if self.resuelta:
            raise TransicionInvalida(
                f"La postulación ya fue resuelta ({self._estado}); no se puede entrevistar."
            )
        self._entrevista = de_tipo(entrevista, Entrevista, "entrevista")
        self._estado = EstadoPostulacion.ENTREVISTADA

    def admitir(
        self,
        categoria: Categoria,
        tope_horas_semanales: Decimal,
        semestre: str | None = None,
    ) -> Asistente:
        if self.resuelta:
            raise TransicionInvalida(f"La postulación ya fue resuelta ({self._estado}).")
        asistente = Asistente(
            id=self._estudiante_id,
            nombre=self._nombre_estudiante,
            categoria=categoria,
            tope_horas_semanales=tope_horas_semanales,
            disponibilidad=self._disponibilidad,
            semestre=semestre,
            laboratorios_ids=self._laboratorios_ids,
        )
        self._estado = EstadoPostulacion.ADMITIDA
        return asistente

    def rechazar(self) -> None:
        if self.resuelta:
            raise TransicionInvalida(f"La postulación ya fue resuelta ({self._estado}).")
        self._estado = EstadoPostulacion.RECHAZADA

    def __eq__(self, otro: object) -> bool:
        return isinstance(otro, Postulacion) and otro._id == self._id

    def __hash__(self) -> int:
        return hash(self._id)
