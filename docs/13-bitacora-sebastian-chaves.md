# 13. Bitácora individual · Sebastián Chaves

**Integrante:** Sebastián Andrés Chaves Rojas (GitHub `Sebas0718`)  **Carné:** ____________

## Registro de sesiones

| Fecha | Horas | Actividad | Resultado / evidencia (archivo, commit, PR) | Dificultades y cómo se resolvieron |
|-------|-------|-----------|----------------------------------------------|------------------------------------|
| 2026-11-13 |  | Análisis del enunciado y decisiones iniciales con el equipo: alcance, tecnología e interpretaciones de las reglas ambiguas | `05cbae3`; `docs/01-requerimientos.md` (sección 1.6); ADR-0008 | El enunciado deja reglas abiertas (recargo, horas sobre el tope, bloque no declarado). Se fijó una lectura para cada una y se documentó como interpretación con su ADR. |
| 2026-11-14 |  | Construcción del núcleo por etapas: base del proyecto, dominio y los tres casos de uso con contratos y pruebas, funciones de aptitud, PostgreSQL, API, pantallas y contenedores; documento de diseño | `fad21d4`, `1bfbd01`, `9df016b`, `b66fc22`, `8ab7ac0`, `11de054` | Faltaba la regla "exactamente una persona responsable": se agregó como regla del dominio y como restricción `EXCLUDE` (I-7). |
| 2026-11-24 |  | Revisión del documento y del código contra la guía del proyecto | `4daabfe`, `17d737c`, `0cd51b9` | La guía pedía cosas que el diseño no tenía: el estudiante no podía registrar su llegada (se agregó CU-16b) y faltaba la constancia de corrección de un mes cerrado (CU-22, en diseño). |
| 2026-11-30 |  | Integración del trabajo del equipo: resolver los conflictos del *pull* con las pantallas de Emmanuel e integrar las fases 5 a 8 de MechaBort | Rebase sobre `a1b51ff`; `bba7cfc`; PR #3 | Conflictos en `cierre.js` y `reservas.js`: se conservó la versión de Emmanuel y se le agregó el botón "Ya llegué". Al integrar las fases 5 a 8 hubo 4 conflictos más (esquema SQL, API, trazabilidad), que se resolvieron conservando ambos lados y verificando con 225 pruebas. |
| 2026-11-30 |  | Corrección de brechas frente al enunciado y documento alineado con lo implementado | `7b62291`, `14678c3`, `d3e3f27` | Tres reglas del enunciado no se cumplían (RF-20 en bajas y en turnos caídos, RF-21). Se corrigieron en el dominio con pruebas nuevas, y se ajustaron dos pruebas del compañero. |
| 2026-11-30 |  | Revisión final: clon limpio siguiendo el README, recorrido de punta a punta de todos los casos de uso contra PostgreSQL y prueba de las pantallas en el navegador | `64bc657`, `6ce6abe` | El recorrido encontró 6 problemas que las pruebas unitarias no veían. Por ejemplo, los datos de demostración generaban 135 avisos falsos y no se podían registrar tarifas nuevas. Todos se corrigieron con su prueba. |

## Decisiones en las que participé

| Decisión (ADR) | Mi aporte | Alternativa que yo defendía | ¿Cómo la explicaría en la defensa? |
|----------------|-----------|------------------------------|------------------------------------|
| Monolito modular con arquitectura hexagonal (ADR-0001) | Elegí el estilo y la regla de dependencia | Hexagonal en un solo desplegable | Las reglas son el corazón del sistema: aisladas del framework y de la base, se prueban en milisegundos con dobles. Cuatro laboratorios no justifican microservicios. |
| Python, pantallas HTML/CSS/JS sin framework, API con PostgreSQL 14 real (ADR-0002, 0013) | Elegí la tecnología con el equipo | La más simple que cumple las restricciones | El enunciado exige contenedores Linux, PostgreSQL 14 y código abierto. Sin framework de front end no hay paso de compilación y las pantallas cargan rápido en el celular. |
| Recargo una sola vez si el turno es nocturno y de fin de semana (I-3) | Decidí la interpretación con el equipo | Una sola vez | El enunciado no dice que se acumulen; pagar dos veces es la lectura más cara y la más difícil de justificar ante Becas. |
| Sobre el tope, quedan sin pagar las **últimas** horas (I-5) | Decidí la interpretación con el equipo | Las últimas en orden cronológico | El tope se supera con las horas que se agregan al final de la semana; elegir las más baratas o las más caras introduce un sesgo difícil de explicar. |
| Bloque no declarado: turno pendiente de aceptación (I-6) | Decidí la interpretación con el equipo | Pendiente hasta que el asistente acepte | "Salvo que el propio asistente lo acepte": el sistema debe comprobar esa aceptación, no confiar en una casilla que marca el coordinador. |
| Archivo para Becas en CSV (ADR-0012) | Elegí el formato | CSV en UTF-8 | Es abierto, lo lee cualquier hoja de cálculo y está detrás del puerto `ExportadorPlanilla`: cambiar de formato no toca el dominio. |
| Integrar las fases 5 a 8 en una rama propia (`integracion-fase-8`) | Propuse y resolví la integración | Rama aparte y PR #3 | No se reescribe la rama del compañero, y el PR muestra en un solo lugar su trabajo y la resolución de los conflictos. |
| Corregir en el código las brechas RF-20 y RF-21 (I-17, I-18) | Decidí corregir en vez de documentar la limitación | Corregir con pruebas | El enunciado las pide explícitamente; documentarlas como limitación habría dejado requisitos sin cumplir. |
| Ofertas solo para asistentes del mismo laboratorio (I-19) | Elegí la interpretación | "Es del laboratorio quien tiene o tuvo turnos ahí" | Funciona con los datos actuales sin cambiar la base. Guardar los laboratorios de la postulación obligaba a cambiar el dominio, y los asistentes de la demo no tienen postulación. |
| Un turno caído cierra el laboratorio para reservar (I-17) | Lo detecté en la revisión final y decidí la regla | Cerrado hasta que el asistente marque entrada | "Mientras hay un turno en curso, el laboratorio está abierto": si el asistente no llegó, no lo está. Antes se aceptaba la reserva y un minuto después se cancelaba. |

## Uso de herramientas de IA

Usé Claude Code (asistente de programación) para generar el código, las pruebas y la
documentación a partir de las decisiones de la tabla anterior, trabajando por etapas.
Lo verifiqué así:
- con las pruebas automáticas;
- con las funciones de aptitud FF-1 y FF-2, plantándoles violaciones a propósito;
- con el CI de GitHub;
- con un recorrido de punta a punta contra PostgreSQL;
- revisando cada cambio antes de hacer el commit.

## Aprendizajes

- **Conceptos nuevos que aprendí** (por ejemplo: arquitectura hexagonal, contratos de operación, funciones de aptitud, restricciones EXCLUDE):
- **Lo que me costó más entender:**
- **Lo que haría distinto:**

## Preparación para la defensa

Marque lo que puede explicar sin mirar el código:

- [ ] Por qué el dominio no importa nada de la infraestructura (FF-1, ADR-0001)
- [ ] Cómo se detecta un traslape, también entre laboratorios y campus
- [ ] Cómo se calcula el tope semanal en una semana partida entre dos meses (ADR-0007)
- [ ] Por qué el dinero se maneja con `Decimal` y no con `float`
- [ ] Qué protege la base de datos y qué protege el dominio (ADR-0004)
- [ ] Qué pasa si falla la generación del archivo de Becas (unidad de trabajo)
- [ ] Qué es un doble de prueba y cuáles se usaron
- [ ] Cómo se demuestra que una función de aptitud "rompe el build"
- [ ] Qué pasa cuando un turno se cae a los 15 minutos (I-17) y por qué cierra el laboratorio
- [ ] Por qué una oferta de turno solo la toma un asistente del mismo laboratorio (I-19)
- [ ] Cómo se resolvieron los conflictos al integrar el trabajo del equipo
