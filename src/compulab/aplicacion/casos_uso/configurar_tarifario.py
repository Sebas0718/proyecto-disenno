"""CU-20 Configurar tarifas y recargo (docs/02-casos-de-uso.md).

El coordinador de soporte registra un Tarifario nuevo con su fecha de vigencia,
sin programar. El sistema impide vigencias traslapadas.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from compulab.aplicacion.casos_uso.comun import identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo
from compulab.dominio.comun.dinero import Dinero
from compulab.dominio.comun.errores import NoAutorizado
from compulab.dominio.horario.asistente import Categoria
from compulab.dominio.pagos.tarifario import CatalogoDeTarifas, Tarifario


@dataclass(frozen=True, slots=True)
class ConfigurarTarifarioComando:
    solicitante_id: str
    vigente_desde: date
    vigente_hasta: date | None
    tarifa_a: Decimal
    tarifa_b: Decimal
    porcentaje_recargo: Decimal


class ConfigurarTarifario:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio

    def ejecutar(self, comando: ConfigurarTarifarioComando) -> Tarifario:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_configurar_tarifas():
            raise NoAutorizado("Solo la Coordinación de Soporte puede configurar tarifas.")
        with self._fabrica_uow() as uow:
            nuevo = Tarifario(
                id=uow.tarifarios.siguiente_id(),
                vigente_desde=comando.vigente_desde,
                vigente_hasta=comando.vigente_hasta,
                tarifas_por_hora={
                    Categoria.A: Dinero(comando.tarifa_a),
                    Categoria.B: Dinero(comando.tarifa_b),
                },
                porcentaje_recargo=comando.porcentaje_recargo,
            )
            CatalogoDeTarifas([*uow.tarifarios.todos(), nuevo])
            uow.tarifarios.agregar(nuevo)
            uow.confirmar()
            return nuevo
