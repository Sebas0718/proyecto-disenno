# ADR-0008 · Interpretaciones de reglas ambiguas del enunciado

- **Estado:** aceptada (decididas con el equipo el 2026-11-13; I-14 e I-16 agregadas en la revisión del 2026-11-24)

## Contexto
El enunciado deja varias reglas abiertas a más de una lectura: cómo se combinan los
recargos, cuáles horas sobre el tope quedan sin pagar, cómo "acepta" un asistente un
bloque no declarado, si dos asistentes pueden compartir un laboratorio, si un turno
puede cruzar la medianoche y qué es un turno "sin asignar" si no existen turnos sin
asistente. Hay que fijar una lectura para poder programar y probar.

## Decisión

| # | Texto del enunciado | Interpretación | Dónde vive |
|---|---------------------|----------------|------------|
| I-3 | "Las horas de turnos que empiezan a las seis de la tarde o después, y las de sábado y domingo, se pagan con un recargo." | El recargo se aplica **una sola vez** aunque se cumplan las dos condiciones: un sábado a las 19:00 paga tarifa × 1,5 y no × 2,25. | `RecargoNocturnoOFinDeSemana` |
| I-4 | Ídem | Lleva recargo **todo** el turno que *empieza* a las 18:00 o después, y no solo la parte posterior a las 18:00. Se mira el **inicio programado** del turno, no la hora en que llegó el asistente. | `Asistencia.inicio_programado` |
| I-5 | "Las horas trabajadas por encima del tope semanal no se pagan" | Se paga en **orden cronológico** hasta el tope; las **últimas** horas de la semana quedan sin pagar. | `LiquidadorMensual.liquidar` |
| I-6 | "...salvo que el propio asistente lo acepte" | El turno se crea **PENDIENTE_ACEPTACION**, se avisa al asistente y él lo acepta o lo rechaza. Mientras está pendiente, ocupa su tiempo y cuenta para su tope, pero **no abre** el laboratorio. | `PoliticaDeAsignacion.asignar`, `Turno` |
| I-7 | "exactamente una persona responsable: no existen [...] turnos compartidos entre dos" | Un laboratorio no puede tener dos turnos que se traslapen. | `UnResponsablePorLaboratorio` y la restricción `turno_un_responsable_por_laboratorio` |
| I-14 | "Un turno es un laboratorio, **un día**, una hora de inicio, una hora de fin" | Un turno empieza y termina **el mismo día**; lo mismo una reserva, y las marcas de entrada y salida son del día del turno. Un horario que pase de medianoche se registra como dos turnos. | Constructores de `Turno`, `Reserva` y `Asistencia`; `CHECK (inicio::date = fin::date)` |
| I-16 | "no existen turnos sin asistente" y, a la vez, "turnos sin asignar" y "sus turnos [...] quedan sin cubrir" | Un turno **nace** siempre con un responsable. Si el asistente renuncia o lo dan de baja, sus turnos futuros pasan a **SIN_CUBRIR**: conservan quién los tenía (historial), ya no abren el laboratorio y esperan que el coordinador los reasigne. Esos son los turnos "sin asignar" de CU-14. | CU-06 y CU-14 (diseño); diagrama de estados del turno (9.5) |

## Alternativas consideradas
- **I-3:** acumular los recargos sumando o multiplicando.
- **I-5:** dejar sin pagar las horas más baratas o las más caras. Introduce un sesgo y es más difícil de explicar a Becas.
- **I-6:** una casilla "el asistente aceptó" que marca el coordinador. Es más simple, pero el sistema no comprobaría la aceptación.
- **I-7:** permitir dos asistentes a la vez. Contradice "exactamente una persona responsable".
- **I-14:** permitir turnos que crucen la medianoche. Complica la semana ISO, el recargo y la consulta del día, y en la práctica los laboratorios cierran antes.
- **I-16:** borrar el turno y dejar un "hueco". Se pierde quién lo tenía y por qué quedó libre, y el coordinador no tendría nada que consultar.

## Consecuencias
Cada interpretación tiene pruebas con nombre propio, para cambiarla con seguridad si
el profesor o la Coordinación la aclaran de otra forma. Por ejemplo, la I-7 se elimina
quitando una regla de la lista `REGLAS_DE_ASIGNACION` y la restricción SQL.
