"""Pruebas del contrato CO-02 reservarMaquina (CU-15), de CU-16 liberación y de CU-16b llegada."""

from datetime import datetime, timedelta

import pytest

from compulab.aplicacion.casos_uso.liberar_reservas import LiberarReservasNoPresentadas
from compulab.aplicacion.casos_uso.registrar_llegada import (
    RegistrarLlegada,
    RegistrarLlegadaComando,
)
from compulab.aplicacion.casos_uso.reservar_maquina import ReservarMaquina, ReservarMaquinaComando
from compulab.dominio.comun.errores import (
    EnElPasado,
    IntervaloInvalido,
    LaboratorioCerrado,
    LimiteSemanalDeReservas,
    MaquinaFueraDeServicio,
    MaquinaOcupada,
    NoAutorizado,
    NoEncontrado,
    ReservaActivaExistente,
    ReservaMuyLarga,
    TransicionInvalida,
)
from compulab.dominio.horario.turno import EstadoTurno
from compulab.dominio.reservas.reserva import EstadoReserva
from tests.dobles import Escenario, asistente, dia, en


@pytest.fixture
def esc() -> Escenario:
    escenario = Escenario()
    escenario.con_asistente(asistente("A1"))
    escenario.con_asistente(asistente("A2"))
    # El LAB-1 abre lunes y martes de 8 a 12 y de 12 a 16 (dos turnos seguidos).
    for d in (0, 1):
        escenario.con_turno(en(dia(d), 8, 12), asistente_id="A1")
        escenario.con_turno(en(dia(d), 12, 16), asistente_id="A2")
    return escenario


def reservar(esc: Escenario, inicio: datetime, fin: datetime, **cambios):
    datos = dict(solicitante_id="E1", maquina_id="M-LAB-1-1", inicio=inicio, fin=fin)
    datos.update(cambios)
    caso = ReservarMaquina(esc.fabrica, esc.directorio, esc.reloj)
    return caso.ejecutar(ReservarMaquinaComando(**datos))


def franja(d: int, desde: int, hasta: int) -> tuple[datetime, datetime]:
    intervalo = en(dia(d), desde, hasta)
    return intervalo.inicio, intervalo.fin


# --- Poscondiciones ---------------------------------------------------------------


def test_pc1_se_crea_una_instancia_de_reserva(esc):
    resultado = reservar(esc, *franja(0, 9, 11))
    assert resultado.reserva_id in esc.almacen.reservas


def test_pc2_la_reserva_queda_asociada_al_estudiante_maquina_y_franja(esc):
    resultado = reservar(esc, *franja(0, 9, 11))
    reserva = esc.almacen.reservas[resultado.reserva_id]
    assert reserva.estudiante_id == "E1"
    assert reserva.maquina_id == "M-LAB-1-1"
    assert reserva.intervalo == en(dia(0), 9, 11)


def test_pc3_la_reserva_queda_activa(esc):
    assert reservar(esc, *franja(0, 9, 11)).estado is EstadoReserva.ACTIVA


def test_pc4_el_limite_de_llegada_es_el_inicio_mas_15_minutos(esc):
    inicio, fin = franja(0, 9, 11)
    assert reservar(esc, inicio, fin).limite_de_llegada == inicio + timedelta(minutes=15)


def test_pc5_la_reserva_queda_persistida_y_ocupa_la_maquina(esc):
    reservar(esc, *franja(0, 9, 11))
    # Mensaje del dominio (el almacén en memoria daría otro sin las horas).
    with pytest.raises(MaquinaOcupada, match="LAB-1-1 ya está reservada de 09:00 a 11:00"):
        reservar(esc, *franja(0, 10, 12), solicitante_id="E2")


def test_pc5_sus_horas_cuentan_para_el_limite_semanal(esc):
    reservar(esc, *franja(0, 9, 11))  # 2 h, guardada por el caso de uso
    esc.reloj.momento = en(dia(0), 11, 12).inicio  # ya terminó: no es "activa"
    esc.con_reserva(en(dia(0), 13, 15), estado=EstadoReserva.LIBERADA, maquina_id="M-LAB-1-2")
    esc.con_reserva(en(dia(0), 15, 16), estado=EstadoReserva.LIBERADA, maquina_id="M-LAB-1-2")
    # 2 h guardadas + 3 h liberadas = 5 h; sin contar la guardada serían 3 h y pasaría.
    with pytest.raises(LimiteSemanalDeReservas, match="ya reservó 5 h"):
        reservar(esc, *franja(1, 9, 11))


def test_dos_turnos_seguidos_cubren_una_reserva_que_cruza_de_uno_a_otro(esc):
    assert reservar(esc, *franja(0, 11, 13)).estado is EstadoReserva.ACTIVA


# --- Extensiones --------------------------------------------------------------------


def test_ext_4a_solo_los_estudiantes_reservan(esc):
    with pytest.raises(NoAutorizado):
        reservar(esc, *franja(0, 9, 11), solicitante_id="CL1")


def test_ext_5a_maquina_inexistente(esc):
    with pytest.raises(NoEncontrado):
        reservar(esc, *franja(0, 9, 11), maquina_id="M-NO-EXISTE")


def test_ext_5b_maquina_fuera_de_servicio(esc):
    with pytest.raises(MaquinaFueraDeServicio):
        reservar(esc, *franja(0, 9, 11), maquina_id="M-ROTA")


def test_ext_6a_fin_no_posterior_al_inicio(esc):
    inicio, _ = franja(0, 9, 11)
    with pytest.raises(IntervaloInvalido):
        reservar(esc, inicio, inicio)


def test_ext_6b_mas_de_dos_horas(esc):
    inicio, _ = franja(0, 9, 11)
    with pytest.raises(ReservaMuyLarga):
        reservar(esc, inicio, inicio + timedelta(hours=2, minutes=1))
    assert esc.almacen.reservas == {}


def test_ext_6c_franja_en_el_pasado(esc):
    esc.reloj.momento = en(dia(0), 10, 11).inicio
    with pytest.raises(EnElPasado):
        reservar(esc, *franja(0, 9, 11))


def test_ext_7a_laboratorio_cerrado_sin_turno(esc):
    with pytest.raises(LaboratorioCerrado):
        reservar(esc, *franja(2, 9, 11))  # miércoles: no hay turnos


def test_ext_7a_laboratorio_cerrado_en_parte_de_la_franja(esc):
    with pytest.raises(LaboratorioCerrado):
        reservar(esc, *franja(0, 15, 17))  # cierra a las 16


def test_ext_7a_un_turno_pendiente_no_abre_el_laboratorio(esc):
    esc.con_turno(en(dia(2), 8, 12), estado=EstadoTurno.PENDIENTE_ACEPTACION)
    with pytest.raises(LaboratorioCerrado):
        reservar(esc, *franja(2, 9, 11))


def test_ext_8a_maquina_ocupada_en_esa_franja(esc):
    esc.con_reserva(en(dia(0), 10, 12), estudiante_id="E2")
    with pytest.raises(MaquinaOcupada, match="10:00"):
        reservar(esc, *franja(0, 9, 11))


def test_ext_8a_otra_maquina_del_mismo_laboratorio_si_esta_libre(esc):
    esc.con_reserva(en(dia(0), 10, 12), estudiante_id="E2")
    assert reservar(esc, *franja(0, 9, 11), maquina_id="M-LAB-1-2").reserva_id


def test_ext_9a_ya_tiene_una_reserva_activa(esc):
    esc.con_reserva(en(dia(1), 9, 10), maquina_id="M-LAB-1-2")
    with pytest.raises(ReservaActivaExistente):
        reservar(esc, *franja(0, 13, 14))


def test_ext_10a_mas_de_seis_horas_en_la_semana(esc):
    # Ya terminaron (no están activas) pero suman 5 h esta semana.
    esc.reloj.momento = en(dia(1), 8, 9).inicio
    esc.con_reserva(en(dia(0), 8, 10), estado=EstadoReserva.EN_USO)
    esc.con_reserva(en(dia(0), 10, 12), estado=EstadoReserva.EN_USO, maquina_id="M-LAB-1-2")
    esc.con_reserva(en(dia(0), 13, 14), estado=EstadoReserva.LIBERADA)
    with pytest.raises(LimiteSemanalDeReservas, match="6 h"):
        reservar(esc, *franja(1, 9, 11))  # 7 h


def test_ext_10a_las_canceladas_no_cuentan_para_el_limite(esc):
    esc.reloj.momento = en(dia(1), 8, 9).inicio
    esc.con_reserva(en(dia(0), 8, 10), estado=EstadoReserva.CANCELADA)
    esc.con_reserva(en(dia(0), 10, 12), estado=EstadoReserva.EN_USO, maquina_id="M-LAB-1-2")
    esc.con_reserva(en(dia(0), 12, 14), estado=EstadoReserva.EN_USO)
    assert reservar(esc, *franja(1, 9, 11)).reserva_id  # 4 + 2 = 6 h


def test_ext_11a_si_no_se_presenta_en_15_minutos_se_libera_y_la_maquina_queda_libre(esc):
    inicio, fin = franja(0, 9, 11)
    reserva_id = reservar(esc, inicio, fin).reserva_id

    esc.reloj.momento = inicio + timedelta(minutes=14)
    liberar = LiberarReservasNoPresentadas(esc.fabrica, esc.reloj)
    assert liberar.ejecutar() == 0

    esc.reloj.momento = inicio + timedelta(minutes=15)
    assert liberar.ejecutar() == 1
    assert esc.almacen.reservas[reserva_id].estado is EstadoReserva.LIBERADA
    # La máquina vuelve a estar disponible para quien llegue (el asistente sí llegó: si
    # no hubiera marcado entrada, el turno se habría caído y el laboratorio estaría
    # cerrado, I-17).
    turno_de_a1 = next(
        t for t in esc.almacen.turnos.values() if t.intervalo.contiene(en(dia(0), 9, 11))
    )
    turno_de_a1.registrar_entrada(turno_de_a1.intervalo.inicio)
    assert reservar(esc, inicio + timedelta(minutes=20), fin, solicitante_id="E2").reserva_id


# --- CU-16b Registrar llegada (lo que evita la liberación de 11a) ---------------------


def llegar(esc: Escenario, reserva_id: str, solicitante: str = "E1"):
    caso = RegistrarLlegada(esc.fabrica, esc.directorio, esc.reloj)
    return caso.ejecutar(RegistrarLlegadaComando(solicitante, reserva_id))


def test_cu16b_si_llega_a_tiempo_la_reserva_queda_en_uso_y_no_se_libera(esc):
    inicio, fin = franja(0, 9, 11)
    reserva_id = reservar(esc, inicio, fin).reserva_id

    esc.reloj.momento = inicio + timedelta(minutes=10)
    assert llegar(esc, reserva_id) is EstadoReserva.EN_USO

    esc.reloj.momento = inicio + timedelta(minutes=30)
    assert LiberarReservasNoPresentadas(esc.fabrica, esc.reloj).ejecutar() == 0
    assert esc.almacen.reservas[reserva_id].estado is EstadoReserva.EN_USO


@pytest.mark.parametrize("minutos", [-5, 15])
def test_cu16b_la_llegada_solo_se_registra_en_los_primeros_15_minutos(esc, minutos):
    inicio, fin = franja(0, 9, 11)
    reserva_id = reservar(esc, inicio, fin).reserva_id
    esc.reloj.momento = inicio + timedelta(minutes=minutos)
    with pytest.raises(TransicionInvalida):
        llegar(esc, reserva_id)
    assert esc.almacen.reservas[reserva_id].estado is EstadoReserva.ACTIVA


def test_cu16b_solo_quien_reservo_registra_su_llegada(esc):
    inicio, fin = franja(0, 9, 11)
    reserva_id = reservar(esc, inicio, fin).reserva_id
    esc.reloj.momento = inicio
    with pytest.raises(NoAutorizado):
        llegar(esc, reserva_id, solicitante="E2")
    assert esc.almacen.reservas[reserva_id].estado is EstadoReserva.ACTIVA


def test_cu16b_la_reserva_no_existe(esc):
    with pytest.raises(NoEncontrado):
        llegar(esc, "R-NO-EXISTE")


# --- I-17: si el asistente no llegó, el laboratorio no está abierto ---------------------


def test_i17_con_el_turno_caido_no_se_reserva_ni_se_muestra_abierto(esc):
    from compulab.aplicacion.consultas import Consultas

    turno = next(t for t in esc.almacen.turnos.values() if t.intervalo.contiene(en(dia(0), 9, 10)))
    esc.reloj.momento = turno.intervalo.inicio + timedelta(minutes=20)  # 8:20, nadie marcó
    inicio, fin = franja(0, 10, 11)
    with pytest.raises(LaboratorioCerrado):
        reservar(esc, inicio, fin)
    ocupacion = Consultas(esc.fabrica).ocupacion("LAB-1", dia(0), esc.reloj.ahora())
    assert all(not f.se_traslapa_con(turno.intervalo) for f in ocupacion.franjas_abiertas)

    turno.registrar_entrada(esc.reloj.ahora())  # llegó tarde: el laboratorio vuelve a abrir
    assert reservar(esc, inicio, fin).reserva_id
