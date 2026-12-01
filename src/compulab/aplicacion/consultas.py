"""Consultas de solo lectura para las pantallas.

Se separan de los casos de uso (que *cambian* el estado) siguiendo la idea de
CQRS en su versión más simple: los comandos pasan por las reglas del dominio,
las consultas solo leen. Nunca llaman a ``confirmar()``.

Los permisos de lectura también salen del enunciado: el coordinador de
soporte "ve lo de todos los laboratorios", cada coordinador "solo lo del suyo".
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from compulab.aplicacion.casos_uso.comun import existente
from compulab.aplicacion.puertos import FabricaDeUnidadDeTrabajo
from compulab.dominio.comun.aviso import Aviso
from compulab.dominio.comun.errores import NoAutorizado
from compulab.dominio.comun.tiempo import IntervaloTiempo, Mes, SemanaISO
from compulab.dominio.comun.usuario import Rol, Usuario
from compulab.dominio.horario.asistente import Asistente
from compulab.dominio.horario.oferta import OfertaDeTurno
from compulab.dominio.horario.turno import EstadoTurno, Turno
from compulab.dominio.pagos.cierre import CierreMensual
from compulab.dominio.pagos.tarifario import Tarifario
from compulab.dominio.reclutamiento.convocatoria import Convocatoria
from compulab.dominio.reclutamiento.postulacion import Postulacion
from compulab.dominio.reservas.laboratorio import (
    CambioDeEstadoMaquina,
    EstadoMaquina,
    Laboratorio,
    Maquina,
)
from compulab.dominio.reservas.reserva import EstadoReserva, Reserva


@dataclass(frozen=True, slots=True)
class UsoMaquina:
    maquina: Maquina
    minutos_reservados: int
    minutos_usados: int
    minutos_fuera_de_servicio: int = 0
    estuvo_fuera_de_servicio: bool = False


@dataclass(frozen=True, slots=True)
class ReporteUsoLaboratorio:
    laboratorio: Laboratorio
    semana: SemanaISO
    en_servicio: int
    fuera_de_servicio: int
    maquinas: tuple[UsoMaquina, ...]


def _minutos_fuera_de_servicio_en(
    maquina: Maquina,
    cambios: list[CambioDeEstadoMaquina],
    periodo: IntervaloTiempo,
) -> tuple[int, bool]:
    """Minutos y bandera de si la máquina estuvo fuera de servicio en ``periodo``."""
    propios = sorted((c for c in cambios if c.maquina_id == maquina.id), key=lambda c: c.en)
    if not propios:
        if not maquina.en_servicio:
            return periodo.minutos, True
        return 0, False

    estado = EstadoMaquina.EN_SERVICIO
    for c in propios:
        if c.en <= periodo.inicio:
            estado = c.estado
        else:
            break

    cursor = periodo.inicio
    segundos = 0.0
    estuvo_fuera = estado is EstadoMaquina.FUERA_DE_SERVICIO
    for c in propios:
        if c.en <= periodo.inicio:
            continue
        if c.en >= periodo.fin:
            break
        if estado is EstadoMaquina.FUERA_DE_SERVICIO:
            segundos += (c.en - cursor).total_seconds()
        estado = c.estado
        if estado is EstadoMaquina.FUERA_DE_SERVICIO:
            estuvo_fuera = True
        cursor = c.en

    if estado is EstadoMaquina.FUERA_DE_SERVICIO:
        segundos += (periodo.fin - cursor).total_seconds()
    return int(segundos // 60), estuvo_fuera


@dataclass(frozen=True, slots=True)
class CargaSemanal:
    asistente: Asistente
    minutos_asignados: int


@dataclass(frozen=True, slots=True)
class OcupacionMaquina:
    maquina: Maquina
    reservas: tuple[Reserva, ...]


@dataclass(frozen=True, slots=True)
class OcupacionDelDia:
    laboratorio: Laboratorio
    franjas_abiertas: tuple[IntervaloTiempo, ...]
    maquinas: tuple[OcupacionMaquina, ...]


def _dias(desde: date, cantidad: int = 1) -> IntervaloTiempo:
    """Desde ``desde`` a las 00:00 y por ``cantidad`` días completos."""
    inicio = datetime.combine(desde, time.min)
    return IntervaloTiempo(inicio, inicio + timedelta(days=cantidad))


def _exigir_soporte(solicitante: Usuario) -> None:
    if not solicitante.puede_cerrar_mes():
        raise NoAutorizado("Solo la Coordinación de Soporte consulta los cierres de mes.")


def _por_inicio(reserva: Reserva) -> datetime:
    return reserva.intervalo.inicio


def _por_codigo(maquina: Maquina) -> str:
    return maquina.codigo


class Consultas:
    def __init__(self, fabrica_uow: FabricaDeUnidadDeTrabajo) -> None:
        self._fabrica_uow = fabrica_uow

    def laboratorios(self) -> list[Laboratorio]:
        with self._fabrica_uow() as uow:
            return uow.laboratorios.listar()

    def horario(self, solicitante: Usuario, laboratorio_id: str, semana: SemanaISO) -> list[Turno]:
        if not solicitante.puede_administrar_horario(laboratorio_id):
            raise NoAutorizado("Solo puede ver el horario de los laboratorios a su cargo.")
        with self._fabrica_uow() as uow:
            existente(uow.laboratorios.obtener(laboratorio_id), f"el laboratorio {laboratorio_id}")
            turnos = uow.turnos.del_laboratorio_en(laboratorio_id, semana.intervalo)
        return sorted(turnos, key=lambda t: t.intervalo.inicio)

    def asistentes_con_carga(self, solicitante: Usuario, semana: SemanaISO) -> list[CargaSemanal]:
        """Asistentes y cuántas horas ya tienen asignadas esa semana (en todos los labs)."""
        if solicitante.rol is Rol.ESTUDIANTE:
            raise NoAutorizado("Solo los coordinadores consultan la carga de los asistentes.")
        with self._fabrica_uow() as uow:
            resultado = []
            for asistente in uow.asistentes.listar():
                turnos = uow.turnos.del_asistente_en(asistente.id, semana.intervalo)
                minutos = sum(t.intervalo.minutos for t in turnos if t.vigente)
                resultado.append(CargaSemanal(asistente, minutos))
        return sorted(resultado, key=lambda c: c.asistente.nombre)

    def asistente(self, asistente_id: str) -> Asistente | None:
        with self._fabrica_uow() as uow:
            return uow.asistentes.obtener(asistente_id)

    def turnos_del_asistente(self, asistente_id: str, desde: date, dias: int = 28) -> list[Turno]:
        with self._fabrica_uow() as uow:
            turnos = uow.turnos.del_asistente_en(asistente_id, _dias(desde, dias))
        return sorted(turnos, key=lambda t: t.intervalo.inicio)

    def ocupacion(self, laboratorio_id: str, fecha: date, ahora: datetime) -> OcupacionDelDia:
        dia = _dias(fecha)
        with self._fabrica_uow() as uow:
            laboratorio = existente(
                uow.laboratorios.obtener(laboratorio_id), f"el laboratorio {laboratorio_id}"
            )
            turnos = uow.turnos.del_laboratorio_en(laboratorio_id, dia)
            maquinas = []
            for maquina in sorted(uow.maquinas.del_laboratorio(laboratorio_id), key=_por_codigo):
                del_dia = uow.reservas.de_maquina_en(maquina.id, dia)
                reservas = [r for r in del_dia if r.ocupa_la_maquina]
                maquinas.append(OcupacionMaquina(maquina, tuple(sorted(reservas, key=_por_inicio))))
        abiertas = sorted(
            (t.intervalo for t in turnos if t.abre_el_laboratorio(ahora)), key=lambda i: i.inicio
        )
        return OcupacionDelDia(laboratorio, tuple(abiertas), tuple(maquinas))

    def reservas_del_estudiante(self, estudiante_id: str, desde: date) -> list[Reserva]:
        with self._fabrica_uow() as uow:
            reservas = uow.reservas.del_estudiante_en(estudiante_id, _dias(desde, 28))
        return sorted(reservas, key=_por_inicio)

    def cierres(self, solicitante: Usuario) -> list[CierreMensual]:
        _exigir_soporte(solicitante)
        with self._fabrica_uow() as uow:
            return sorted(uow.cierres.listar(), key=lambda c: c.mes, reverse=True)

    def cierre(self, solicitante: Usuario, mes: Mes) -> CierreMensual | None:
        _exigir_soporte(solicitante)
        with self._fabrica_uow() as uow:
            return uow.cierres.obtener(mes)

    def tarifarios(self, solicitante: Usuario) -> list[Tarifario]:
        if not solicitante.puede_configurar_tarifas():
            raise NoAutorizado("Solo la Coordinación de Soporte consulta los tarifarios.")
        with self._fabrica_uow() as uow:
            return sorted(uow.tarifarios.todos(), key=lambda t: t.vigente_desde, reverse=True)

    def convocatorias(self) -> list[Convocatoria]:
        with self._fabrica_uow() as uow:
            return sorted(uow.convocatorias.listar(), key=lambda c: c.fecha_apertura, reverse=True)

    def postulaciones_de_convocatoria(
        self, solicitante: Usuario, convocatoria_id: str
    ) -> list[Postulacion]:
        if not solicitante.puede_administrar_reclutamiento():
            raise NoAutorizado("Solo la Coordinación de Soporte revisa las postulaciones.")
        with self._fabrica_uow() as uow:
            existente(
                uow.convocatorias.obtener(convocatoria_id),
                f"la convocatoria {convocatoria_id}",
            )
            return uow.postulaciones.de_convocatoria(convocatoria_id)

    def mis_postulaciones(self, estudiante_id: str) -> list[Postulacion]:
        with self._fabrica_uow() as uow:
            return uow.postulaciones.del_estudiante(estudiante_id)

    def ofertas_del_laboratorio(
        self, solicitante: Usuario, laboratorio_id: str
    ) -> list[OfertaDeTurno]:
        """Las ven los coordinadores de ese laboratorio (para aprobarlas) y los
        asistentes que trabajan en él (I-19); a los demás se les muestra la lista vacía."""
        with self._fabrica_uow() as uow:
            if not (
                solicitante.puede_administrar_horario(laboratorio_id)
                or uow.turnos.trabaja_en(solicitante.id, laboratorio_id)
            ):
                return []
            return uow.ofertas.activas_del_laboratorio(laboratorio_id)

    def turnos_sin_cubrir(
        self, solicitante: Usuario, laboratorio_id: str, semana: SemanaISO
    ) -> list[Turno]:
        """CU-14: turnos sin asignar o no cubiertos de una semana."""
        if not solicitante.puede_administrar_horario(laboratorio_id):
            raise NoAutorizado("Solo puede consultar turnos sin cubrir de su laboratorio.")
        with self._fabrica_uow() as uow:
            existente(uow.laboratorios.obtener(laboratorio_id), f"el laboratorio {laboratorio_id}")
            turnos = uow.turnos.del_laboratorio_en(laboratorio_id, semana.intervalo)
        return sorted(
            (t for t in turnos if t.estado in (EstadoTurno.SIN_ASIGNAR, EstadoTurno.NO_CUBIERTO)),
            key=lambda t: t.intervalo.inicio,
        )

    def avisos_de(self, destinatario_id: str, limite: int = 10) -> list[Aviso]:
        with self._fabrica_uow() as uow:
            return uow.avisos.de(destinatario_id, limite)

    def reporte_uso_maquinas(
        self, solicitante: Usuario, laboratorio_id: str, semana: SemanaISO
    ) -> ReporteUsoLaboratorio:
        """CU-18: reporte por laboratorio y semana de máquinas fuera de servicio y uso."""
        if not solicitante.puede_administrar_horario(laboratorio_id):
            raise NoAutorizado("Solo los coordinadores consultan el reporte de uso.")
        with self._fabrica_uow() as uow:
            lab = existente(
                uow.laboratorios.obtener(laboratorio_id), f"el laboratorio {laboratorio_id}"
            )
            maquinas = sorted(uow.maquinas.del_laboratorio(laboratorio_id), key=_por_codigo)
            cambios = uow.maquinas.cambios_estado_del_laboratorio(
                laboratorio_id, semana.intervalo.fin
            )
            detalle: list[UsoMaquina] = []
            for m in maquinas:
                reservas = uow.reservas.de_maquina_en(m.id, semana.intervalo)
                reservados = sum(
                    r.intervalo.minutos for r in reservas if r.cuenta_para_el_limite_semanal
                )
                usados = sum(
                    r.intervalo.minutos for r in reservas if r.estado is EstadoReserva.EN_USO
                )
                min_fuera, estuvo_fuera = _minutos_fuera_de_servicio_en(
                    m, cambios, semana.intervalo
                )
                detalle.append(UsoMaquina(m, reservados, usados, min_fuera, estuvo_fuera))
        fuera = sum(1 for um in detalle if um.estuvo_fuera_de_servicio)
        return ReporteUsoLaboratorio(
            laboratorio=lab,
            semana=semana,
            en_servicio=len(maquinas) - fuera,
            fuera_de_servicio=fuera,
            maquinas=tuple(detalle),
        )
