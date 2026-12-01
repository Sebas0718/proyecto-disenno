# 2. Casos de uso

## 2.1 Diagrama general

Mermaid no tiene un diagrama de casos de uso UML, así que se dibuja como diagrama de flujo
con la misma notación: los actores a los lados, los casos de uso como óvalos y el
recuadro **Sistema CompuLab** como la frontera del sistema. Las tareas automáticas las
inicia el actor secundario **Reloj / Sistema**.

```mermaid
flowchart LR
    CS([Coordinador de soporte])
    CL([Coordinador de laboratorio])
    AS([Asistente])
    ES([Estudiante])
    REL([Reloj / Sistema])
    DIR[[Directorio institucional]]
    PLA[[Planilla · archivo de Becas]]

    subgraph SIS[Sistema CompuLab]
      subgraph Reclutamiento
        CU01(CU-01 Abrir convocatoria)
        CU02(CU-02 Postularse)
        CU03(CU-03 Registrar entrevista)
        CU04(CU-04 Resolver postulación)
        CU05(CU-05 Corregir tope)
        CU06(CU-06 Renunciar / dar de baja)
        CU06B(CU-06b Cerrar semestre)
      end
      subgraph Horario
        CU07(["★ CU-07 Asignar turno"])
        CU07B(CU-07b Cancelar turno)
        CU08(["★ CU-08 Responder turno pendiente"])
        CU09(CU-09 Ofrecer turno)
        CU10(CU-10 Tomar oferta)
        CU11(CU-11 Aprobar cambio de turno)
        CU12(CU-12 Retirar / vencer oferta)
        CU13(CU-13 Marcar entrada y salida)
        CU14(CU-14 Consultar turnos sin cubrir)
      end
      subgraph Máquinas
        CU15(["★ CU-15 Reservar máquina"])
        CU16(["★ CU-16 Liberar reservas no presentadas"])
        CU16B(["★ CU-16b Registrar llegada"])
        CU16C(CU-16c Cancelar reserva)
        CU17(CU-17 Fuera de servicio / reparada)
        CU18(CU-18 Reporte de uso)
      end
      subgraph Pago
        CU19(["★ CU-19 Cerrar el mes"])
        CU20(CU-20 Configurar tarifas)
        CU22(CU-22 Dejar constancia de corrección)
      end
      CU21(CU-21 Identificarse)
    end

    CS --- CU01 & CU03 & CU04 & CU05 & CU06 & CU06B & CU19 & CU20 & CU18 & CU22
    CS --- CU07 & CU07B & CU17
    CL --- CU07 & CU07B & CU11 & CU14 & CU17 & CU18
    AS --- CU02 & CU08 & CU09 & CU10 & CU12 & CU13 & CU17 & CU06
    ES --- CU02 & CU15 & CU16B & CU16C
    REL --- CU12 & CU13 & CU16
    CU08 -.->|«extend» bloque no declarado| CU07
    CU11 -.->|reutiliza reglas de| CU07
    CU19 --- PLA
    CU21 --- DIR
```

★ = caso de uso del núcleo que pide el enunciado: caso de uso completo, contrato y una prueba
por poscondición y por extensión. Los demás también están programados, en forma breve
(sección 2.6); solo CU-22 queda en diseño.

## 2.2 Catálogo

| CU | Nombre | Actor principal | Nivel de detalle | En el código |
|----|--------|-----------------|------------------|--------------|
| CU-01 | Abrir convocatoria | Coord. soporte | Breve | Sí |
| CU-02 | Postularse | Estudiante | Breve | Sí |
| CU-03 | Registrar entrevista | Coord. soporte | Breve | Sí |
| CU-04 | Resolver postulación | Coord. soporte | Breve | Sí |
| CU-05 | Corregir tope semanal | Coord. soporte | Breve | Sí |
| CU-06 | Renunciar / dar de baja | Asistente / Coord. soporte | Breve | Sí |
| CU-06b | Cerrar semestre | Coord. soporte | Breve | Sí |
| **CU-07** | **Asignar turno** | Coord. laboratorio | **Completo + contrato CO-01** | Sí |
| CU-07b | Cancelar turno | Coord. laboratorio / soporte | Breve | Sí |
| **CU-08** | **Responder turno pendiente** | Asistente | Extensiones 9a1 a 9a6 de CU-07 + contrato CO-04 | Sí |
| CU-09 | Ofrecer turno | Asistente | Breve | Sí |
| CU-10 | Tomar oferta | Asistente | Breve | Sí |
| CU-11 | Aprobar o rechazar cambio de turno | Coord. laboratorio | Breve | Sí |
| CU-12 | Retirar oferta / vencimiento | Asistente / sistema | Breve | Sí |
| CU-13 | Marcar entrada y salida | Asistente / sistema | Breve | Sí |
| CU-14 | Consultar turnos sin asignar y no cubiertos | Coord. laboratorio | Breve | Sí |
| **CU-15** | **Reservar máquina** | Estudiante | **Completo + contrato CO-02** | Sí |
| **CU-16** | **Liberar reservas no presentadas** | Sistema (reloj) | Casual (extensión 11a de CU-15) + contrato CO-05 | Sí |
| **CU-16b** | **Registrar llegada a la reserva** | Estudiante | Casual + contrato CO-06 | Sí |
| CU-16c | Cancelar reserva propia | Estudiante | Breve | Sí |
| CU-17 | Marcar máquina fuera de servicio / reparada | Asistente de turno / Coord. | Breve | Sí |
| CU-18 | Reporte de uso de máquinas | Coord. soporte / laboratorio | Breve | Sí |
| **CU-19** | **Cerrar el mes** | Coord. soporte | **Completo + contrato CO-03** | Sí |
| CU-20 | Configurar tarifas y recargo | Coord. soporte | Breve | Sí |
| CU-21 | Identificarse | Todos | Breve | Simulado (ADR-0011) |
| CU-22 | Dejar constancia de una corrección externa | Coord. soporte | Breve | No: solo diseño |

En el núcleo ejecutable hay **seis** operaciones de sistema: las tres que pide el
enunciado (CO-01 a CO-03, con su caso de uso completo) y tres que las completan
(CO-04 a CO-06). Todas tienen sus pruebas (sección 11.2). Los casos de uso breves
también están programados, con el mismo estilo (reglas en el dominio, permisos en
`Usuario.puede_*`, avisos por el puerto `Notificador`) y con sus pruebas en
`tests/aplicacion/`.

---

## 2.3 CU-07 Asignar turno ★

- **Actor principal:** coordinador de laboratorio. El coordinador de soporte también puede hacerlo, en cualquier laboratorio.
- **Interesados:**
  - **El laboratorio:** necesita quedar cubierto.
  - **El asistente:** no debe recibir traslapes ni pasarse de su tope, porque si lo hace Becas rechaza el reporte.
  - **Los estudiantes:** necesitan que el laboratorio esté abierto.
- **Precondiciones:** el coordinador se identificó en el directorio institucional (CU-21).
- **Garantía de éxito:** el turno queda registrado como CONFIRMADO, o como PENDIENTE_ACEPTACION si está fuera de la disponibilidad. Cumple las reglas RF-08 a RF-12.

**Escenario principal**

1. El coordinador abre el horario de su laboratorio para una semana.
2. El sistema muestra los turnos de la semana y los asistentes, con las horas que ya tienen asignadas y su tope.
3. El coordinador elige un asistente, un día y las horas de inicio y fin, y confirma.
4. El sistema verifica que el laboratorio existe y que el coordinador lo puede administrar.
5. El sistema verifica que la hora de fin es posterior a la de inicio.
6. El sistema verifica que el asistente existe, que el turno es futuro y que el asistente está activo.
7. El sistema verifica que el turno no se traslapa con otro turno vigente del asistente, **en cualquier laboratorio o campus**. También verifica que el laboratorio no tenga ya un responsable en esa franja.
8. El sistema verifica que, con este turno, el asistente no supera su tope en esa semana, sumando todos los laboratorios.
9. El sistema verifica que el bloque está dentro de la disponibilidad que el asistente declaró.
10. El sistema registra el turno como CONFIRMADO y lo muestra en el horario.

**Extensiones**

- **4a.** El laboratorio no existe: el sistema informa `E-NO-ENCONTRADO` y el caso termina.
- **4b.** El solicitante no es coordinador de ese laboratorio ni coordinador de soporte: el sistema rechaza la operación con `E-NO-AUTORIZADO`.
- **5a.** La hora de fin no es posterior a la de inicio: `E-INTERVALO-INVALIDO`.
- **6a.** El asistente no existe: `E-NO-ENCONTRADO`.
- **6b.** El turno empieza en el pasado: `E-EN-EL-PASADO`.
- **6c.** El asistente renunció o fue dado de baja: `E-ASISTENTE-INACTIVO`.
- **7a.** El turno se traslapa con otro del asistente: `E-TRASLAPE`, y el sistema indica el laboratorio y las horas del turno con que choca. Dos turnos seguidos (uno termina a las 10:00 y el otro empieza a las 10:00) no se traslapan. Un turno rechazado no cuenta.
- **7b.** El laboratorio ya tiene otro turno en esa franja: `E-LABORATORIO-CUBIERTO`.
- **8a.** El asistente superaría su tope semanal: `E-TOPE-SEMANAL`, con las horas que ya tiene, las que tendría y el tope. Llegar exactamente al tope sí se permite.
- **9a.** El bloque está fuera de la disponibilidad declarada: el turno se registra como **PENDIENTE_ACEPTACION** y el sistema avisa al asistente. Sigue CU-08.
  - **9a1.** El asistente acepta: el turno queda CONFIRMADO.
  - **9a2.** El asistente rechaza: el turno queda RECHAZADO, deja de ocupar su tiempo y el sistema avisa al coordinador que lo asignó.
  - **9a3.** Alguien que no es el asistente del turno intenta responder: `E-NO-AUTORIZADO`.
  - **9a4.** El turno ya no estaba pendiente: `E-TRANSICION-INVALIDA`.
  - **9a5.** El asistente quiere aceptar, pero mientras el turno estaba pendiente renunció o lo dieron de baja: `E-ASISTENTE-INACTIVO`. El turno sigue pendiente.
  - **9a6.** El asistente quiere aceptar un turno que ya empezó: `E-EN-EL-PASADO`. El turno sigue pendiente.

  Al aceptar no se vuelven a revisar el traslape ni el tope: mientras estuvo pendiente,
  el turno ya ocupaba el tiempo del asistente y contaba para su tope.

En todas las extensiones que rechazan la operación, **no se guarda nada**.

**Requisitos especiales:** responder en menos de 1 segundo (AC-01). Si dos coordinadores asignan a la vez, gana uno y el otro recibe `E-TRASLAPE` o `E-TOPE-SEMANAL` (AC-05).

### Contrato CO-01 · `asignarTurno(solicitante, laboratorio, asistente, dia, horaInicio, horaFin)`

- **Referencias:** CU-07, RF-07 a RF-12.
- **Precondiciones:** el solicitante existe en el directorio institucional.
- **Poscondiciones:**
  - **PC1.** Se creó una instancia `t` de `Turno`.
  - **PC2.** `t` quedó asociado al laboratorio, al asistente, al día y a las horas indicadas, y registra quién lo asignó (`asignado_por`).
  - **PC3.** Si el bloque estaba en la disponibilidad declarada, `t.estado = CONFIRMADO`.
  - **PC4.** Si no lo estaba, `t.estado = PENDIENTE_ACEPTACION` y se envió un aviso al asistente.
  - **PC5.** `t` quedó registrado de forma persistente (se confirmó la transacción) y cuenta para el traslape y el tope de las asignaciones siguientes.

### Contrato CO-04 · `responderTurno(solicitante, turno, acepta)` (CU-08)

- **Precondiciones:** el solicitante existe en el directorio; `turno.estado = PENDIENTE_ACEPTACION`; si acepta, el asistente sigue activo y el turno no ha empezado.
- **Poscondiciones:**
  - **PC1.** Si acepta, `turno.estado = CONFIRMADO`.
  - **PC2.** Si rechaza, `turno.estado = RECHAZADO`, el turno deja de contar para el traslape y el tope, y se envió un aviso a quien lo asignó (`asignado_por`).

---

## 2.4 CU-15 Reservar máquina ★

- **Actor principal:** estudiante de la Escuela. Un asistente también es estudiante.
- **Interesados:**
  - **El estudiante:** quiere una máquina garantizada.
  - **La Coordinación de Soporte:** quiere uso justo (2 h por reserva, 6 h por semana) y que nadie llegue a un laboratorio cerrado.
- **Precondiciones:** el estudiante se identificó (CU-21).
- **Garantía de éxito:** la reserva queda ACTIVA y la máquina, ocupada en esa franja.

**Escenario principal**

1. El estudiante elige un laboratorio y una fecha.
2. El sistema muestra las franjas en que el laboratorio estará abierto (con turno confirmado) y las máquinas con su ocupación.
3. El estudiante elige una máquina, la hora de inicio y la duración, y confirma.
4. El sistema verifica que el solicitante es estudiante.
5. El sistema verifica que la máquina existe y que está en servicio.
6. El sistema verifica que la franja es válida, de máximo 2 horas, y que no empezó todavía.
7. El sistema verifica que el laboratorio está abierto durante **toda** la franja. Dos turnos seguidos la cubren.
8. El sistema verifica que la máquina está libre en esa franja.
9. El sistema verifica que el estudiante no tiene otra reserva activa.
10. El sistema verifica que no acumula más de 6 horas reservadas en esa semana.
11. El sistema registra la reserva como ACTIVA y muestra la hora límite de llegada (inicio + 15 min).

**Extensiones**

- **4a.** El solicitante no es estudiante: `E-NO-AUTORIZADO`.
- **5a.** La máquina no existe: `E-NO-ENCONTRADO`.
- **5b.** La máquina está fuera de servicio: `E-MAQUINA-FUERA-DE-SERVICIO`.
- **6a.** La hora de fin no es posterior a la de inicio: `E-INTERVALO-INVALIDO`.
- **6b.** La franja dura más de 2 horas: `E-RESERVA-MUY-LARGA`.
- **6c.** La franja ya empezó: `E-EN-EL-PASADO`.
- **7a.** No hay un turno confirmado que cubra toda la franja: `E-LABORATORIO-CERRADO`. Un turno pendiente de aceptación no abre el laboratorio.
- **8a.** La máquina ya está reservada en una franja que se traslapa: `E-MAQUINA-OCUPADA`, con la franja ocupada. Otra máquina del mismo laboratorio sí se puede reservar.
- **9a.** El estudiante ya tiene una reserva activa: `E-RESERVA-ACTIVA-EXISTENTE`.
- **10a.** Superaría 6 horas en la semana: `E-LIMITE-SEMANAL-RESERVAS`. Las canceladas no cuentan.
- **11a.** El estudiante no se presenta en los primeros 15 minutos: la reserva se **libera sola** (CU-16) y la máquina queda disponible para quien llegue.

### Contrato CO-02 · `reservarMaquina(estudiante, maquina, inicio, fin)`

- **Referencias:** CU-15, RF-18, RF-19.
- **Precondiciones:** el estudiante existe en el directorio institucional.
- **Poscondiciones:**
  - **PC1.** Se creó una instancia `r` de `Reserva`.
  - **PC2.** `r` quedó asociada al estudiante y a la máquina, con el inicio y el fin indicados.
  - **PC3.** `r.estado = ACTIVA`.
  - **PC4.** `r.limite_de_llegada = inicio + 15 minutos`.
  - **PC5.** `r` quedó registrada de forma persistente: la máquina queda ocupada en esa franja y sus horas cuentan para el límite semanal del estudiante.

### CU-16 Liberar reservas no presentadas ★

Lo dispara el reloj, con una tarea periódica cada minuto. Para cada reserva ACTIVA cuyo límite de llegada ya pasó, el sistema la marca como LIBERADA y la máquina vuelve a estar disponible. La operación es idempotente: correrla dos veces no cambia el resultado.

### Contrato CO-05 · `liberarReservasNoPresentadas(ahora)` (CU-16)

- **Precondiciones:** ninguna (lo invoca el sistema).
- **Poscondiciones:**
  - **PC1.** Toda reserva con `estado = ACTIVA` y `limite_de_llegada <= ahora` pasó a `LIBERADA`, y su máquina deja de estar ocupada en esa franja.
  - **PC2.** Las reservas EN_USO, CANCELADAS o con el plazo sin vencer no cambiaron.

### CU-16b Registrar llegada a la reserva ★

El estudiante llega al laboratorio y, en "Mis reservas", toca **"Ya llegué"**. El sistema verifica que la reserva es suya y que está entre el inicio y los 15 minutos siguientes, y la pasa a EN_USO: la máquina queda a su nombre hasta el final de la reserva y CU-16 ya no la libera.

- **a.** La reserva no existe: `E-NO-ENCONTRADO`.
- **b.** La reserva es de otro estudiante: `E-NO-AUTORIZADO`.
- **c.** Todavía no empieza, ya pasaron los 15 minutos o ya no está ACTIVA: `E-TRANSICION-INVALIDA`.

### Contrato CO-06 · `registrarLlegada(estudiante, reserva)` (CU-16b)

- **Precondiciones:** el estudiante existe en el directorio; `reserva.estudiante_id = estudiante`; `reserva.estado = ACTIVA`; `inicio <= ahora < limite_de_llegada`.
- **Poscondiciones:**
  - **PC1.** `reserva.estado = EN_USO`.
  - **PC2.** La reserva quedó registrada de forma persistente y CU-16 ya no la libera.

---

## 2.5 CU-19 Cerrar el mes ★

- **Actor principal:** coordinador de soporte. En el prototipo lo solicita a mano; en producción lo dispararía una tarea programada el día 1 a las 00:05 (el caso de uso es el mismo).
- **Interesados:**
  - **Los asistentes:** quieren cobrar lo que trabajaron.
  - **Becas y Planilla:** Planilla recibe el resultado y lo paga; quieren un archivo correcto, en el formato que acepta Becas, que no haya que rechazar.
  - **La Coordinación:** necesita saber de las horas trabajadas y no pagadas.
- **Precondiciones:** el coordinador se identificó.
- **Garantía de éxito:** el mes queda cerrado de forma **inmutable**, con una liquidación por asistente y el archivo para Becas generado.

**Escenario principal**

1. El coordinador de soporte elige el mes que terminó y solicita cerrarlo.
2. El sistema verifica que el solicitante es coordinador de soporte.
3. El sistema verifica que el mes ya terminó y que no se había cerrado antes.
4. El sistema obtiene las asistencias (marcas reales de entrada y salida) del mes y de los días del mes anterior que caen en la primera semana. Esos días cuentan para el tope semanal.
5. Para cada asistente con horas en el mes, el sistema recorre sus horas en orden cronológico, semana por semana:
   - paga hasta llegar al tope y deja el resto como **no pagado**;
   - clasifica las horas pagadas en **base** o **con recargo** (turno que empieza a las 18:00 o después, o en sábado o domingo);
   - calcula el monto con el tarifario vigente en la fecha de cada asistencia.
6. El sistema registra el cierre.
7. El sistema genera el archivo para Becas.
8. El sistema muestra el resumen y permite descargar el archivo, que se le entrega a Planilla.

Si después se descubre un error en un mes cerrado, **no se corrige aquí**: se arregla
fuera del sistema y se deja constancia con CU-22.

**Extensiones**

- **2a.** El solicitante no es coordinador de soporte: `E-NO-AUTORIZADO`.
- **3a.** El mes todavía no terminó: `E-MES-NO-TERMINADO`.
- **3b.** El mes ya estaba cerrado: `E-MES-YA-CERRADO`. El cierre existente no cambia, aunque hayan llegado datos nuevos.
- **4a.** Nadie trabajó ese mes: el cierre se registra sin liquidaciones y el archivo solo trae el encabezado.
- **5a.** Hubo horas por encima del tope: quedan registradas como no pagadas y el sistema **avisa al coordinador de soporte** con el detalle por asistente.
- **5b.** Alguna fecha trabajada no tiene tarifario vigente: `E-SIN-TARIFARIO` y el mes no se cierra.
- **7a.** Falla la generación del archivo: se revierte todo y el mes **no** queda cerrado. Se puede reintentar.

### Contrato CO-03 · `cerrarMes(solicitante, anio, mes)`

- **Referencias:** CU-19, RF-23 a RF-25.
- **Precondiciones:** el solicitante existe en el directorio institucional.
- **Poscondiciones:**
  - **PC1.** Se creó una instancia `c` de `CierreMensual` para el año y el mes indicados, con `c.cerrado_en = ahora`.
  - **PC2.** Se creó una `LiquidacionAsistente` asociada a `c` por cada asistente con asistencias en el mes, y solo por esos.
  - **PC3.** Las horas pagadas se clasificaron:
    - **con recargo**, las de turnos cuyo inicio *programado* es a las 18:00 o después, o en sábado o domingo. El recargo se aplica una sola vez;
    - **base**, el resto.
  - **PC4.** Las horas por encima del tope semanal (semana ISO, incluidos los días del mes anterior) quedaron como `minutos_no_pagados` (se guardan en minutos y se muestran en horas) y no suman al monto. Son las últimas en orden cronológico.
  - **PC5.** `monto = horasBase × tarifa(categoría) + horasConRecargo × tarifa × (1 + recargo/100)`, con el tarifario vigente en la fecha de cada asistencia, redondeado a céntimos.
  - **PC6.** `c` quedó registrado y el mes quedó cerrado: otra solicitud para el mismo mes se rechaza.
  - **PC7.** Se generó el archivo para Becas con una fila por liquidación.

---

## 2.6 Casos de uso breves

Se describen en formato breve (sin contrato). Todos están programados salvo CU-22; entre
paréntesis va la clase que lo implementa.

- **CU-01 Abrir convocatoria** (`AbrirConvocatoria`). El coordinador de soporte abre la convocatoria del semestre con una fecha de cierre. Solo hay **una abierta a la vez**: si la anterior ya pasó su fecha de cierre, se cierra al abrir la nueva; si no, se rechaza (`E-CONVOCATORIA-ABIERTA`).
- **CU-02 Postularse** (`Postularse`). Un estudiante elige los bloques semanales en que podría trabajar (que serán su `Disponibilidad`) y los laboratorios que le sirven. La convocatoria tiene que estar abierta y dentro de su fecha (`E-CONVOCATORIA-CERRADA`), y hay **una postulación por estudiante en cada convocatoria** (`E-POSTULACION-DUPLICADA`, protegida también por `UNIQUE` en la base). Un rechazado puede volver a postularse en la convocatoria siguiente.
- **CU-03 Registrar entrevista** (`RegistrarEntrevista`). De la entrevista queda quién la hizo, cuándo y con qué resultado (`Entrevista`), y la postulación pasa a ENTREVISTADA.
- **CU-04 Resolver postulación** (`ResolverPostulacion`). Si la admite, crea un `Asistente` ACTIVO con el mismo identificador del estudiante, la categoría (A o B), el tope semanal que fijó Becas, la disponibilidad, los laboratorios declarados y el semestre de la convocatoria. Si no, la marca como rechazada. En los dos casos se avisa al estudiante.
- **CU-05 Corregir tope** (`CorregirTope`). Cuando Becas cambia el tope, el coordinador de soporte lo registra con `Asistente.corregir_tope(nuevo_tope, vigente_desde=ahora.date())`. Se conserva el historial de topes (`CambioDeTope`): las asignaciones nuevas usan el tope vigente y el cierre mensual aplica el tope vigente en cada semana ISO.
- **CU-06 Renunciar / dar de baja** (`BajaAsistente`). La renuncia la registra el propio asistente; la baja, el coordinador de soporte. El asistente pasa a RENUNCIO o DADO_DE_BAJA y sus turnos futuros pasan a **SIN_ASIGNAR**: conservan quién los tenía, para el historial, pero ya no abren el laboratorio (I-16). Además, sus ofertas activas de cambio de turno se cancelan (si las ofreció) o se devuelven a PUBLICADA (si era el candidato). Las reservas de esas franjas se **cancelan** y se avisa a cada estudiante (RF-20), y se avisa a los coordinadores de los laboratorios afectados para que reasignen a tiempo. A partir de ahí no se le pueden asignar turnos (CU-07, extensión 6c).
- **CU-06b Cerrar semestre** (`CerrarSemestre`). El coordinador de soporte finaliza a los asistentes activos de un semestre (`EstadoAsistente.FINALIZADO`), marca sus turnos futuros como SIN_ASIGNAR, cancela o libera sus ofertas activas y cancela las reservas afectadas con aviso a cada estudiante.
- **CU-07b Cancelar turno** (`CancelarTurno`). El coordinador del laboratorio (o de soporte) cancela un turno futuro aún no iniciado (`EstadoTurno.CANCELADO`), liberando el horario del asistente y del laboratorio, retirando ofertas activas sobre el turno y cancelando las reservas afectadas con aviso al asistente y a los estudiantes.
- **CU-09 Ofrecer turno** (`OfrecerTurno`). El asistente publica una `OfertaDeTurno` sobre un turno **suyo, confirmado y futuro**; cada turno tiene a lo sumo una oferta activa. La oferta la ven los asistentes de ese laboratorio y sus coordinadores (I-19).
- **CU-10 Tomar oferta** (`TomarOferta`). La puede tomar un asistente **activo del mismo laboratorio** (que tiene o tuvo turnos en él, o lo declaró en su postulación, I-19), distinto de quien la ofreció, hasta 24 h antes del turno. El primero queda como candidato y la oferta pasa a TOMADA (`E-OFERTA-YA-TOMADA` para el siguiente, garantizado atómicamente en BD). Se avisa a quien la ofreció.
- **CU-11 Aprobar o rechazar cambio** (`ResolverCambioTurno`). El coordinador del laboratorio (o el de soporte) aprueba o rechaza sin dar razón. Al aprobar se **reutilizan** cuatro reglas de la `PoliticaDeAsignacion` con el candidato: `TurnoDebeSerFuturo`, `AsistenteDebeEstarActivo`, `SinTraslapes` y `DentroDelTopeSemanal`. Si el turno ya empezó o ya tiene entrada real, no se puede aprobar (`E-EN-EL-PASADO` / `E-TRANSICION-INVALIDA`). Si pasan, `Turno.reasignar()` cambia el responsable. Se avisa a los dos.
- **CU-12 Retirar o vencer oferta** (`RetirarOferta`, `VencerOfertas`). Quien ofreció la puede retirar mientras nadie la haya tomado. Una tarea periódica vence las ofertas PUBLICADA 24 h antes del turno (y las ofertas TOMADA sin resolver si el turno ya empezó) y avisa a los involucrados; el turno sigue siendo del titular.
- **CU-13 Marcar entrada y salida** (`MarcarEntrada`, `MarcarSalida`, `CerrarTurnosNoCubiertos`). Desde el celular, el asistente marca la entrada dentro de la ventana `[inicio − 15 min, fin)` y la salida hasta `fin + 15 min`, sin traslapar con otra entrada abierta ni otra asistencia registrada (`E-VENTANA-MARCA`, `E-ASISTENCIA-TRASLAPADA`); al marcar la salida el turno pasa a CUBIERTO y se crea la `Asistencia` con las horas reales, que son las que se pagan. Una tarea periódica (coordinada con bloqueo consultivo en BD) vigila los turnos:
  - a los **15 minutos** del inicio sin entrada, el turno **se cayó**: se cancelan las reservas de esa franja, se avisa a cada estudiante y el laboratorio se considera cerrado para reservar hasta que el asistente marque entrada (RF-20, interpretación I-17);
  - si el turno **termina** sin entrada (tanto CONFIRMADO como PENDIENTE_ACEPTACION vencido), pasa a **NO_CUBIERTO** y se avisa al coordinador del laboratorio (RF-16);
  - si un turno quedó con entrada abierta y venció `fin + 15 min`, se cierra automáticamente a la hora programada de fin (`cerrar_salida_olvidada`), crea la `Asistencia` y avisa al asistente y al coordinador.
- **CU-14 Consultar turnos sin cubrir** (`Consultas.turnos_sin_cubrir`). Por semana, el coordinador ve los turnos **sin asignar** (SIN_ASIGNAR, porque su asistente renunció o fue dado de baja; I-16) y los **no cubiertos** (NO_CUBIERTO, porque terminaron sin marca de entrada o sin aceptación). El de laboratorio ve solo el suyo; el de soporte, todos.
- **CU-16c Cancelar reserva propia** (`CancelarReserva`). Un estudiante cancela su reserva ACTIVA antes de que inicie, liberando la máquina de inmediato y su cupo semanal de 6 horas.
- **CU-17 Fuera de servicio / reparada** (`CambiarEstadoMaquina`). Lo registra el **asistente de turno**, es decir, quien tiene en ese momento un turno confirmado en el laboratorio de la máquina (`Turno.esta_en_curso`, interpretación I-18), o un coordinador de ese laboratorio o de soporte. Cada transición queda registrada en el historial `cambio_estado_maquina`. Al marcarla fuera de servicio, sus reservas futuras se cancelan y se avisa a cada estudiante. `marcar_reparada()` la devuelve al servicio.
- **CU-18 Reporte de uso** (`Consultas.reporte_uso_maquinas`). Por laboratorio y semana: cuántas máquinas están en servicio y fuera de servicio, y por máquina los minutos reservados (sin contar las canceladas), los usados (reservas EN_USO) y los minutos que estuvo fuera de servicio en esa semana a partir del historial de estados. Lo consultan el coordinador de soporte y el del laboratorio.
- **CU-20 Configurar tarifas** (`ConfigurarTarifario`). El coordinador de soporte registra un `Tarifario` nuevo con su vigencia, las tarifas por hora de las categorías A y B y el porcentaje de recargo. Si el tarifario vigente no tenía fecha de fin, se cierra el día anterior al nuevo (`CatalogoDeTarifas.registrar`); cualquier otro traslape se rechaza, y en la base lo impide también la restricción `tarifario_sin_vigencias_traslapadas`. Un tarifario nuevo no puede empezar dentro de un mes ya cerrado (`E-MES-YA-CERRADO`).
- **CU-21 Identificarse.** El directorio institucional autentica a la persona y devuelve su rol. En el prototipo se simula con un selector (ADR-0011).
- **CU-22 Dejar constancia de corrección** (solo diseño). Si un mes cerrado tenía un error, se arregla fuera del sistema. El coordinador de soporte registra una `ConstanciaDeCorreccion` asociada al cierre (qué pasó, qué se hizo fuera y quién lo registró). El cierre **no cambia**; la constancia queda al lado.
