"""Repositorios PostgreSQL con SQL plano (psycopg 3), sin ORM (ADR-0003).

Cada repositorio traduce filas a objetos del dominio y de vuelta. Las
violaciones de las restricciones EXCLUDE / PRIMARY KEY se traducen a los mismos
errores de dominio que lanzaría la política, así que para el caso de uso no
importa quién detectó el problema (ADR-0004).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from typing import Any

import psycopg
from psycopg import errors

from compulab.dominio.comun.aviso import Aviso
from compulab.dominio.comun.dinero import Dinero
from compulab.dominio.comun.errores import (
    AsistenciaTraslapada,
    DatoInvalido,
    ErrorDeDominio,
    LaboratorioYaCubierto,
    MaquinaOcupada,
    MesYaCerrado,
    OfertaYaTomada,
    PostulacionDuplicada,
    TraslapeDeTurno,
)
from compulab.dominio.comun.tiempo import IntervaloTiempo, Mes
from compulab.dominio.horario.asistente import Asistente, CambioDeTope, Categoria, EstadoAsistente
from compulab.dominio.horario.disponibilidad import BloqueDisponible, DiaSemana, Disponibilidad
from compulab.dominio.horario.oferta import EstadoOferta, OfertaDeTurno
from compulab.dominio.horario.turno import TOLERANCIA_DE_ENTRADA, EstadoTurno, Turno
from compulab.dominio.pagos.asistencia import Asistencia
from compulab.dominio.pagos.cierre import CierreMensual
from compulab.dominio.pagos.liquidacion import LiquidacionAsistente
from compulab.dominio.pagos.tarifario import Tarifario
from compulab.dominio.reclutamiento.convocatoria import Convocatoria, EstadoConvocatoria
from compulab.dominio.reclutamiento.postulacion import Entrevista, EstadoPostulacion, Postulacion
from compulab.dominio.reservas.laboratorio import (
    CambioDeEstadoMaquina,
    EstadoMaquina,
    Laboratorio,
    Maquina,
)
from compulab.dominio.reservas.reserva import TOLERANCIA_DE_LLEGADA, EstadoReserva, Reserva

Fila = dict[str, Any]

# Nombre de la restricción en 001_esquema.sql -> error de dominio equivalente.
RESTRICCIONES: dict[str, tuple[type[ErrorDeDominio], str]] = {
    "turno_sin_traslape_del_asistente": (
        TraslapeDeTurno,
        "El asistente ya tiene un turno que se traslapa (otro coordinador lo asignó recién).",
    ),
    "turno_un_responsable_por_laboratorio": (
        LaboratorioYaCubierto,
        "El laboratorio ya tiene un turno en esa franja.",
    ),
    "reserva_sin_traslape_en_maquina": (
        MaquinaOcupada,
        "Otra persona acaba de reservar esa máquina en esa franja.",
    ),
    "asistencia_sin_traslape_del_asistente": (
        AsistenciaTraslapada,
        "El asistente ya tiene otra asistencia que se traslapa en ese horario.",
    ),
    "cierre_mensual_pkey": (MesYaCerrado, "El mes ya fue cerrado."),
    "tarifario_sin_vigencias_traslapadas": (
        DatoInvalido,
        "Las vigencias del tarifario se traslapan con otro existente.",
    ),
    "postulacion_convocatoria_estudiante_key": (
        PostulacionDuplicada,
        "Ya registró una postulación en esta convocatoria.",
    ),
}


@contextmanager
def _traducir_restricciones() -> Iterator[None]:
    try:
        yield
    except (errors.ExclusionViolation, errors.UniqueViolation) as error:
        restriccion = error.diag.constraint_name or ""
        if restriccion in RESTRICCIONES:
            tipo, mensaje = RESTRICCIONES[restriccion]
            raise tipo(mensaje) from error
        raise
    except (errors.CheckViolation, errors.NumericValueOutOfRange) as error:
        raise DatoInvalido("Los datos incumplen los límites o restricciones permitidos.") from error


class _Base:
    def __init__(self, conexion: psycopg.Connection[Fila]) -> None:
        self._c = conexion

    def _uno(self, sql: str, params: tuple[Any, ...] = ()) -> Fila | None:
        return self._c.execute(sql, params).fetchone()

    def _todos(self, sql: str, params: tuple[Any, ...] = ()) -> list[Fila]:
        return self._c.execute(sql, params).fetchall()


# --- Laboratorios y máquinas --------------------------------------------------------


def _laboratorio(f: Fila) -> Laboratorio:
    return Laboratorio(f["id"], f["nombre"], f["campus"])


def _maquina(f: Fila) -> Maquina:
    return Maquina(f["id"], f["laboratorio_id"], f["codigo"], EstadoMaquina(f["estado"]))


class RepositorioLaboratoriosPostgres(_Base):
    def obtener(self, laboratorio_id: str) -> Laboratorio | None:
        fila = self._uno("SELECT * FROM laboratorio WHERE id = %s", (laboratorio_id,))
        return _laboratorio(fila) if fila else None

    def listar(self) -> list[Laboratorio]:
        return [_laboratorio(f) for f in self._todos("SELECT * FROM laboratorio ORDER BY id")]

    def agregar(self, laboratorio: Laboratorio) -> None:
        self._c.execute(
            "INSERT INTO laboratorio (id, nombre, campus) VALUES (%s, %s, %s)",
            (laboratorio.id, laboratorio.nombre, laboratorio.campus),
        )


class RepositorioMaquinasPostgres(_Base):
    def obtener(self, maquina_id: str) -> Maquina | None:
        fila = self._uno("SELECT * FROM maquina WHERE id = %s", (maquina_id,))
        return _maquina(fila) if fila else None

    def del_laboratorio(self, laboratorio_id: str) -> list[Maquina]:
        filas = self._todos(
            "SELECT * FROM maquina WHERE laboratorio_id = %s ORDER BY codigo", (laboratorio_id,)
        )
        return [_maquina(f) for f in filas]

    def agregar(self, maquina: Maquina) -> None:
        self._c.execute(
            "INSERT INTO maquina (id, laboratorio_id, codigo, estado) VALUES (%s, %s, %s, %s)",
            (maquina.id, maquina.laboratorio_id, maquina.codigo, maquina.estado.value),
        )

    def actualizar(self, maquina: Maquina) -> None:
        self._c.execute(
            "UPDATE maquina SET estado = %s WHERE id = %s",
            (maquina.estado.value, maquina.id),
        )

    def registrar_cambio_estado(self, cambio: CambioDeEstadoMaquina) -> None:
        self._c.execute(
            "INSERT INTO cambio_estado_maquina (maquina_id, estado, registrado_por, en)"
            " VALUES (%s, %s, %s, %s)",
            (cambio.maquina_id, cambio.estado.value, cambio.registrado_por, cambio.en),
        )

    def cambios_estado_del_laboratorio(
        self, laboratorio_id: str, hasta: datetime
    ) -> list[CambioDeEstadoMaquina]:
        filas = self._todos(
            "SELECT c.* FROM cambio_estado_maquina c JOIN maquina m ON m.id = c.maquina_id"
            " WHERE m.laboratorio_id = %s AND c.en <= %s ORDER BY c.en, c.id",
            (laboratorio_id, hasta),
        )
        return [
            CambioDeEstadoMaquina(
                f["maquina_id"], EstadoMaquina(f["estado"]), f["registrado_por"], f["en"]
            )
            for f in filas
        ]


# --- Asistentes ----------------------------------------------------------------------


class RepositorioAsistentesPostgres(_Base):
    def _bloques(self, ids: list[str]) -> dict[str, list[BloqueDisponible]]:
        filas = self._todos("SELECT * FROM bloque_disponible WHERE asistente_id = ANY(%s)", (ids,))
        bloques: dict[str, list[BloqueDisponible]] = defaultdict(list)
        for f in filas:
            bloques[f["asistente_id"]].append(
                BloqueDisponible(DiaSemana(f["dia_semana"]), f["hora_inicio"], f["hora_fin"])
            )
        return bloques

    def _laboratorios(self, ids: list[str]) -> dict[str, list[str]]:
        filas = self._todos(
            "SELECT * FROM asistente_laboratorio WHERE asistente_id = ANY(%s)", (ids,)
        )
        labs: dict[str, list[str]] = defaultdict(list)
        for f in filas:
            labs[f["asistente_id"]].append(f["laboratorio_id"])
        return labs

    def _historial_topes(self, ids: list[str]) -> dict[str, list[CambioDeTope]]:
        filas = self._todos(
            "SELECT * FROM historial_tope WHERE asistente_id = ANY(%s) ORDER BY vigente_desde",
            (ids,),
        )
        hist: dict[str, list[CambioDeTope]] = defaultdict(list)
        for f in filas:
            hist[f["asistente_id"]].append(
                CambioDeTope(f["vigente_desde"], Decimal(f["tope_horas"]))
            )
        return hist

    def _armar(self, filas: list[Fila]) -> list[Asistente]:
        if not filas:
            return []
        ids = [f["id"] for f in filas]
        bloques = self._bloques(ids)
        labs = self._laboratorios(ids)
        historial = self._historial_topes(ids)
        return [
            Asistente(
                f["id"],
                f["nombre"],
                Categoria(f["categoria"]),
                Decimal(f["tope_horas_semanales"]),
                Disponibilidad(bloques[f["id"]]),
                EstadoAsistente(f["estado"]),
                semestre=f.get("semestre"),
                laboratorios_ids=labs[f["id"]],
                historial_topes=historial[f["id"]],
            )
            for f in filas
        ]

    def obtener(self, asistente_id: str, *, bloquear: bool = False) -> Asistente | None:
        # FOR UPDATE: la fila queda bloqueada hasta el commit/rollback (ADR-0005).
        sql = "SELECT * FROM asistente WHERE id = %s" + (" FOR UPDATE" if bloquear else "")
        fila = self._uno(sql, (asistente_id,))
        return self._armar([fila])[0] if fila else None

    def listar(self) -> list[Asistente]:
        return self._armar(self._todos("SELECT * FROM asistente ORDER BY nombre"))

    def _guardar_detalles(self, asistente: Asistente) -> None:
        self._c.execute("DELETE FROM bloque_disponible WHERE asistente_id = %s", (asistente.id,))
        for b in asistente.disponibilidad.bloques:
            self._c.execute(
                "INSERT INTO bloque_disponible (asistente_id, dia_semana, hora_inicio, hora_fin)"
                " VALUES (%s, %s, %s, %s)",
                (asistente.id, int(b.dia), b.hora_inicio, b.hora_fin),
            )
        self._c.execute(
            "DELETE FROM asistente_laboratorio WHERE asistente_id = %s", (asistente.id,)
        )
        for lab_id in asistente.laboratorios_ids:
            self._c.execute(
                "INSERT INTO asistente_laboratorio (asistente_id, laboratorio_id) VALUES (%s, %s)",
                (asistente.id, lab_id),
            )
        self._c.execute("DELETE FROM historial_tope WHERE asistente_id = %s", (asistente.id,))
        for c in asistente.historial_topes:
            self._c.execute(
                "INSERT INTO historial_tope (asistente_id, vigente_desde, tope_horas)"
                " VALUES (%s, %s, %s)",
                (asistente.id, c.vigente_desde, c.tope_horas),
            )

    def agregar(self, asistente: Asistente) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO asistente (id, nombre, categoria, tope_horas_semanales, estado,"
                " semestre) VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    asistente.id,
                    asistente.nombre,
                    asistente.categoria.value,
                    asistente.tope_horas_semanales,
                    asistente.estado.value,
                    asistente.semestre,
                ),
            )
        self._guardar_detalles(asistente)

    def actualizar(self, asistente: Asistente) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "UPDATE asistente SET categoria = %s, tope_horas_semanales = %s, estado = %s,"
                " semestre = %s WHERE id = %s",
                (
                    asistente.categoria.value,
                    asistente.tope_horas_semanales,
                    asistente.estado.value,
                    asistente.semestre,
                    asistente.id,
                ),
            )
        self._guardar_detalles(asistente)


# --- Turnos ----------------------------------------------------------------------------


def _turno(f: Fila) -> Turno:
    return Turno(
        f["id"],
        f["laboratorio_id"],
        f["asistente_id"],
        IntervaloTiempo(f["inicio"], f["fin"]),
        EstadoTurno(f["estado"]),
        f["asignado_por"],
        f.get("entrada_real"),
    )


class RepositorioTurnosPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'T-' || nextval('turno_numero') AS id")
        assert fila is not None
        return fila["id"]

    def obtener(self, turno_id: str) -> Turno | None:
        fila = self._uno("SELECT * FROM turno WHERE id = %s", (turno_id,))
        return _turno(fila) if fila else None

    def agregar(self, turno: Turno) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO turno (id, laboratorio_id, asistente_id, asignado_por, inicio, fin,"
                " estado, entrada_real) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    turno.id,
                    turno.laboratorio_id,
                    turno.asistente_id,
                    turno.asignado_por,
                    turno.intervalo.inicio,
                    turno.intervalo.fin,
                    turno.estado.value,
                    turno.entrada_real,
                ),
            )

    def actualizar(self, turno: Turno) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "UPDATE turno SET asistente_id = %s, estado = %s, entrada_real = %s WHERE id = %s",
                (turno.asistente_id, turno.estado.value, turno.entrada_real, turno.id),
            )

    def del_asistente_en(self, asistente_id: str, periodo: IntervaloTiempo) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE asistente_id = %s AND inicio < %s AND fin > %s",
            (asistente_id, periodo.fin, periodo.inicio),
        )
        return [_turno(f) for f in filas]

    def del_laboratorio_en(self, laboratorio_id: str, periodo: IntervaloTiempo) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE laboratorio_id = %s AND inicio < %s AND fin > %s",
            (laboratorio_id, periodo.fin, periodo.inicio),
        )
        return [_turno(f) for f in filas]

    def pendientes_del_asistente(self, asistente_id: str) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE asistente_id = %s AND estado = 'PENDIENTE_ACEPTACION'",
            (asistente_id,),
        )
        return [_turno(f) for f in filas]

    def futuros_del_asistente(self, asistente_id: str, desde: datetime) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE asistente_id = %s AND inicio >= %s",
            (asistente_id, desde),
        )
        return [_turno(f) for f in filas]

    def confirmados_terminados(self, ahora: datetime) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE estado = 'CONFIRMADO' AND entrada_real IS NULL"
            " AND fin <= %s",
            (ahora,),
        )
        return [_turno(f) for f in filas]

    def pendientes_vencidos(self, ahora: datetime) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE estado = 'PENDIENTE_ACEPTACION' AND inicio <= %s",
            (ahora,),
        )
        return [_turno(f) for f in filas]

    def con_entrada_abierta(self, asistente_id: str) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE asistente_id = %s AND estado = 'CONFIRMADO'"
            " AND entrada_real IS NOT NULL",
            (asistente_id,),
        )
        return [_turno(f) for f in filas]

    def con_salida_olvidada(self, limite: datetime) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE estado = 'CONFIRMADO' AND entrada_real IS NOT NULL"
            " AND fin <= %s",
            (limite,),
        )
        return [_turno(f) for f in filas]

    def caidos(self, ahora: datetime) -> list[Turno]:
        filas = self._todos(
            "SELECT * FROM turno WHERE estado = 'CONFIRMADO' AND entrada_real IS NULL"
            " AND inicio + %s <= %s",
            (TOLERANCIA_DE_ENTRADA, ahora),
        )
        return [_turno(f) for f in filas]

    def trabaja_en(self, asistente_id: str, laboratorio_id: str) -> bool:
        fila = self._uno(
            "SELECT EXISTS (SELECT 1 FROM turno WHERE asistente_id = %s AND laboratorio_id = %s"
            " AND estado <> 'RECHAZADO') AS trabaja",
            (asistente_id, laboratorio_id),
        )
        return bool(fila and fila["trabaja"])


# --- Reservas ----------------------------------------------------------------------------


def _reserva(f: Fila) -> Reserva:
    return Reserva(
        f["id"],
        f["estudiante_id"],
        f["maquina_id"],
        IntervaloTiempo(f["inicio"], f["fin"]),
        EstadoReserva(f["estado"]),
    )


class RepositorioReservasPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'R-' || nextval('reserva_numero') AS id")
        assert fila is not None
        return fila["id"]

    def bloquear_estudiante(self, estudiante_id: str) -> None:
        # Bloqueo transaccional por estudiante (evita dos reservas activas simultáneas).
        self._c.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            (f"reserva:{estudiante_id}",),
        )

    def obtener(self, reserva_id: str) -> Reserva | None:
        fila = self._uno("SELECT * FROM reserva WHERE id = %s", (reserva_id,))
        return _reserva(fila) if fila else None

    def agregar(self, reserva: Reserva) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO reserva (id, estudiante_id, maquina_id, inicio, fin, estado)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    reserva.id,
                    reserva.estudiante_id,
                    reserva.maquina_id,
                    reserva.intervalo.inicio,
                    reserva.intervalo.fin,
                    reserva.estado.value,
                ),
            )

    def actualizar(self, reserva: Reserva) -> None:
        self._c.execute(
            "UPDATE reserva SET estado = %s WHERE id = %s", (reserva.estado.value, reserva.id)
        )

    def de_maquina_en(self, maquina_id: str, periodo: IntervaloTiempo) -> list[Reserva]:
        filas = self._todos(
            "SELECT * FROM reserva WHERE maquina_id = %s AND inicio < %s AND fin > %s",
            (maquina_id, periodo.fin, periodo.inicio),
        )
        return [_reserva(f) for f in filas]

    def del_estudiante_en(self, estudiante_id: str, periodo: IntervaloTiempo) -> list[Reserva]:
        filas = self._todos(
            "SELECT * FROM reserva WHERE estudiante_id = %s AND inicio < %s AND fin > %s",
            (estudiante_id, periodo.fin, periodo.inicio),
        )
        return [_reserva(f) for f in filas]

    def activas_del_estudiante(self, estudiante_id: str, ahora: datetime) -> list[Reserva]:
        filas = self._todos(
            "SELECT * FROM reserva WHERE estudiante_id = %s AND fin > %s"
            " AND estado IN ('ACTIVA', 'EN_USO')",
            (estudiante_id, ahora),
        )
        return [_reserva(f) for f in filas]

    def sin_presentarse(self, ahora: datetime) -> list[Reserva]:
        filas = self._todos(
            "SELECT * FROM reserva WHERE estado = 'ACTIVA' AND inicio + %s <= %s",
            (TOLERANCIA_DE_LLEGADA, ahora),
        )
        return [_reserva(f) for f in filas]

    def activas_en_laboratorio(
        self, laboratorio_id: str, periodo: IntervaloTiempo
    ) -> list[Reserva]:
        filas = self._todos(
            "SELECT r.* FROM reserva r JOIN maquina m ON m.id = r.maquina_id"
            " WHERE m.laboratorio_id = %s AND r.estado = 'ACTIVA'"
            " AND r.inicio < %s AND r.fin > %s",
            (laboratorio_id, periodo.fin, periodo.inicio),
        )
        return [_reserva(f) for f in filas]

    def activas_futuras_de_maquina(self, maquina_id: str, ahora: datetime) -> list[Reserva]:
        filas = self._todos(
            "SELECT * FROM reserva WHERE maquina_id = %s AND estado = 'ACTIVA' AND fin > %s",
            (maquina_id, ahora),
        )
        return [_reserva(f) for f in filas]


# --- Asistencias y tarifas -------------------------------------------------------------------


class RepositorioAsistenciasPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'ASIS-' || nextval('asistencia_numero') AS id")
        assert fila is not None
        return fila["id"]

    def en(self, periodo: IntervaloTiempo) -> list[Asistencia]:
        filas = self._todos(
            "SELECT * FROM asistencia WHERE entrada >= %s AND entrada < %s ORDER BY entrada",
            (periodo.inicio, periodo.fin),
        )
        return [
            Asistencia(
                f["id"],
                f["turno_id"],
                f["asistente_id"],
                f["inicio_programado"],
                f["entrada"],
                f["salida"],
            )
            for f in filas
        ]

    def del_asistente_en(self, asistente_id: str, periodo: IntervaloTiempo) -> list[Asistencia]:
        filas = self._todos(
            "SELECT * FROM asistencia WHERE asistente_id = %s AND entrada < %s AND salida > %s",
            (asistente_id, periodo.fin, periodo.inicio),
        )
        return [
            Asistencia(
                f["id"],
                f["turno_id"],
                f["asistente_id"],
                f["inicio_programado"],
                f["entrada"],
                f["salida"],
            )
            for f in filas
        ]

    def agregar(self, asistencia: Asistencia) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO asistencia (id, turno_id, asistente_id, inicio_programado, entrada,"
                " salida) VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    asistencia.id,
                    asistencia.turno_id,
                    asistencia.asistente_id,
                    asistencia.inicio_programado,
                    asistencia.trabajado.inicio,
                    asistencia.trabajado.fin,
                ),
            )


class RepositorioTarifariosPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'TAR-' || nextval('tarifario_numero') AS id")
        assert fila is not None
        return fila["id"]

    def todos(self) -> list[Tarifario]:
        tarifas: dict[str, dict[Categoria, Dinero]] = defaultdict(dict)
        for f in self._todos("SELECT * FROM tarifa_categoria"):
            tarifas[f["tarifario_id"]][Categoria(f["categoria"])] = Dinero(f["monto_por_hora"])
        return [
            Tarifario(
                f["id"],
                f["vigente_desde"],
                f["vigente_hasta"],
                tarifas[f["id"]],
                Decimal(f["porcentaje_recargo"]),
            )
            for f in self._todos("SELECT * FROM tarifario ORDER BY vigente_desde")
        ]

    def agregar(self, tarifario: Tarifario) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO tarifario (id, vigente_desde, vigente_hasta, porcentaje_recargo)"
                " VALUES (%s, %s, %s, %s)",
                (
                    tarifario.id,
                    tarifario.vigente_desde,
                    tarifario.vigente_hasta,
                    tarifario.porcentaje_recargo,
                ),
            )
        for categoria in Categoria:
            self._c.execute(
                "INSERT INTO tarifa_categoria (tarifario_id, categoria, monto_por_hora)"
                " VALUES (%s, %s, %s)",
                (tarifario.id, categoria.value, tarifario.tarifa_de(categoria).monto),
            )

    def actualizar(self, tarifario: Tarifario) -> None:
        """Lo único que cambia de un tarifario es el fin de su vigencia."""
        with _traducir_restricciones():
            self._c.execute(
                "UPDATE tarifario SET vigente_hasta = %s WHERE id = %s",
                (tarifario.vigente_hasta, tarifario.id),
            )


# --- Cierres -----------------------------------------------------------------------------------


class RepositorioCierresPostgres(_Base):
    def existe(self, mes: Mes) -> bool:
        fila = self._uno(
            "SELECT 1 FROM cierre_mensual WHERE anio = %s AND mes = %s", (mes.anio, mes.numero)
        )
        return fila is not None

    def agregar(self, cierre: CierreMensual) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO cierre_mensual (anio, mes, cerrado_en) VALUES (%s, %s, %s)",
                (cierre.mes.anio, cierre.mes.numero, cierre.cerrado_en),
            )
        for li in cierre.liquidaciones:
            self._c.execute(
                "INSERT INTO liquidacion (anio, mes, asistente_id, nombre, categoria,"
                " minutos_base, minutos_con_recargo, minutos_no_pagados, monto)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    cierre.mes.anio,
                    cierre.mes.numero,
                    li.asistente_id,
                    li.nombre,
                    li.categoria.value,
                    li.minutos_base,
                    li.minutos_con_recargo,
                    li.minutos_no_pagados,
                    li.monto.monto,
                ),
            )

    def _armar(self, filas_cierre: list[Fila]) -> list[CierreMensual]:
        if not filas_cierre:
            return []
        liquidaciones: dict[tuple[int, int], list[LiquidacionAsistente]] = defaultdict(list)
        if len(filas_cierre) == 1:
            fc = filas_cierre[0]
            filas_liq = self._todos(
                "SELECT * FROM liquidacion WHERE anio = %s AND mes = %s ORDER BY asistente_id",
                (fc["anio"], fc["mes"]),
            )
        else:
            pares = [f"{f['anio']}-{f['mes']}" for f in filas_cierre]
            filas_liq = self._todos(
                "SELECT * FROM liquidacion WHERE (anio::text || '-' || mes::text) = ANY(%s)"
                " ORDER BY asistente_id",
                (pares,),
            )
        for f in filas_liq:
            liquidaciones[(f["anio"], f["mes"])].append(
                LiquidacionAsistente(
                    asistente_id=f["asistente_id"],
                    nombre=f["nombre"],
                    categoria=Categoria(f["categoria"]),
                    minutos_base=f["minutos_base"],
                    minutos_con_recargo=f["minutos_con_recargo"],
                    minutos_no_pagados=f["minutos_no_pagados"],
                    monto=Dinero(f["monto"]),
                )
            )
        return [
            CierreMensual(
                Mes(f["anio"], f["mes"]),
                f["cerrado_en"],
                liquidaciones[(f["anio"], f["mes"])],
            )
            for f in filas_cierre
        ]

    def obtener(self, mes: Mes) -> CierreMensual | None:
        filas = self._todos(
            "SELECT * FROM cierre_mensual WHERE anio = %s AND mes = %s", (mes.anio, mes.numero)
        )
        cierres = self._armar(filas)
        return cierres[0] if cierres else None

    def listar(self) -> list[CierreMensual]:
        return self._armar(self._todos("SELECT * FROM cierre_mensual ORDER BY anio, mes"))


# --- Reclutamiento -----------------------------------------------------------------------------


def _convocatoria(f: Fila) -> Convocatoria:
    return Convocatoria(
        f["id"],
        f["semestre"],
        f["fecha_apertura"],
        f["fecha_cierre"],
        EstadoConvocatoria(f["estado"]),
    )


class RepositorioConvocatoriasPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'CONV-' || nextval('convocatoria_numero') AS id")
        assert fila is not None
        return fila["id"]

    def obtener(self, convocatoria_id: str) -> Convocatoria | None:
        fila = self._uno("SELECT * FROM convocatoria WHERE id = %s", (convocatoria_id,))
        return _convocatoria(fila) if fila else None

    def abierta(self) -> Convocatoria | None:
        fila = self._uno(
            "SELECT * FROM convocatoria WHERE estado = 'ABIERTA'"
            " ORDER BY fecha_apertura DESC LIMIT 1"
        )
        return _convocatoria(fila) if fila else None

    def listar(self) -> list[Convocatoria]:
        return [
            _convocatoria(f)
            for f in self._todos("SELECT * FROM convocatoria ORDER BY fecha_apertura DESC")
        ]

    def agregar(self, convocatoria: Convocatoria) -> None:
        self._c.execute(
            "INSERT INTO convocatoria (id, semestre, fecha_apertura, fecha_cierre, estado)"
            " VALUES (%s, %s, %s, %s, %s)",
            (
                convocatoria.id,
                convocatoria.semestre,
                convocatoria.fecha_apertura,
                convocatoria.fecha_cierre,
                convocatoria.estado.value,
            ),
        )

    def actualizar(self, convocatoria: Convocatoria) -> None:
        self._c.execute(
            "UPDATE convocatoria SET estado = %s WHERE id = %s",
            (convocatoria.estado.value, convocatoria.id),
        )


class RepositorioPostulacionesPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'POST-' || nextval('postulacion_numero') AS id")
        assert fila is not None
        return fila["id"]

    def _armar(self, filas: list[Fila]) -> list[Postulacion]:
        if not filas:
            return []
        ids = [f["id"] for f in filas]
        labs: dict[str, list[str]] = defaultdict(list)
        for fl in self._todos(
            "SELECT * FROM postulacion_laboratorio WHERE postulacion_id = ANY(%s)", (ids,)
        ):
            labs[fl["postulacion_id"]].append(fl["laboratorio_id"])
        bloques: dict[str, list[BloqueDisponible]] = defaultdict(list)
        for fb in self._todos(
            "SELECT * FROM postulacion_bloque WHERE postulacion_id = ANY(%s)", (ids,)
        ):
            bloques[fb["postulacion_id"]].append(
                BloqueDisponible(DiaSemana(fb["dia_semana"]), fb["hora_inicio"], fb["hora_fin"])
            )
        resultado = []
        for f in filas:
            entrevista = (
                Entrevista(f["entrevistador_id"], f["entrevista_fecha"], f["entrevista_res"])
                if f["entrevistador_id"] is not None
                else None
            )
            resultado.append(
                Postulacion(
                    id=f["id"],
                    convocatoria_id=f["convocatoria_id"],
                    estudiante_id=f["estudiante_id"],
                    nombre_estudiante=f["nombre_estudiante"],
                    laboratorios_ids=labs[f["id"]],
                    disponibilidad=Disponibilidad(bloques[f["id"]]),
                    estado=EstadoPostulacion(f["estado"]),
                    entrevista=entrevista,
                )
            )
        return resultado

    def obtener(self, postulacion_id: str) -> Postulacion | None:
        fila = self._uno("SELECT * FROM postulacion WHERE id = %s", (postulacion_id,))
        return self._armar([fila])[0] if fila else None

    def de_convocatoria(self, convocatoria_id: str) -> list[Postulacion]:
        return self._armar(
            self._todos(
                "SELECT * FROM postulacion WHERE convocatoria_id = %s ORDER BY id",
                (convocatoria_id,),
            )
        )

    def del_estudiante_en(self, convocatoria_id: str, estudiante_id: str) -> Postulacion | None:
        fila = self._uno(
            "SELECT * FROM postulacion WHERE convocatoria_id = %s AND estudiante_id = %s",
            (convocatoria_id, estudiante_id),
        )
        return self._armar([fila])[0] if fila else None

    def del_estudiante(self, estudiante_id: str) -> list[Postulacion]:
        return self._armar(
            self._todos(
                "SELECT * FROM postulacion WHERE estudiante_id = %s ORDER BY id DESC",
                (estudiante_id,),
            )
        )

    def agregar(self, postulacion: Postulacion) -> None:
        with _traducir_restricciones():
            self._c.execute(
                "INSERT INTO postulacion (id, convocatoria_id, estudiante_id, nombre_estudiante,"
                " estado) VALUES (%s, %s, %s, %s, %s)",
                (
                    postulacion.id,
                    postulacion.convocatoria_id,
                    postulacion.estudiante_id,
                    postulacion.nombre_estudiante,
                    postulacion.estado.value,
                ),
            )
        for lab_id in postulacion.laboratorios_ids:
            self._c.execute(
                "INSERT INTO postulacion_laboratorio (postulacion_id, laboratorio_id)"
                " VALUES (%s, %s)",
                (postulacion.id, lab_id),
            )
        for b in postulacion.disponibilidad.bloques:
            self._c.execute(
                "INSERT INTO postulacion_bloque (postulacion_id, dia_semana, hora_inicio,"
                " hora_fin) VALUES (%s, %s, %s, %s)",
                (postulacion.id, int(b.dia), b.hora_inicio, b.hora_fin),
            )

    def actualizar(self, postulacion: Postulacion) -> None:
        e = postulacion.entrevista
        self._c.execute(
            "UPDATE postulacion SET estado = %s, entrevistador_id = %s, entrevista_fecha = %s,"
            " entrevista_res = %s WHERE id = %s",
            (
                postulacion.estado.value,
                e.entrevistador_id if e else None,
                e.fecha if e else None,
                e.resultado if e else None,
                postulacion.id,
            ),
        )


# --- Ofertas de turno --------------------------------------------------------------------------


def _oferta(f: Fila) -> OfertaDeTurno:
    return OfertaDeTurno(
        id=f["id"],
        turno_id=f["turno_id"],
        laboratorio_id=f["laboratorio_id"],
        ofrecido_por=f["ofrecido_por"],
        inicio_turno=f["inicio_turno"],
        estado=EstadoOferta(f["estado"]),
        candidato_id=f["candidato_id"],
    )


class RepositorioOfertasPostgres(_Base):
    def siguiente_id(self) -> str:
        fila = self._uno("SELECT 'OF-' || nextval('oferta_numero') AS id")
        assert fila is not None
        return fila["id"]

    def obtener(self, oferta_id: str, *, bloquear: bool = False) -> OfertaDeTurno | None:
        sql = "SELECT * FROM oferta_turno WHERE id = %s" + (" FOR UPDATE" if bloquear else "")
        fila = self._uno(sql, (oferta_id,))
        return _oferta(fila) if fila else None

    def activas_del_laboratorio(self, laboratorio_id: str) -> list[OfertaDeTurno]:
        filas = self._todos(
            "SELECT * FROM oferta_turno WHERE laboratorio_id = %s"
            " AND estado IN ('PUBLICADA', 'TOMADA') ORDER BY inicio_turno",
            (laboratorio_id,),
        )
        return [_oferta(f) for f in filas]

    def activas_del_asistente(self, asistente_id: str) -> list[OfertaDeTurno]:
        filas = self._todos(
            "SELECT * FROM oferta_turno WHERE (ofrecido_por = %s OR candidato_id = %s)"
            " AND estado IN ('PUBLICADA', 'TOMADA')",
            (asistente_id, asistente_id),
        )
        return [_oferta(f) for f in filas]

    def por_turno(self, turno_id: str) -> OfertaDeTurno | None:
        fila = self._uno(
            "SELECT * FROM oferta_turno WHERE turno_id = %s"
            " AND estado IN ('PUBLICADA', 'TOMADA') LIMIT 1",
            (turno_id,),
        )
        return _oferta(fila) if fila else None

    def publicadas(self) -> list[OfertaDeTurno]:
        return [
            _oferta(f) for f in self._todos("SELECT * FROM oferta_turno WHERE estado = 'PUBLICADA'")
        ]

    def activas_para_vencer(self) -> list[OfertaDeTurno]:
        return [
            _oferta(f)
            for f in self._todos(
                "SELECT * FROM oferta_turno WHERE estado IN ('PUBLICADA', 'TOMADA')"
            )
        ]

    def agregar(self, oferta: OfertaDeTurno) -> None:
        self._c.execute(
            "INSERT INTO oferta_turno (id, turno_id, laboratorio_id, ofrecido_por,"
            " inicio_turno, estado, candidato_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                oferta.id,
                oferta.turno_id,
                oferta.laboratorio_id,
                oferta.ofrecido_por,
                oferta.inicio_turno,
                oferta.estado.value,
                oferta.candidato_id,
            ),
        )

    def actualizar(self, oferta: OfertaDeTurno) -> None:
        self._c.execute(
            "UPDATE oferta_turno SET estado = %s, candidato_id = %s WHERE id = %s",
            (oferta.estado.value, oferta.candidato_id, oferta.id),
        )

    def tomar_si_publicada(self, oferta: OfertaDeTurno) -> None:
        cursor = self._c.execute(
            "UPDATE oferta_turno SET estado = 'TOMADA', candidato_id = %s"
            " WHERE id = %s AND estado = 'PUBLICADA'",
            (oferta.candidato_id, oferta.id),
        )
        if cursor.rowcount != 1:
            raise OfertaYaTomada("Otro asistente ya tomó esta oferta.")


# --- Avisos persistentes -----------------------------------------------------------------------


class RepositorioAvisosPostgres(_Base):
    def agregar(self, aviso: Aviso) -> None:
        self._c.execute(
            "INSERT INTO aviso (destinatario_id, asunto, mensaje, creado_en)"
            " VALUES (%s, %s, %s, %s)",
            (aviso.destinatario_id, aviso.asunto, aviso.mensaje, aviso.creado_en),
        )

    def de(self, destinatario_id: str, limite: int = 10) -> list[Aviso]:
        filas = self._todos(
            "SELECT * FROM aviso WHERE destinatario_id = %s ORDER BY id DESC LIMIT %s",
            (destinatario_id, limite),
        )
        return [
            Aviso(f["destinatario_id"], f["asunto"], f["mensaje"], f["creado_en"]) for f in filas
        ]
