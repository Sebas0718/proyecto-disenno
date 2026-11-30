"""CU-02 Postularse (docs/02-casos-de-uso.md).

Un estudiante elige los bloques semanales en que podría trabajar y los
laboratorios que le sirven. Un rechazado puede volver a postularse en otro
semestre sin restricción.
"""

from __future__ import annotations

from dataclasses import dataclass

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo, Reloj
from compulab.dominio.comun.errores import (
    ConvocatoriaCerrada,
    NoAutorizado,
    PostulacionDuplicada,
)
from compulab.dominio.horario.disponibilidad import BloqueDisponible, Disponibilidad
from compulab.dominio.reclutamiento.postulacion import Postulacion


@dataclass(frozen=True, slots=True)
class PostularseComando:
    solicitante_id: str
    convocatoria_id: str
    laboratorios_ids: tuple[str, ...]
    bloques: tuple[BloqueDisponible, ...]


class Postularse:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: PostularseComando) -> Postulacion:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_reservar():
            raise NoAutorizado("Solo los estudiantes pueden postularse como asistentes.")
        hoy = self._reloj.ahora().date()
        with self._fabrica_uow() as uow:
            convocatoria = existente(
                uow.convocatorias.obtener(comando.convocatoria_id),
                f"la convocatoria {comando.convocatoria_id}",
            )
            if not convocatoria.esta_abierta_en(hoy):
                raise ConvocatoriaCerrada("La convocatoria no está abierta.")
            if uow.postulaciones.del_estudiante_en(convocatoria.id, solicitante.id) is not None:
                raise PostulacionDuplicada("Ya registró una postulación en esta convocatoria.")
            for lab_id in comando.laboratorios_ids:
                existente(uow.laboratorios.obtener(lab_id), f"el laboratorio {lab_id}")
            postulacion = Postulacion(
                id=uow.postulaciones.siguiente_id(),
                convocatoria_id=convocatoria.id,
                estudiante_id=solicitante.id,
                nombre_estudiante=solicitante.nombre,
                laboratorios_ids=comando.laboratorios_ids,
                disponibilidad=Disponibilidad(comando.bloques),
            )
            uow.postulaciones.agregar(postulacion)
            uow.confirmar()
            return postulacion
