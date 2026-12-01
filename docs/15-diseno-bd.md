# 15. Diseño de la base de datos

- **Motor:** PostgreSQL 14 (restricción R-02).
- **Esquema:** [`db/migraciones/001_esquema.sql`](../db/migraciones/001_esquema.sql).
- **Carga del esquema:** Postgres lo ejecuta solo la primera vez que crea la base. El archivo se monta en `/docker-entrypoint-initdb.d`.

## 15.1 Modelo entidad-relación

```mermaid
erDiagram
    LABORATORIO ||--o{ MAQUINA : tiene
    LABORATORIO ||--o{ TURNO : "se cubre con"
    ASISTENTE ||--o{ BLOQUE_DISPONIBLE : declara
    ASISTENTE ||--o{ TURNO : "es responsable de"
    TURNO ||--o| ASISTENCIA : "se trabaja en"
    ASISTENTE ||--o{ ASISTENCIA : marca
    MAQUINA ||--o{ RESERVA : "se reserva en"
    TARIFARIO ||--|{ TARIFA_CATEGORIA : define
    CIERRE_MENSUAL ||--o{ LIQUIDACION : contiene
    ASISTENTE ||--o{ LIQUIDACION : "se le liquida"

    LABORATORIO {
      text id PK
      text nombre
      text campus
    }
    MAQUINA {
      text id PK
      text laboratorio_id FK
      text codigo "UNIQUE con laboratorio"
      text estado "EN_SERVICIO | FUERA_DE_SERVICIO"
    }
    ASISTENTE {
      text id PK "id del directorio"
      text nombre
      text categoria "A | B"
      numeric tope_horas_semanales "0 < x <= 168"
      text estado "ACTIVO | RENUNCIO | DADO_DE_BAJA"
    }
    BLOQUE_DISPONIBLE {
      text asistente_id PK,FK
      smallint dia_semana PK "0=lunes"
      time hora_inicio PK
      time hora_fin
    }
    TURNO {
      text id PK
      text laboratorio_id FK
      text asistente_id FK "NOT NULL: un responsable"
      text asignado_por
      timestamp inicio
      timestamp fin
      text estado "6 estados (9.5)"
      timestamp entrada_real "NULL hasta marcar entrada"
    }
    RESERVA {
      text id PK
      text estudiante_id "id del directorio"
      text maquina_id FK
      timestamp inicio
      timestamp fin "fin - inicio <= 2 h"
      text estado
    }
    ASISTENCIA {
      text id PK
      text turno_id FK,UK
      text asistente_id FK
      timestamp inicio_programado
      timestamp entrada
      timestamp salida
    }
    TARIFARIO {
      text id PK
      date vigente_desde
      date vigente_hasta "NULL = abierto"
      numeric porcentaje_recargo
    }
    TARIFA_CATEGORIA {
      text tarifario_id PK,FK
      text categoria PK
      numeric monto_por_hora
    }
    CIERRE_MENSUAL {
      smallint anio PK
      smallint mes PK
      timestamp cerrado_en
    }
    LIQUIDACION {
      smallint anio PK,FK
      smallint mes PK,FK
      text asistente_id PK,FK
      text nombre "copia"
      text categoria "copia"
      integer minutos_base
      integer minutos_con_recargo
      integer minutos_no_pagados
      numeric monto
    }
```

## 15.2 Decisiones de modelado

| Decisión | Por qué |
|----------|---------|
| **Ids de texto** (`'T-15'`, `'A-01'`) | Los ids de personas vienen del directorio institucional, que usa texto. Turnos y reservas usan secuencias (`turno_numero`, `reserva_numero`) con prefijo, para que se lean en los logs. |
| **Sin tabla de usuarios** | Quién es quién lo dice el directorio (ADR-0011). `reserva.estudiante_id` y `turno.asignado_por` guardan el id del directorio sin llave foránea. |
| **Disponibilidad en una tabla aparte** (`bloque_disponible`) | Un asistente declara de 0 a N bloques. Es primera forma normal: nada de listas en una columna. |
| **Asistencia separada de turno**, con `inicio_programado` copiado | Se paga lo trabajado (entrada y salida), pero el recargo depende del inicio programado (ADR-0008). Copiarlo hace la asistencia autocontenida para el cálculo. |
| **`liquidacion` copia el nombre y la categoría** | Es una desnormalización intencional: el cierre es un **documento histórico** inmutable. Si mañana cambia el nombre o la categoría, el cierre de octubre debe seguir diciendo lo que se pagó. |
| **Minutos enteros en `liquidacion`** | Exactos y sin redondeos intermedios. Las horas se calculan al mostrar. |
| **`numeric` para montos y porcentajes** | Es exacto; corresponde al `Decimal` del dominio (ADR-0006). |
| **`timestamp without time zone`** | Hora local de Costa Rica (ADR-0009). |
| **Estados como `text` con `CHECK`** en lugar de tipos `ENUM` | Agregar un estado es cambiar un CHECK, sin `ALTER TYPE`. Además se lee igual que el enum de Python. |

## 15.3 Restricciones que protegen invariantes (ADR-0004)

| Restricción | Tabla | Invariante | Error de dominio al violarla |
|-------------|-------|------------|------------------------------|
| `turno_sin_traslape_del_asistente` — `EXCLUDE USING gist (asistente_id WITH =, tsrange(inicio, fin) WITH &&) WHERE estado NOT IN ('RECHAZADO', 'SIN_ASIGNAR', 'CANCELADO')` | turno | Un asistente no tiene dos turnos simultáneos, en ningún laboratorio | `E-TRASLAPE` |
| `turno_un_responsable_por_laboratorio` — ídem con `laboratorio_id` | turno | Un laboratorio no tiene dos turnos simultáneos | `E-LABORATORIO-CUBIERTO` |
| `asistencia_sin_traslape_del_asistente` — `EXCLUDE USING gist (asistente_id WITH =, tsrange(entrada, salida) WITH &&)` | asistencia | Un asistente no puede registrar dos asistencias traslapadas | `E-ASISTENCIA-TRASLAPADA` |
| `CHECK (inicio::date = fin::date)` (en asistencia, `entrada::date = salida::date`) | turno, reserva, asistencia | Empieza y termina el mismo día (I-14) | `E-DATO-INVALIDO` |
| `reserva_sin_traslape_en_maquina` — `EXCLUDE … (maquina_id WITH =, tsrange WITH &&) WHERE estado IN ('ACTIVA','EN_USO')` | reserva | Una máquina no se reserva dos veces; las liberadas y canceladas no bloquean | `E-MAQUINA-OCUPADA` |
| `CHECK (fin - inicio <= interval '2 hours')` | reserva | Máximo 2 horas | `E-DATO-INVALIDO` |
| `tarifario_sin_vigencias_traslapadas` — `EXCLUDE … (daterange(vigente_desde, vigente_hasta, '[]') WITH &&)` | tarifario | Hay un solo tarifario vigente por fecha | `E-TRASLAPE` |
| `PRIMARY KEY (anio, mes)` | cierre_mensual | Un mes se cierra una vez | `E-MES-YA-CERRADO` |
| Triggers `cierre_mensual_inmutable` y `liquidacion_inmutable` (`BEFORE UPDATE OR DELETE`), `*_sin_truncate` (`BEFORE TRUNCATE`) y `liquidacion_solo_al_cerrar` (`BEFORE INSERT`: solo en la misma transacción que creó el cierre) | cierre_mensual, liquidacion | "Un mes cerrado no se vuelve a calcular ni se corrige" | Error de integridad |
| `turno.asistente_id NOT NULL` | turno | "No existen turnos sin asistente" | — |
| `postulacion_convocatoria_estudiante_key` — `UNIQUE (convocatoria_id, estudiante_id)` | postulacion | Una postulación por estudiante en cada convocatoria | `E-POSTULACION-DUPLICADA` |
| `UPDATE oferta_turno SET estado='TOMADA', candidato_id=$1 WHERE id=$2 AND estado='PUBLICADA'` | oferta_turno | Solo un candidato puede tomar una oferta concurrentemente | `E-OFERTA-YA-TOMADA` |

**Qué es `EXCLUDE USING gist`.** Es una generalización de `UNIQUE`. En lugar de "no
puede haber dos filas con el mismo valor", dice "no puede haber dos filas en que *todas*
estas comparaciones sean verdaderas". Por ejemplo: mismo asistente (`=`) **y** rangos
de tiempo que se traslapan (`&&`).

- `tsrange(inicio, fin)` construye un rango `[inicio, fin)`, así que dos turnos seguidos no chocan.
- La extensión `btree_gist` permite combinar `=` sobre texto con `&&` sobre rangos en el mismo índice GiST.

**Concurrencia y bloqueos transaccionales (ADR-0005):**
- el **tope semanal** y el **control de marcas de asistencia** se protegen con `SELECT … FOR UPDATE` sobre `asistente`;
- la regla de **una reserva activa** y el límite de **6 h por semana** se serializan por estudiante con `pg_advisory_xact_lock(hashtext('reserva:' || estudiante_id))`;
- la ejecución de **tareas periódicas** en réplicas paralelas se coordina con `pg_try_advisory_xact_lock(hashtext('tarea:' || clave))`.

## 15.4 Índices

| Índice | Consulta que acelera |
|--------|----------------------|
| GiST de las restricciones EXCLUDE | Búsquedas de traslape por asistente, laboratorio o máquina |
| `turno_por_asistente (asistente_id, inicio)` | Turnos del asistente en la semana (tope) |
| `reserva_por_estudiante (estudiante_id, inicio)` | Reservas del estudiante en la semana (6 h) |
| `reserva_activas (inicio) WHERE estado = 'ACTIVA'` | Liberación cada minuto (índice parcial, pequeño) |
| `asistencia_por_entrada (entrada)` | Asistencias del periodo al cerrar el mes |

## 15.5 Tablas de reclutamiento y ofertas de turno

| Tabla | Columnas principales | CU |
|-------|----------------------|----|
| `convocatoria` | id, semestre, fecha_apertura, fecha_cierre, estado; `CHECK (fecha_cierre >= fecha_apertura)` | CU-01 |
| `postulacion` | id, convocatoria_id, estudiante_id, nombre_estudiante, estado, y la entrevista (entrevistador_id, entrevista_fecha, entrevista_res); `UNIQUE (convocatoria_id, estudiante_id)` | CU-02 a CU-04 |
| `postulacion_laboratorio` | postulacion_id, laboratorio_id (PK compuesta) | CU-02 |
| `postulacion_bloque` | postulacion_id, dia_semana, hora_inicio, hora_fin (PK: postulacion, día, hora de inicio) | CU-02 |
| `oferta_turno` | id, turno_id, laboratorio_id, ofrecido_por, inicio_turno, estado, candidato_id | CU-09 a CU-12 |

Decisiones de modelado:
- **La entrevista va en la misma fila que la postulación.** El dominio guarda a lo sumo una entrevista por postulación (`Entrevista` es un objeto de valor, 0..1), así que una tabla aparte solo agregaría un *join*. Si un día hubiera varias entrevistas, se separa.
- **Los laboratorios y los bloques van en tablas propias** y no en una lista dentro de `postulacion`, por la misma razón que la disponibilidad del asistente (primera forma normal). `ON DELETE CASCADE` los borra junto con su postulación.
- **`oferta_turno` copia `laboratorio_id` e `inicio_turno` del turno** para listar las ofertas de un laboratorio y vencerlas sin leer los turnos. Son datos que no cambian: un turno no se mueve de laboratorio ni de hora.
- **"Una oferta activa por turno"** se verifica en `OfrecerTurno`, no en la base.

```mermaid
erDiagram
    convocatoria ||--o{ postulacion : recibe
    postulacion ||--|{ postulacion_laboratorio : "le sirven"
    laboratorio ||--o{ postulacion_laboratorio : ""
    postulacion ||--|{ postulacion_bloque : declara
    turno ||--o{ oferta_turno : "se ofrece"
    asistente ||--o{ oferta_turno : "ofrece o toma"

    convocatoria {
        text id PK
        text semestre
        date fecha_apertura
        date fecha_cierre
        text estado "ABIERTA | CERRADA"
    }
    postulacion {
        text id PK
        text convocatoria_id FK
        text estudiante_id "UNIQUE con convocatoria"
        text nombre_estudiante
        text estado "PENDIENTE | ENTREVISTADA | ADMITIDA | RECHAZADA"
        text entrevistador_id "NULL sin entrevista"
        timestamp entrevista_fecha
        text entrevista_res
    }
    postulacion_laboratorio {
        text postulacion_id PK,FK
        text laboratorio_id PK,FK
    }
    postulacion_bloque {
        text postulacion_id PK,FK
        smallint dia_semana PK
        time hora_inicio PK
        time hora_fin
    }
    oferta_turno {
        text id PK
        text turno_id FK
        text laboratorio_id FK
        text ofrecido_por FK
        timestamp inicio_turno
        text estado "PUBLICADA | TOMADA | RETIRADA | VENCIDA | APROBADA | RECHAZADA"
        text candidato_id FK "NULL hasta que la toman"
    }
```

**Tablas auxiliares de historial, avisos y laboratorios del asistente:**

| Tabla | Columnas principales | Propósito |
|-------|----------------------|-----------|
| `asistente_laboratorio` | `asistente_id`, `laboratorio_id` (PK compuesta) | Laboratorios declarados por el asistente al postularse (verificados al asignar turno, CU-07) |
| `historial_tope` | `asistente_id`, `vigente_desde` (PK compuesta), `tope_semanal` | Historial de cambios de tope por fecha (CU-05) para el cálculo exacto en el cierre mensual (CU-19) |
| `cambio_estado_maquina` | `id`, `maquina_id`, `estado`, `registrado_en`, `registrado_por` | Historial de cambios de estado de máquinas (CU-17) para calcular minutos fuera de servicio por semana en CU-18 |
| `aviso` | `id`, `destinatario_id`, `mensaje`, `creado_en` | Persistencia compartida de avisos (`NotificadorPersistente`) para mantener la API sin estado en memoria (ADR-0015) |

**Lo que queda en diseño.** CU-22 necesitaría una tabla
`constancia_correccion (id, anio, mes → cierre_mensual, registrada_por, registrada_en,
descripcion)`, sin triggers de inmutabilidad sobre el cierre porque **no lo modifica**.

## 15.6 Pruebas de la base

`tests/integracion/test_postgres.py` crea un **esquema temporal** por prueba
(`prueba_xxxxxxxx`), aplica `001_esquema.sql` y lo borra al terminar. Verifica:

- el mapeo de filas a objetos del dominio;
- las restricciones `EXCLUDE` de turnos, asistencias y máquinas, *saltándose* el dominio a propósito;
- los triggers de inmutabilidad (UPDATE, INSERT tardío y TRUNCATE);
- el rollback de lo no confirmado;
- los **tres** casos de uso de punta a punta contra PostgreSQL real (asignar turno, reservar máquina y cerrar el mes);
- concurrencia real con hilos y barreras (`threading.Barrier`) para reservas del mismo estudiante (`pg_advisory_xact_lock`) y toma simultánea de una oferta (`UPDATE ... WHERE estado='PUBLICADA'`);
- consultas que dependen de SQL propio de PostgreSQL: los turnos caídos (`inicio + interval '15 minutes'`, I-17);
- que la marca de entrada se guarde también al insertar un turno (los turnos cubiertos de la demo);
- CU-20: un tarifario nuevo cierra el abierto anterior y la restricción `tarifario_sin_vigencias_traslapadas` lo acepta.
