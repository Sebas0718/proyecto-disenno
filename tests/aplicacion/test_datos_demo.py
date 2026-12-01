"""Los datos de demostración son coherentes con las tareas periódicas.

Al arrancar la demo corre la tarea de CU-13 (turnos sin entrada). Si los turnos
pasados que sí se trabajaron no tuvieran su marca de entrada, la tarea los marcaría
NO_CUBIERTO y llenaría de avisos falsos a los coordinadores.
"""

from datetime import date, datetime, time

from compulab.aplicacion.casos_uso.marcar_asistencia import CerrarTurnosNoCubiertos
from compulab.dominio.horario.turno import EstadoTurno
from compulab.infraestructura.datos_demo import cargar_datos_demo, usuarios_demo
from compulab.infraestructura.memoria.unidad_de_trabajo import (
    AlmacenEnMemoria,
    fabrica_en_memoria,
)
from compulab.infraestructura.servicios import DirectorioEnMemoria
from tests.dobles import NotificadorEspia, RelojFijo

HOY = date(2026, 11, 30)  # lunes


def _demo() -> tuple[AlmacenEnMemoria, object]:
    almacen = AlmacenEnMemoria()
    fabrica = fabrica_en_memoria(almacen)
    with fabrica() as uow:
        assert cargar_datos_demo(uow, HOY)
        uow.confirmar()
    return almacen, fabrica


def test_los_turnos_pasados_trabajados_quedan_cubiertos_con_su_entrada():
    almacen, _ = _demo()
    pasados = [t for t in almacen.turnos.values() if t.intervalo.fin.date() < HOY]
    no_cubiertos = [t for t in pasados if t.estado is EstadoTurno.NO_CUBIERTO]
    assert len(no_cubiertos) == 1  # Pablo, el último viernes del mes anterior
    assert all(
        t.estado is EstadoTurno.CUBIERTO and t.entrada_real is not None
        for t in pasados
        if t not in no_cubiertos
    )


def test_al_arrancar_la_tarea_periodica_no_genera_avisos_falsos():
    _, fabrica = _demo()
    notificador = NotificadorEspia()
    reloj = RelojFijo(datetime.combine(HOY, time(7, 0)))  # antes del primer turno de hoy
    tarea = CerrarTurnosNoCubiertos(
        fabrica, DirectorioEnMemoria(usuarios_demo()), reloj, notificador
    )
    assert tarea.ejecutar() == 0
    assert notificador.enviados == []


def test_al_arrancar_en_la_tarde_tampoco_genera_avisos_falsos_ni_cierra_turno_en_curso():
    almacen = AlmacenEnMemoria()
    fabrica = fabrica_en_memoria(almacen)
    tarde = datetime.combine(HOY, time(16, 0))
    with fabrica() as uow:
        assert cargar_datos_demo(uow, tarde)
        uow.confirmar()
    notificador = NotificadorEspia()
    tarea = CerrarTurnosNoCubiertos(
        fabrica, DirectorioEnMemoria(usuarios_demo()), RelojFijo(tarde), notificador
    )
    assert tarea.ejecutar() == 0
    assert notificador.enviados == []

    # En medio de un turno (14:00): el turno en curso tiene entrada y el lab sigue abierto.
    almacen2 = AlmacenEnMemoria()
    fabrica2 = fabrica_en_memoria(almacen2)
    en_curso = datetime.combine(HOY, time(14, 0))
    with fabrica2() as uow:
        assert cargar_datos_demo(uow, en_curso)
        uow.confirmar()
    turnos_hoy = [
        t
        for t in almacen2.turnos.values()
        if t.laboratorio_id == "LAB-1" and t.intervalo.inicio <= en_curso < t.intervalo.fin
    ]
    assert len(turnos_hoy) == 1
    assert turnos_hoy[0].abre_el_laboratorio(en_curso)
