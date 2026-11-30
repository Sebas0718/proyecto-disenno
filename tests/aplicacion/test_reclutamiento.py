"""Pruebas de CU-01 a CU-04 (reclutamiento)."""

from datetime import date, time, timedelta
from decimal import Decimal

import pytest

from compulab.aplicacion.casos_uso.abrir_convocatoria import (
    AbrirConvocatoria,
    AbrirConvocatoriaComando,
)
from compulab.aplicacion.casos_uso.postularse import Postularse, PostularseComando
from compulab.aplicacion.casos_uso.registrar_entrevista import (
    RegistrarEntrevista,
    RegistrarEntrevistaComando,
)
from compulab.aplicacion.casos_uso.resolver_postulacion import (
    ResolverPostulacion,
    ResolverPostulacionComando,
)
from compulab.dominio.comun.errores import (
    ConvocatoriaCerrada,
    ConvocatoriaYaAbierta,
    DatoInvalido,
    NoAutorizado,
    PostulacionDuplicada,
)
from compulab.dominio.horario.asistente import Categoria
from compulab.dominio.horario.disponibilidad import BloqueDisponible, DiaSemana
from compulab.dominio.reclutamiento.postulacion import EstadoPostulacion
from tests.dobles import AHORA, Escenario


@pytest.fixture
def esc() -> Escenario:
    return Escenario()


def _bloques() -> tuple[BloqueDisponible, ...]:
    return (BloqueDisponible(DiaSemana.LUNES, time(8, 0), time(12, 0)),)


def test_flujo_completo_reclutamiento(esc: Escenario):
    abrir = AbrirConvocatoria(esc.fabrica, esc.directorio, esc.reloj)
    cierre = AHORA.date() + timedelta(days=7)
    conv = abrir.ejecutar(AbrirConvocatoriaComando("SOP", "2027-I", cierre))

    postular = Postularse(esc.fabrica, esc.directorio, esc.reloj)
    post = postular.ejecutar(PostularseComando("E1", conv.id, ("LAB-1",), _bloques()))
    assert post.estado is EstadoPostulacion.PENDIENTE

    entrevistar = RegistrarEntrevista(esc.fabrica, esc.directorio, esc.reloj)
    post_ent = entrevistar.ejecutar(RegistrarEntrevistaComando("SOP", post.id, "Buen perfil"))
    assert post_ent.estado is EstadoPostulacion.ENTREVISTADA
    assert post_ent.entrevista is not None

    resolver = ResolverPostulacion(esc.fabrica, esc.directorio, esc.notificador)
    estado = resolver.ejecutar(
        ResolverPostulacionComando("SOP", post.id, True, Categoria.A, Decimal(10))
    )
    assert estado is EstadoPostulacion.ADMITIDA
    assert "E1" in esc.almacen.asistentes
    assert any(dest == "E1" for dest, _, _ in esc.notificador.enviados)


def test_no_se_abren_dos_convocatorias_a_la_vez(esc: Escenario):
    abrir = AbrirConvocatoria(esc.fabrica, esc.directorio, esc.reloj)
    abrir.ejecutar(AbrirConvocatoriaComando("SOP", "2027-I", AHORA.date() + timedelta(days=7)))
    with pytest.raises(ConvocatoriaYaAbierta):
        abrir.ejecutar(
            AbrirConvocatoriaComando("SOP", "2027-II", AHORA.date() + timedelta(days=14))
        )


def test_rechazado_puede_volver_a_postularse_en_otro_semestre(esc: Escenario):
    abrir = AbrirConvocatoria(esc.fabrica, esc.directorio, esc.reloj)
    postular = Postularse(esc.fabrica, esc.directorio, esc.reloj)
    resolver = ResolverPostulacion(esc.fabrica, esc.directorio, esc.notificador)

    c1 = abrir.ejecutar(AbrirConvocatoriaComando("SOP", "2027-I", AHORA.date() + timedelta(days=5)))
    p1 = postular.ejecutar(PostularseComando("E1", c1.id, ("LAB-1",), _bloques()))
    with pytest.raises(PostulacionDuplicada):
        postular.ejecutar(PostularseComando("E1", c1.id, ("LAB-1",), _bloques()))
    resolver.ejecutar(ResolverPostulacionComando("SOP", p1.id, False))

    esc.reloj.momento += timedelta(days=10)
    c2 = abrir.ejecutar(AbrirConvocatoriaComando("SOP", "2027-II", date(2026, 12, 15)))
    p2 = postular.ejecutar(PostularseComando("E1", c2.id, ("LAB-2",), _bloques()))
    assert p2.estado is EstadoPostulacion.PENDIENTE


def test_no_se_postula_a_convocatoria_vencida_y_solo_estudiantes_postulan(esc: Escenario):
    abrir = AbrirConvocatoria(esc.fabrica, esc.directorio, esc.reloj)
    c1 = abrir.ejecutar(AbrirConvocatoriaComando("SOP", "2027-I", AHORA.date() + timedelta(days=1)))
    postular = Postularse(esc.fabrica, esc.directorio, esc.reloj)

    with pytest.raises(NoAutorizado):
        postular.ejecutar(PostularseComando("CL1", c1.id, ("LAB-1",), _bloques()))

    esc.reloj.momento += timedelta(days=5)
    with pytest.raises(ConvocatoriaCerrada):
        postular.ejecutar(PostularseComando("E1", c1.id, ("LAB-1",), _bloques()))


def test_admitir_sin_categoria_o_tope_falla(esc: Escenario):
    abrir = AbrirConvocatoria(esc.fabrica, esc.directorio, esc.reloj)
    c = abrir.ejecutar(AbrirConvocatoriaComando("SOP", "2027-I", AHORA.date() + timedelta(days=5)))
    p = Postularse(esc.fabrica, esc.directorio, esc.reloj).ejecutar(
        PostularseComando("E1", c.id, ("LAB-1",), _bloques())
    )
    resolver = ResolverPostulacion(esc.fabrica, esc.directorio, esc.notificador)
    with pytest.raises(DatoInvalido):
        resolver.ejecutar(ResolverPostulacionComando("SOP", p.id, True))
