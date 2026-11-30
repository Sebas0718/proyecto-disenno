"""Pruebas de CU-20 configurar tarifas y recargo."""

from datetime import date
from decimal import Decimal

import pytest

from compulab.aplicacion.casos_uso.configurar_tarifario import (
    ConfigurarTarifario,
    ConfigurarTarifarioComando,
)
from compulab.dominio.comun.dinero import Dinero
from compulab.dominio.comun.errores import DatoInvalido, NoAutorizado
from compulab.dominio.horario.asistente import Categoria
from compulab.dominio.pagos.tarifario import Tarifario
from tests.dobles import Escenario


@pytest.fixture
def esc() -> Escenario:
    escenario = Escenario()
    escenario.almacen.tarifarios["T-BASE"] = Tarifario(
        "T-BASE",
        date(2026, 1, 1),
        date(2026, 6, 30),
        {Categoria.A: Dinero(Decimal(2500)), Categoria.B: Dinero(Decimal(2000))},
        Decimal(50),
    )
    return escenario


def test_soporte_registra_tarifario_sin_traslape(esc: Escenario):
    caso = ConfigurarTarifario(esc.fabrica, esc.directorio)
    creado = caso.ejecutar(
        ConfigurarTarifarioComando(
            solicitante_id="SOP",
            vigente_desde=date(2026, 7, 1),
            vigente_hasta=None,
            tarifa_a=Decimal(2700),
            tarifa_b=Decimal(2200),
            porcentaje_recargo=Decimal(50),
        )
    )
    assert creado.vigente_desde == date(2026, 7, 1)
    assert creado.tarifa_de(Categoria.A) == Dinero(Decimal(2700))
    assert creado.id in esc.almacen.tarifarios


@pytest.mark.parametrize("solicitante", ["CL1", "A1", "E1"])
def test_solo_soporte_configura_tarifas(esc: Escenario, solicitante: str):
    caso = ConfigurarTarifario(esc.fabrica, esc.directorio)
    with pytest.raises(NoAutorizado):
        caso.ejecutar(
            ConfigurarTarifarioComando(
                solicitante_id=solicitante,
                vigente_desde=date(2026, 7, 1),
                vigente_hasta=None,
                tarifa_a=Decimal(2700),
                tarifa_b=Decimal(2200),
                porcentaje_recargo=Decimal(50),
            )
        )


def test_rechaza_vigencias_traslapadas(esc: Escenario):
    caso = ConfigurarTarifario(esc.fabrica, esc.directorio)
    with pytest.raises(DatoInvalido):
        caso.ejecutar(
            ConfigurarTarifarioComando(
                solicitante_id="SOP",
                vigente_desde=date(2026, 6, 15),
                vigente_hasta=None,
                tarifa_a=Decimal(2700),
                tarifa_b=Decimal(2200),
                porcentaje_recargo=Decimal(50),
            )
        )
