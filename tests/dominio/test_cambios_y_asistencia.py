"""Invariantes de OfertaDeTurno y marcas de asistencia en Turno."""

from datetime import datetime, timedelta

import pytest

from compulab.dominio.comun.errores import (
    DatoInvalido,
    OfertaVencida,
    OfertaYaTomada,
    TransicionInvalida,
)
from compulab.dominio.horario.oferta import EstadoOferta, OfertaDeTurno
from compulab.dominio.horario.turno import EstadoTurno, Turno
from tests.dobles import dia, en


class TestOfertaDeTurno:
    def _oferta(self) -> OfertaDeTurno:
        return OfertaDeTurno("OF-1", "T-1", "LAB-1", "A1", en(dia(2), 8, 10).inicio)

    def test_tomar_y_aprobar(self):
        o = self._oferta()
        o.tomar("A2", o.inicio_turno - timedelta(hours=30))
        assert o.estado is EstadoOferta.TOMADA
        assert o.candidato_id == "A2"
        assert o.aprobar() == "A2"
        assert o.estado is EstadoOferta.APROBADA

    def test_no_se_toma_propia_ni_ya_tomada_ni_vencida(self):
        o = self._oferta()
        antes = o.inicio_turno - timedelta(hours=30)
        with pytest.raises(DatoInvalido):
            o.tomar("A1", antes)
        with pytest.raises(OfertaVencida):
            o.tomar("A2", o.inicio_turno - timedelta(hours=10))
        o.tomar("A2", antes)
        with pytest.raises(OfertaYaTomada):
            o.tomar("A3", antes)

    def test_vencer_24_horas_antes(self):
        o = self._oferta()
        assert not o.vencer(o.inicio_turno - timedelta(hours=25))
        assert o.vencer(o.inicio_turno - timedelta(hours=24))
        assert o.estado is EstadoOferta.VENCIDA


class TestMarcasDeTurno:
    def test_entrada_y_salida_pasan_a_cubierto(self):
        i = en(dia(0), 8, 12)
        t = Turno("T-1", "LAB-1", "A1", i, EstadoTurno.CONFIRMADO, "CL1")
        t.registrar_entrada(datetime.combine(dia(0), i.inicio.time()))
        entrada, salida = t.registrar_salida(datetime.combine(dia(0), i.fin.time()))
        assert entrada == i.inicio
        assert salida == i.fin
        assert t.estado is EstadoTurno.CUBIERTO

    def test_salida_sin_entrada_falla(self):
        i = en(dia(0), 8, 12)
        t = Turno("T-1", "LAB-1", "A1", i, EstadoTurno.CONFIRMADO, "CL1")
        with pytest.raises(TransicionInvalida):
            t.registrar_salida(i.fin)


class TestTurnoEnCursoYCaido:
    """RF-21 ("el asistente de turno") y RF-20 ("si el turno se cae")."""

    def _turno(self, estado: EstadoTurno = EstadoTurno.CONFIRMADO) -> Turno:
        return Turno("T-1", "LAB-1", "A1", en(dia(0), 8, 12), estado, "CL1")

    def test_en_curso_desde_el_inicio_hasta_antes_del_fin(self):
        t = self._turno()
        assert not t.esta_en_curso(t.intervalo.inicio - timedelta(minutes=1))
        assert t.esta_en_curso(t.intervalo.inicio)
        assert not t.esta_en_curso(t.intervalo.fin)

    def test_un_pendiente_no_esta_en_curso(self):
        t = self._turno(EstadoTurno.PENDIENTE_ACEPTACION)
        assert not t.esta_en_curso(t.intervalo.inicio)

    def test_se_cae_a_los_15_minutos_sin_entrada(self):
        t = self._turno()
        assert not t.se_cayo(t.intervalo.inicio + timedelta(minutes=14))
        assert t.se_cayo(t.intervalo.inicio + timedelta(minutes=15))

    def test_con_entrada_no_se_cae(self):
        t = self._turno()
        t.registrar_entrada(t.intervalo.inicio + timedelta(minutes=5))
        assert not t.se_cayo(t.intervalo.inicio + timedelta(minutes=30))

    def test_abre_el_laboratorio_mientras_no_se_haya_caido(self):
        t = self._turno()
        assert t.abre_el_laboratorio(t.intervalo.inicio + timedelta(minutes=14))
        assert not t.abre_el_laboratorio(t.intervalo.inicio + timedelta(minutes=15))
        t.registrar_entrada(t.intervalo.inicio + timedelta(minutes=20))
        assert t.abre_el_laboratorio(t.intervalo.inicio + timedelta(minutes=20))
        assert not self._turno(EstadoTurno.PENDIENTE_ACEPTACION).abre_el_laboratorio(
            t.intervalo.inicio
        )
