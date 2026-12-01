"""Pruebas de aplicación de reglas operativas, cierres automáticos e invariantes.

Cubre ventana de entrada/salida, asistencias traslapadas, cambios de turno,
cancelaciones, salidas olvidadas, validación de límites numéricos, avisos
persistentes, historial de máquinas y de topes, cierre de semestre,
laboratorios declarados, cancelación de reservas e invariantes de constructores.
"""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from compulab.api.app import crear_app
from compulab.api.composicion import construir_contenedor
from compulab.aplicacion.casos_uso.asignar_turno import AsignarTurno, AsignarTurnoComando
from compulab.aplicacion.casos_uso.baja_asistente import BajaAsistente, BajaAsistenteComando
from compulab.aplicacion.casos_uso.cambiar_estado_maquina import (
    CambiarEstadoMaquina,
    CambiarEstadoMaquinaComando,
)
from compulab.aplicacion.casos_uso.cancelar_reserva import CancelarReserva, CancelarReservaComando
from compulab.aplicacion.casos_uso.cancelar_turno import CancelarTurno, CancelarTurnoComando
from compulab.aplicacion.casos_uso.cerrar_mes import CerrarMes, CerrarMesComando
from compulab.aplicacion.casos_uso.cerrar_semestre import CerrarSemestre, CerrarSemestreComando
from compulab.aplicacion.casos_uso.corregir_tope import CorregirTope, CorregirTopeComando
from compulab.aplicacion.casos_uso.marcar_asistencia import (
    CerrarTurnosNoCubiertos,
    MarcarAsistenciaComando,
    MarcarEntrada,
    MarcarSalida,
)
from compulab.aplicacion.casos_uso.ofertar_turno import (
    OfrecerTurno,
    OfrecerTurnoComando,
    TomarOferta,
    TomarOfertaComando,
    VencerOfertas,
)
from compulab.aplicacion.casos_uso.reservar_maquina import ReservarMaquina, ReservarMaquinaComando
from compulab.aplicacion.casos_uso.resolver_cambio_turno import (
    ResolverCambioTurno,
    ResolverCambioTurnoComando,
)
from compulab.aplicacion.consultas import Consultas
from compulab.dominio.comun.dinero import Dinero
from compulab.dominio.comun.errores import (
    AsistenciaTraslapada,
    AsistenteInactivo,
    DatoInvalido,
    EnElPasado,
    FueraDeVentanaDeMarca,
    TransicionInvalida,
)
from compulab.dominio.horario.asistente import Asistente, Categoria, EstadoAsistente
from compulab.dominio.horario.disponibilidad import BloqueDisponible, DiaSemana, Disponibilidad
from compulab.dominio.horario.oferta import EstadoOferta, OfertaDeTurno
from compulab.dominio.horario.turno import EstadoTurno, Turno
from compulab.dominio.pagos.asistencia import Asistencia
from compulab.dominio.pagos.tarifario import Tarifario
from compulab.dominio.reclutamiento.convocatoria import Convocatoria
from compulab.dominio.reclutamiento.postulacion import Entrevista
from compulab.dominio.reservas.reserva import EstadoReserva, Reserva
from tests.dobles import SOPORTE, Escenario, ExportadorEspia, asistente, dia, en, tarifario

# --- Ventana de entrada y salida ----------------------------------------------


def test_no_se_puede_marcar_entrada_horas_antes_ni_salida_horas_despues():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    turno = esc.con_turno(en(dia(0), 18, 20), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)

    # 11 horas antes -> rechazado
    esc.reloj.momento = datetime.combine(dia(0), time(7, 0))
    with pytest.raises(FueraDeVentanaDeMarca):
        MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
            MarcarAsistenciaComando("A1", turno.id)
        )

    # 15 minutos antes -> permitido
    esc.reloj.momento = datetime.combine(dia(0), time(17, 45))
    MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", turno.id)
    )

    # 3 horas después del fin -> rechazado
    esc.reloj.momento = datetime.combine(dia(0), time(23, 0))
    with pytest.raises(FueraDeVentanaDeMarca):
        MarcarSalida(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
            MarcarAsistenciaComando("A1", turno.id)
        )

    # Dentro del margen (fin + 10 min) -> permitido
    esc.reloj.momento = datetime.combine(dia(0), time(20, 10))
    asis = MarcarSalida(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", turno.id)
    )
    assert asis.minutos_trabajados == 145


def test_entrada_en_otro_dia_falla():
    t = Turno("T-1", "LAB-1", "A1", en(dia(0), 8, 10), EstadoTurno.CONFIRMADO, "CL1")
    with pytest.raises(TransicionInvalida):
        t.registrar_entrada(datetime.combine(dia(1), time(8, 0)))


# --- Asistencias traslapadas --------------------------------------------------


def test_impide_dos_entradas_abiertas_simultaneas():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    t1 = esc.con_turno(en(dia(0), 8, 11), laboratorio_id="LAB-1", asistente_id="A1")
    t2 = esc.con_turno(en(dia(0), 11, 13), laboratorio_id="LAB-2", asistente_id="A1")

    esc.reloj.momento = datetime.combine(dia(0), time(8, 0))
    MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", t1.id)
    )

    # A las 10:50 entra en ventana de t2, pero t1 sigue abierto -> AsistenciaTraslapada
    esc.reloj.momento = datetime.combine(dia(0), time(10, 50))
    with pytest.raises(AsistenciaTraslapada):
        MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
            MarcarAsistenciaComando("A1", t2.id)
        )


# --- Cambios de turno después de iniciado y candidato inactivo ----------------


def test_no_aprobar_cambio_si_turno_ya_empezo_o_tiene_entrada_y_vence_tomada():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_asistente(asistente("E2", tope=10))
    esc.con_turno(en(dia(1), 8, 10), asistente_id="E2")  # trabaja en LAB-1 (I-19)
    turno = esc.con_turno(en(dia(0), 8, 11), asistente_id="A1")

    oferta = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", turno.id)
    )
    TomarOferta(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        TomarOfertaComando("E2", oferta.id)
    )

    # Llega la hora del turno y A1 marca entrada
    esc.reloj.momento = datetime.combine(dia(0), time(8, 0))
    MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", turno.id)
    )

    # A las 09:30 el coordinador intenta aprobar -> falla por EnElPasado (TurnoDebeSerFuturo)
    esc.reloj.momento = datetime.combine(dia(0), time(9, 30))
    with pytest.raises(EnElPasado):
        ResolverCambioTurno(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
            ResolverCambioTurnoComando("CL1", oferta.id, True)
        )

    # También Turno.reasignar directo falla si tiene entrada_real
    with pytest.raises(TransicionInvalida):
        esc.almacen.turnos[turno.id].reasignar("E2")

    # Y la tarea periódica vence la oferta TOMADA al iniciar el turno
    assert VencerOfertas(esc.fabrica, esc.reloj, esc.notificador).ejecutar() == 1
    assert esc.almacen.ofertas[oferta.id].estado is EstadoOferta.VENCIDA


def test_aprobar_cambio_rechaza_candidato_inactivo():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_asistente(asistente("E2", tope=10))
    esc.con_turno(en(dia(1), 8, 10), asistente_id="E2")
    turno = esc.con_turno(en(dia(0), 8, 10), asistente_id="A1")

    oferta = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", turno.id)
    )
    TomarOferta(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        TomarOfertaComando("E2", oferta.id)
    )
    # E2 queda inactivo directamente en almacén antes de aprobar
    esc.almacen.asistentes["E2"].dar_de_baja()

    with pytest.raises(AsistenteInactivo):
        ResolverCambioTurno(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
            ResolverCambioTurnoComando("CL1", oferta.id, True)
        )


# --- Cancelación de turno y vencimiento de pendientes -------------------------


def test_coordinador_cancela_turno_y_pendiente_vencido_pasa_a_no_cubierto():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    pend = esc.con_turno(
        en(dia(0), 8, 10), asistente_id="A1", estado=EstadoTurno.PENDIENTE_ACEPTACION
    )
    conf = esc.con_turno(en(dia(1), 8, 10), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)
    esc.almacen.reservas["R-1"] = Reserva(
        "R-1", "E1", "M-LAB-1-1", en(dia(1), 8, 9), EstadoReserva.ACTIVA
    )

    # Coordinador cancela el turno confirmado futuro
    res = CancelarTurno(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        CancelarTurnoComando("CL1", conf.id)
    )
    assert res.reservas_canceladas == 1
    assert esc.almacen.turnos[conf.id].estado is EstadoTurno.CANCELADO
    assert esc.almacen.reservas["R-1"].estado is EstadoReserva.CANCELADA

    # El pendiente llega a su inicio sin respuesta -> pasa a NO_CUBIERTO y avisa
    esc.reloj.momento = datetime.combine(dia(0), time(8, 0))
    cerrados = CerrarTurnosNoCubiertos(
        esc.fabrica, esc.directorio, esc.reloj, esc.notificador
    ).ejecutar()
    assert cerrados == 1
    assert esc.almacen.turnos[pend.id].estado is EstadoTurno.NO_CUBIERTO
    sin_cubrir = Consultas(esc.fabrica).turnos_sin_cubrir(
        SOPORTE, "LAB-1", en(dia(0), 8, 10).semana
    )
    assert any(t.id == pend.id for t in sin_cubrir)


# --- Salida olvidada ----------------------------------------------------------


def test_salida_olvidada_cierra_asistencia_y_avisa():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    turno = esc.con_turno(en(dia(0), 8, 10), asistente_id="A1", estado=EstadoTurno.CONFIRMADO)

    esc.reloj.momento = datetime.combine(dia(0), time(8, 5))
    MarcarEntrada(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        MarcarAsistenciaComando("A1", turno.id)
    )

    # Pasa fin + 15 min sin marcar salida
    esc.reloj.momento = datetime.combine(dia(0), time(10, 20))
    CerrarTurnosNoCubiertos(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar()

    assert esc.almacen.turnos[turno.id].estado is EstadoTurno.CUBIERTO
    asistencias = list(esc.almacen.asistencias.values())
    assert len(asistencias) == 1
    assert asistencias[0].minutos_trabajados == 115
    assert any(dest == "A1" for dest, _, _ in esc.notificador.enviados)
    assert any(dest == "CL1" for dest, _, _ in esc.notificador.enviados)


# --- Precisiones y límites alineados entre dominio y BD -----------------------


def test_rechaza_topes_y_tarifas_fuera_de_precision_o_rango():
    a = asistente("A1", tope=10)
    with pytest.raises(DatoInvalido):
        a.corregir_tope(Decimal("0.001"))
    with pytest.raises(DatoInvalido):
        a.corregir_tope(Decimal("12.345"))

    tarifas_ok = {Categoria.A: Dinero(Decimal(2500)), Categoria.B: Dinero(Decimal(3000))}
    with pytest.raises(DatoInvalido):
        Tarifario("T1", date(2026, 1, 1), None, tarifas_ok, Decimal(1000))
    with pytest.raises(DatoInvalido):
        Tarifario(
            "T2",
            date(2026, 1, 1),
            None,
            {Categoria.A: Dinero(Decimal("1000000000000")), Categoria.B: Dinero(Decimal(3000))},
            Decimal(50),
        )


# --- Avisos persistentes y descarga CSV por el puerto -------------------------


def test_avisos_persisten_en_almacen_entre_contenedores(tmp_path):
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_tarifario(tarifario())
    # Contenedor 1 genera un aviso persistente
    c1 = construir_contenedor(esc.fabrica, esc.reloj, tmp_path, esc.directorio)
    app1 = TestClient(crear_app(c1, liberar_en_segundo_plano=False))
    app1.post(
        "/api/turnos",
        json={
            "laboratorio_id": "LAB-1",
            "asistente_id": "A1",
            "dia": dia(5).isoformat(),  # sábado (fuera de disponibilidad) -> aviso a A1
            "hora_inicio": "08:00",
            "hora_fin": "10:00",
        },
        headers={"X-Usuario-Id": "CL1"},
    )

    # Simulamos un reinicio completo del proceso (nuevo Contenedor sobre el mismo almacén)
    c2 = construir_contenedor(esc.fabrica, esc.reloj, tmp_path, esc.directorio)
    app2 = TestClient(crear_app(c2, liberar_en_segundo_plano=False))
    yo = app2.get("/api/yo", headers={"X-Usuario-Id": "A1"}).json()
    assert len(yo["avisos"]) >= 1


# --- Reporte de uso histórico de máquinas -------------------------------------


def test_reporte_recuerda_maquinas_que_estuvieron_fuera_de_servicio():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_turno(en(dia(0), 8, 12), asistente_id="A1")
    caso = CambiarEstadoMaquina(esc.fabrica, esc.directorio, esc.reloj, esc.notificador)

    # Lunes 09:00 se daña M-LAB-1-1; lunes 11:00 se repara.
    esc.reloj.momento = datetime.combine(dia(0), time(9, 0))
    caso.ejecutar(CambiarEstadoMaquinaComando("A1", "M-LAB-1-1", en_servicio=False))
    esc.reloj.momento = datetime.combine(dia(0), time(11, 0))
    caso.ejecutar(CambiarEstadoMaquinaComando("A1", "M-LAB-1-1", en_servicio=True))

    # Aunque hoy M-LAB-1-1 está EN_SERVICIO, el reporte de esa semana la cuenta fuera 2 h
    reporte = Consultas(esc.fabrica).reporte_uso_maquinas(
        SOPORTE, "LAB-1", en(dia(0), 8, 10).semana
    )
    m1 = next(m for m in reporte.maquinas if m.maquina.id == "M-LAB-1-1")
    assert m1.maquina.en_servicio is True
    assert m1.estuvo_fuera_de_servicio is True
    assert m1.minutos_fuera_de_servicio == 120


# --- Historial de topes no altera semanas ya trabajadas -----------------------


def test_bajar_tope_al_final_del_mes_no_recorta_semanas_pasadas():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_tarifario(tarifario())
    # Trabajó 10 h en la semana del 2 de noviembre
    t = en(date(2026, 11, 2), 8, 18)
    esc.almacen.asistencias["AS-1"] = Asistencia("AS-1", "T-1", "A1", t.inicio, t.inicio, t.fin)

    # El 30 de noviembre Becas baja el tope a 5 h
    esc.reloj.momento = datetime(2026, 11, 30, 10, 0)
    CorregirTope(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        CorregirTopeComando("SOP", "A1", Decimal(5))
    )

    # Al cerrar noviembre el 1 de diciembre, la semana del 2/11 conserva su tope de 10 h
    esc.reloj.momento = datetime(2026, 12, 1, 8, 0)
    res = CerrarMes(
        esc.fabrica, esc.directorio, esc.reloj, esc.notificador, ExportadorEspia()
    ).ejecutar(CerrarMesComando("SOP", 2026, 11))
    li = res.cierre.liquidaciones[0]
    assert li.horas_base == Decimal("10.00")
    assert li.horas_no_pagadas == Decimal("0.00")


# --- Cierre de semestre, laboratorios, reservas, constructores y ofertas ------


def test_cerrar_semestre_desactiva_asistentes_del_semestre():
    esc = Escenario()
    disp = Disponibilidad([BloqueDisponible(DiaSemana.LUNES, time(8, 0), time(12, 0))])
    esc.con_asistente(Asistente("A1", "Ana", Categoria.A, Decimal(10), disp, semestre="2026-II"))
    esc.con_turno(en(dia(0), 8, 10), asistente_id="A1")

    res = CerrarSemestre(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        CerrarSemestreComando("SOP", "2026-II")
    )
    assert res.asistentes_finalizados == 1
    assert res.turnos_liberados == 1
    assert esc.almacen.asistentes["A1"].estado is EstadoAsistente.FINALIZADO


def test_laboratorio_no_declarado_queda_pendiente():
    esc = Escenario()
    disp = Disponibilidad([BloqueDisponible(DiaSemana.LUNES, time(8, 0), time(12, 0))])
    esc.con_asistente(
        Asistente("A1", "Ana", Categoria.A, Decimal(10), disp, laboratorios_ids=("LAB-1",))
    )
    res = AsignarTurno(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        AsignarTurnoComando("SOP", "LAB-2", "A1", dia(0), time(8, 0), time(10, 0))
    )
    assert res.estado is EstadoTurno.PENDIENTE_ACEPTACION


def test_estudiante_cancela_reserva_y_puede_reservar_otra():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_turno(en(dia(0), 8, 12), asistente_id="A1")
    reservar = ReservarMaquina(esc.fabrica, esc.directorio, esc.reloj)
    r1 = reservar.ejecutar(
        ReservarMaquinaComando("E1", "M-LAB-1-1", en(dia(0), 8, 9).inicio, en(dia(0), 8, 9).fin)
    )
    CancelarReserva(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        CancelarReservaComando("E1", r1.reserva_id)
    )
    r2 = reservar.ejecutar(
        ReservarMaquinaComando("E1", "M-LAB-1-2", en(dia(0), 9, 10).inicio, en(dia(0), 9, 10).fin)
    )
    assert r2.estado is EstadoReserva.ACTIVA


def test_constructores_rechazan_estados_invalidos():
    with pytest.raises(DatoInvalido):
        Turno("T1", "LAB-1", "A1", en(dia(0), 8, 10), EstadoTurno.CUBIERTO, "CL1")
    with pytest.raises(DatoInvalido):
        Turno(
            "T2",
            "LAB-1",
            "A1",
            en(dia(0), 8, 10),
            EstadoTurno.PENDIENTE_ACEPTACION,
            "CL1",
            datetime(1999, 1, 1, 8, 0),
        )
    with pytest.raises(DatoInvalido):
        Turno("T3", "LAB-1", "A1", en(dia(0), 8, 10), EstadoTurno.CONFIRMADO, "CL1", "ayer")  # type: ignore[arg-type]
    with pytest.raises(DatoInvalido):
        OfertaDeTurno("OF1", "T1", "LAB-1", "A1", en(dia(0), 8, 10).inicio, EstadoOferta.TOMADA)
    with pytest.raises(DatoInvalido):
        OfertaDeTurno("OF2", "T1", "LAB-1", "A1", "mañana")  # type: ignore[arg-type]
    with pytest.raises(DatoInvalido):
        Entrevista("SOP", 42, "ok")  # type: ignore[arg-type]
    with pytest.raises(DatoInvalido):
        Convocatoria("C1", "2027-I", "2026-11-01", "2026-11-30")  # type: ignore[arg-type]


def test_renuncia_retira_ofertas_propias_y_libera_las_tomadas():
    esc = Escenario()
    esc.con_asistente(asistente("A1", tope=10))
    esc.con_asistente(asistente("E2", tope=10))
    t1 = esc.con_turno(en(dia(0), 8, 10), asistente_id="A1")
    t2 = esc.con_turno(en(dia(1), 8, 10), asistente_id="E2")

    of_a1 = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("A1", t1.id)
    )
    of_e2 = OfrecerTurno(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        OfrecerTurnoComando("E2", t2.id)
    )
    TomarOferta(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        TomarOfertaComando("A1", of_e2.id)
    )

    BajaAsistente(esc.fabrica, esc.directorio, esc.reloj, esc.notificador).ejecutar(
        BajaAsistenteComando("A1", "A1", es_renuncia=True)
    )
    assert esc.almacen.ofertas[of_a1.id].estado is EstadoOferta.RETIRADA
    assert esc.almacen.ofertas[of_e2.id].estado is EstadoOferta.PUBLICADA
    assert esc.almacen.ofertas[of_e2.id].candidato_id is None
