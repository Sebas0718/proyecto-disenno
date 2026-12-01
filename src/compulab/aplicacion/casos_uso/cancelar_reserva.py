"""CU-16c Cancelar reserva (el estudiante libera su propia reserva antes de iniciar)."""

from __future__ import annotations

from dataclasses import dataclass

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo, Reloj
from compulab.dominio.comun.errores import EnElPasado, NoAutorizado
from compulab.dominio.reservas.reserva import EstadoReserva


@dataclass(frozen=True, slots=True)
class CancelarReservaComando:
    solicitante_id: str
    reserva_id: str


class CancelarReserva:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: CancelarReservaComando) -> EstadoReserva:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            uow.reservas.bloquear_estudiante(solicitante.id)
            reserva = existente(
                uow.reservas.obtener(comando.reserva_id), f"la reserva {comando.reserva_id}"
            )
            if reserva.estudiante_id != solicitante.id:
                raise NoAutorizado("Solo quien hizo la reserva puede cancelarla.")
            if ahora >= reserva.intervalo.inicio:
                raise EnElPasado("Solo se puede cancelar una reserva antes de su hora de inicio.")
            reserva.cancelar()
            uow.reservas.actualizar(reserva)
            uow.confirmar()
            return reserva.estado
