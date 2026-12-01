# 9. Comportamiento

Hay dos tipos de diagrama en esta sección:

- **Diagramas de secuencia:** muestran *quién llama a quién* en cada caso de uso implementado.
- **Diagramas de estado:** muestran *cómo cambia* cada entidad.

## 9.1 Secuencia · CU-07 Asignar turno

```mermaid
sequenceDiagram
    autonumber
    actor C as Coordinador
    participant W as Pantalla horario.js
    participant A as API /api/turnos
    participant U as AsignarTurno
    participant D as DirectorioInstitucional
    participant T as UnidadDeTrabajo
    participant P as PoliticaDeAsignacion
    participant N as Notificador

    C->>W: elige asistente, día, horas
    W-->>C: pistas: horas/tope y disponibilidad (prevención)
    C->>W: Asignar turno
    W->>A: POST {laboratorio, asistente, día, inicio, fin}
    A->>U: ejecutar(AsignarTurnoComando)
    U->>D: buscar(solicitante)
    U->>T: with fabrica() (abre transacción)
    U->>T: laboratorios.obtener(lab)
    U->>U: solicitante.puede_administrar_horario(lab)?
    U->>U: IntervaloTiempo.en_dia(...)  (inv: fin > inicio)
    U->>T: asistentes.obtener(id, bloquear=True)  (SELECT … FOR UPDATE)
    U->>T: turnos.del_asistente_en(semana) / del_laboratorio_en(franja)
    U->>P: asignar(id, coordinador, solicitud)
    loop cada regla
        P->>P: futuro · activo · sin traslape · un responsable · tope
    end
    P->>P: declaro_disponible? → CONFIRMADO : PENDIENTE
    P-->>U: Turno
    U->>T: turnos.agregar(turno)  (EXCLUDE en PostgreSQL)
    U->>T: confirmar()  (COMMIT)
    opt PENDIENTE_ACEPTACION
        U->>N: notificar(asistente, "Turno pendiente…")
    end
    U-->>A: TurnoAsignado(id, estado)
    A-->>W: 201 {turno_id, estado}
    W-->>C: "Turno asignado" / "Enviado para aceptación"
    Note over U,A: Si una regla falla: ErrorDeDominio → ROLLBACK → 409/403/404/422 {codigo, mensaje}
```

## 9.2 Secuencia · CU-15 Reservar máquina (con CU-16b y CU-16)

```mermaid
sequenceDiagram
    autonumber
    actor E as Estudiante
    participant W as reservas.js
    participant A as API /api/reservas
    participant U as ReservarMaquina
    participant T as UnidadDeTrabajo
    participant R as Reserva
    participant P as PoliticaDeReserva
    participant G as RegistrarLlegada
    participant L as LiberarReservasNoPresentadas

    E->>W: elige laboratorio y fecha
    W->>A: GET ocupacion (franjas abiertas + máquinas)
    E->>W: elige máquina, hora y duración (máx. 2 h en la lista)
    W->>A: POST {maquina, inicio, fin}
    A->>U: ejecutar(comando)
    U->>U: estudiante.puede_reservar()?
    U->>T: maquinas.obtener(id)
    U->>R: Reserva(...)  (inv: ≤ 2 h, mismo día)
    U->>T: turnos.del_laboratorio_en · reservas.de_maquina_en · activas_del_estudiante · del_estudiante_en(semana)
    U->>P: verificar(SolicitudDeReserva)
    P->>P: en servicio · futura · laboratorio abierto (cubren) · máquina libre · 1 activa · ≤ 6 h
    U->>T: reservas.agregar(r)  (EXCLUDE máquina)
    U->>T: confirmar()
    U-->>A: ReservaRegistrada(id, ACTIVA, limite = inicio + 15 min)
    A-->>W: 201
    W-->>E: "Preséntese antes de las HH:MM"

    alt llega a tiempo (CU-16b)
      E->>W: toca "Ya llegué"
      W->>A: POST /api/reservas/{id}/llegada
      A->>G: ejecutar(comando)
      G->>T: reservas.obtener(id)
      G->>R: registrar_llegada(ahora)  (ACTIVA → EN_USO, solo en los primeros 15 min)
      G->>T: actualizar(r) · confirmar()
      A-->>W: 200 {EN_USO}
    else no llega
      Note over A,L: Cada minuto, la tarea de fondo de la API (CU-16)
      A->>L: ejecutar()
      L->>T: reservas.sin_presentarse(ahora)
      L->>R: liberar_por_ausencia(ahora)  (ACTIVA → LIBERADA)
      L->>T: actualizar(r) · confirmar()
    end
```

## 9.3 Secuencia · CU-19 Cerrar el mes

```mermaid
sequenceDiagram
    autonumber
    actor S as Coord. soporte
    participant W as cierre.js
    participant A as API /api/cierres
    participant U as CerrarMes
    participant T as UnidadDeTrabajo
    participant L as LiquidadorMensual
    participant X as ExportadorPlanilla
    participant N as Notificador

    S->>W: elige mes y confirma (diálogo "es irreversible")
    W->>A: POST {anio, mes}
    A->>U: ejecutar(CerrarMesComando)
    U->>U: puede_cerrar_mes()? · mes.termino_en(ahora)?
    U->>T: cierres.existe(mes)?  → E-MES-YA-CERRADO
    U->>T: tarifarios.todos() → CatalogoDeTarifas
    U->>T: asistencias.en(lunes de la semana del día 1 … fin de mes)
    loop por asistente con horas en el mes
        U->>T: asistentes.obtener(id)
        U->>L: liquidar(mes, asistente, asistencias, tarifas)
        L->>L: orden cronológico · tope por semana ISO · recargo · tarifa vigente
        L-->>U: LiquidacionAsistente
    end
    U->>U: CierreMensual(mes, ahora, liquidaciones)
    U->>T: cierres.agregar(c)  (PK anio, mes)
    U->>X: exportar(c) → "becas-AAAA-MM.csv"
    U->>T: confirmar()  (si X falla: ROLLBACK, el mes NO queda cerrado)
    opt hay horas no pagadas
        U->>N: notificar(coordinador de soporte, detalle)
    end
    U-->>A: MesCerrado(cierre, archivo)
    A-->>W: 201 {liquidaciones, total}
    W-->>S: tabla + aviso de horas no pagadas + botón CSV
```

## 9.4 Actividad · cálculo de una liquidación

```mermaid
flowchart TD
    A[Asistencias del asistente desde el lunes de la semana del día 1] --> B[Ordenar por hora de entrada]
    B --> C{¿Quedan asistencias?}
    C -- no --> Z[Redondear monto a céntimos → LiquidacionAsistente]
    C -- sí --> D[semana = SemanaISO de la fecha]
    D --> E["pagables = min(trabajados, tope − usados[semana])"]
    E --> F["usados[semana] += trabajados"]
    F --> G{¿La fecha es del mes que se cierra?}
    G -- no, es del mes anterior --> C
    G -- sí --> H[tarifario = vigente en la fecha]
    H --> I{¿Turno empieza ≥ 18:00 o es sábado/domingo?}
    I -- sí --> J["con_recargo += pagables<br/>monto += tarifa × horas × (1 + %)"]
    I -- no --> K["base += pagables<br/>monto += tarifa × horas"]
    J & K --> L["no_pagados += trabajados − pagables"]
    L --> C
```

## 9.5 Estados · Turno

```mermaid
stateDiagram-v2
    [*] --> CONFIRMADO: asignar() dentro de la disponibilidad
    [*] --> PENDIENTE_ACEPTACION: asignar() fuera de la disponibilidad
    PENDIENTE_ACEPTACION --> CONFIRMADO: aceptar(ahora) [el asistente del turno, activo, antes de que empiece]
    PENDIENTE_ACEPTACION --> RECHAZADO: rechazar() [solo el asistente] / avisar al coordinador
    PENDIENTE_ACEPTACION --> NO_CUBIERTO: marcar_no_cubierto() [terminó sin aceptación] / avisar al coordinador
    PENDIENTE_ACEPTACION --> CANCELADO: cancelar(ahora) [futuro, por coordinador]
    RECHAZADO --> [*]
    CONFIRMADO --> SIN_ASIGNAR: marcar_sin_asignar() · renuncia, baja o fin de semestre (CU-06/CU-06b) / avisar, cancelar reservas
    PENDIENTE_ACEPTACION --> SIN_ASIGNAR: marcar_sin_asignar() · renuncia, baja o fin de semestre (CU-06/CU-06b)
    CONFIRMADO --> CANCELADO: cancelar(ahora) [futuro, sin entrada, por coordinador] (CU-07b) / cancelar reservas
    SIN_ASIGNAR --> [*]: el coordinador asigna la franja a otra persona (turno nuevo, CU-07)
    CANCELADO --> [*]
    CONFIRMADO --> CONFIRMADO: reasignar() · cambio de turno aprobado (CU-11, solo antes de iniciar)
    CONFIRMADO --> CUBIERTO: registrar_salida() [entrada en ventana, salida ≤ fin + 15 min] / crea Asistencia (CU-13)
    CONFIRMADO --> CUBIERTO: cerrar_salida_olvidada() [ahora > fin + 15 min con entrada abierta] / crea Asistencia y avisa
    CONFIRMADO --> NO_CUBIERTO: marcar_no_cubierto() [terminó sin entrada] / avisar al coordinador (CU-13)
    CUBIERTO --> [*]
    NO_CUBIERTO --> [*]
```

- **SIN_ASIGNAR y CANCELADO** ya no abren el laboratorio ni ocupan el tiempo del asistente (I-16). Por eso las restricciones `EXCLUDE` de la base ignoran los turnos `RECHAZADO`, `SIN_ASIGNAR` y `CANCELADO`.
- **Turno caído (I-17)** no es un estado. Si a los 15 minutos del inicio un turno CONFIRMADO no tiene entrada (`se_cayo(ahora)`), la tarea periódica cancela las reservas de su franja y avisa a cada estudiante. Desde ese momento el laboratorio se considera cerrado para reservar en esa franja (`abre_el_laboratorio(ahora)` es falso). El turno sigue CONFIRMADO: si el asistente llega tarde y marca entrada, el laboratorio vuelve a abrir; si no llega, al terminar pasa a NO_CUBIERTO.
- **Ventana de marca y salida olvidada:** `registrar_entrada(ahora)` exige `inicio − 15 min ≤ ahora < fin` y que el asistente no tenga otra entrada abierta ni asistencia traslapada; `registrar_salida(ahora)` exige `entrada < ahora ≤ fin + 15 min`. Si el asistente olvida marcar salida y pasa `fin + 15 min`, la tarea periódica cierra el turno a la hora programada de fin (`cerrar_salida_olvidada`).
- **Asistente de turno (I-18):** `esta_en_curso(ahora)` es verdadero mientras el turno está CONFIRMADO y `inicio ≤ ahora < fin`. Es lo que se pide para marcar una máquina fuera de servicio (CU-17).

## 9.6 Estados · Reserva

```mermaid
stateDiagram-v2
    [*] --> ACTIVA: reservar()
    ACTIVA --> EN_USO: registrar_llegada(ahora) [inicio ≤ ahora < inicio + 15 min]
    ACTIVA --> LIBERADA: liberar_por_ausencia(ahora) [ahora ≥ inicio + 15 min]
    ACTIVA --> CANCELADA: cancelar() · estudiante (CU-16c) · máquina fuera de servicio · turno caído o cancelado
    EN_USO --> [*]: termina la franja
    LIBERADA --> [*]
    CANCELADA --> [*]
```

## 9.7 Estados · Asistente, Máquina y Oferta de turno

```mermaid
stateDiagram-v2
    state Asistente {
      [*] --> ACTIVO: admitir (CU-04)
      ACTIVO --> RENUNCIO: renunciar()
      ACTIVO --> DADO_DE_BAJA: dar_de_baja()
      ACTIVO --> FINALIZADO: finalizar_semestre() (CU-06b)
    }
    state Maquina {
      [*] --> EN_SERVICIO
      EN_SERVICIO --> FUERA_DE_SERVICIO: marcar_fuera_de_servicio() / cancelar reservas futuras, registrar historial
      FUERA_DE_SERVICIO --> EN_SERVICIO: marcar_reparada() / registrar historial
    }
    state OfertaDeTurno {
      [*] --> PUBLICADA: ofrecer (CU-09) [turno propio, confirmado y futuro; una oferta activa por turno]
      PUBLICADA --> TOMADA: tomar (CU-10) [asistente activo del mismo laboratorio (I-19), hasta 24 h antes]
      PUBLICADA --> RETIRADA: retirar [titular] · cancelar_por_baja()
      PUBLICADA --> VENCIDA: vencer · 24 h antes del turno (tarea periódica, CU-12)
      TOMADA --> PUBLICADA: liberar_candidato() [baja del candidato antes de 24 h]
      TOMADA --> RETIRADA: cancelar_por_baja() [baja del titular o cancelación del turno]
      TOMADA --> VENCIDA: vencer [si el turno ya empezó sin resolverse]
      TOMADA --> APROBADA: aprobar (CU-11) [turno futuro, candidato activo, sin traslape y dentro del tope] / reasignar turno
      TOMADA --> RECHAZADA: rechazar (CU-11, sin razón)
    }
```

## 9.8 Estados · Convocatoria y Postulación

```mermaid
stateDiagram-v2
    state Convocatoria {
      [*] --> ABIERTA: abrir (CU-01) [no hay otra abierta dentro de su fecha]
      ABIERTA --> CERRADA: cerrar() · al abrir la siguiente, si ya pasó su fecha de cierre
      CERRADA --> [*]
    }
    state Postulacion {
      [*] --> PENDIENTE: postularse (CU-02) [convocatoria abierta en la fecha; una por estudiante]
      PENDIENTE --> ENTREVISTADA: registrar_entrevista (CU-03)
      PENDIENTE --> ADMITIDA: admitir (CU-04)
      PENDIENTE --> RECHAZADA: rechazar (CU-04)
      ENTREVISTADA --> ADMITIDA: admitir con categoría y tope (CU-04) / crea Asistente ACTIVO
      ENTREVISTADA --> RECHAZADA: rechazar (CU-04)
      ADMITIDA --> [*]
      RECHAZADA --> [*]: puede postularse otra vez en la convocatoria siguiente
    }
```

Pasada su fecha de cierre, una convocatoria **ya no recibe postulaciones** aunque siga
ABIERTA (`esta_abierta_en(fecha)`); pasa a CERRADA cuando se abre la siguiente. Al aprobar
una oferta, `ResolverCambioTurno` **reutiliza** las reglas `TurnoDebeSerFuturo`,
`AsistenteDebeEstarActivo`, `SinTraslapes` y `DentroDelTopeSemanal` de la política de
asignación (ver [10-patrones.md](10-patrones.md)).
