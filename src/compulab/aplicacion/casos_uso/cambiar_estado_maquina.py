"""CU-17 Marcar máquina fuera de servicio / reparada (docs/02-casos-de-uso.md).

El asistente de turno (o un coordinador) marca una máquina fuera de servicio
(cancelando sus reservas futuras y avisando a cada estudiante) o la devuelve al
servicio.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import (
    DirectorioInstitucional,
    FabricaDeUnidadDeTrabajo,
    Notificador,
    Reloj,
)
from compulab.dominio.comun.errores import NoAutorizado
from compulab.dominio.comun.tiempo import IntervaloTiempo
from compulab.dominio.reservas.laboratorio import CambioDeEstadoMaquina, EstadoMaquina


@dataclass(frozen=True, slots=True)
class CambiarEstadoMaquinaComando:
    solicitante_id: str
    maquina_id: str
    en_servicio: bool


@dataclass(frozen=True, slots=True)
class CambioEstadoMaquinaResultado:
    estado: EstadoMaquina
    reservas_canceladas: int


class CambiarEstadoMaquina:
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

    def ejecutar(self, comando: CambiarEstadoMaquinaComando) -> CambioEstadoMaquinaResultado:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        avisos: list[tuple[str, str, str]] = []

        with self._fabrica_uow() as uow:
            maquina = existente(
                uow.maquinas.obtener(comando.maquina_id), f"la máquina {comando.maquina_id}"
            )
            # RF-21: "el asistente de turno", es decir, quien tiene en este momento un
            # turno confirmado en el laboratorio de la máquina.
            este_minuto = IntervaloTiempo(ahora, ahora + timedelta(minutes=1))
            es_asistente_de_turno = any(
                t.asistente_id == solicitante.id and t.esta_en_curso(ahora)
                for t in uow.turnos.del_laboratorio_en(maquina.laboratorio_id, este_minuto)
            )
            if not (
                es_asistente_de_turno
                or solicitante.puede_administrar_horario(maquina.laboratorio_id)
            ):
                raise NoAutorizado(
                    "Solo el asistente de turno en ese laboratorio o un coordinador puede "
                    "cambiar el estado de una máquina."
                )

            if comando.en_servicio:
                maquina.marcar_reparada()
                uow.maquinas.actualizar(maquina)
                uow.maquinas.registrar_cambio_estado(
                    CambioDeEstadoMaquina(maquina.id, maquina.estado, solicitante.id, ahora)
                )
            else:
                maquina.marcar_fuera_de_servicio()
                uow.maquinas.actualizar(maquina)
                uow.maquinas.registrar_cambio_estado(
                    CambioDeEstadoMaquina(maquina.id, maquina.estado, solicitante.id, ahora)
                )
                for reserva in uow.reservas.activas_futuras_de_maquina(maquina.id, ahora):
                    reserva.cancelar()
                    uow.reservas.actualizar(reserva)
                    avisos.append(
                        (
                            reserva.estudiante_id,
                            f"Reserva cancelada en {maquina.laboratorio_id}",
                            f"La máquina {maquina.codigo} quedó fuera de servicio y su reserva "
                            f"({reserva.intervalo.inicio:%d/%m %H:%M}) fue cancelada.",
                        )
                    )
            uow.confirmar()

        for dest, asunto, msg in avisos:
            self._notificador.notificar(dest, asunto, msg)

        return CambioEstadoMaquinaResultado(maquina.estado, len(avisos))
