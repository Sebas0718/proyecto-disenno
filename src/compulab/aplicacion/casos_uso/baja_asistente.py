"""CU-06 Renunciar / dar de baja (docs/02-casos-de-uso.md).

El asistente pasa a RENUNCIO o DADO_DE_BAJA. Sus turnos futuros quedan
SIN_ASIGNAR y se avisa a los coordinadores de esos laboratorios para que los
reasignen.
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
from compulab.dominio.comun.usuario import Rol
from compulab.dominio.horario.asistente import EstadoAsistente


@dataclass(frozen=True, slots=True)
class BajaAsistenteComando:
    solicitante_id: str
    asistente_id: str
    es_renuncia: bool


@dataclass(frozen=True, slots=True)
class BajaAsistenteResultado:
    estado: EstadoAsistente
    turnos_liberados: int


class BajaAsistente:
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

    def ejecutar(self, comando: BajaAsistenteComando) -> BajaAsistenteResultado:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if comando.es_renuncia:
            if solicitante.id != comando.asistente_id:
                raise NoAutorizado("Solo el propio asistente puede registrar su renuncia.")
        elif not solicitante.puede_dar_de_baja():
            raise NoAutorizado("Solo la Coordinación de Soporte puede dar de baja a un asistente.")

        ahora = self._reloj.ahora()
        liberados: list[tuple[str, str]] = []
        with self._fabrica_uow() as uow:
            asistente = existente(
                uow.asistentes.obtener(comando.asistente_id, bloquear=True),
                f"el asistente {comando.asistente_id}",
            )
            if comando.es_renuncia:
                asistente.renunciar()
            else:
                asistente.dar_de_baja()
            uow.asistentes.actualizar(asistente)

            for turno in uow.turnos.futuros_del_asistente(asistente.id, ahora):
                if not turno.vigente:
                    continue
                turno.marcar_sin_asignar()
                uow.turnos.actualizar(turno)
                liberados.append(
                    (
                        turno.laboratorio_id,
                        f"{turno.intervalo.inicio:%d/%m %H:%M}–{turno.intervalo.fin:%H:%M}",
                    )
                )
            uow.confirmar()

        if liberados:
            labs_afectados = {lab_id for lab_id, _ in liberados}
            usuarios = self._directorio.listar()
            for lab_id in sorted(labs_afectados):
                franjas = ", ".join(franja for lid, franja in liberados if lid == lab_id)
                asunto = f"Turnos sin asignar en {lab_id}"
                mensaje = (
                    f"{asistente.nombre} pasó a {asistente.estado.value}. "
                    f"Quedaron sin asignar: {franjas}."
                )
                for u in usuarios:
                    if u.rol is Rol.COORDINADOR_LABORATORIO and u.laboratorio_id == lab_id:
                        self._notificador.notificar(u.id, asunto, mensaje)

        return BajaAsistenteResultado(asistente.estado, len(liberados))
