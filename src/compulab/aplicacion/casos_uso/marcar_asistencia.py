"""CU-13 Marcar entrada y salida + detección de turnos no cubiertos."""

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
from compulab.dominio.pagos.asistencia import Asistencia


@dataclass(frozen=True, slots=True)
class MarcarAsistenciaComando:
    solicitante_id: str
    turno_id: str


class MarcarEntrada:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: MarcarAsistenciaComando) -> None:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            turno = existente(uow.turnos.obtener(comando.turno_id), f"el turno {comando.turno_id}")
            if turno.asistente_id != solicitante.id:
                raise NoAutorizado("Solo el asistente asignado puede marcar su entrada.")
            turno.registrar_entrada(ahora)
            uow.turnos.actualizar(turno)
            uow.confirmar()


class MarcarSalida:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: MarcarAsistenciaComando) -> Asistencia:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            turno = existente(uow.turnos.obtener(comando.turno_id), f"el turno {comando.turno_id}")
            if turno.asistente_id != solicitante.id:
                raise NoAutorizado("Solo el asistente asignado puede marcar su salida.")
            entrada, salida = turno.registrar_salida(ahora)
            asistencia = Asistencia(
                id=uow.asistencias.siguiente_id(),
                turno_id=turno.id,
                asistente_id=turno.asistente_id,
                inicio_programado=turno.intervalo.inicio,
                entrada=entrada,
                salida=salida,
            )
            uow.turnos.actualizar(turno)
            uow.asistencias.agregar(asistencia)
            uow.confirmar()
            return asistencia


class CerrarTurnosNoCubiertos:
    """Tarea periódica (CU-13): vigila los turnos confirmados sin marca de entrada.

    - RF-20: a los 15 minutos del inicio sin entrada, el turno "se cayó": se cancelan
      las reservas de su franja y se avisa a cada estudiante.
    - RF-16: si termina sin entrada, queda NO_CUBIERTO y se avisa al coordinador.
    """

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

    def ejecutar(self) -> int:
        ahora = self._reloj.ahora()
        no_cubiertos: list[tuple[str, str]] = []
        estudiantes_avisar: list[tuple[str, str]] = []
        with self._fabrica_uow() as uow:
            for turno in uow.turnos.confirmados_terminados(ahora):
                turno.marcar_no_cubierto()
                uow.turnos.actualizar(turno)
                franja = f"{turno.intervalo.inicio:%d/%m %H:%M}–{turno.intervalo.fin:%H:%M}"
                no_cubiertos.append((turno.laboratorio_id, franja))
                for reserva in uow.reservas.activas_en_laboratorio(
                    turno.laboratorio_id, turno.intervalo
                ):
                    reserva.cancelar()
                    uow.reservas.actualizar(reserva)
                    estudiantes_avisar.append((reserva.estudiante_id, turno.laboratorio_id))
            # Los que siguen en curso pero ya se cayeron. Es idempotente: una reserva
            # cancelada deja de estar ACTIVA y no se vuelve a avisar en la otra vuelta.
            for turno in uow.turnos.caidos(ahora):
                for reserva in uow.reservas.activas_en_laboratorio(
                    turno.laboratorio_id, turno.intervalo
                ):
                    reserva.cancelar()
                    uow.reservas.actualizar(reserva)
                    estudiantes_avisar.append((reserva.estudiante_id, turno.laboratorio_id))
            if no_cubiertos or estudiantes_avisar:
                uow.confirmar()

        if no_cubiertos:
            usuarios = self._directorio.listar()
            for lab_id, franja in no_cubiertos:
                for u in usuarios:
                    if u.rol is Rol.COORDINADOR_LABORATORIO and u.laboratorio_id == lab_id:
                        self._notificador.notificar(
                            u.id,
                            f"Turno no cubierto en {lab_id}",
                            f"El turno {franja} terminó sin marca de entrada.",
                        )
        for est_id, lab_id in estudiantes_avisar:
            self._notificador.notificar(
                est_id,
                f"Reserva cancelada en {lab_id}",
                "El turno del asistente no fue cubierto y su reserva fue cancelada.",
            )
        return len(no_cubiertos)
