"""Invariantes de Convocatoria, Entrevista y Postulacion (reclutamiento)."""

from datetime import date, datetime, time
from decimal import Decimal

import pytest

from compulab.dominio.comun.errores import DatoInvalido, TransicionInvalida
from compulab.dominio.horario.asistente import Categoria, EstadoAsistente
from compulab.dominio.horario.disponibilidad import BloqueDisponible, DiaSemana, Disponibilidad
from compulab.dominio.reclutamiento.convocatoria import Convocatoria, EstadoConvocatoria
from compulab.dominio.reclutamiento.postulacion import (
    Entrevista,
    EstadoPostulacion,
    Postulacion,
)


def _disp() -> Disponibilidad:
    return Disponibilidad([BloqueDisponible(DiaSemana.LUNES, time(8, 0), time(12, 0))])


class TestConvocatoria:
    def test_cierre_anterior_a_apertura_falla(self):
        with pytest.raises(DatoInvalido):
            Convocatoria("C1", "2027-I", date(2026, 11, 10), date(2026, 11, 9))

    def test_esta_abierta_segun_fecha_y_estado(self):
        c = Convocatoria("C1", "2027-I", date(2026, 11, 1), date(2026, 11, 15))
        assert c.esta_abierta_en(date(2026, 11, 15))
        assert not c.esta_abierta_en(date(2026, 11, 16))
        c.cerrar()
        assert c.estado is EstadoConvocatoria.CERRADA
        assert not c.esta_abierta_en(date(2026, 11, 10))


class TestPostulacion:
    def test_exige_al_menos_un_laboratorio_y_un_bloque(self):
        with pytest.raises(DatoInvalido):
            Postulacion("P1", "C1", "E1", "Ana", [], _disp())
        with pytest.raises(DatoInvalido):
            Postulacion("P1", "C1", "E1", "Ana", ["LAB-1"], Disponibilidad([]))

    def test_entrevista_y_admision_crea_asistente(self):
        p = Postulacion("P1", "C1", "E1", "Ana", ["LAB-1"], _disp())
        p.registrar_entrevista(Entrevista("SOP", datetime(2026, 11, 14, 10, 0), "Recomendada"))
        assert p.estado is EstadoPostulacion.ENTREVISTADA

        asistente = p.admitir(Categoria.A, Decimal(12))
        assert p.estado is EstadoPostulacion.ADMITIDA
        assert asistente.id == "E1"
        assert asistente.estado is EstadoAsistente.ACTIVO
        assert asistente.tope_horas_semanales == Decimal(12)

        with pytest.raises(TransicionInvalida):
            p.rechazar()
        with pytest.raises(TransicionInvalida):
            p.registrar_entrevista(Entrevista("SOP", datetime(2026, 11, 15, 10, 0), "Otra"))
