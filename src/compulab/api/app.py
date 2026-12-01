"""API HTTP de CompuLab (adaptador de entrada).

Cada endpoint hace tres cosas y nada más:
  1. identifica al solicitante (cabecera ``X-Usuario-Id``, que simula la
     sesión del directorio institucional; ADR-0011);
  2. llama a un caso de uso o a una consulta;
  3. convierte el resultado (o el error de dominio) a JSON / HTTP.

Arranque:  uvicorn compulab.api.app:app_desde_entorno --factory
"""

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from compulab.api.composicion import Contenedor, contenedor_desde_entorno
from compulab.api.esquemas import (
    AbrirConvocatoriaEntrada,
    AsignarTurnoEntrada,
    CerrarMesEntrada,
    ConfigurarTarifarioEntrada,
    CorregirTopeEntrada,
    EstadoMaquinaEntrada,
    PostularseEntrada,
    RegistrarEntrevistaEntrada,
    ReservarMaquinaEntrada,
    ResolverCambioEntrada,
    ResolverPostulacionEntrada,
    RespuestaTurnoEntrada,
    carga_json,
    cierre_json,
    convocatoria_json,
    ocupacion_json,
    oferta_json,
    postulacion_json,
    reporte_uso_json,
    reserva_json,
    tarifario_json,
    turno_json,
    usuario_json,
)
from compulab.aplicacion.casos_uso.abrir_convocatoria import AbrirConvocatoriaComando
from compulab.aplicacion.casos_uso.asignar_turno import AsignarTurnoComando
from compulab.aplicacion.casos_uso.baja_asistente import BajaAsistenteComando
from compulab.aplicacion.casos_uso.cambiar_estado_maquina import CambiarEstadoMaquinaComando
from compulab.aplicacion.casos_uso.cancelar_reserva import CancelarReservaComando
from compulab.aplicacion.casos_uso.cancelar_turno import CancelarTurnoComando
from compulab.aplicacion.casos_uso.cerrar_mes import CerrarMesComando
from compulab.aplicacion.casos_uso.cerrar_semestre import CerrarSemestreComando
from compulab.aplicacion.casos_uso.configurar_tarifario import ConfigurarTarifarioComando
from compulab.aplicacion.casos_uso.corregir_tope import CorregirTopeComando
from compulab.aplicacion.casos_uso.marcar_asistencia import MarcarAsistenciaComando
from compulab.aplicacion.casos_uso.ofertar_turno import (
    OfrecerTurnoComando,
    RetirarOfertaComando,
    TomarOfertaComando,
)
from compulab.aplicacion.casos_uso.postularse import PostularseComando
from compulab.aplicacion.casos_uso.registrar_entrevista import RegistrarEntrevistaComando
from compulab.aplicacion.casos_uso.registrar_llegada import RegistrarLlegadaComando
from compulab.aplicacion.casos_uso.reservar_maquina import ReservarMaquinaComando
from compulab.aplicacion.casos_uso.resolver_cambio_turno import ResolverCambioTurnoComando
from compulab.aplicacion.casos_uso.resolver_postulacion import ResolverPostulacionComando
from compulab.aplicacion.casos_uso.responder_turno import ResponderTurnoComando
from compulab.dominio.comun.errores import (
    DatoInvalido,
    ErrorDeDominio,
    NoAutorizado,
    NoEncontrado,
    ReglaDeNegocioViolada,
)
from compulab.dominio.comun.tiempo import Mes, SemanaISO
from compulab.dominio.comun.usuario import Usuario
from compulab.dominio.horario.disponibilidad import BloqueDisponible, DiaSemana

registro = logging.getLogger("compulab.api")

CARPETA_WEB = Path(os.environ.get("COMPULAB_WEB", Path(__file__).resolve().parents[3] / "web"))
SEGUNDOS_ENTRE_LIBERACIONES = 60

# Error de dominio -> código HTTP. 409 "Conflict": los datos están bien, pero una
# regla del negocio impide la operación.
CODIGOS_HTTP: list[tuple[type[ErrorDeDominio], int]] = [
    (NoAutorizado, 403),
    (NoEncontrado, 404),
    (DatoInvalido, 422),
    (ReglaDeNegocioViolada, 409),
]


def codigo_http(error: ErrorDeDominio) -> int:
    for tipo, codigo in CODIGOS_HTTP:
        if isinstance(error, tipo):
            return codigo
    return 400


def crear_app(contenedor: Contenedor, liberar_en_segundo_plano: bool = True) -> FastAPI:
    @contextlib.asynccontextmanager
    async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
        tarea = None
        if liberar_en_segundo_plano:
            tarea = asyncio.create_task(_liberar_periodicamente(contenedor))
        yield
        if tarea:
            tarea.cancel()

    app = FastAPI(
        title="CompuLab",
        description="Administración de los laboratorios de la Escuela de Computación.",
        version="0.1.0",
        lifespan=ciclo_de_vida,
    )

    @app.exception_handler(ErrorDeDominio)
    async def error_de_dominio(_: Request, error: ErrorDeDominio) -> JSONResponse:
        return JSONResponse(
            status_code=codigo_http(error),
            content={"codigo": error.codigo, "mensaje": error.mensaje},
        )

    def solicitante(x_usuario_id: Annotated[str | None, Header()] = None) -> Usuario:
        usuario = contenedor.directorio.buscar(x_usuario_id or "")
        if usuario is None:
            raise HTTPException(status_code=401, detail="Debe identificarse para continuar.")
        return usuario

    Solicitante = Annotated[Usuario, Depends(solicitante)]
    nombres = {u.id: u.nombre for u in contenedor.directorio.listar()}
    consultas = contenedor.consultas

    def es_asistente(usuario: Usuario) -> bool:
        return consultas.asistente(usuario.id) is not None

    # --- Sesión -------------------------------------------------------------------
    @app.get("/api/salud")
    def salud() -> dict[str, str]:
        return {"estado": "ok"}

    @app.get("/api/usuarios")
    def usuarios() -> list[dict[str, Any]]:
        """Lista del directorio simulado, para elegir con quién entrar en la demo."""
        return [usuario_json(u, es_asistente(u)) for u in contenedor.directorio.listar()]

    @app.get("/api/yo")
    def yo(usuario: Solicitante) -> dict[str, Any]:
        return {
            **usuario_json(usuario, es_asistente(usuario)),
            "ahora": contenedor.reloj.ahora().isoformat(),
            "avisos": [
                {"asunto": n.asunto, "mensaje": n.mensaje}
                for n in consultas.avisos_de(usuario.id, 10)
            ],
        }

    @app.get("/api/laboratorios")
    def laboratorios() -> list[dict[str, str]]:
        return [
            {"id": lab.id, "nombre": lab.nombre, "campus": lab.campus}
            for lab in consultas.laboratorios()
        ]

    # --- Horario (CU-07 y CU-08) --------------------------------------------------
    @app.get("/api/laboratorios/{laboratorio_id}/horario")
    def horario(laboratorio_id: str, fecha: date, usuario: Solicitante) -> dict[str, Any]:
        semana = SemanaISO.de(fecha)
        turnos = consultas.horario(usuario, laboratorio_id, semana)
        return {
            "semana": str(semana),
            "lunes": semana.lunes.isoformat(),
            "turnos": [turno_json(t, nombres) for t in turnos],
        }

    @app.get("/api/asistentes")
    def asistentes(fecha: date, usuario: Solicitante) -> list[dict[str, Any]]:
        return [carga_json(c) for c in consultas.asistentes_con_carga(usuario, SemanaISO.de(fecha))]

    @app.patch("/api/asistentes/{asistente_id}/tope")
    def corregir_tope(
        asistente_id: str, entrada: CorregirTopeEntrada, usuario: Solicitante
    ) -> dict[str, float]:
        tope = contenedor.corregir_tope.ejecutar(
            CorregirTopeComando(usuario.id, asistente_id, entrada.nuevo_tope)
        )
        return {"tope_horas": float(tope)}

    @app.post("/api/asistentes/{asistente_id}/renuncia")
    def renunciar(asistente_id: str, usuario: Solicitante) -> dict[str, Any]:
        resultado = contenedor.baja_asistente.ejecutar(
            BajaAsistenteComando(usuario.id, asistente_id, es_renuncia=True)
        )
        return {
            "estado": resultado.estado.value,
            "turnos_liberados": resultado.turnos_liberados,
            "reservas_canceladas": resultado.reservas_canceladas,
        }

    @app.post("/api/asistentes/{asistente_id}/baja")
    def dar_de_baja(asistente_id: str, usuario: Solicitante) -> dict[str, Any]:
        resultado = contenedor.baja_asistente.ejecutar(
            BajaAsistenteComando(usuario.id, asistente_id, es_renuncia=False)
        )
        return {
            "estado": resultado.estado.value,
            "turnos_liberados": resultado.turnos_liberados,
            "reservas_canceladas": resultado.reservas_canceladas,
        }

    @app.post("/api/turnos", status_code=201)
    def asignar_turno(entrada: AsignarTurnoEntrada, usuario: Solicitante) -> dict[str, Any]:
        resultado = contenedor.asignar_turno.ejecutar(
            AsignarTurnoComando(solicitante_id=usuario.id, **entrada.model_dump())
        )
        return {
            "turno_id": resultado.turno_id,
            "estado": resultado.estado.value,
            "requiere_aceptacion": resultado.requiere_aceptacion,
        }

    @app.get("/api/mis-turnos")
    def mis_turnos(usuario: Solicitante) -> list[dict[str, Any]]:
        hoy = contenedor.reloj.ahora().date()
        return [turno_json(t, nombres) for t in consultas.turnos_del_asistente(usuario.id, hoy)]

    @app.post("/api/turnos/{turno_id}/respuesta")
    def responder_turno(
        turno_id: str, entrada: RespuestaTurnoEntrada, usuario: Solicitante
    ) -> dict[str, str]:
        estado = contenedor.responder_turno.ejecutar(
            ResponderTurnoComando(usuario.id, turno_id, entrada.acepta)
        )
        return {"estado": estado.value}

    # --- Reservas (CU-15, CU-16 y CU-16b) -----------------------------------------
    @app.get("/api/laboratorios/{laboratorio_id}/ocupacion")
    def ocupacion(laboratorio_id: str, fecha: date, usuario: Solicitante) -> dict[str, Any]:
        ocupacion = consultas.ocupacion(laboratorio_id, fecha, contenedor.reloj.ahora())
        return ocupacion_json(ocupacion, usuario.id)

    @app.post("/api/reservas", status_code=201)
    def reservar(entrada: ReservarMaquinaEntrada, usuario: Solicitante) -> dict[str, Any]:
        resultado = contenedor.reservar_maquina.ejecutar(
            ReservarMaquinaComando(usuario.id, entrada.maquina_id, entrada.inicio, entrada.fin)
        )
        return {
            "reserva_id": resultado.reserva_id,
            "estado": resultado.estado.value,
            "limite_de_llegada": resultado.limite_de_llegada.isoformat(),
        }

    @app.post("/api/reservas/{reserva_id}/llegada")
    def registrar_llegada(reserva_id: str, usuario: Solicitante) -> dict[str, str]:
        estado = contenedor.registrar_llegada.ejecutar(
            RegistrarLlegadaComando(usuario.id, reserva_id)
        )
        return {"estado": estado.value}

    @app.post("/api/turnos/{turno_id}/cancelar")
    def cancelar_turno(turno_id: str, usuario: Solicitante) -> dict[str, Any]:
        res = contenedor.cancelar_turno.ejecutar(CancelarTurnoComando(usuario.id, turno_id))
        return {"turno_id": res.turno_id, "reservas_canceladas": res.reservas_canceladas}

    @app.get("/api/mis-reservas")
    def mis_reservas(usuario: Solicitante) -> list[dict[str, Any]]:
        hoy = contenedor.reloj.ahora().date()
        return [reserva_json(r) for r in consultas.reservas_del_estudiante(usuario.id, hoy)]

    @app.post("/api/reservas/{reserva_id}/cancelar")
    def cancelar_reserva(reserva_id: str, usuario: Solicitante) -> dict[str, str]:
        estado = contenedor.cancelar_reserva.ejecutar(
            CancelarReservaComando(usuario.id, reserva_id)
        )
        return {"estado": estado.value}

    @app.post("/api/semestres/{semestre}/cierre")
    def cerrar_semestre(semestre: str, usuario: Solicitante) -> dict[str, Any]:
        res = contenedor.cerrar_semestre.ejecutar(CerrarSemestreComando(usuario.id, semestre))
        return {
            "semestre": res.semestre,
            "asistentes_finalizados": res.asistentes_finalizados,
            "turnos_liberados": res.turnos_liberados,
        }

    # --- Cierre de mes (CU-19) ----------------------------------------------------
    @app.get("/api/cierres")
    def cierres(usuario: Solicitante) -> list[dict[str, Any]]:
        return [cierre_json(c, con_detalle=False) for c in consultas.cierres(usuario)]

    @app.post("/api/cierres", status_code=201)
    def cerrar_mes(entrada: CerrarMesEntrada, usuario: Solicitante) -> dict[str, Any]:
        resultado = contenedor.cerrar_mes.ejecutar(
            CerrarMesComando(usuario.id, entrada.anio, entrada.mes)
        )
        return {**cierre_json(resultado.cierre), "archivo": Path(resultado.archivo).name}

    @app.get("/api/cierres/{anio}/{mes}")
    def cierre(anio: int, mes: int, usuario: Solicitante) -> dict[str, Any]:
        encontrado = consultas.cierre(usuario, Mes(anio, mes))
        if encontrado is None:
            raise NoEncontrado(f"El mes {anio}-{mes:02d} no está cerrado.")
        return cierre_json(encontrado)

    @app.get("/api/cierres/{anio}/{mes}/archivo")
    def archivo_becas(anio: int, mes: int, usuario: Solicitante) -> Response:
        """El archivo se regenera por el puerto ``ExportadorPlanilla`` desde el cierre guardado:
        el cierre es inmutable, así que cualquier réplica sirve exactamente el mismo archivo."""
        encontrado = consultas.cierre(usuario, Mes(anio, mes))
        if encontrado is None:
            raise NoEncontrado(f"El mes {anio}-{mes:02d} no está cerrado.")
        nombre = contenedor.exportador.nombre_de_archivo(encontrado)
        return Response(
            content=contenedor.exportador.contenido(encontrado),
            media_type=contenedor.exportador.tipo_contenido(),
            headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
        )

    @app.get("/api/tarifarios")
    def tarifarios(usuario: Solicitante) -> list[dict[str, Any]]:
        return [tarifario_json(t) for t in consultas.tarifarios(usuario)]

    @app.post("/api/tarifarios", status_code=201)
    def configurar_tarifario(
        entrada: ConfigurarTarifarioEntrada, usuario: Solicitante
    ) -> dict[str, Any]:
        tarifario = contenedor.configurar_tarifario.ejecutar(
            ConfigurarTarifarioComando(
                usuario.id,
                entrada.vigente_desde,
                entrada.vigente_hasta,
                entrada.tarifa_a,
                entrada.tarifa_b,
                entrada.porcentaje_recargo,
            )
        )
        return tarifario_json(tarifario)

    # --- Reclutamiento (CU-01 a CU-04) ---------------------------------------------
    @app.get("/api/convocatorias")
    def convocatorias(usuario: Solicitante) -> list[dict[str, Any]]:
        hoy = contenedor.reloj.ahora().date()
        return [convocatoria_json(c, hoy) for c in consultas.convocatorias()]

    @app.post("/api/convocatorias", status_code=201)
    def abrir_convocatoria(
        entrada: AbrirConvocatoriaEntrada, usuario: Solicitante
    ) -> dict[str, Any]:
        c = contenedor.abrir_convocatoria.ejecutar(
            AbrirConvocatoriaComando(usuario.id, entrada.semestre, entrada.fecha_cierre)
        )
        return convocatoria_json(c, contenedor.reloj.ahora().date())

    @app.get("/api/convocatorias/{convocatoria_id}/postulaciones")
    def postulaciones(convocatoria_id: str, usuario: Solicitante) -> list[dict[str, Any]]:
        return [
            postulacion_json(p)
            for p in consultas.postulaciones_de_convocatoria(usuario, convocatoria_id)
        ]

    @app.post("/api/convocatorias/{convocatoria_id}/postulaciones", status_code=201)
    def postularse(
        convocatoria_id: str, entrada: PostularseEntrada, usuario: Solicitante
    ) -> dict[str, Any]:
        bloques: list[BloqueDisponible] = []
        for b in entrada.bloques:
            try:
                dia_sem = DiaSemana(b.dia)
            except ValueError as err:
                raise DatoInvalido(f"Día de la semana inválido: {b.dia}.") from err
            bloques.append(BloqueDisponible(dia_sem, b.hora_inicio, b.hora_fin))
        p = contenedor.postularse.ejecutar(
            PostularseComando(
                usuario.id, convocatoria_id, tuple(entrada.laboratorios_ids), tuple(bloques)
            )
        )
        return postulacion_json(p)

    @app.get("/api/mis-postulaciones")
    def mis_postulaciones(usuario: Solicitante) -> list[dict[str, Any]]:
        return [postulacion_json(p) for p in consultas.mis_postulaciones(usuario.id)]

    @app.post("/api/postulaciones/{postulacion_id}/entrevista")
    def registrar_entrevista(
        postulacion_id: str, entrada: RegistrarEntrevistaEntrada, usuario: Solicitante
    ) -> dict[str, Any]:
        p = contenedor.registrar_entrevista.ejecutar(
            RegistrarEntrevistaComando(usuario.id, postulacion_id, entrada.resultado)
        )
        return postulacion_json(p)

    @app.post("/api/postulaciones/{postulacion_id}/resolucion")
    def resolver_postulacion(
        postulacion_id: str, entrada: ResolverPostulacionEntrada, usuario: Solicitante
    ) -> dict[str, str]:
        estado = contenedor.resolver_postulacion.ejecutar(
            ResolverPostulacionComando(
                usuario.id,
                postulacion_id,
                entrada.admitir,
                entrada.categoria,
                entrada.tope_horas_semanales,
            )
        )
        return {"estado": estado.value}

    # --- Cambios de turno y asistencia (CU-09 a CU-14) ----------------------------
    @app.get("/api/laboratorios/{laboratorio_id}/sin-cubrir")
    def turnos_sin_cubrir(
        laboratorio_id: str, fecha: date, usuario: Solicitante
    ) -> list[dict[str, Any]]:
        turnos = consultas.turnos_sin_cubrir(usuario, laboratorio_id, SemanaISO.de(fecha))
        return [turno_json(t, nombres) for t in turnos]

    @app.get("/api/laboratorios/{laboratorio_id}/ofertas")
    def ofertas_del_laboratorio(laboratorio_id: str, usuario: Solicitante) -> list[dict[str, Any]]:
        ofertas = consultas.ofertas_del_laboratorio(usuario, laboratorio_id)
        return [oferta_json(o, nombres) for o in ofertas]

    @app.post("/api/turnos/{turno_id}/oferta", status_code=201)
    def ofrecer_turno(turno_id: str, usuario: Solicitante) -> dict[str, Any]:
        oferta = contenedor.ofrecer_turno.ejecutar(OfrecerTurnoComando(usuario.id, turno_id))
        return oferta_json(oferta, nombres)

    @app.post("/api/ofertas/{oferta_id}/tomar")
    def tomar_oferta(oferta_id: str, usuario: Solicitante) -> dict[str, Any]:
        oferta = contenedor.tomar_oferta.ejecutar(TomarOfertaComando(usuario.id, oferta_id))
        return oferta_json(oferta, nombres)

    @app.post("/api/ofertas/{oferta_id}/retirar")
    def retirar_oferta(oferta_id: str, usuario: Solicitante) -> dict[str, Any]:
        oferta = contenedor.retirar_oferta.ejecutar(RetirarOfertaComando(usuario.id, oferta_id))
        return oferta_json(oferta, nombres)

    @app.post("/api/ofertas/{oferta_id}/resolucion")
    def resolver_cambio(
        oferta_id: str, entrada: ResolverCambioEntrada, usuario: Solicitante
    ) -> dict[str, str]:
        estado = contenedor.resolver_cambio.ejecutar(
            ResolverCambioTurnoComando(usuario.id, oferta_id, entrada.aprobar)
        )
        return {"estado": estado.value}

    @app.post("/api/turnos/{turno_id}/entrada")
    def marcar_entrada(turno_id: str, usuario: Solicitante) -> dict[str, str]:
        contenedor.marcar_entrada.ejecutar(MarcarAsistenciaComando(usuario.id, turno_id))
        return {"estado": "ENTRADA_MARCADA"}

    @app.post("/api/turnos/{turno_id}/salida")
    def marcar_salida(turno_id: str, usuario: Solicitante) -> dict[str, Any]:
        asistencia = contenedor.marcar_salida.ejecutar(
            MarcarAsistenciaComando(usuario.id, turno_id)
        )
        return {
            "asistencia_id": asistencia.id,
            "minutos_trabajados": asistencia.minutos_trabajados,
        }

    # --- Máquinas y reporte de uso (CU-17 y CU-18) --------------------------------
    @app.patch("/api/maquinas/{maquina_id}/estado")
    def cambiar_estado_maquina(
        maquina_id: str, entrada: EstadoMaquinaEntrada, usuario: Solicitante
    ) -> dict[str, Any]:
        res = contenedor.cambiar_estado_maquina.ejecutar(
            CambiarEstadoMaquinaComando(usuario.id, maquina_id, entrada.en_servicio)
        )
        return {
            "estado": res.estado.value,
            "reservas_canceladas": res.reservas_canceladas,
        }

    @app.get("/api/laboratorios/{laboratorio_id}/reporte-uso")
    def reporte_uso(laboratorio_id: str, fecha: date, usuario: Solicitante) -> dict[str, Any]:
        return reporte_uso_json(
            consultas.reporte_uso_maquinas(usuario, laboratorio_id, SemanaISO.de(fecha))
        )

    if CARPETA_WEB.is_dir():
        app.mount("/", StaticFiles(directory=CARPETA_WEB, html=True), name="web")
    return app


async def _liberar_periodicamente(contenedor: Contenedor) -> None:
    """Tareas de fondo (cada minuto): CU-16, CU-12 y CU-13."""
    while True:
        try:
            liberadas = await asyncio.to_thread(contenedor.liberar_reservas.ejecutar)
            if liberadas:
                registro.info("Se liberaron %s reservas por ausencia.", liberadas)
            vencidas = await asyncio.to_thread(contenedor.vencer_ofertas.ejecutar)
            if vencidas:
                registro.info("Se vencieron %s ofertas de turno.", vencidas)
            no_cubiertos = await asyncio.to_thread(contenedor.cerrar_no_cubiertos.ejecutar)
            if no_cubiertos:
                registro.info("Se cerraron %s turnos como no cubiertos.", no_cubiertos)
        except Exception:  # la tarea no debe morir por un fallo puntual
            registro.exception("Falló la tarea periódica en segundo plano.")
        await asyncio.sleep(SEGUNDOS_ENTRE_LIBERACIONES)


def app_desde_entorno() -> FastAPI:
    logging.basicConfig(level=logging.INFO)
    return crear_app(contenedor_desde_entorno())
