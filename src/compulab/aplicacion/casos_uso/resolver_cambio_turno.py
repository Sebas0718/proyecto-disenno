"""CU-11 Aprobar o rechazar cambio de turno (docs/02-casos-de-uso.md).

Al aprobar, el sistema reutiliza las reglas de PoliticaDeAsignacion
(AsistenteDebeEstarActivo, SinTraslapes y DentroDelTopeSemanal) para el
candidato. Si alguna falla, no se puede aprobar, aunque ambos asistentes estén
de acuerdo.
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
from compulab.dominio.horario.oferta import EstadoOferta
from compulab.dominio.horario.politica_asignacion import (
    AsistenteDebeEstarActivo,
    DentroDelTopeSemanal,
    PoliticaDeAsignacion,
    SinTraslapes,
    SolicitudDeAsignacion,
    TurnoDebeSerFuturo,
)


@dataclass(frozen=True, slots=True)
class ResolverCambioTurnoComando:
    solicitante_id: str
    oferta_id: str
    aprobar: bool


class ResolverCambioTurno:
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
        self._politica = PoliticaDeAsignacion(
            reglas=(
                TurnoDebeSerFuturo(),
                AsistenteDebeEstarActivo(),
                SinTraslapes(),
                DentroDelTopeSemanal(),
            )
        )

    def ejecutar(self, comando: ResolverCambioTurnoComando) -> EstadoOferta:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            oferta = existente(
                uow.ofertas.obtener(comando.oferta_id, bloquear=True),
                f"la oferta {comando.oferta_id}",
            )
            if not solicitante.puede_administrar_horario(oferta.laboratorio_id):
                raise NoAutorizado(
                    "Solo el coordinador de ese laboratorio o soporte puede aprobar cambios."
                )
            turno = existente(uow.turnos.obtener(oferta.turno_id), f"el turno {oferta.turno_id}")
            if comando.aprobar:
                candidato_id = oferta.aprobar()
                candidato = existente(
                    uow.asistentes.obtener(candidato_id, bloquear=True),
                    f"el asistente {candidato_id}",
                )
                semana = turno.intervalo.semana.intervalo
                solicitud = SolicitudDeAsignacion(
                    asistente=candidato,
                    laboratorio_id=turno.laboratorio_id,
                    intervalo=turno.intervalo,
                    turnos_de_la_semana=tuple(uow.turnos.del_asistente_en(candidato.id, semana)),
                    turnos_del_laboratorio=(),
                    ahora=ahora,
                )
                self._politica.verificar(solicitud)
                turno.reasignar(candidato.id)
                uow.turnos.actualizar(turno)
            else:
                oferta.rechazar()
            uow.ofertas.actualizar(oferta)
            uow.confirmar()

        estado_txt = "aprobado" if comando.aprobar else "rechazado"
        self._notificador.notificar(
            oferta.ofrecido_por,
            f"Cambio de turno {estado_txt}",
            f"El coordinador ha {estado_txt} el cambio del turno en {oferta.laboratorio_id}.",
        )
        if oferta.candidato_id:
            self._notificador.notificar(
                oferta.candidato_id,
                f"Cambio de turno {estado_txt}",
                f"El coordinador ha {estado_txt} su postulación al cambio en "
                f"{oferta.laboratorio_id}.",
            )
        return oferta.estado
