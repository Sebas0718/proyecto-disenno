"""CU-20 Configurar tarifas y recargo (docs/02-casos-de-uso.md).

El coordinador de soporte registra un Tarifario nuevo con su fecha de vigencia,
sin programar. Si el vigente no tenía fecha de fin, se cierra el día anterior al
nuevo (``CatalogoDeTarifas.registrar``); cualquier otro traslape se rechaza. Y no se
puede empezar dentro de un mes ya cerrado: cambiaría la historia de un cierre.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from compulab.aplicacion.casos_uso.comun import identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo
from compulab.dominio.comun.dinero import Dinero
from compulab.dominio.comun.errores import MesYaCerrado, NoAutorizado
from compulab.dominio.comun.tiempo import Mes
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
            cerrados = [c.mes for c in uow.cierres.listar()]
            if cerrados and Mes.de(comando.vigente_desde) <= (ultimo := max(cerrados)):
                raise MesYaCerrado(
                    f"El mes {ultimo.numero:02d}/{ultimo.anio} ya está cerrado: las tarifas "
                    "nuevas deben empezar después del último mes cerrado."
                )
            cerrado = CatalogoDeTarifas(uow.tarifarios.todos()).registrar(nuevo)
            if cerrado is not None:
                uow.tarifarios.actualizar(cerrado)  # antes del nuevo: la base valida al insertar
            uow.tarifarios.agregar(nuevo)
            uow.confirmar()
            return nuevo
