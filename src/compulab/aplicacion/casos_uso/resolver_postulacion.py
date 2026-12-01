"""CU-04 Resolver postulación (docs/02-casos-de-uso.md).

Si la admite, crea (o reactiva) un Asistente ACTIVO con su categoría, el tope
semanal que fijó Becas y la disponibilidad de la postulación. Si no, la rechaza.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import (
    DirectorioInstitucional,
    FabricaDeUnidadDeTrabajo,
    Notificador,
)
from compulab.dominio.comun.errores import DatoInvalido, NoAutorizado
from compulab.dominio.horario.asistente import Categoria
from compulab.dominio.reclutamiento.postulacion import EstadoPostulacion


@dataclass(frozen=True, slots=True)
class ResolverPostulacionComando:
    solicitante_id: str
    postulacion_id: str
    admitir: bool
    categoria: Categoria | None = None
    tope_horas_semanales: Decimal | None = None


class ResolverPostulacion:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        notificador: Notificador,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._notificador = notificador

    def ejecutar(self, comando: ResolverPostulacionComando) -> EstadoPostulacion:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_administrar_reclutamiento():
            raise NoAutorizado("Solo la Coordinación de Soporte puede resolver postulaciones.")

        with self._fabrica_uow() as uow:
            postulacion = existente(
                uow.postulaciones.obtener(comando.postulacion_id),
                f"la postulación {comando.postulacion_id}",
            )
            if comando.admitir:
                if comando.categoria is None or comando.tope_horas_semanales is None:
                    raise DatoInvalido(
                        "Para admitir debe indicar categoría y tope de horas semanales."
                    )
                convocatoria = uow.convocatorias.obtener(postulacion.convocatoria_id)
                semestre = convocatoria.semestre if convocatoria is not None else None
                asistente = postulacion.admitir(
                    comando.categoria, comando.tope_horas_semanales, semestre=semestre
                )
                if uow.asistentes.obtener(asistente.id) is None:
                    uow.asistentes.agregar(asistente)
                else:
                    uow.asistentes.actualizar(asistente)
            else:
                postulacion.rechazar()
            uow.postulaciones.actualizar(postulacion)
            uow.confirmar()

        asunto = "Postulación admitida" if comando.admitir else "Resultado de postulación"
        mensaje = (
            f"Fue admitido como asistente categoría {comando.categoria.value} "
            f"con tope de {comando.tope_horas_semanales} h semanales."
            if comando.admitir and comando.categoria is not None
            else "Su postulación fue rechazada en esta convocatoria."
        )
        self._notificador.notificar(postulacion.estudiante_id, asunto, mensaje)
        return postulacion.estado
