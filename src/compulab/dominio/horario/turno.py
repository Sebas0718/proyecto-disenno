"""Turno: un laboratorio, un día, una hora de inicio, una de fin y un responsable.

"No existen turnos sin asistente ni turnos compartidos entre dos": por eso el
constructor exige exactamente un ``asistente_id``.

Máquina de estados (patrón State, versión simple con un Enum):

    PENDIENTE_ACEPTACION --aceptar(ahora)--> CONFIRMADO   (solo antes de que empiece)
    PENDIENTE_ACEPTACION --rechazar()-> RECHAZADO
    (se crea CONFIRMADO directamente si el bloque estaba en la disponibilidad)
    CONFIRMADO --registrar_salida()--> CUBIERTO
    CONFIRMADO --marcar_no_cubierto()--> NO_CUBIERTO   (terminó sin marca de entrada)
    CONFIRMADO o PENDIENTE --marcar_sin_asignar()--> SIN_ASIGNAR   (renuncia o baja)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum

from compulab.dominio.comun.errores import DatoInvalido, EnElPasado, TransicionInvalida
from compulab.dominio.comun.tiempo import IntervaloTiempo
from compulab.dominio.comun.validacion import de_tipo, texto_requerido

# Si a los 15 minutos del inicio nadie marcó entrada, el turno "se cayó" (RF-20): la
# misma tolerancia que tiene un estudiante para llegar a su reserva.
TOLERANCIA_DE_ENTRADA = timedelta(minutes=15)


class EstadoTurno(StrEnum):
    PENDIENTE_ACEPTACION = "PENDIENTE_ACEPTACION"
    CONFIRMADO = "CONFIRMADO"
    RECHAZADO = "RECHAZADO"
    SIN_ASIGNAR = "SIN_ASIGNAR"
    CUBIERTO = "CUBIERTO"
    NO_CUBIERTO = "NO_CUBIERTO"


class Turno:
    def __init__(
        self,
        id: str,
        laboratorio_id: str,
        asistente_id: str,
        intervalo: IntervaloTiempo,
        estado: EstadoTurno,
        asignado_por: str,
        entrada_real: datetime | None = None,
    ) -> None:
        self._id = texto_requerido(id, "id")
        self._laboratorio_id = texto_requerido(laboratorio_id, "laboratorio_id")
        self._asistente_id = texto_requerido(asistente_id, "asistente_id")
        self._intervalo = de_tipo(intervalo, IntervaloTiempo, "intervalo")
        if intervalo.inicio.date() != intervalo.fin.date():
            raise DatoInvalido("Un turno empieza y termina el mismo día.")
        self._estado = de_tipo(estado, EstadoTurno, "estado")
        self._asignado_por = texto_requerido(asignado_por, "asignado_por")
        self._entrada_real = entrada_real

    @property
    def id(self) -> str:
        return self._id

    @property
    def laboratorio_id(self) -> str:
        return self._laboratorio_id

    @property
    def asistente_id(self) -> str:
        return self._asistente_id

    @property
    def intervalo(self) -> IntervaloTiempo:
        return self._intervalo

    @property
    def estado(self) -> EstadoTurno:
        return self._estado

    @property
    def asignado_por(self) -> str:
        return self._asignado_por

    @property
    def entrada_real(self) -> datetime | None:
        return self._entrada_real

    @property
    def vigente(self) -> bool:
        """Un turno vigente ocupa el tiempo del asistente y cuenta para su tope.

        Los pendientes también cuentan: si no, se podrían crear dos pendientes
        que se traslapan y el asistente terminaría aceptando ambos.
        """
        return self._estado not in (EstadoTurno.RECHAZADO, EstadoTurno.SIN_ASIGNAR)

    @property
    def confirmado(self) -> bool:
        """Solo un turno confirmado abre el laboratorio."""
        return self._estado is EstadoTurno.CONFIRMADO

    def aceptar(self, ahora: datetime) -> None:
        """El asistente acepta un turno fuera de su disponibilidad declarada.

        Solo antes de que empiece: aceptar un turno que ya empezó (o pasó) no tiene
        sentido, porque el laboratorio ya estuvo cerrado en esa franja.
        """
        if ahora >= self._intervalo.inicio:
            raise EnElPasado("El turno ya empezó; no se puede aceptar.")
        self._salir_de_pendiente(EstadoTurno.CONFIRMADO)

    def rechazar(self) -> None:
        self._salir_de_pendiente(EstadoTurno.RECHAZADO)

    def esta_en_curso(self, ahora: datetime) -> bool:
        """Su asistente "está de turno": confirmado y dentro del horario (RF-21)."""
        return self.confirmado and self._intervalo.inicio <= ahora < self._intervalo.fin

    def se_cayo(self, ahora: datetime) -> bool:
        """Pasó la tolerancia desde el inicio y nadie marcó entrada (RF-20)."""
        return (
            self.confirmado
            and self._entrada_real is None
            and ahora >= self._intervalo.inicio + TOLERANCIA_DE_ENTRADA
        )

    def abre_el_laboratorio(self, ahora: datetime) -> bool:
        """Un turno confirmado abre el laboratorio, salvo que ya se haya caído (I-17):
        si el asistente no llegó, el laboratorio está cerrado aunque el turno no termine.
        Si llega tarde y marca entrada, vuelve a abrirlo."""
        return self.confirmado and not self.se_cayo(ahora)

    def marcar_sin_asignar(self) -> None:
        """El asistente renunció o fue dado de baja: el turno futuro queda libre."""
        if not self.vigente:
            raise TransicionInvalida(f"El turno no puede pasar a sin asignar desde {self._estado}.")
        self._estado = EstadoTurno.SIN_ASIGNAR

    def reasignar(self, nuevo_asistente_id: str) -> None:
        """Aprueba un cambio de turno hacia otro asistente (CU-11)."""
        if self._estado is not EstadoTurno.CONFIRMADO:
            raise TransicionInvalida(f"Solo se reasigna un turno confirmado (está {self._estado}).")
        self._asistente_id = texto_requerido(nuevo_asistente_id, "nuevo_asistente_id")

    def registrar_entrada(self, ahora: datetime) -> None:
        if self._estado is not EstadoTurno.CONFIRMADO:
            raise TransicionInvalida(
                f"Solo se marca entrada en un turno confirmado (está {self._estado})."
            )
        if self._entrada_real is not None:
            raise TransicionInvalida("La entrada de este turno ya fue marcada.")
        if ahora.date() != self._intervalo.inicio.date():
            raise TransicionInvalida("La entrada debe marcarse el mismo día del turno.")
        self._entrada_real = ahora

    def registrar_salida(self, ahora: datetime) -> tuple[datetime, datetime]:
        if self._estado is not EstadoTurno.CONFIRMADO:
            raise TransicionInvalida(
                f"Solo se marca salida en un turno confirmado (está {self._estado})."
            )
        if self._entrada_real is None:
            raise TransicionInvalida("Debe marcar la entrada antes de marcar la salida.")
        if ahora <= self._entrada_real:
            raise DatoInvalido("La hora de salida debe ser posterior a la de entrada.")
        if ahora.date() != self._entrada_real.date():
            raise DatoInvalido("La entrada y la salida deben ser del mismo día.")
        entrada = self._entrada_real
        self._estado = EstadoTurno.CUBIERTO
        return entrada, ahora

    def marcar_no_cubierto(self) -> None:
        if self._estado is not EstadoTurno.CONFIRMADO or self._entrada_real is not None:
            raise TransicionInvalida("Solo pasa a no cubierto un turno confirmado sin entrada.")
        self._estado = EstadoTurno.NO_CUBIERTO

    def _salir_de_pendiente(self, nuevo: EstadoTurno) -> None:
        if self._estado is not EstadoTurno.PENDIENTE_ACEPTACION:
            raise TransicionInvalida(
                f"El turno ya no está pendiente de aceptación (está {self._estado})."
            )
        self._estado = nuevo

    def __eq__(self, otro: object) -> bool:
        return isinstance(otro, Turno) and otro._id == self._id

    def __hash__(self) -> int:
        return hash(self._id)

    def __repr__(self) -> str:
        i = self._intervalo
        return (
            f"Turno({self._id!r}, {self._laboratorio_id}, {i.inicio:%Y-%m-%d %H:%M}-"
            f"{i.fin:%H:%M}, {self._asistente_id}, {self._estado.value})"
        )
