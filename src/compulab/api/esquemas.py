"""Esquemas de entrada (pydantic) y conversión de objetos del dominio a JSON.

Pydantic valida el *formato* (que "dia" sea una fecha, que "acepta" sea
booleano). Las *reglas* las sigue validando el dominio. Los montos salen como
texto ("40000.00") para no perder precisión convirtiéndolos a float.
"""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from compulab.aplicacion.consultas import (
    CargaSemanal,
    OcupacionDelDia,
    ReporteUsoLaboratorio,
)
from compulab.dominio.comun.tiempo import IntervaloTiempo
from compulab.dominio.comun.usuario import Usuario
from compulab.dominio.horario.asistente import Categoria
from compulab.dominio.horario.oferta import OfertaDeTurno
from compulab.dominio.horario.turno import Turno
from compulab.dominio.pagos.cierre import CierreMensual
from compulab.dominio.pagos.tarifario import Tarifario
from compulab.dominio.reclutamiento.convocatoria import Convocatoria
from compulab.dominio.reclutamiento.postulacion import Postulacion
from compulab.dominio.reservas.reserva import Reserva

# --- Entrada -----------------------------------------------------------------------


class AsignarTurnoEntrada(BaseModel):
    laboratorio_id: str = Field(min_length=1)
    asistente_id: str = Field(min_length=1)
    dia: date
    hora_inicio: time
    hora_fin: time


class RespuestaTurnoEntrada(BaseModel):
    acepta: bool


class ReservarMaquinaEntrada(BaseModel):
    maquina_id: str = Field(min_length=1)
    inicio: datetime
    fin: datetime


class CerrarMesEntrada(BaseModel):
    anio: int
    mes: int


class CorregirTopeEntrada(BaseModel):
    nuevo_tope: Decimal


class ConfigurarTarifarioEntrada(BaseModel):
    vigente_desde: date
    vigente_hasta: date | None = None
    tarifa_a: Decimal
    tarifa_b: Decimal
    porcentaje_recargo: Decimal


class AbrirConvocatoriaEntrada(BaseModel):
    semestre: str = Field(min_length=1)
    fecha_cierre: date


class BloqueEntrada(BaseModel):
    dia: int
    hora_inicio: time
    hora_fin: time


class PostularseEntrada(BaseModel):
    laboratorios_ids: list[str]
    bloques: list[BloqueEntrada]


class RegistrarEntrevistaEntrada(BaseModel):
    resultado: str = Field(min_length=1)


class ResolverPostulacionEntrada(BaseModel):
    admitir: bool
    categoria: Categoria | None = None
    tope_horas_semanales: Decimal | None = None


class ResolverCambioEntrada(BaseModel):
    aprobar: bool


class EstadoMaquinaEntrada(BaseModel):
    en_servicio: bool


# --- Salida ------------------------------------------------------------------------


def intervalo_json(intervalo: IntervaloTiempo) -> dict[str, str]:
    return {"inicio": intervalo.inicio.isoformat(), "fin": intervalo.fin.isoformat()}


def usuario_json(usuario: Usuario, es_asistente: bool) -> dict[str, Any]:
    return {
        "id": usuario.id,
        "nombre": usuario.nombre,
        "rol": usuario.rol.value,
        "laboratorio_id": usuario.laboratorio_id,
        "es_asistente": es_asistente,
    }


def turno_json(turno: Turno, nombres: dict[str, str] | None = None) -> dict[str, Any]:
    nombres = nombres or {}
    return {
        "id": turno.id,
        "laboratorio_id": turno.laboratorio_id,
        "asistente_id": turno.asistente_id,
        "asistente_nombre": nombres.get(turno.asistente_id, turno.asistente_id),
        "estado": turno.estado.value,
        "horas": turno.intervalo.minutos / 60,
        "entrada_real": turno.entrada_real.isoformat() if turno.entrada_real else None,
        **intervalo_json(turno.intervalo),
    }


def carga_json(carga: CargaSemanal) -> dict[str, Any]:
    a = carga.asistente
    return {
        "id": a.id,
        "nombre": a.nombre,
        "categoria": a.categoria.value,
        "estado": a.estado.value,
        "activo": a.esta_activo,
        "tope_horas": float(a.tope_horas_semanales),
        "horas_asignadas": carga.minutos_asignados / 60,
        "disponibilidad": [
            {
                "dia": int(b.dia),
                "hora_inicio": b.hora_inicio.isoformat("minutes"),
                "hora_fin": b.hora_fin.isoformat("minutes"),
            }
            for b in a.disponibilidad.bloques
        ],
    }


def reserva_json(reserva: Reserva) -> dict[str, Any]:
    return {
        "id": reserva.id,
        "maquina_id": reserva.maquina_id,
        "estado": reserva.estado.value,
        "limite_de_llegada": reserva.limite_de_llegada.isoformat(),
        **intervalo_json(reserva.intervalo),
    }


def ocupacion_json(ocupacion: OcupacionDelDia, estudiante_id: str) -> dict[str, Any]:
    return {
        "laboratorio": {
            "id": ocupacion.laboratorio.id,
            "nombre": ocupacion.laboratorio.nombre,
            "campus": ocupacion.laboratorio.campus,
        },
        "franjas_abiertas": [intervalo_json(i) for i in ocupacion.franjas_abiertas],
        "maquinas": [
            {
                "id": om.maquina.id,
                "codigo": om.maquina.codigo,
                "en_servicio": om.maquina.en_servicio,
                "reservas": [
                    {**intervalo_json(r.intervalo), "propia": r.estudiante_id == estudiante_id}
                    for r in om.reservas
                ],
            }
            for om in ocupacion.maquinas
        ],
    }


def cierre_json(cierre: CierreMensual, con_detalle: bool = True) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "anio": cierre.mes.anio,
        "mes": cierre.mes.numero,
        "cerrado_en": cierre.cerrado_en.isoformat(),
        "total": f"{cierre.total.monto:.2f}",
        "asistentes": len(cierre.liquidaciones),
        "con_horas_no_pagadas": len(cierre.con_horas_no_pagadas),
    }
    if con_detalle:
        datos["liquidaciones"] = [
            {
                "asistente_id": li.asistente_id,
                "nombre": li.nombre,
                "categoria": li.categoria.value,
                "horas_base": f"{li.horas_base:.2f}",
                "horas_con_recargo": f"{li.horas_con_recargo:.2f}",
                "horas_no_pagadas": f"{li.horas_no_pagadas:.2f}",
                "monto": f"{li.monto.monto:.2f}",
            }
            for li in cierre.liquidaciones
        ]
    return datos


def tarifario_json(tarifario: Tarifario) -> dict[str, Any]:
    return {
        "id": tarifario.id,
        "vigente_desde": tarifario.vigente_desde.isoformat(),
        "vigente_hasta": tarifario.vigente_hasta.isoformat() if tarifario.vigente_hasta else None,
        "tarifa_a": f"{tarifario.tarifa_de(Categoria.A).monto:.2f}",
        "tarifa_b": f"{tarifario.tarifa_de(Categoria.B).monto:.2f}",
        "porcentaje_recargo": f"{tarifario.porcentaje_recargo:.2f}",
    }


def convocatoria_json(c: Convocatoria, hoy: date) -> dict[str, Any]:
    return {
        "id": c.id,
        "semestre": c.semestre,
        "fecha_apertura": c.fecha_apertura.isoformat(),
        "fecha_cierre": c.fecha_cierre.isoformat(),
        "estado": c.estado.value,
        "abierta": c.esta_abierta_en(hoy),
    }


def postulacion_json(p: Postulacion) -> dict[str, Any]:
    return {
        "id": p.id,
        "convocatoria_id": p.convocatoria_id,
        "estudiante_id": p.estudiante_id,
        "nombre_estudiante": p.nombre_estudiante,
        "laboratorios_ids": list(p.laboratorios_ids),
        "disponibilidad": [
            {
                "dia": int(b.dia),
                "hora_inicio": b.hora_inicio.isoformat("minutes"),
                "hora_fin": b.hora_fin.isoformat("minutes"),
            }
            for b in p.disponibilidad.bloques
        ],
        "estado": p.estado.value,
        "entrevista": (
            {
                "entrevistador_id": p.entrevista.entrevistador_id,
                "fecha": p.entrevista.fecha.isoformat(),
                "resultado": p.entrevista.resultado,
            }
            if p.entrevista
            else None
        ),
    }


def oferta_json(o: OfertaDeTurno, nombres: dict[str, str] | None = None) -> dict[str, Any]:
    nombres = nombres or {}
    return {
        "id": o.id,
        "turno_id": o.turno_id,
        "laboratorio_id": o.laboratorio_id,
        "ofrecido_por": o.ofrecido_por,
        "ofrecido_por_nombre": nombres.get(o.ofrecido_por, o.ofrecido_por),
        "inicio_turno": o.inicio_turno.isoformat(),
        "estado": o.estado.value,
        "candidato_id": o.candidato_id,
        "candidato_nombre": nombres.get(o.candidato_id, o.candidato_id) if o.candidato_id else None,
    }


def reporte_uso_json(r: ReporteUsoLaboratorio) -> dict[str, Any]:
    return {
        "laboratorio": {
            "id": r.laboratorio.id,
            "nombre": r.laboratorio.nombre,
            "campus": r.laboratorio.campus,
        },
        "semana": str(r.semana),
        "lunes": r.semana.lunes.isoformat(),
        "en_servicio": r.en_servicio,
        "fuera_de_servicio": r.fuera_de_servicio,
        "maquinas": [
            {
                "id": um.maquina.id,
                "codigo": um.maquina.codigo,
                "estado": um.maquina.estado.value,
                "en_servicio": um.maquina.en_servicio,
                "estuvo_fuera_de_servicio": um.estuvo_fuera_de_servicio,
                "horas_fuera_de_servicio": um.minutos_fuera_de_servicio / 60,
                "horas_reservadas": um.minutos_reservados / 60,
                "horas_usadas": um.minutos_usados / 60,
            }
            for um in r.maquinas
        ],
    }
