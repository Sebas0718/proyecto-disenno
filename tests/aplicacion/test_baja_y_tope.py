"""Pruebas de CU-05 (corregir tope) y CU-06 (renunciar / dar de baja)."""

from decimal import Decimal

import pytest

from compulab.aplicacion.casos_uso.baja_asistente import BajaAsistente, BajaAsistenteComando
from compulab.aplicacion.casos_uso.corregir_tope import CorregirTope, CorregirTopeComando
from compulab.dominio.comun.errores import NoAutorizado, NoEncontrado, TransicionInvalida
from compulab.dominio.horario.asistente import EstadoAsistente
from compulab.dominio.horario.turno import EstadoTurno
from compulab.dominio.reservas.reserva import EstadoReserva
from tests.dobles import Escenario, asistente, dia, en


@pytest.fixture
def esc() -> Escenario:
    escenario = Escenario()
    escenario.con_asistente(asistente("A1", tope=10))
    return escenario


class TestCorregirTope:
    def test_soporte_corrige_el_tope_de_un_asistente(self, esc: Escenario):
        caso = CorregirTope(esc.fabrica, esc.directorio)
        nuevo = caso.ejecutar(CorregirTopeComando("SOP", "A1", Decimal(15)))
        assert nuevo == Decimal(15)
        assert esc.almacen.asistentes["A1"].tope_horas_semanales == Decimal(15)

    @pytest.mark.parametrize("solicitante", ["CL1", "A1", "E1"])
    def test_solo_soporte_puede_corregir_tope(self, esc: Escenario, solicitante: str):
        caso = CorregirTope(esc.fabrica, esc.directorio)
        with pytest.raises(NoAutorizado):
            caso.ejecutar(CorregirTopeComando(solicitante, "A1", Decimal(12)))

    def test_asistente_inexistente_falla(self, esc: Escenario):
        caso = CorregirTope(esc.fabrica, esc.directorio)
        with pytest.raises(NoEncontrado):
            caso.ejecutar(CorregirTopeComando("SOP", "NO-EXISTE", Decimal(12)))


class TestBajaAsistente:
    def test_asistente_renuncia_y_libera_turnos_futuros(self, esc: Escenario):
        pasado = esc.con_turno(en(dia(-7), 8, 10), estado=EstadoTurno.CONFIRMADO)
        futuro_1 = esc.con_turno(en(dia(0), 8, 10), estado=EstadoTurno.CONFIRMADO)
        futuro_2 = esc.con_turno(
            en(dia(1), 8, 10), laboratorio_id="LAB-2", estado=EstadoTurno.PENDIENTE_ACEPTACION
        )
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)

        res = caso.ejecutar(BajaAsistenteComando("A1", "A1", es_renuncia=True))

        assert res.estado is EstadoAsistente.RENUNCIO
        assert res.turnos_liberados == 2
        assert esc.almacen.asistentes["A1"].estado is EstadoAsistente.RENUNCIO
        assert esc.almacen.turnos[pasado.id].estado is EstadoTurno.CONFIRMADO
        assert esc.almacen.turnos[futuro_1.id].estado is EstadoTurno.SIN_ASIGNAR
        assert esc.almacen.turnos[futuro_2.id].estado is EstadoTurno.SIN_ASIGNAR
        assert any(dest == "CL1" for dest, _, _ in esc.notificador.enviados)
        assert any(dest == "CL2" for dest, _, _ in esc.notificador.enviados)

    def test_soporte_da_de_baja_a_un_asistente(self, esc: Escenario):
        futuro = esc.con_turno(en(dia(0), 10, 12), estado=EstadoTurno.CONFIRMADO)
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)

        res = caso.ejecutar(BajaAsistenteComando("SOP", "A1", es_renuncia=False))

        assert res.estado is EstadoAsistente.DADO_DE_BAJA
        assert res.turnos_liberados == 1
        assert esc.almacen.turnos[futuro.id].estado is EstadoTurno.SIN_ASIGNAR

    def test_un_coordinador_de_lab_no_puede_dar_de_baja(self, esc: Escenario):
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
        with pytest.raises(NoAutorizado):
            caso.ejecutar(BajaAsistenteComando("CL1", "A1", es_renuncia=False))

    def test_nadie_puede_renunciar_por_otro(self, esc: Escenario):
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
        with pytest.raises(NoAutorizado):
            caso.ejecutar(BajaAsistenteComando("SOP", "A1", es_renuncia=True))

    def test_no_se_puede_dar_de_baja_dos_veces(self, esc: Escenario):
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)
        caso.ejecutar(BajaAsistenteComando("SOP", "A1", es_renuncia=False))
        with pytest.raises(TransicionInvalida):
            caso.ejecutar(BajaAsistenteComando("SOP", "A1", es_renuncia=False))

    def test_turnos_rechazados_no_se_cuentan_como_liberados(self, esc: Escenario):
        esc.con_turno(en(dia(0), 8, 10), estado=EstadoTurno.RECHAZADO)
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)

        res = caso.ejecutar(BajaAsistenteComando("A1", "A1", es_renuncia=True))

        assert res.turnos_liberados == 0
        assert esc.notificador.enviados == []

    def test_la_baja_cancela_las_reservas_de_las_franjas_liberadas(self, esc: Escenario):
        """RF-20: sin su responsable el laboratorio no abre; se avisa a quien reservó."""
        esc.con_turno(en(dia(0), 8, 12), estado=EstadoTurno.CONFIRMADO)
        dentro = esc.con_reserva(en(dia(0), 9, 10))
        fuera = esc.con_reserva(en(dia(0), 13, 14), estudiante_id="E2")
        caso = BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)

        res = caso.ejecutar(BajaAsistenteComando("SOP", "A1", es_renuncia=False))

        assert res.reservas_canceladas == 1
        assert esc.almacen.reservas[dentro.id].estado is EstadoReserva.CANCELADA
        assert esc.almacen.reservas[fuera.id].estado is EstadoReserva.ACTIVA
        assert any(dest == "E1" for dest, _, _ in esc.notificador.enviados)
        assert not any(dest == "E2" for dest, _, _ in esc.notificador.enviados)
