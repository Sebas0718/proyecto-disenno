"""CU-06b Cerrar semestre (desactiva a los asistentes admitidos en ese semestre)."""

from __future__ import annotations

from dataclasses import dataclass

from compulab.aplicacion.casos_uso.comun import identificar
from compulab.aplicacion.puertos import (
    DirectorioInstitucional,
    FabricaDeUnidadDeTrabajo,
    Notificador,
    Reloj,
)
from compulab.dominio.comun.errores import NoAutorizado


@dataclass(frozen=True, slots=True)
class CerrarSemestreComando:
    solicitante_id: str
    semestre: str


@dataclass(frozen=True, slots=True)
class SemestreCerrado:
    semestre: str
    asistentes_finalizados: int
    turnos_liberados: int


class CerrarSemestre:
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

    def ejecutar(self, comando: CerrarSemestreComando) -> SemestreCerrado:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_administrar_reclutamiento():
            raise NoAutorizado("Solo la Coordinación de Soporte puede cerrar el semestre.")
        ahora = self._reloj.ahora()
        finalizados: list[str] = []
        turnos_liberados = 0

        with self._fabrica_uow() as uow:
            for asistente in uow.asistentes.listar():
                if not asistente.esta_activo or asistente.semestre != comando.semestre:
                    continue
                asistente.finalizar_semestre()
                uow.asistentes.actualizar(asistente)
                finalizados.append(asistente.id)

                for oferta in uow.ofertas.activas_del_asistente(asistente.id):
                    if oferta.ofrecido_por == asistente.id:
                        oferta.cancelar_por_baja()
                    elif oferta.candidato_id == asistente.id:
                        oferta.liberar_candidato(ahora)
                    uow.ofertas.actualizar(oferta)

                for turno in uow.turnos.futuros_del_asistente(asistente.id, ahora):
                    if not turno.vigente:
                        continue
                    turno.marcar_sin_asignar()
                    uow.turnos.actualizar(turno)
                    turnos_liberados += 1
                    for reserva in uow.reservas.activas_en_laboratorio(
                        turno.laboratorio_id, turno.intervalo
                    ):
                        reserva.cancelar()
                        uow.reservas.actualizar(reserva)
            if finalizados:
                uow.confirmar()

        for asistente_id in finalizados:
            self._notificador.notificar(
                asistente_id,
                f"Fin del semestre {comando.semestre}",
                "Su periodo como asistente ha finalizado. Puede volver a postularse el próximo "
                "semestre.",
            )
        return SemestreCerrado(comando.semestre, len(finalizados), turnos_liberados)
