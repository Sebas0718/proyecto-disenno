# 8. Clases

## 8.1 Convenciones del modelo de dominio

- **Entidades.** Tienen identidad propia (`id`) y estado que cambia: `Asistente`, `Turno`, `Reserva`, `Maquina`, `Tarifario`, `Asistencia`, `CierreMensual` y `Usuario`.
  - Sus **atributos son privados** (`self._estado`) y se leen con propiedades de solo lectura.
  - El estado **solo cambia con métodos que verifican la regla**: `turno.aceptar(ahora)`, `reserva.registrar_llegada(ahora)`, `reserva.liberar_por_ausencia(ahora)`.
  - Dos entidades son iguales si tienen el mismo `id`.
- **Objetos de valor.** No tienen identidad y son inmutables: `IntervaloTiempo`, `SemanaISO`, `Mes`, `Dinero`, `BloqueDisponible`, `LiquidacionAsistente`.
  - Son `@dataclass(frozen=True)`: cualquier intento de asignar un atributo lanza `FrozenInstanceError`.
  - Sus campos se pueden **leer** (`intervalo.inicio`), pero no **cambiar**. El objetivo de los atributos privados es que nadie altere el estado saltándose una regla; en un objeto inmutable eso ya es imposible, y su validación corre en `__post_init__` (el constructor de una dataclass).
- **Invariantes en el constructor.** Ningún objeto inválido llega a existir. Si los datos rompen una regla o no son del tipo esperado, el constructor lanza un `ErrorDeDominio`.
- **Sin modelo anémico.** En un modelo anémico, las clases son solo datos con *getters* y *setters*, y toda la lógica vive en "servicios". Aquí, las clases con reglas tienen el comportamiento que las protege (`Turno.aceptar`, `Reserva.registrar_llegada`, `Maquina.marcar_fuera_de_servicio`, `Asistente.corregir_tope`) y **no hay setters**. Solo `Laboratorio` es un contenedor de datos simple, y es a propósito: el enunciado no le da ninguna regla propia (sus máquinas son entidades aparte).
- **El rol "asistente" no está en `Rol`.** El directorio institucional solo sabe que alguien es estudiante o coordinador. Ser asistente es un dato **de CompuLab** (existe un `Asistente` activo con ese id), y por eso un asistente entra con el rol ESTUDIANTE y también puede reservar.

## 8.2 Dominio: común

```mermaid
classDiagram
    class IntervaloTiempo {
      <<value object>>
      +inicio: datetime
      +fin: datetime
      +en_dia(dia, hora_inicio, hora_fin)$ IntervaloTiempo
      +duracion: timedelta
      +minutos: int
      +semana: SemanaISO
      +se_traslapa_con(otro) bool
      +contiene(otro) bool
    }
    note for IntervaloTiempo "inv: fin > inicio; sin zona horaria"
    class SemanaISO {
      <<value object>>
      +anio: int
      +numero: int
      +de(fecha)$ SemanaISO
      +lunes: date
      +intervalo: IntervaloTiempo
    }
    class Mes {
      <<value object>>
      +anio: int
      +numero: int
      +primer_dia: date
      +siguiente() Mes
      +contiene(fecha) bool
      +termino_en(ahora) bool
    }
    class Dinero {
      <<value object>>
      +monto: Decimal
      +cero()$ Dinero
      +__add__(otro) Dinero
      +por(factor) Dinero
      +redondeado() Dinero
    }
    note for Dinero "inv: Decimal (no float), >= 0"
    class Rol {
      <<enumeration>>
      ESTUDIANTE
      COORDINADOR_LABORATORIO
      COORDINADOR_SOPORTE
    }
    class Usuario {
      -_id: str
      -_nombre: str
      -_rol: Rol
      -_laboratorio_id: str?
      +puede_administrar_horario(lab) bool
      +puede_reservar() bool
      +puede_cerrar_mes() bool
    }
    note for Usuario "inv: coord. de laboratorio tiene exactamente 1 lab; los demás ninguno"
    class ErrorDeDominio {
      +codigo: str
      +mensaje: str
    }
    ErrorDeDominio <|-- NoAutorizado
    ErrorDeDominio <|-- NoEncontrado
    ErrorDeDominio <|-- DatoInvalido
    ErrorDeDominio <|-- ReglaDeNegocioViolada
    Usuario --> Rol
    IntervaloTiempo ..> SemanaISO
```

`cubren(intervalos, objetivo)` es una función del módulo `tiempo`. Responde si un
conjunto de intervalos cubre otro **sin huecos**. Se usa para saber si un laboratorio
está abierto toda una reserva y si un turno está dentro de la disponibilidad.

## 8.3 Dominio: horario

```mermaid
classDiagram
    class Categoria {
      <<enumeration>>
      A
      B
    }
    class EstadoAsistente {
      <<enumeration>>
      ACTIVO
      RENUNCIO
      DADO_DE_BAJA
    }
    class BloqueDisponible {
      <<value object>>
      +dia: DiaSemana
      +hora_inicio: time
      +hora_fin: time
    }
    class Disponibilidad {
      -_bloques: tuple
      +incluye(intervalo) bool
    }
    class Asistente {
      -_id
      -_nombre
      -_categoria: Categoria
      -_tope: Decimal
      -_disponibilidad: Disponibilidad
      -_estado: EstadoAsistente
      +esta_activo: bool
      +tope_minutos_semanales: int
      +declaro_disponible(intervalo) bool
      +corregir_tope(nuevo)
      +renunciar()
      +dar_de_baja()
    }
    note for Asistente "inv: 0 < tope <= 168; categoría válida"
    class EstadoTurno {
      <<enumeration>>
      PENDIENTE_ACEPTACION
      CONFIRMADO
      RECHAZADO
      SIN_ASIGNAR
      CUBIERTO
      NO_CUBIERTO
    }
    class Turno {
      -_id
      -_laboratorio_id
      -_asistente_id
      -_intervalo: IntervaloTiempo
      -_estado: EstadoTurno
      -_asignado_por
      -_entrada_real: datetime?
      +vigente: bool
      +confirmado: bool
      +aceptar(ahora)
      +rechazar()
      +esta_en_curso(ahora) bool
      +se_cayo(ahora) bool
      +abre_el_laboratorio(ahora) bool
      +registrar_entrada(ahora)
      +registrar_salida(ahora) tuple
      +marcar_no_cubierto()
      +marcar_sin_asignar()
      +reasignar(asistente_id)
    }
    note for Turno "inv: exactamente 1 asistente; empieza y termina el mismo día; se acepta solo antes de empezar; entrada y salida el día del turno"
    class SolicitudDeAsignacion {
      <<value object>>
      +asistente: Asistente
      +laboratorio_id
      +intervalo
      +turnos_de_la_semana
      +turnos_del_laboratorio
      +ahora: datetime
    }
    class ReglaDeAsignacion {
      <<interface>>
      +verificar(solicitud)
    }
    class PoliticaDeAsignacion {
      -_reglas: tuple~ReglaDeAsignacion~
      +verificar(solicitud)
      +asignar(turno_id, asignado_por, solicitud) Turno
    }
    ReglaDeAsignacion <|.. TurnoDebeSerFuturo
    ReglaDeAsignacion <|.. AsistenteDebeEstarActivo
    ReglaDeAsignacion <|.. SinTraslapes
    ReglaDeAsignacion <|.. UnResponsablePorLaboratorio
    ReglaDeAsignacion <|.. DentroDelTopeSemanal
    PoliticaDeAsignacion o--> "1..*" ReglaDeAsignacion
    PoliticaDeAsignacion ..> Turno : crea
    PoliticaDeAsignacion ..> SolicitudDeAsignacion
    Asistente *-- Disponibilidad
    Disponibilidad *-- "0..*" BloqueDisponible
    Asistente --> Categoria
    Asistente --> EstadoAsistente
    Turno --> EstadoTurno
    Turno ..> IntervaloTiempo
```

## 8.4 Dominio: reservas

```mermaid
classDiagram
    class Laboratorio {
      -_id
      -_nombre
      -_campus
    }
    class Maquina {
      -_id
      -_laboratorio_id
      -_codigo
      -_estado: EstadoMaquina
      +en_servicio: bool
      +marcar_fuera_de_servicio()
      +marcar_reparada()
    }
    class EstadoReserva {
      <<enumeration>>
      ACTIVA
      EN_USO
      LIBERADA
      CANCELADA
    }
    class Reserva {
      -_id
      -_estudiante_id
      -_maquina_id
      -_intervalo: IntervaloTiempo
      -_estado: EstadoReserva
      +limite_de_llegada: datetime
      +ocupa_la_maquina: bool
      +cuenta_para_el_limite_semanal: bool
      +esta_activa_en(ahora) bool
      +registrar_llegada(ahora)
      +liberar_por_ausencia(ahora) bool
      +cancelar()
    }
    note for Reserva "inv: duración <= 2 h; mismo día"
    class ReglaDeReserva {
      <<interface>>
      +verificar(solicitud)
    }
    class PoliticaDeReserva {
      -_reglas
      +verificar(solicitud)
    }
    class SolicitudDeReserva {
      <<value object>>
      +reserva
      +maquina
      +ahora
      +turnos_del_laboratorio
      +reservas_de_la_maquina
      +reservas_activas_del_estudiante
      +reservas_de_la_semana
    }
    ReglaDeReserva <|.. MaquinaEnServicio
    ReglaDeReserva <|.. ReservaFutura
    ReglaDeReserva <|.. LaboratorioAbierto
    ReglaDeReserva <|.. MaquinaLibre
    ReglaDeReserva <|.. UnaReservaActivaALaVez
    ReglaDeReserva <|.. SeisHorasPorSemana
    PoliticaDeReserva o--> "1..*" ReglaDeReserva
    Laboratorio "1" o-- "*" Maquina
    Maquina "1" <-- "*" Reserva
    Reserva --> EstadoReserva
    SolicitudDeReserva --> Reserva
    SolicitudDeReserva --> Maquina
```

## 8.5 Dominio: pagos

```mermaid
classDiagram
    class Tarifario {
      -_id
      -_desde: date
      -_hasta: date?
      -_tarifas: dict~Categoria, Dinero~
      -_porcentaje_recargo: Decimal
      +factor_de_recargo: Decimal
      +tarifa_de(categoria) Dinero
      +aplica_en(fecha) bool
      +cerrar_vigencia(ultimo_dia)
    }
    note for Tarifario "inv: tarifa > 0 para A y B; recargo >= 0; hasta >= desde"
    class CatalogoDeTarifas {
      -_tarifarios
      +vigente_en(fecha) Tarifario
      +registrar(nuevo) Tarifario?
    }
    note for CatalogoDeTarifas "inv: vigencias no traslapadas"
    class Asistencia {
      -_id
      -_turno_id
      -_asistente_id
      -_inicio_programado: datetime
      -_trabajado: IntervaloTiempo
      +minutos_trabajados: int
    }
    class PoliticaDeRecargo {
      <<interface>>
      +aplica(asistencia) bool
    }
    class RecargoNocturnoOFinDeSemana {
      +hora_nocturna: time = 18:00
      +aplica(asistencia) bool
    }
    class LiquidadorMensual {
      -_recargo: PoliticaDeRecargo
      +liquidar(mes, asistente, asistencias, tarifas) LiquidacionAsistente
    }
    class LiquidacionAsistente {
      <<value object>>
      +asistente_id
      +nombre
      +categoria
      +minutos_base
      +minutos_con_recargo
      +minutos_no_pagados
      +monto: Dinero
    }
    class CierreMensual {
      -_mes: Mes
      -_cerrado_en: datetime
      -_liquidaciones: tuple
      +total: Dinero
      +con_horas_no_pagadas
    }
    note for CierreMensual "inv: mes terminado; 1 liquidación por asistente; inmutable"
    PoliticaDeRecargo <|.. RecargoNocturnoOFinDeSemana
    LiquidadorMensual --> PoliticaDeRecargo
    LiquidadorMensual ..> CatalogoDeTarifas
    LiquidadorMensual ..> Asistencia
    LiquidadorMensual ..> LiquidacionAsistente : crea
    CatalogoDeTarifas o-- "*" Tarifario
    CierreMensual *-- "*" LiquidacionAsistente
```

## 8.6 Aplicación

```mermaid
classDiagram
    class AsignarTurno {
      +ejecutar(AsignarTurnoComando) TurnoAsignado
    }
    class ResponderTurnoPendiente {
      +ejecutar(ResponderTurnoComando) EstadoTurno
    }
    class ReservarMaquina {
      +ejecutar(ReservarMaquinaComando) ReservaRegistrada
    }
    class RegistrarLlegada {
      +ejecutar(RegistrarLlegadaComando) EstadoReserva
    }
    class LiberarReservasNoPresentadas {
      +ejecutar() int
    }
    class CerrarMes {
      +ejecutar(CerrarMesComando) MesCerrado
    }
    class UnidadDeTrabajo {
      <<interface>>
      +turnos
      +reservas
      +asistentes
      +...
      +confirmar()
    }
    class Reloj {
      <<interface>>
      +ahora() datetime
    }
    class Notificador {
      <<interface>>
      +notificar(destinatario, asunto, mensaje)
    }
    class ExportadorPlanilla {
      <<interface>>
      +exportar(cierre) str
    }
    class DirectorioInstitucional {
      <<interface>>
      +buscar(id) Usuario?
    }
    AsignarTurno --> UnidadDeTrabajo
    AsignarTurno --> Reloj
    AsignarTurno --> Notificador
    AsignarTurno --> DirectorioInstitucional
    AsignarTurno --> PoliticaDeAsignacion
    ReservarMaquina --> PoliticaDeReserva
    RegistrarLlegada --> UnidadDeTrabajo
    RegistrarLlegada --> Reloj
    CerrarMes --> ExportadorPlanilla
    CerrarMes --> LiquidadorMensual
    UnidadDeTrabajo <|.. UnidadDeTrabajoPostgres
    UnidadDeTrabajo <|.. UnidadDeTrabajoEnMemoria
    ExportadorPlanilla <|.. ExportadorCsvBecas
    Reloj <|.. RelojDelSistema
```

Los **comandos** (`AsignarTurnoComando`…) y los **resultados** (`TurnoAsignado`…) son
dataclasses inmutables: son los datos que cruzan la frontera del caso de uso.

El diagrama muestra los casos de uso del núcleo. Los breves de la sección 2.6
(`AbrirConvocatoria`, `BajaAsistente`, `OfrecerTurno`, `MarcarSalida`, `CambiarEstadoMaquina`,
`ConfigurarTarifario`…) tienen la misma forma: reciben los puertos por el constructor y
un comando inmutable en `ejecutar()`.

## 8.7 Dominio: reclutamiento, ofertas de turno y constancia

Estas clases siguen las mismas convenciones que el resto (atributos privados,
invariantes en el constructor, cambios de estado solo por métodos con reglas) y se
conectan con las del núcleo: una postulación admitida **crea** el `Asistente`, y aprobar
una oferta **reutiliza** reglas de la `PoliticaDeAsignacion`. `Convocatoria` y
`Postulacion` viven en el paquete `dominio.reclutamiento`; `OfertaDeTurno`, en
`dominio.horario`, junto al `Turno` que intercambia. `ConstanciaDeCorreccion` (CU-22)
es **solo diseño**.

```mermaid
classDiagram
    class Convocatoria {
      -_id
      -_semestre: str
      -_apertura: date
      -_cierre: date
      -_estado: EstadoConvocatoria
      +esta_abierta_en(fecha) bool
      +cerrar()
    }
    note for Convocatoria "inv: semestre no vacío; cierre >= apertura; una sola ABIERTA a la vez (AbrirConvocatoria)"
    class EstadoConvocatoria {
      <<enumeration>>
      ABIERTA
      CERRADA
    }
    class Postulacion {
      -_id
      -_convocatoria_id
      -_estudiante_id
      -_nombre_estudiante
      -_laboratorios_ids: tuple
      -_disponibilidad: Disponibilidad
      -_estado: EstadoPostulacion
      -_entrevista: Entrevista?
      +resuelta: bool
      +registrar_entrevista(entrevista)
      +admitir(categoria, tope) Asistente
      +rechazar()
    }
    note for Postulacion "inv: al menos un laboratorio y un bloque; se admite o rechaza una sola vez"
    class Entrevista {
      <<value object>>
      +entrevistador_id
      +fecha: datetime
      +resultado: str
    }
    class EstadoPostulacion {
      <<enumeration>>
      PENDIENTE
      ENTREVISTADA
      ADMITIDA
      RECHAZADA
    }
    class OfertaDeTurno {
      -_id
      -_turno_id
      -_laboratorio_id
      -_ofrecido_por
      -_inicio_turno: datetime
      -_estado: EstadoOferta
      -_candidato_id: str?
      +limite_para_tomar: datetime
      +tomar(candidato_id, ahora)
      +retirar(solicitante_id)
      +vencer(ahora) bool
      +aprobar() candidato_id
      +rechazar()
    }
    note for OfertaDeTurno "inv: se toma hasta 24 h antes del turno; no la toma quien la ofreció; solo la retira quien la ofreció"
    class EstadoOferta {
      <<enumeration>>
      PUBLICADA
      TOMADA
      APROBADA
      RECHAZADA
      RETIRADA
      VENCIDA
    }
    class ConstanciaDeCorreccion {
      <<diseño>>
      -_id
      -_mes: Mes
      -_registrada_por
      -_registrada_en: datetime
      -_descripcion: str
    }
    note for ConstanciaDeCorreccion "inv: el mes ya está cerrado; descripción no vacía; no modifica el cierre"
    Convocatoria --> EstadoConvocatoria
    Convocatoria "1" o-- "*" Postulacion
    Postulacion *-- "0..1" Entrevista
    Postulacion *-- Disponibilidad
    Postulacion --> EstadoPostulacion
    Postulacion ..> Asistente : crea al admitir
    OfertaDeTurno --> Turno
    OfertaDeTurno --> EstadoOferta
    ConstanciaDeCorreccion --> CierreMensual
```

Al aprobar una oferta, el caso de uso `ResolverCambioTurno` verifica con el candidato
tres reglas de la política de asignación (`AsistenteDebeEstarActivo`, `SinTraslapes`,
`DentroDelTopeSemanal`) y luego llama a `Turno.reasignar()`. La oferta no conoce la
política: así `OfertaDeTurno` queda como una máquina de estados simple y las reglas
siguen en un solo lugar.

## 8.8 Tabla de invariantes

| Clase | Invariante | Error | Prueba |
|-------|------------|-------|--------|
| `IntervaloTiempo` | fin > inicio; sin zona horaria | `E-INTERVALO-INVALIDO`, `E-DATO-INVALIDO` | `tests/dominio/test_comun.py::TestIntervaloTiempo` |
| `Dinero` | Decimal y >= 0 | `E-DATO-INVALIDO` | `TestDinero` |
| `Mes`, `SemanaISO` | Existen en el calendario | `E-DATO-INVALIDO` | `TestSemanaYMes` |
| `Usuario` | Un coordinador de laboratorio tiene exactamente 1 laboratorio | `E-DATO-INVALIDO` | `TestUsuario` |
| `BloqueDisponible`, `Disponibilidad` | Día de la semana válido; fin > inicio; solo bloques del tipo correcto | `E-DATO-INVALIDO` | `tests/dominio/test_horario.py::TestDisponibilidad` |
| `Asistente` | 0 < tope ≤ 168, Decimal, categoría A o B | `E-DATO-INVALIDO` | `tests/dominio/test_horario.py::TestAsistente` |
| `Turno` | Exactamente un asistente; mismo día; transiciones solo desde PENDIENTE; se acepta solo antes de empezar | `E-DATO-INVALIDO`, `E-TRANSICION-INVALIDA`, `E-EN-EL-PASADO` | `TestTurno` |
| `Turno` (marcas) | Entrada una sola vez y el día del turno; salida después de la entrada; solo un confirmado se marca, se reasigna o pasa a NO_CUBIERTO | `E-TRANSICION-INVALIDA`, `E-DATO-INVALIDO` | `tests/dominio/test_cambios_y_asistencia.py::TestMarcasDeTurno`, `TestTurnoEnCursoYCaido` |
| `OfertaDeTurno` | Se toma hasta 24 h antes; no la toma quien la ofreció ni dos personas; transiciones solo desde PUBLICADA o TOMADA | `E-OFERTA-VENCIDA`, `E-OFERTA-YA-TOMADA`, `E-TRANSICION-INVALIDA` | `TestOfertaDeTurno` |
| `Convocatoria` | Semestre no vacío; cierre ≥ apertura | `E-DATO-INVALIDO` | `tests/dominio/test_reclutamiento.py::TestConvocatoria` |
| `Postulacion` | Al menos un laboratorio y un bloque; se resuelve una sola vez | `E-DATO-INVALIDO`, `E-TRANSICION-INVALIDA` | `TestPostulacion` |
| `Reserva` | ≤ 2 h; mismo día; llegada dentro de los 15 min | `E-RESERVA-MUY-LARGA`, `E-TRANSICION-INVALIDA` | `tests/dominio/test_reservas.py` |
| `Tarifario` | Fechas de vigencia válidas y coherentes; una tarifa en `Dinero` > 0 para A y B (y ninguna otra categoría); recargo ≥ 0 | `E-DATO-INVALIDO` | `tests/dominio/test_pagos.py::TestTarifario` |
| `Asistencia` | Salida > entrada; las dos el mismo día, que es el del turno; hora local | `E-DATO-INVALIDO` | `TestAsistenciaYRecargo` |
| `CatalogoDeTarifas` | Vigencias sin traslape; un tarifario nuevo cierra el abierto anterior; si se traslapa con otro, no cambia nada | `E-DATO-INVALIDO` | ídem; `TestCatalogoRegistrar` |
| `LiquidacionAsistente` | Datos obligatorios y tipos; horas ≥ 0; sin horas pagadas no hay monto | `E-DATO-INVALIDO` | `TestLiquidacionYCierre` |
| `CierreMensual` | Fecha de cierre válida; mes terminado; solo liquidaciones; 1 por asistente; sin métodos que lo modifiquen | `E-MES-NO-TERMINADO`, `E-DATO-INVALIDO` | ídem |
