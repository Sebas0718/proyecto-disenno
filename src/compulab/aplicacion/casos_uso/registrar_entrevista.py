"""CU-03 Registrar entrevista (docs/02-casos-de-uso.md).

El coordinador de soporte registra quién hizo la entrevista, cuándo y con qué
resultado.
"""

from __future__ import annotations

from dataclasses import dataclass

from compulab.aplicacion.casos_uso.comun import existente, identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo, Reloj
from compulab.dominio.comun.errores import NoAutorizado
from compulab.dominio.reclutamiento.postulacion import Entrevista, Postulacion


@dataclass(frozen=True, slots=True)
class RegistrarEntrevistaComando:
    solicitante_id: str
    postulacion_id: str
    resultado: str


class RegistrarEntrevista:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: RegistrarEntrevistaComando) -> Postulacion:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_administrar_reclutamiento():
            raise NoAutorizado("Solo la Coordinación de Soporte puede registrar entrevistas.")
        with self._fabrica_uow() as uow:
            postulacion = existente(
                uow.postulaciones.obtener(comando.postulacion_id),
                f"la postulación {comando.postulacion_id}",
            )
            postulacion.registrar_entrevista(
                Entrevista(
                    entrevistador_id=solicitante.id,
                    fecha=self._reloj.ahora(),
                    resultado=comando.resultado,
                )
            )
            uow.postulaciones.actualizar(postulacion)
            uow.confirmar()
            return postulacion
