# 7. Componentes

Un **componente** es una parte del sistema con una responsabilidad clara y una interfaz
(lo que ofrece y lo que necesita). En CompuLab, los componentes son los paquetes de
Python, y las interfaces que necesitan son los **puertos**.

## 7.1 Diagrama de componentes

```mermaid
flowchart TB
    subgraph web["web/ (pantallas)"]
      UI[Vistas: horario, turnos, reservas,<br/>reclutamiento, cierre]
      CLI[api.js · cliente HTTP]
      UI --> CLI
    end

    subgraph api["compulab.api"]
      APP[app.py · endpoints<br/>errores → HTTP]
      COMP[composicion.py<br/>raíz de composición]
      ESQ[esquemas.py]
      APP --> ESQ
      APP --> COMP
    end

    subgraph aplicacion["compulab.aplicacion"]
      CU[Casos de uso del núcleo<br/>AsignarTurno · ResponderTurnoPendiente<br/>ReservarMaquina · RegistrarLlegada · LiberarReservasNoPresentadas · CerrarMes<br/>y los breves: reclutamiento, tope y bajas, ofertas,<br/>asistencia, máquinas, tarifas]
      CON[Consultas]
      P{{Puertos<br/>UnidadDeTrabajo · Repositorio* · Reloj<br/>Notificador · DirectorioInstitucional · ExportadorPlanilla}}
      CU --> P
      CON --> P
    end

    subgraph dominio["compulab.dominio"]
      HOR[horario<br/>Asistente · Turno · PoliticaDeAsignacion · OfertaDeTurno]
      RES[reservas<br/>Maquina · Reserva · PoliticaDeReserva]
      PAG[pagos<br/>Tarifario · LiquidadorMensual · CierreMensual]
      COM[comun<br/>IntervaloTiempo · Dinero · Usuario · errores]
      REC[reclutamiento<br/>Convocatoria · Postulacion]
      HOR --> COM
      RES --> COM
      RES --> HOR
      PAG --> COM
      PAG --> HOR
      REC --> COM
      REC --> HOR
    end

    subgraph infra["compulab.infraestructura"]
      MEM[memoria · repos en memoria]
      PGA[postgres · repos SQL]
      SRV[servicios · reloj, notificador, directorio]
      CSV[exportador_csv]
      DEMO[datos_demo]
    end

    CLI -->|HTTP JSON| APP
    APP --> CU & CON
    CU --> HOR & RES & PAG & REC
    COMP --> MEM & PGA & SRV & CSV & DEMO
    MEM & PGA & SRV & CSV -. implementan .-> P
    PGA --> DB[(PostgreSQL 14)]
```

## 7.2 Responsabilidades

| Componente | Responsabilidad | Ofrece | Necesita |
|------------|-----------------|--------|----------|
| `web/` | Mostrar la información y recoger las acciones de cada rol; anticipar errores | Pantallas | API HTTP |
| `api.app` | Traducir HTTP ↔ comandos y consultas; traducir errores de dominio a códigos HTTP | Endpoints `/api/...` | Contenedor de casos de uso |
| `api.composicion` | Decidir qué adaptador va en cada puerto (**el único lugar** con clases concretas) | `Contenedor` | Todo |
| `aplicacion.casos_uso` | Coordinar cada operación: cargar, delegar en el dominio, guardar y avisar | `ejecutar(comando)` | Puertos |
| `aplicacion.consultas` | Lecturas para las pantallas, con permisos | Métodos de consulta | `UnidadDeTrabajo` |
| `aplicacion.puertos` | Contratos (Protocol) con el exterior | Interfaces | — |
| `dominio.horario` | Reglas de asignación: traslape, tope, disponibilidad, actividad y un responsable; ciclo de vida del turno (marcas, turno caído, sin asignar) y ofertas de turno | `PoliticaDeAsignacion`, `Turno`, `OfertaDeTurno` | `dominio.comun` |
| `dominio.reclutamiento` | Convocatoria semestral, postulación, entrevista y admisión | `Convocatoria`, `Postulacion` (crea el `Asistente`) | `comun`, `horario` |
| `dominio.reservas` | Reglas de reserva: abierto, 2 h, 1 activa, 6 h, máquina libre y en servicio; llegada y liberación a los 15 min | `PoliticaDeReserva`, `Reserva` | `comun`, `horario.Turno` |
| `dominio.pagos` | Cálculo del pago: tope semanal, recargo, tarifas vigentes; cierre inmutable | `LiquidadorMensual`, `CierreMensual` | `comun`, `horario.Asistente` |
| `dominio.comun` | Tiempo, dinero, usuarios y permisos, errores | Objetos de valor | Solo la biblioteca estándar |
| `infraestructura.postgres` | Persistencia transaccional y traducción de restricciones a errores de dominio | Implementa los repositorios y `UnidadDeTrabajo` | psycopg, PostgreSQL |
| `infraestructura.memoria` | Persistencia en memoria con transacciones (demo y dobles de prueba) | Ídem | — |
| `infraestructura.servicios` | Reloj real, avisos (log) y directorio simulado | `Reloj`, `Notificador`, `DirectorioInstitucional` | zoneinfo, logging |
| `infraestructura.exportador_csv` | Formato del archivo para Becas | `ExportadorPlanilla` | csv, disco |

## 7.3 Interfaces (puertos)

Están definidas en `src/compulab/aplicacion/puertos.py`:

| Puerto | Operaciones | Adaptadores |
|--------|-------------|-------------|
| `UnidadDeTrabajo` | `__enter__`, `__exit__`, `confirmar()` y los 11 repositorios | `UnidadDeTrabajoPostgres`, `UnidadDeTrabajoEnMemoria` |
| `RepositorioTurnos` | `siguiente_id`, `obtener`, `agregar`, `actualizar`, `del_asistente_en`, `del_laboratorio_en`, `pendientes_del_asistente`, `futuros_del_asistente`, `confirmados_terminados`, `caidos`, `trabaja_en` | Postgres, memoria |
| `RepositorioReservas` | `siguiente_id`, `obtener`, `agregar`, `actualizar`, `de_maquina_en`, `del_estudiante_en`, `activas_del_estudiante`, `sin_presentarse`, `activas_en_laboratorio`, `activas_futuras_de_maquina` | Postgres, memoria |
| `RepositorioAsistentes` | `obtener(id, bloquear)`, `listar`, `agregar`, `actualizar` | Postgres (`FOR UPDATE`), memoria |
| `RepositorioConvocatorias`, `RepositorioPostulaciones`, `RepositorioOfertas` | Altas, cambios y lecturas (`abierta`, `de_convocatoria`, `del_estudiante`, `activas_del_laboratorio`, `por_turno`, `publicadas`) | Postgres, memoria |
| `RepositorioAsistencias`, `RepositorioTarifarios`, `RepositorioCierres`, `RepositorioLaboratorios`, `RepositorioMaquinas` | Lecturas y altas (`RepositorioTarifarios` también `actualizar`, para cerrar la vigencia del anterior) | Postgres, memoria |
| `Reloj` | `ahora()` | `RelojDelSistema`, `RelojFijo` (prueba) |
| `Notificador` | `notificar(destinatario, asunto, mensaje)` | `NotificadorDeRegistro`, `NotificadorEspia` (prueba) |
| `DirectorioInstitucional` | `buscar(id)`, `listar()` | `DirectorioEnMemoria` |
| `ExportadorPlanilla` | `exportar(cierre) -> str` | `ExportadorCsvBecas`, `ExportadorEspia` (prueba) |

## 7.4 API HTTP

| Método y ruta | Caso de uso o consulta | Quién |
|---------------|------------------------|-------|
| `POST /api/turnos` | CU-07 Asignar turno | Coordinadores |
| `POST /api/turnos/{id}/respuesta` | CU-08 Responder turno | Asistente del turno |
| `GET /api/laboratorios/{id}/horario?fecha=` | Horario semanal | Coordinador de ese laboratorio o de soporte |
| `GET /api/asistentes?fecha=` | Carga semanal de cada asistente | Coordinadores |
| `GET /api/mis-turnos` | Turnos propios | Asistente |
| `POST /api/reservas` | CU-15 Reservar máquina | Estudiantes |
| `POST /api/reservas/{id}/llegada` | CU-16b Registrar llegada ("Ya llegué") | El estudiante de la reserva |
| `GET /api/laboratorios/{id}/ocupacion?fecha=` | Franjas abiertas y máquinas | Todos |
| `GET /api/mis-reservas` | Reservas propias | Estudiantes |
| `POST /api/cierres` | CU-19 Cerrar el mes | Coordinador de soporte |
| `GET /api/cierres`, `GET /api/cierres/{a}/{m}`, `GET /api/cierres/{a}/{m}/archivo` | Historial, detalle y CSV | Coordinador de soporte |
| `GET /api/tarifarios`, `POST /api/tarifarios` | CU-20 Configurar tarifas y recargo | Coordinador de soporte |
| `PATCH /api/asistentes/{id}/tope` | CU-05 Corregir tope | Coordinador de soporte |
| `POST /api/asistentes/{id}/renuncia` · `POST /api/asistentes/{id}/baja` | CU-06 Renunciar · dar de baja | El propio asistente · coordinador de soporte |
| `GET /api/convocatorias`, `POST /api/convocatorias` | CU-01 Abrir convocatoria | Todos ven · coordinador de soporte abre |
| `GET /api/convocatorias/{id}/postulaciones` · `POST` (misma ruta) | Revisar postulaciones · CU-02 Postularse | Coordinador de soporte · estudiantes |
| `GET /api/mis-postulaciones` | Postulaciones propias | Estudiantes |
| `POST /api/postulaciones/{id}/entrevista` · `/resolucion` | CU-03 Registrar entrevista · CU-04 Resolver | Coordinador de soporte |
| `POST /api/turnos/{id}/oferta` | CU-09 Ofrecer turno | Asistente del turno |
| `GET /api/laboratorios/{id}/ofertas` | Ofertas activas del laboratorio | Asistentes de ese laboratorio (I-19) y sus coordinadores; a los demás, lista vacía |
| `POST /api/ofertas/{id}/tomar` · `/retirar` · `/resolucion` | CU-10 Tomar · CU-12 Retirar · CU-11 Aprobar o rechazar | Asistente activo del laboratorio · quien ofreció · coordinador |
| `POST /api/turnos/{id}/entrada` · `/salida` | CU-13 Marcar entrada y salida | Asistente del turno |
| `GET /api/laboratorios/{id}/sin-cubrir?fecha=` | CU-14 Turnos sin asignar y no cubiertos | Coordinador de ese laboratorio o de soporte |
| `PATCH /api/maquinas/{id}/estado` | CU-17 Fuera de servicio / reparada | Asistente de turno en ese laboratorio o coordinador |
| `GET /api/laboratorios/{id}/reporte-uso?fecha=` | CU-18 Reporte de uso | Coordinador de ese laboratorio o de soporte |
| `GET /api/usuarios`, `GET /api/yo`, `GET /api/laboratorios`, `GET /api/salud` | Sesión simulada, avisos, catálogo y *health check* | Todos |

**Errores:** responden JSON `{"codigo": "E-...", "mensaje": "..."}`. El código HTTP
depende del tipo de error:
- 403: no autorizado;
- 404: no encontrado;
- 422: dato inválido;
- 409: una regla del negocio impide la operación.

La documentación interactiva queda en `/docs` (OpenAPI).

Además de las peticiones, una **tarea en segundo plano** corre cada minuto: libera las
reservas no presentadas (CU-16), vence ofertas (CU-12) y vigila los turnos sin entrada
(CU-13: turno caído a los 15 minutos y NO_CUBIERTO al terminar).
