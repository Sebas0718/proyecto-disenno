"""Raíz de composición: el ÚNICO lugar que conoce las clases concretas.

Aquí se decide qué adaptador recibe cada puerto (inyección de dependencias
manual, sin framework). Cambiar PostgreSQL por memoria, o el CSV por otro
formato, es cambiar una línea aquí; ningún caso de uso se entera.

Variables de entorno:
    COMPULAB_ALMACEN      "postgres" o "memoria" (por defecto: memoria)
    COMPULAB_DB_URL       URL de PostgreSQL (si el almacén es postgres)
    COMPULAB_DATOS_DEMO   "1" para cargar los datos de demostración si la base está vacía
    COMPULAB_ARCHIVOS     carpeta donde se escriben los CSV para Becas
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from compulab.aplicacion.casos_uso.abrir_convocatoria import AbrirConvocatoria
from compulab.aplicacion.casos_uso.asignar_turno import AsignarTurno
from compulab.aplicacion.casos_uso.baja_asistente import BajaAsistente
from compulab.aplicacion.casos_uso.cambiar_estado_maquina import CambiarEstadoMaquina
from compulab.aplicacion.casos_uso.cancelar_reserva import CancelarReserva
from compulab.aplicacion.casos_uso.cancelar_turno import CancelarTurno
from compulab.aplicacion.casos_uso.cerrar_mes import CerrarMes
from compulab.aplicacion.casos_uso.cerrar_semestre import CerrarSemestre
from compulab.aplicacion.casos_uso.configurar_tarifario import ConfigurarTarifario
from compulab.aplicacion.casos_uso.corregir_tope import CorregirTope
from compulab.aplicacion.casos_uso.liberar_reservas import LiberarReservasNoPresentadas
from compulab.aplicacion.casos_uso.marcar_asistencia import (
    CerrarTurnosNoCubiertos,
    MarcarEntrada,
    MarcarSalida,
)
from compulab.aplicacion.casos_uso.ofertar_turno import (
    OfrecerTurno,
    RetirarOferta,
    TomarOferta,
    VencerOfertas,
)
from compulab.aplicacion.casos_uso.postularse import Postularse
from compulab.aplicacion.casos_uso.registrar_entrevista import RegistrarEntrevista
from compulab.aplicacion.casos_uso.registrar_llegada import RegistrarLlegada
from compulab.aplicacion.casos_uso.reservar_maquina import ReservarMaquina
from compulab.aplicacion.casos_uso.resolver_cambio_turno import ResolverCambioTurno
from compulab.aplicacion.casos_uso.resolver_postulacion import ResolverPostulacion
from compulab.aplicacion.casos_uso.responder_turno import ResponderTurnoPendiente
from compulab.aplicacion.consultas import Consultas
from compulab.aplicacion.puertos import (
    DirectorioInstitucional,
    ExportadorPlanilla,
    FabricaDeUnidadDeTrabajo,
    Notificador,
    Reloj,
)
from compulab.infraestructura.datos_demo import cargar_datos_demo, usuarios_demo
from compulab.infraestructura.exportador_csv import ExportadorCsvBecas
from compulab.infraestructura.memoria import AlmacenEnMemoria, fabrica_en_memoria
from compulab.infraestructura.servicios import (
    DirectorioEnMemoria,
    NotificadorPersistente,
    RelojDelSistema,
)


@dataclass(frozen=True)
class Contenedor:
    """Todo lo que la API necesita, ya armado (solo puertos y casos de uso)."""

    directorio: DirectorioInstitucional
    notificador: Notificador
    exportador: ExportadorPlanilla
    reloj: Reloj
    consultas: Consultas
    asignar_turno: AsignarTurno
    cancelar_turno: CancelarTurno
    responder_turno: ResponderTurnoPendiente
    reservar_maquina: ReservarMaquina
    registrar_llegada: RegistrarLlegada
    cancelar_reserva: CancelarReserva
    liberar_reservas: LiberarReservasNoPresentadas
    cerrar_mes: CerrarMes
    corregir_tope: CorregirTope
    baja_asistente: BajaAsistente
    cerrar_semestre: CerrarSemestre
    configurar_tarifario: ConfigurarTarifario
    abrir_convocatoria: AbrirConvocatoria
    postularse: Postularse
    registrar_entrevista: RegistrarEntrevista
    resolver_postulacion: ResolverPostulacion
    ofrecer_turno: OfrecerTurno
    tomar_oferta: TomarOferta
    retirar_oferta: RetirarOferta
    vencer_ofertas: VencerOfertas
    resolver_cambio: ResolverCambioTurno
    marcar_entrada: MarcarEntrada
    marcar_salida: MarcarSalida
    cerrar_no_cubiertos: CerrarTurnosNoCubiertos
    cambiar_estado_maquina: CambiarEstadoMaquina


def construir_contenedor(
    fabrica_uow: FabricaDeUnidadDeTrabajo,
    reloj: Reloj,
    carpeta_archivos: Path,
    directorio: DirectorioInstitucional | None = None,
    notificador: Notificador | None = None,
    exportador: ExportadorPlanilla | None = None,
) -> Contenedor:
    directorio = directorio or DirectorioEnMemoria(usuarios_demo())
    notificador = notificador or NotificadorPersistente(fabrica_uow, reloj)
    exportador = exportador or ExportadorCsvBecas(carpeta_archivos)
    return Contenedor(
        directorio=directorio,
        notificador=notificador,
        exportador=exportador,
        reloj=reloj,
        consultas=Consultas(fabrica_uow),
        asignar_turno=AsignarTurno(fabrica_uow, directorio, reloj, notificador),
        cancelar_turno=CancelarTurno(fabrica_uow, directorio, reloj, notificador),
        responder_turno=ResponderTurnoPendiente(fabrica_uow, directorio, reloj, notificador),
        reservar_maquina=ReservarMaquina(fabrica_uow, directorio, reloj),
        registrar_llegada=RegistrarLlegada(fabrica_uow, directorio, reloj),
        cancelar_reserva=CancelarReserva(fabrica_uow, directorio, reloj),
        liberar_reservas=LiberarReservasNoPresentadas(fabrica_uow, reloj),
        cerrar_mes=CerrarMes(fabrica_uow, directorio, reloj, notificador, exportador),
        corregir_tope=CorregirTope(fabrica_uow, directorio, reloj),
        baja_asistente=BajaAsistente(fabrica_uow, directorio, reloj, notificador),
        cerrar_semestre=CerrarSemestre(fabrica_uow, directorio, reloj, notificador),
        configurar_tarifario=ConfigurarTarifario(fabrica_uow, directorio),
        abrir_convocatoria=AbrirConvocatoria(fabrica_uow, directorio, reloj),
        postularse=Postularse(fabrica_uow, directorio, reloj),
        registrar_entrevista=RegistrarEntrevista(fabrica_uow, directorio, reloj),
        resolver_postulacion=ResolverPostulacion(fabrica_uow, directorio, notificador),
        ofrecer_turno=OfrecerTurno(fabrica_uow, directorio, reloj),
        tomar_oferta=TomarOferta(fabrica_uow, directorio, reloj, notificador),
        retirar_oferta=RetirarOferta(fabrica_uow, directorio),
        vencer_ofertas=VencerOfertas(fabrica_uow, reloj, notificador),
        resolver_cambio=ResolverCambioTurno(fabrica_uow, directorio, reloj, notificador),
        marcar_entrada=MarcarEntrada(fabrica_uow, directorio, reloj),
        marcar_salida=MarcarSalida(fabrica_uow, directorio, reloj),
        cerrar_no_cubiertos=CerrarTurnosNoCubiertos(fabrica_uow, directorio, reloj, notificador),
        cambiar_estado_maquina=CambiarEstadoMaquina(fabrica_uow, directorio, reloj, notificador),
    )


def fabrica_desde_entorno() -> FabricaDeUnidadDeTrabajo:
    almacen = os.environ.get("COMPULAB_ALMACEN", "memoria")
    if almacen == "postgres":
        from compulab.infraestructura.postgres import fabrica_postgres

        return fabrica_postgres(os.environ["COMPULAB_DB_URL"])
    if almacen == "memoria":
        return fabrica_en_memoria(AlmacenEnMemoria())
    raise ValueError(f"COMPULAB_ALMACEN desconocido: {almacen!r}")


def contenedor_desde_entorno() -> Contenedor:
    reloj = RelojDelSistema()
    fabrica = fabrica_desde_entorno()
    if os.environ.get("COMPULAB_DATOS_DEMO", "1") == "1":
        with fabrica() as uow:
            if cargar_datos_demo(uow, reloj.ahora()):
                uow.confirmar()
    carpeta = Path(os.environ.get("COMPULAB_ARCHIVOS", "archivos"))
    return construir_contenedor(fabrica, reloj, carpeta)
