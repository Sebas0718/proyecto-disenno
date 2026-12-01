"""CU-09 Ofrecer turno, CU-10 Tomar oferta y CU-12 Retirar / vencer oferta.

"La oferta queda visible para los demás asistentes del mismo laboratorio": solo la
toma quien tiene o tuvo turnos en ese laboratorio (interpretación I-19).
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
from compulab.dominio.comun.errores import (
    AsistenteInactivo,
    DatoInvalido,
    EnElPasado,
    NoAutorizado,
    TransicionInvalida,
)
from compulab.dominio.horario.oferta import OfertaDeTurno
from compulab.dominio.horario.turno import EstadoTurno


@dataclass(frozen=True, slots=True)
class OfrecerTurnoComando:
    solicitante_id: str
    turno_id: str


class OfrecerTurno:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: OfrecerTurnoComando) -> OfertaDeTurno:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            turno = existente(uow.turnos.obtener(comando.turno_id), f"el turno {comando.turno_id}")
            if turno.asistente_id != solicitante.id:
                raise NoAutorizado("Solo el asistente asignado puede ofrecer su turno.")
            if turno.estado is not EstadoTurno.CONFIRMADO:
                raise TransicionInvalida("Solo se puede ofrecer un turno confirmado.")
            if turno.intervalo.inicio <= ahora:
                raise EnElPasado("No se puede ofrecer un turno que ya empezó o pasó.")
            existente_oferta = uow.ofertas.por_turno(turno.id)
            if existente_oferta is not None and existente_oferta.estado.value in (
                "PUBLICADA",
                "TOMADA",
            ):
                raise DatoInvalido("Este turno ya tiene una oferta activa.")
            oferta = OfertaDeTurno(
                id=uow.ofertas.siguiente_id(),
                turno_id=turno.id,
                laboratorio_id=turno.laboratorio_id,
                ofrecido_por=solicitante.id,
                inicio_turno=turno.intervalo.inicio,
            )
            uow.ofertas.agregar(oferta)
            uow.confirmar()
            return oferta


@dataclass(frozen=True, slots=True)
class TomarOfertaComando:
    solicitante_id: str
    oferta_id: str


class TomarOferta:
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

    def ejecutar(self, comando: TomarOfertaComando) -> OfertaDeTurno:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            asistente = uow.asistentes.obtener(solicitante.id)
            if asistente is None or not asistente.esta_activo:
                raise AsistenteInactivo("Solo un asistente activo puede tomar una oferta de turno.")
            oferta = existente(
                uow.ofertas.obtener(comando.oferta_id, bloquear=True),
                f"la oferta {comando.oferta_id}",
            )
            if not uow.turnos.trabaja_en(solicitante.id, oferta.laboratorio_id):
                raise NoAutorizado(
                    "La oferta es para los asistentes de ese laboratorio: usted no tiene "
                    f"turnos en {oferta.laboratorio_id}."
                )
            oferta.tomar(solicitante.id, ahora)
            uow.ofertas.tomar_si_publicada(oferta)
            uow.confirmar()

        self._notificador.notificar(
            oferta.ofrecido_por,
            "Oferta de turno tomada",
            f"{solicitante.nombre} tomó su oferta en {oferta.laboratorio_id}; "
            "espera aprobación del coordinador.",
        )
        return oferta


@dataclass(frozen=True, slots=True)
class RetirarOfertaComando:
    solicitante_id: str
    oferta_id: str


class RetirarOferta:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio

    def ejecutar(self, comando: RetirarOfertaComando) -> OfertaDeTurno:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        with self._fabrica_uow() as uow:
            oferta = existente(
                uow.ofertas.obtener(comando.oferta_id), f"la oferta {comando.oferta_id}"
            )
            oferta.retirar(solicitante.id)
            uow.ofertas.actualizar(oferta)
            uow.confirmar()
            return oferta


class VencerOfertas:
    """Tarea periódica (CU-12): vence ofertas no tomadas 24 h antes del turno."""

    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        reloj: Reloj,
        notificador: Notificador,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._reloj = reloj
        self._notificador = notificador

    def ejecutar(self) -> int:
        ahora = self._reloj.ahora()
        vencidas: list[OfertaDeTurno] = []
        with self._fabrica_uow() as uow:
            if not uow.intentar_bloqueo_tarea("vencer_ofertas"):
                return 0
            for oferta in uow.ofertas.activas_para_vencer():
                if oferta.vencer(ahora):
                    uow.ofertas.actualizar(oferta)
                    vencidas.append(oferta)
            if vencidas:
                uow.confirmar()

        for o in vencidas:
            self._notificador.notificar(
                o.ofrecido_por,
                "Oferta de turno vencida",
                f"Su oferta en {o.laboratorio_id} venció sin concretarse el cambio.",
            )
            if o.candidato_id:
                self._notificador.notificar(
                    o.candidato_id,
                    "Cambio de turno vencido",
                    f"El cambio que tomó en {o.laboratorio_id} venció al iniciar el turno "
                    "sin aprobación del coordinador.",
                )
        return len(vencidas)
