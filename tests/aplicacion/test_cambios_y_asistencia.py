"""Pruebas de CU-09 a CU-13 (cambios de turno y asistencia)."""

from datetime import datetime, time, timedelta

import pytest

from compulab.aplicacion.casos_uso.marcar_asistencia import (
    CerrarTurnosNoCubiertos,
    MarcarAsistenciaComando,
    MarcarEntrada,
    MarcarSalida,
)
from compulab.aplicacion.casos_uso.ofertar_turno import (
    OfrecerTurno,
    OfrecerTurnoComando,
    RetirarOferta,
    RetirarOfertaComando,
    TomarOferta,
    TomarOfertaComando,
    VencerOfertas,
)
from compulab.aplicacion.casos_uso.resolver_cambio_turno import (
    ResolverCambioTurno,
    ResolverCambioTurnoComando,
)
from compulab.dominio.comun.errores import TopeSemanalExcedido, TraslapeDeTurno
from compulab.dominio.horario.oferta import EstadoOferta
from compulab.dominio.horario.turno import EstadoTurno
from compulab.dominio.reservas.reserva import EstadoReserva, Reserva
from tests.dobles import Escenario, asistente, dia, en


@pytest.fixture
def esc() -> Escenario:
    escenario = Escenario()
    escenario.con_asistente(asistente("A1", tope=10))
    escenario.con_asistente(asistente("E2", tope=10))
    return escenario


def test_ofrecer_tomar_y_aprobar_cambio_reasigna_turno(esc: Escenario):
    turno = esc.con_turno(en(dia(0), 8, 10), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    oferta = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", turno.id)
    )
    TomarOferta(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        TomarOfertaComando("E2", oferta.id)
    )
    estado = ResolverCambioTurno(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        ResolverCambioTurnoComando("CL1", oferta.id, True)
    )
    assert estado is EstadoOferta.APROBADA
    assert esc.almacen.turnos[turno.id].asistente_id == "E2"


def test_aprobar_cambio_falla_si_candidato_tiene_traslape_o_supera_tope(esc: Escenario):
    turno = esc.con_turno(en(dia(0), 8, 10), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    esc.con_turno(
        en(dia(0), 9, 11),
        laboratorio_id="LAB-2",
        asistente_id="E2",
        estado=EstadoTurno.CONFIRMADO,
    )
    oferta = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", turno.id)
    )
    TomarOferta(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        TomarOfertaComando("E2", oferta.id)
    )
    with pytest.raises(TraslapeDeTurno):
        ResolverCambioTurno(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
            ResolverCambioTurnoComando("CL1", oferta.id, True)
        )

    # También bloquea si excede tope
    esc2 = Escenario()
    esc2.con_asistente(asistente("A1", tope=10))
    esc2.con_asistente(asistente("E2", tope=4))
    t1 = esc2.con_turno(en(dia(0), 8, 11), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    esc2.con_turno(en(dia(1), 8, 10), asistente_id="E2", estado=EstadoTurno.CONFIRMADO)
    of2 = OfrecerTurno(esc2.fabrica, esc2.directorio, esc2.reloj).ejecutar(
        OfrecerTurnoComando("A1", t1.id)
    )
    TomarOferta(esc2.fabrica, esc2.directorio, esc2.reloj, esc2.notificador).ejecutar(
        TomarOfertaComando("E2", of2.id)
    )
    with pytest.raises(TopeSemanalExcedido):
        ResolverCambioTurno(esc2.fabrica, esc2.directorio, esc2.reloj, esc2.notificador).ejecutar(
            ResolverCambioTurnoComando("CL1", of2.id, True)
        )


def test_retirar_y_vencer_oferta(esc: Escenario):
    t1 = esc.con_turno(en(dia(0), 8, 10), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    o1 = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", t1.id)
    )
    retirada = RetirarOferta(esc.fabrica, esc.directorio).ejecutar(
        RetirarOfertaComando("A1", o1.id)
    )
    assert retirada.estado is EstadoOferta.RETIRADA

    t2 = esc.con_turno(en(dia(0), 13, 15), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    o2 = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", t2.id)
    )
    esc.reloj.momento = o2.inicio_turno - timedelta(hours=23)
    vencidas = VencerOfertas(esc.fabrica, esc.reloj, esc.notificador).ejecutar()
    assert vencidas == 1
    assert esc.almacen.ofertas[o2.id].estado is EstadoOferta.VENCIDA


def test_marcar_entrada_y_salida_crea_asistencia(esc: Escenario):
    turno = esc.con_turno(en(dia(0), 8, 12), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    esc.reloj.momento = datetime.combine(dia(0), time(8, 5))
    MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", turno.id)
    )
    esc.reloj.momento = datetime.combine(dia(0), time(12, 0))
    asis = MarcarSalida(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", turno.id)
    )
    assert asis.minutos_trabajados == 235
    assert esc.almacen.turnos[turno.id].estado is EstadoTurno.CUBIERTO
    assert asis.id in esc.almacen.asistencias


def test_turno_sin_entrada_queda_no_cubierto_y_cancela_reservas(esc: Escenario):
    turno = esc.con_turno(en(dia(0), 8, 12), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    esc.almacen.reservas["R-1"] = Reserva(
        "R-1", "E1", "M-LAB-1-1", en(dia(0), 9, 10), EstadoReserva.ACTIVA
    )
    esc.reloj.momento = datetime.combine(dia(0), time(12, 1))
    cerrados = CerrarTurnosNoCubiertos(
        esc.fabrica, esc.directorio, esc.reloj, esc.notificador
    ).ejecutar()
    assert cerrados == 1
    assert esc.almacen.turnos[turno.id].estado is EstadoTurno.NO_CUBIERTO
    assert esc.almacen.reservas["R-1"].estado is EstadoReserva.CANCELADA
    assert any(dest == "CL1" for dest, _, _ in esc.notificador.enviados)
    assert any(dest == "E1" for dest, _, _ in esc.notificador.enviados)
