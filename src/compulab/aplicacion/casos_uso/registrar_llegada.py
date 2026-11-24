"""CU-16b Registrar llegada a una reserva (completa la extensión 11a de CU-15).

"Si no se presenta dentro de los primeros quince minutos, la reserva se libera
sola." Para que la reserva NO se libere, el estudiante tiene que poder decir que
sí llegó: lo hace él mismo desde el celular, con el botón "Ya llegué".
La regla de los 15 minutos vive en ``Reserva.registrar_llegada``.
"""

from __future__ import annotations

from dataclasses import dataclass

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo, Reloj
from compulab.dominio.comun.errores import NoAutorizado
from compulab.dominio.reservas.reserva import EstadoReserva


@dataclass(frozen=True, slots=True)
class RegistrarLlegadaComando:
    solicitante_id: str
    reserva_id: str


class RegistrarLlegada:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: RegistrarLlegadaComando) -> EstadoReserva:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        ahora = self._reloj.ahora()
        with self._fabrica_uow() as uow:
            reserva = existente(
                uow.reservas.obtener(comando.reserva_id), f"la reserva {comando.reserva_id}"
            )
            if reserva.estudiante_id != solicitante.id:
                raise NoAutorizado("Solo quien hizo la reserva puede registrar su llegada.")
            reserva.registrar_llegada(ahora)
            uow.reservas.actualizar(reserva)
            uow.confirmar()
        return reserva.estado
