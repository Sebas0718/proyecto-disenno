"""Pruebas de CU-17 (máquina fuera de servicio / reparada) y CU-18 (reporte de uso)."""

from datetime import datetime, time

import pytest

from compulab.aplicacion.casos_uso.cambiar_estado_maquina import (
    CambiarEstadoMaquina,
    CambiarEstadoMaquinaComando,
)
from compulab.aplicacion.consultas import Consultas
from compulab.dominio.comun.errores import NoAutorizado
from compulab.dominio.reservas.laboratorio import EstadoMaquina
from compulab.dominio.reservas.reserva import EstadoReserva, Reserva
from tests.dobles import SOPORTE, Escenario, asistente, dia, en


@pytest.fixture
def esc() -> Escenario:
    escenario = Escenario()
    escenario.con_asistente(asistente("A1", tope=10))
    return escenario


def de_turno_en_lab_1(esc: Escenario) -> None:
    """A1 tiene un turno de 8 a 12 en LAB-1 y el reloj marca las 8:30 de ese día."""
    esc.con_turno(en(dia(0), 8, 12))
    esc.reloj.momento = datetime.combine(dia(0), time(8, 30))


def test_asistente_de_turno_marca_fuera_de_servicio_y_cancela_reservas(esc: Escenario):
    de_turno_en_lab_1(esc)
    esc.almacen.reservas["R-1"] = Reserva(
        "R-1", "E1", "M-LAB-1-1", en(dia(0), 9, 11), EstadoReserva.ACTIVA
    )
    caso = CambiarEstadoMaquina(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)

    res = caso.ejecutar(CambiarEstadoMaquinaComando("A1", "M-LAB-1-1", en_servicio=False))
    assert res.estado is EstadoMaquina.FUERA_DE_SERVICIO
    assert res.reservas_canceladas == 1
    assert esc.almacen.reservas["R-1"].estado is EstadoReserva.CANCELADA
    assert any(dest == "E1" for dest, _, _ in esc.notificador.enviados)

    reparada = caso.ejecutar(CambiarEstadoMaquinaComando("A1", "M-LAB-1-1", en_servicio=True))
    assert reparada.estado is EstadoMaquina.EN_SERVICIO


def test_asistente_sin_turno_en_curso_no_puede_cambiar_estado(esc: Escenario):
    esc.con_turno(en(dia(0), 8, 12))  # el reloj de la prueba está el viernes anterior
    caso = CambiarEstadoMaquina(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
    with pytest.raises(NoAutorizado):
        caso.ejecutar(CambiarEstadoMaquinaComando("A1", "M-LAB-1-1", en_servicio=False))


def test_asistente_de_turno_en_otro_laboratorio_no_puede(esc: Escenario):
    de_turno_en_lab_1(esc)
    caso = CambiarEstadoMaquina(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
    with pytest.raises(NoAutorizado):
        caso.ejecutar(CambiarEstadoMaquinaComando("A1", "M-LAB-2-1", en_servicio=False))


def test_coordinador_del_laboratorio_puede_sin_estar_de_turno(esc: Escenario):
    caso = CambiarEstadoMaquina(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
    res = caso.ejecutar(CambiarEstadoMaquinaComando("CL1", "M-LAB-1-1", en_servicio=False))
    assert res.estado is EstadoMaquina.FUERA_DE_SERVICIO


def test_estudiante_no_puede_cambiar_estado_de_maquina(esc: Escenario):
    caso = CambiarEstadoMaquina(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
    with pytest.raises(NoAutorizado):
        caso.ejecutar(CambiarEstadoMaquinaComando("E1", "M-LAB-1-1", en_servicio=False))


def test_reporte_de_uso_muestra_fuera_de_servicio_y_horas(esc: Escenario):
    esc.almacen.maquinas["M-LAB-1-1"].marcar_fuera_de_servicio()
    esc.almacen.reservas["R-1"] = Reserva(
        "R-1", "E1", "M-LAB-1-2", en(dia(0), 8, 10), EstadoReserva.EN_USO
    )
    esc.almacen.reservas["R-2"] = Reserva(
        "R-2", "E2", "M-LAB-1-2", en(dia(1), 8, 9), EstadoReserva.CANCELADA
    )

    semana = en(dia(0), 8, 10).semana
    reporte = Consultas(esc.fabrica).reporte_uso_maquinas(SOPORTE, "LAB-1", semana)
    assert reporte.fuera_de_servicio >= 1
    assert reporte.en_servicio >= 1
    m2 = next(m for m in reporte.maquinas if m.maquina.id == "M-LAB-1-2")
    assert m2.minutos_reservados == 120
    assert m2.minutos_usados == 120
