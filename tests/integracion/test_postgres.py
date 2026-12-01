"""Los repositorios PostgreSQL guardan y leen lo mismo que el dominio espera, y
las restricciones de la base protegen las invariantes aunque se salte el dominio."""

from datetime import date, datetime, time, timedelta

import psycopg
import pytest

from compulab.aplicacion.casos_uso.asignar_turno import AsignarTurno, AsignarTurnoComando
from compulab.aplicacion.casos_uso.cerrar_mes import CerrarMes, CerrarMesComando
from compulab.aplicacion.casos_uso.reservar_maquina import ReservarMaquina, ReservarMaquinaComando
from compulab.dominio.comun.errores import (
    LaboratorioYaCubierto,
    MaquinaOcupada,
    MesYaCerrado,
    TraslapeDeTurno,
)
from compulab.dominio.comun.tiempo import IntervaloTiempo, Mes
from compulab.dominio.horario.turno import EstadoTurno, Turno
from compulab.dominio.reservas.reserva import Reserva
from compulab.infraestructura.datos_demo import cargar_datos_demo, usuarios_demo
from compulab.infraestructura.servicios import DirectorioEnMemoria
from tests.dobles import ExportadorEspia, NotificadorEspia, RelojFijo

pytestmark = pytest.mark.integracion

HOY = date(2026, 11, 13)  # viernes
AHORA = datetime(2026, 11, 13, 7, 0)
LUNES = date(2026, 11, 16)


@pytest.fixture
def con_demo(fabrica):
    with fabrica() as uow:
        assert cargar_datos_demo(uow, HOY)
        uow.confirmar()
    return fabrica


def test_los_datos_se_leen_como_objetos_del_dominio(con_demo):
    with con_demo() as uow:
        asistente = uow.asistentes.obtener("A-02", bloquear=True)
        assert asistente is not None
        assert asistente.declaro_disponible(IntervaloTiempo.en_dia(LUNES, time(13), time(15)))
        assert len(uow.maquinas.del_laboratorio("LAB-1")) == 8
        assert len(uow.tarifarios.todos()) == 1


def test_caso_de_uso_asignar_turno_de_punta_a_punta(con_demo):
    caso = AsignarTurno(
        con_demo, DirectorioEnMemoria(usuarios_demo()), RelojFijo(AHORA), NotificadorEspia()
    )
    resultado = caso.ejecutar(
        AsignarTurnoComando("CL-1", "LAB-1", "A-05", date(2026, 11, 20), time(15), time(17))
    )
    with con_demo() as uow:
        assert uow.turnos.obtener(resultado.turno_id).estado is EstadoTurno.CONFIRMADO


def test_restriccion_de_traslape_aunque_se_salte_el_dominio(con_demo):
    with con_demo() as uow, pytest.raises(TraslapeDeTurno):
        uow.turnos.agregar(
            Turno(
                "T-X", "LAB-4", "A-02",
                IntervaloTiempo.en_dia(LUNES, time(14), time(16)),
                EstadoTurno.CONFIRMADO, "SOP-1",
            )
        )  # fmt: skip


def test_restriccion_de_un_responsable_por_laboratorio(con_demo):
    with con_demo() as uow, pytest.raises(LaboratorioYaCubierto):
        uow.turnos.agregar(
            Turno(
                "T-X", "LAB-1", "A-05",
                IntervaloTiempo.en_dia(LUNES, time(9), time(10)),
                EstadoTurno.CONFIRMADO, "SOP-1",
            )
        )  # fmt: skip


def test_reservar_y_restriccion_de_maquina_ocupada(con_demo):
    caso = ReservarMaquina(con_demo, DirectorioEnMemoria(usuarios_demo()), RelojFijo(AHORA))
    inicio, fin = datetime(2026, 11, 16, 9, 0), datetime(2026, 11, 16, 10, 30)
    caso.ejecutar(ReservarMaquinaComando("E-01", "M-L1-01", inicio, fin))
    with con_demo() as uow, pytest.raises(MaquinaOcupada):
        uow.reservas.agregar(Reserva("R-X", "E-02", "M-L1-01", IntervaloTiempo(inicio, fin)))


def test_cerrar_mes_y_el_cierre_es_inmutable_en_la_base(con_demo):
    caso = CerrarMes(
        con_demo,
        DirectorioEnMemoria(usuarios_demo()),
        RelojFijo(AHORA),
        NotificadorEspia(),
        ExportadorEspia(),
    )
    cierre = caso.ejecutar(CerrarMesComando("SOP-1", 2026, 10)).cierre
    with con_demo() as uow:
        guardado = uow.cierres.obtener(Mes(2026, 10))
        assert guardado is not None
        assert guardado.total == cierre.total
        assert {li.asistente_id for li in guardado.liquidaciones} == {
            "A-01",
            "A-02",
            "A-03",
            "A-05",
        }
    with pytest.raises(MesYaCerrado):
        caso.ejecutar(CerrarMesComando("SOP-1", 2026, 10))
    with con_demo() as uow, pytest.raises(psycopg.errors.IntegrityConstraintViolation):
        uow.cierres._c.execute("UPDATE liquidacion SET monto = 0")  # el trigger lo impide
    with con_demo() as uow, pytest.raises(psycopg.errors.IntegrityConstraintViolation):
        uow.cierres._c.execute(  # tampoco se le agrega una liquidación después de cerrado
            "INSERT INTO liquidacion VALUES (2026, 10, 'A-04', 'Tardía', 'A', 60, 0, 0, 1000)"
        )
    with con_demo() as uow, pytest.raises(psycopg.errors.IntegrityConstraintViolation):
        uow.cierres._c.execute("TRUNCATE liquidacion, cierre_mensual")


def test_lo_no_confirmado_se_revierte(con_demo):
    with con_demo() as uow:
        uow.turnos.actualizar(
            Turno(
                "TS-PENDIENTE", "LAB-3", "A-01",
                IntervaloTiempo.en_dia(date(2026, 11, 21), time(11), time(12)),
                EstadoTurno.RECHAZADO, "CL-3",
            )
        )  # fmt: skip
        # sin confirmar()
    with con_demo() as uow:
        assert uow.turnos.obtener("TS-PENDIENTE").estado is EstadoTurno.PENDIENTE_ACEPTACION


def test_consulta_de_turnos_caidos_respeta_los_15_minutos(con_demo):
    inicio = datetime(2026, 11, 12, 5, 0)  # madrugada: no choca con la demo
    with con_demo() as uow:
        uow.turnos.agregar(
            Turno(
                "T-CAIDO", "LAB-1", "A-02",
                IntervaloTiempo(inicio, inicio + timedelta(hours=1)),
                EstadoTurno.CONFIRMADO, "CL-1",
            )
        )  # fmt: skip
        uow.confirmar()
    with con_demo() as uow:
        assert "T-CAIDO" not in {t.id for t in uow.turnos.caidos(inicio + timedelta(minutes=14))}
        assert "T-CAIDO" in {t.id for t in uow.turnos.caidos(inicio + timedelta(minutes=15))}


def test_la_marca_de_entrada_se_guarda_al_agregar_el_turno(con_demo):
    with con_demo() as uow:
        cubiertos = [
            t for t in uow.turnos.del_laboratorio_en(
                "LAB-1", IntervaloTiempo.en_dia(date(2026, 11, 10), time(0), time(23))
            )
            if t.estado is EstadoTurno.CUBIERTO
        ]  # fmt: skip
        assert cubiertos
        assert all(t.entrada_real is not None for t in cubiertos)


def test_tarifas_nuevas_cierran_el_tarifario_abierto_de_la_demo(con_demo):
    """CU-20 en PostgreSQL: la restricción EXCLUDE acepta el cambio y el id no choca."""
    from decimal import Decimal

    from compulab.aplicacion.casos_uso.configurar_tarifario import (
        ConfigurarTarifario,
        ConfigurarTarifarioComando,
    )

    caso = ConfigurarTarifario(con_demo, DirectorioEnMemoria(usuarios_demo()))
    nuevo = caso.ejecutar(
        ConfigurarTarifarioComando(
            "SOP-1", date(2027, 1, 1), None, Decimal(2800), Decimal(3300), Decimal(60)
        )
    )
    with con_demo() as uow:
        vigencias = {t.id: t.vigente_hasta for t in uow.tarifarios.todos()}
    assert vigencias == {"TAR-DEMO": date(2026, 12, 31), nuevo.id: None}


def test_restriccion_asistencia_sin_traslape_del_asistente(con_demo):
    """La restricción EXCLUDE en PostgreSQL impide dos asistencias simultáneas."""
    from compulab.dominio.comun.errores import AsistenciaTraslapada
    from compulab.dominio.pagos.asistencia import Asistencia

    dia_prueba = date(2026, 11, 22)  # domingo: sin turnos en demo
    t1 = Turno(
        "T-ASIS-1", "LAB-1", "A-01",
        IntervaloTiempo.en_dia(dia_prueba, time(8), time(10)),
        EstadoTurno.CUBIERTO, "CL-1", datetime.combine(dia_prueba, time(8)),
    )  # fmt: skip
    t2 = Turno(
        "T-ASIS-2", "LAB-2", "A-01",
        IntervaloTiempo.en_dia(dia_prueba, time(10), time(12)),
        EstadoTurno.CUBIERTO, "SOP-1", datetime.combine(dia_prueba, time(10)),
    )  # fmt: skip
    with con_demo() as uow:
        uow.turnos.agregar(t1)
        uow.turnos.agregar(t2)
        uow.asistencias.agregar(
            Asistencia(
                "AS-C2-1", t1.id, "A-01", t1.intervalo.inicio,
                datetime.combine(dia_prueba, time(8)), datetime.combine(dia_prueba, time(10)),
            )
        )  # fmt: skip
        uow.confirmar()

    with pytest.raises(AsistenciaTraslapada), con_demo() as uow:
        uow.asistencias.agregar(
            Asistencia(
                "AS-C2-2", t2.id, "A-01", t2.intervalo.inicio,
                datetime.combine(dia_prueba, time(9)), datetime.combine(dia_prueba, time(11)),
            )
        )  # fmt: skip


def test_reservas_concurrentes_del_mismo_estudiante_solo_crean_una(con_demo):
    """El advisory lock por estudiante impide dos reservas activas a la vez."""
    import threading

    from compulab.aplicacion.casos_uso.reservar_maquina import (
        ReservarMaquina,
        ReservarMaquinaComando,
    )
    from compulab.dominio.comun.errores import ReservaActivaExistente

    lunes = date(2026, 11, 16)
    caso = ReservarMaquina(
        con_demo, DirectorioEnMemoria(usuarios_demo()), RelojFijo(datetime(2026, 11, 13, 9, 0))
    )
    barrera = threading.Barrier(2)
    resultados: list[str] = []

    def intentar(maquina_id: str, hora_inicio: int) -> None:
        barrera.wait()
        try:
            caso.ejecutar(
                ReservarMaquinaComando(
                    "E-01",
                    maquina_id,
                    datetime.combine(lunes, time(hora_inicio)),
                    datetime.combine(lunes, time(hora_inicio + 1)),
                )
            )
            resultados.append("OK")
        except ReservaActivaExistente:
            resultados.append("BLOQUEADA")

    h1 = threading.Thread(target=intentar, args=("M-L1-01", 8))
    h2 = threading.Thread(target=intentar, args=("M-L1-02", 9))
    h1.start()
    h2.start()
    h1.join()
    h2.join()
    assert sorted(resultados) == ["BLOQUEADA", "OK"]


def test_tomar_oferta_concurrente_solo_gana_el_primero(con_demo):
    """Dos asistentes tomando la misma oferta a la vez; solo uno gana."""
    import threading

    from compulab.aplicacion.casos_uso.ofertar_turno import (
        OfrecerTurno,
        OfrecerTurnoComando,
        TomarOferta,
        TomarOfertaComando,
    )
    from compulab.dominio.comun.errores import OfertaYaTomada

    reloj = RelojFijo(datetime(2026, 11, 13, 9, 0))
    directorio = DirectorioEnMemoria(usuarios_demo())
    notificador = NotificadorEspia()

    with con_demo() as uow:
        turno_a1 = next(
            t
            for t in uow.turnos.del_laboratorio_en(
                "LAB-1", IntervaloTiempo.en_dia(date(2026, 11, 16), time(0), time(23))
            )
            if t.asistente_id == "A-01"
        )
    oferta = OfrecerTurno(con_demo, directorio, reloj).ejecutar(
        OfrecerTurnoComando("A-01", turno_a1.id)
    )

    tomar = TomarOferta(con_demo, directorio, reloj, notificador)
    barrera = threading.Barrier(2)
    resultados: list[str] = []

    def intentar(asistente_id: str) -> None:
        barrera.wait()
        try:
            tomar.ejecutar(TomarOfertaComando(asistente_id, oferta.id))
            resultados.append("OK")
        except OfertaYaTomada:
            resultados.append("RECHAZADA")

    h1 = threading.Thread(target=intentar, args=("A-02",))
    h2 = threading.Thread(target=intentar, args=("A-03",))
    h1.start()
    h2.start()
    h1.join()
    h2.join()
    assert sorted(resultados) == ["OK", "RECHAZADA"]
