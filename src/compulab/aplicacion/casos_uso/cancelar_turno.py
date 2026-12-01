"""CU-07b Cancelar turno (RF-12: el coordinador modifica el horario de su laboratorio).

Permite al coordinador de laboratorio (o soporte) retirar un turno futuro que
aún no empieza (confirmado o pendiente de aceptación), cancelando cualquier
oferta o reserva activa en esa franja y avisando a los afectados.
"""

from __future__ import annotations

from dataclasses import dataclass

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import (
    DirectorioInstitucional,
    FabricaDeUnidadDeTrabajo,
    Notificador,
    Reloj,
)
from compulab.dominio.comun.errores import NoAutorizado


@dataclass(frozen=True, slots=True)
class CancelarTurnoComando:
    solicitante_id: str
    turno_id: str


@dataclass(frozen=True, slots=True)
class TurnoCancelado:
    turno_id: str
    reservas_canceladas: int


class CancelarTurno:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
        notificador: Notificador,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj
        self._notificador = notificador

    def ejecutar(self, comando: CancelarTurnoComando) -> TurnoCancelado:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        reservas_avisar: list[tuple[str, str, str]] = []
        candidato_avisar: str | None = None

        with self._fabrica_uow() as uow:
            turno = existente(uow.turnos.obtener(comando.turno_id), f"el turno {comando.turno_id}")
            if not solicitante.puede_administrar_horario(turno.laboratorio_id):
                raise NoAutorizado(
                    f"{solicitante.nombre} no puede modificar el horario de {turno.laboratorio_id}."
                )
            franja = f"{turno.intervalo.inicio:%d/%m %H:%M}–{turno.intervalo.fin:%H:%M}"
            turno.cancelar(ahora)
            uow.turnos.actualizar(turno)

            oferta = uow.ofertas.por_turno(turno.id)
            if oferta is not None:
                candidato_avisar = oferta.candidato_id
                oferta.cancelar_por_baja()
                uow.ofertas.actualizar(oferta)

            for reserva in uow.reservas.activas_en_laboratorio(
                turno.laboratorio_id, turno.intervalo
            ):
                reserva.cancelar()
                uow.reservas.actualizar(reserva)
                reservas_avisar.append((reserva.estudiante_id, turno.laboratorio_id, franja))
            uow.confirmar()

        self._notificador.notificar(
            turno.asistente_id,
            f"Turno cancelado en {turno.laboratorio_id}",
            f"{solicitante.nombre} canceló su turno del {franja}.",
        )
        if candidato_avisar:
            self._notificador.notificar(
                candidato_avisar,
                f"Cambio de turno cancelado en {turno.laboratorio_id}",
                f"El turno del {franja} fue cancelado por coordinación.",
            )
        for est_id, lab_id, franja_r in reservas_avisar:
            self._notificador.notificar(
                est_id,
                f"Reserva cancelada en {lab_id}",
                f"Se canceló el turno del {franja_r} y el laboratorio no abrirá en esa franja.",
            )
        return TurnoCancelado(turno.id, len(reservas_avisar))
