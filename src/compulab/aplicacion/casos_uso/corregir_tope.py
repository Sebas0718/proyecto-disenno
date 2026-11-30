"""CU-05 Corregir tope semanal (docs/02-casos-de-uso.md).

El coordinador de soporte corrige el tope semanal de un asistente cuando Becas
lo cambia; solo afecta las asignaciones futuras.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo
from compulab.dominio.comun.errores import NoAutorizado


@dataclass(frozen=True, slots=True)
class CorregirTopeComando:
    solicitante_id: str
    asistente_id: str
    nuevo_tope: Decimal


class CorregirTope:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio

    def ejecutar(self, comando: CorregirTopeComando) -> Decimal:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_corregir_tope():
            raise NoAutorizado("Solo la Coordinación de Soporte puede corregir topes.")
        with self._fabrica_uow() as uow:
            asistente = existente(
                uow.asistentes.obtener(comando.asistente_id, bloquear=True),
                f"el asistente {comando.asistente_id}",
            )
            asistente.corregir_tope(comando.nuevo_tope)
            uow.asistentes.actualizar(asistente)
            uow.confirmar()
            return asistente.tope_horas_semanales
