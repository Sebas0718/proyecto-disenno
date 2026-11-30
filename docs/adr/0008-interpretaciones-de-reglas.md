# ADR-0008 · Interpretaciones de reglas ambiguas del enunciado

- **Estado:** aceptada (decididas con el equipo el 2026-11-13; I-14 e I-16 agregadas en la revisión del 2026-11-24; I-17, I-18 e I-19 el 2026-11-30, al integrar CU-06, CU-09 a CU-13 y CU-17)

## Contexto
El enunciado deja varias reglas abiertas a más de una lectura: cómo se combinan los
recargos, cuáles horas sobre el tope quedan sin pagar, cómo "acepta" un asistente un
bloque no declarado, si dos asistentes pueden compartir un laboratorio, si un turno
puede cruzar la medianoche, qué es un turno "sin asignar" si no existen turnos sin
asistente, cuándo "se cae" un turno, quién es "el asistente de turno" y quiénes son "los
asistentes del mismo laboratorio". Hay que fijar una lectura para poder programar y probar.

## Decisión

| # | Texto del enunciado | Interpretación | Dónde vive |
|---|---------------------|----------------|------------|
| I-3 | "Las horas de turnos que empiezan a las seis de la tarde o después, y las de sábado y domingo, se pagan con un recargo." | El recargo se aplica **una sola vez** aunque se cumplan las dos condiciones: un sábado a las 19:00 paga tarifa × 1,5 y no × 2,25. | `RecargoNocturnoOFinDeSemana` |
| I-4 | Ídem | Lleva recargo **todo** el turno que *empieza* a las 18:00 o después, y no solo la parte posterior a las 18:00. Se mira el **inicio programado** del turno, no la hora en que llegó el asistente. | `Asistencia.inicio_programado` |
| I-5 | "Las horas trabajadas por encima del tope semanal no se pagan" | Se paga en **orden cronológico** hasta el tope; las **últimas** horas de la semana quedan sin pagar. | `LiquidadorMensual.liquidar` |
| I-6 | "...salvo que el propio asistente lo acepte" | El turno se crea **PENDIENTE_ACEPTACION**, se avisa al asistente y él lo acepta o lo rechaza. Mientras está pendiente, ocupa su tiempo y cuenta para su tope, pero **no abre** el laboratorio. | `PoliticaDeAsignacion.asignar`, `Turno` |
| I-7 | "exactamente una persona responsable: no existen [...] turnos compartidos entre dos" | Un laboratorio no puede tener dos turnos que se traslapen. | `UnResponsablePorLaboratorio` y la restricción `turno_un_responsable_por_laboratorio` |
| I-14 | "Un turno es un laboratorio, **un día**, una hora de inicio, una hora de fin" | Un turno empieza y termina **el mismo día**; lo mismo una reserva, y las marcas de entrada y salida son del día del turno. Un horario que pase de medianoche se registra como dos turnos. | Constructores de `Turno`, `Reserva` y `Asistencia`; `CHECK (inicio::date = fin::date)` |
| I-16 | "no existen turnos sin asistente" y, a la vez, "turnos sin asignar" y "sus turnos [...] quedan sin cubrir" | Un turno **nace** siempre con un responsable. Si el asistente renuncia o lo dan de baja, sus turnos futuros pasan a **SIN_ASIGNAR**: conservan quién los tenía (historial), ya no abren el laboratorio (las reservas de esas franjas se cancelan) y esperan que el coordinador los reasigne. Esos son los turnos "sin asignar" de CU-14. | `Turno.marcar_sin_asignar`, `BajaAsistente`, `Consultas.turnos_sin_cubrir`; diagrama 9.5 |
| I-17 | "si el turno se cae [...] hay que avisarle a quien reservó" | Un turno confirmado **se cae** cuando pasan **15 minutos** de su inicio sin marca de entrada, la misma tolerancia que tiene un estudiante con su reserva. En ese momento se cancelan las reservas de su franja y se avisa a cada estudiante; si además termina sin entrada, queda NO_CUBIERTO (RF-16). Mientras el turno esté caído, el laboratorio se considera **cerrado** en esa franja: no se aceptan reservas nuevas ni se muestra como abierto. Si el asistente llega después y marca entrada, el laboratorio vuelve a abrir, pero las reservas ya canceladas no vuelven. | `Turno.se_cayo`, `Turno.abre_el_laboratorio`, `TOLERANCIA_DE_ENTRADA`, `LaboratorioAbierto`, `CerrarTurnosNoCubiertos` |
| I-18 | "El asistente de turno puede marcar una máquina como fuera de servicio" | Es el asistente que tiene **en ese momento** un turno confirmado en el laboratorio de la máquina. Un asistente de otro laboratorio, o fuera de su horario, no puede; los coordinadores de ese laboratorio y de soporte sí. | `Turno.esta_en_curso`, `CambiarEstadoMaquina` |
| I-19 | "La oferta queda visible para los demás asistentes del mismo laboratorio" | Un asistente **es del laboratorio** si tiene o tuvo al menos un turno no rechazado en él. Solo esos asistentes (y los coordinadores de ese laboratorio y de soporte) ven sus ofertas, y solo esos asistentes las pueden tomar. | `RepositorioTurnos.trabaja_en`, `TomarOferta`, `Consultas.ofertas_del_laboratorio` |

## Alternativas consideradas
- **I-3:** acumular los recargos sumando o multiplicando.
- **I-5:** dejar sin pagar las horas más baratas o las más caras. Introduce un sesgo y es más difícil de explicar a Becas.
- **I-6:** una casilla "el asistente aceptó" que marca el coordinador. Es más simple, pero el sistema no comprobaría la aceptación.
- **I-7:** permitir dos asistentes a la vez. Contradice "exactamente una persona responsable".
- **I-14:** permitir turnos que crucen la medianoche. Complica la semana ISO, el recargo y la consulta del día, y en la práctica los laboratorios cierran antes.
- **I-16:** borrar el turno y dejar un "hueco". Se pierde quién lo tenía y por qué quedó libre, y el coordinador no tendría nada que consultar.
- **I-17:** esperar a que el turno termine para cancelar las reservas. Llega tarde: el estudiante ya fue y encontró el laboratorio cerrado. Otra opción, cancelar apenas empieza el turno sin entrada, castiga un atraso de un minuto.
- **I-18:** dejar que cualquier asistente activo marque cualquier máquina. Es más simple, pero un asistente que no está en el laboratorio no puede saber si la máquina funciona.
- **I-19:** guardar en el `Asistente` los laboratorios que eligió al postularse (CU-02). Es más fiel al reclutamiento, pero obliga a cambiar el dominio y la base, y un asistente al que reasignan a otro laboratorio quedaría fuera de sus ofertas. Otra opción, dejar que cualquier asistente tome cualquier oferta, contradice el enunciado.

## Consecuencias
Cada interpretación tiene pruebas con nombre propio, para cambiarla con seguridad si
el profesor o la Coordinación la aclaran de otra forma. Por ejemplo, la I-7 se elimina
quitando una regla de la lista `REGLAS_DE_ASIGNACION` y la restricción SQL.
