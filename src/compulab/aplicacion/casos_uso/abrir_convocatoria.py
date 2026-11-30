"""CU-01 Abrir convocatoria (docs/02-casos-de-uso.md).

El coordinador de soporte abre la convocatoria del semestre, con una fecha de
cierre. Solo hay una abierta por semestre.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from compulab.aplicacion.casos_uso.comun import identificar
from compulab.aplicacion.puertos import DirectorioInstitucional, FabricaDeUnidadDeTrabajo, Reloj
from compulab.dominio.comun.errores import ConvocatoriaYaAbierta, NoAutorizado
from compulab.dominio.reclutamiento.convocatoria import Convocatoria


@dataclass(frozen=True, slots=True)
class AbrirConvocatoriaComando:
    solicitante_id: str
    semestre: str
    fecha_cierre: date


class AbrirConvocatoria:
    def __init__(
        self,
        fabrica_uow: FabricaDeUnidadDeTrabajo,
        directorio: DirectorioInstitucional,
        reloj: Reloj,
    ) -> None:
        self._fabrica_uow = fabrica_uow
        self._directorio = directorio
        self._reloj = reloj

    def ejecutar(self, comando: AbrirConvocatoriaComando) -> Convocatoria:
        solicitante = identificar(self._directorio, comando.solicitante_id)
        if not solicitante.puede_administrar_reclutamiento():
            raise NoAutorizado("Solo la Coordinación de Soporte puede abrir convocatorias.")
        hoy = self._reloj.ahora().date()
        with self._fabrica_uow() as uow:
            abierta = uow.convocatorias.abierta()
            if abierta is not None and abierta.esta_abierta_en(hoy):
                raise ConvocatoriaYaAbierta(
                    f"Ya hay una convocatoria abierta ({abierta.semestre})."
                )
            if abierta is not None:
                abierta.cerrar()
                uow.convocatorias.actualizar(abierta)
            convocatoria = Convocatoria(
                id=uow.convocatorias.siguiente_id(),
                semestre=comando.semestre,
                fecha_apertura=hoy,
                fecha_cierre=comando.fecha_cierre,
            )
            uow.convocatorias.agregar(convocatoria)
            uow.confirmar()
            return convocatoria
