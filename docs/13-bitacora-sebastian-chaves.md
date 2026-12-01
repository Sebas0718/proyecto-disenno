# 13. Bitácora individual · Sebastián Chaves

**Integrante:** Sebastián Andrés Chaves Rojas (GitHub `Sebas0718`)  **Carné:** *(por completar)*

## Registro de sesiones

| Fecha      | Horas | Actividad                                                                                                                                                                                            | Resultado / evidencia (archivo, commit, PR)                      | Dificultades y cómo se resolvieron                                                                                                                                                                                                                                               |
| ---------- | ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2026-11-13 |       | Análisis del enunciado y decisiones iniciales con el equipo: alcance, tecnología e interpretaciones de las reglas ambiguas                                                                           | `05cbae3`; `docs/01-requerimientos.md` (sección 1.6); ADR-0008   | El enunciado deja reglas abiertas (recargo, horas sobre el tope, bloque no declarado). Se fijó una lectura para cada una y se documentó como interpretación con su ADR.                                                                                                          |
| 2026-11-14 |       | Construcción del núcleo por etapas: base del proyecto, dominio y los tres casos de uso con contratos y pruebas, funciones de aptitud, PostgreSQL, API, pantallas y contenedores; documento de diseño | `fad21d4`, `1bfbd01`, `9df016b`, `b66fc22`, `8ab7ac0`, `11de054` | Faltaba la regla "exactamente una persona responsable": se agregó como regla del dominio y como restricción `EXCLUDE` (I-7).                                                                                                                                                     |
| 2026-11-24 |       | Revisión del documento y del código contra la guía del proyecto                                                                                                                                      | `4daabfe`, `17d737c`, `0cd51b9`                                  | La guía pedía cosas que el diseño no tenía: el estudiante no podía registrar su llegada (se agregó CU-16b) y faltaba la constancia de corrección de un mes cerrado (CU-22, en diseño).                                                                                           |
| 2026-11-30 |       | Integración del trabajo del equipo: resolver los conflictos del _pull_ con las pantallas de Emmanuel e integrar las fases 5 a 8 de MechaBort                                                         | Rebase sobre `a1b51ff`; `bba7cfc`; PR #3                         | Conflictos en `cierre.js` y `reservas.js`: se conservó la versión de Emmanuel y se le agregó el botón "Ya llegué". Al integrar las fases 5 a 8 hubo 4 conflictos más (esquema SQL, API, trazabilidad), que se resolvieron conservando ambos lados y verificando con 225 pruebas. |
| 2026-11-30 |       | Corrección de brechas frente al enunciado y documento alineado con lo implementado                                                                                                                   | `7b62291`, `14678c3`, `d3e3f27`                                  | Tres reglas del enunciado no se cumplían (RF-20 en bajas y en turnos caídos, RF-21). Se corrigieron en el dominio con pruebas nuevas, y se ajustaron dos pruebas del compañero.                                                                                                  |
| 2026-11-30 |       | Revisión final: clon limpio siguiendo el README, recorrido de punta a punta de todos los casos de uso contra PostgreSQL y prueba de las pantallas en el navegador                                    | `64bc657`, `6ce6abe`                                             | El recorrido encontró 6 problemas que las pruebas unitarias no veían. Por ejemplo, los datos de demostración generaban 135 avisos falsos y no se podían registrar tarifas nuevas. Todos se corrigieron con su prueba.                                                            |

## Decisiones en las que participé

| Decisión (ADR)                                                                           | Mi aporte                                          | Alternativa que yo defendía                        | ¿Cómo la explicaría en la defensa?                                                                                                                                                |
| ---------------------------------------------------------------------------------------- | -------------------------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Monolito modular con arquitectura hexagonal (ADR-0001)                                   | Elegí el estilo y la regla de dependencia          | Hexagonal en un solo desplegable                   | Las reglas son el corazón del sistema: aisladas del framework y de la base, se prueban en milisegundos con dobles. Cuatro laboratorios no justifican microservicios.              |
| Python, pantallas HTML/CSS/JS sin framework, API con PostgreSQL 14 real (ADR-0002, 0013) | Elegí la tecnología con el equipo                  | La más simple que cumple las restricciones         | El enunciado exige contenedores Linux, PostgreSQL 14 y código abierto. Sin framework de front end no hay paso de compilación y las pantallas cargan rápido en el celular.         |
| Recargo una sola vez si el turno es nocturno y de fin de semana (I-3)                    | Decidí la interpretación con el equipo             | Una sola vez                                       | El enunciado no dice que se acumulen; pagar dos veces es la lectura más cara y la más difícil de justificar ante Becas.                                                           |
| Sobre el tope, quedan sin pagar las **últimas** horas (I-5)                              | Decidí la interpretación con el equipo             | Las últimas en orden cronológico                   | El tope se supera con las horas que se agregan al final de la semana; elegir las más baratas o las más caras introduce un sesgo difícil de explicar.                              |
| Bloque no declarado: turno pendiente de aceptación (I-6)                                 | Decidí la interpretación con el equipo             | Pendiente hasta que el asistente acepte            | "Salvo que el propio asistente lo acepte": el sistema debe comprobar esa aceptación, no confiar en una casilla que marca el coordinador.                                          |
| Archivo para Becas en CSV (ADR-0012)                                                     | Elegí el formato                                   | CSV en UTF-8                                       | Es abierto, lo lee cualquier hoja de cálculo y está detrás del puerto `ExportadorPlanilla`: cambiar de formato no toca el dominio.                                                |
| Integrar las fases 5 a 8 en una rama propia (`integracion-fase-8`)                       | Propuse y resolví la integración                   | Rama aparte y PR #3                                | No se reescribe la rama del compañero, y el PR muestra en un solo lugar su trabajo y la resolución de los conflictos.                                                             |
| Corregir en el código las brechas RF-20 y RF-21 (I-17, I-18)                             | Decidí corregir en vez de documentar la limitación | Corregir con pruebas                               | El enunciado las pide explícitamente; documentarlas como limitación habría dejado requisitos sin cumplir.                                                                         |
| Ofertas solo para asistentes del mismo laboratorio (I-19)                                | Elegí la interpretación                            | "Es del laboratorio quien tiene o tuvo turnos ahí" | Funciona con los datos actuales sin cambiar la base. Guardar los laboratorios de la postulación obligaba a cambiar el dominio, y los asistentes de la demo no tienen postulación. |
| Un turno caído cierra el laboratorio para reservar (I-17)                                | Lo detecté en la revisión final y decidí la regla  | Cerrado hasta que el asistente marque entrada      | "Mientras hay un turno en curso, el laboratorio está abierto": si el asistente no llegó, no lo está. Antes se aceptaba la reserva y un minuto después se cancelaba.               |

## Uso de herramientas de IA

Usé Claude Code (asistente de programación con inteligencia artificial) para generar
y validar código, pruebas y documentación a partir de las decisiones de la tabla anterior,
trabajando por etapas. Lo verifiqué así:

- con las pruebas automáticas;
- con las funciones de aptitud FF-1 y FF-2, plantándoles violaciones a propósito;
- con el CI de GitHub;
- con un recorrido de punta a punta contra PostgreSQL;
- revisando cada cambio antes de hacer el commit.

## Aprendizajes

- **Conceptos nuevos que aprendí**
  - **Arquitectura hexagonal (puertos y adaptadores).** El dominio no depende de PostgreSQL ni de FastAPI: las dependencias externas son interfaces (`Protocol`) que se inyectan. Por eso las reglas se prueban en milisegundos con dobles de prueba, como un reloj fijo y espías del notificador y del exportador.
  - **Contratos de operación.** Cada poscondición y cada extensión de un caso de uso se convierte en una prueba con nombre propio (`test_pcN_…`, `test_ext_XX_…`), y así se puede demostrar que el requisito se cumple.
  - **Funciones de aptitud.** Son pruebas que verifican una propiedad del diseño y hacen fallar el build si alguien la rompe. En este proyecto hay dos: la regla de dependencia entre capas, con import-linter, y la pureza del dominio, con un análisis del árbol sintáctico.
  - **Restricciones `EXCLUDE USING gist` de PostgreSQL.** La base de datos impide los traslapes aunque alguien se salte el dominio, y los triggers hacen inmutable un mes cerrado.
  - **Unidad de trabajo y bloqueo pesimista (`SELECT … FOR UPDATE`).** Evitan que dos coordinadores, al mismo tiempo, le asignen a un asistente más horas que su tope.
  - **`Decimal` para el dinero y semanas ISO para el tope semanal**, incluido el caso de una semana partida entre dos meses.
- **Lo que me costó más entender:**
  - **Los conflictos de un _rebase_ al hacer `git pull`.** Git estaba reaplicando mis commits encima de los del equipo, y la solución era combinar las dos versiones, no quedarme con una sola.
  - **Que todas las pruebas unitarias en verde no garantizan que el sistema funcione completo.** La revisión final de punta a punta, contra la base real y con el reloj real, encontró problemas que no aparecían en las piezas por separado. Por ejemplo, los datos de demostración generaban avisos falsos y no se podían registrar tarifas nuevas.
  - **Interpretar las reglas ambiguas del enunciado** ("el asistente de turno", "si el turno se cae", "los asistentes del mismo laboratorio") y documentar cada lectura como una decisión, con sus alternativas.
- **Lo que haría distinto:**
  - **Integrar el trabajo del equipo más seguido**, y no el día de la entrega. Las fases 5 a 8 llegaron juntas, y las diferencias con el enunciado se vieron recién al integrarlas.
  - **Pedir que otra persona revise cada pull request** antes de fusionarlo.
  - **Hacer un recorrido de punta a punta contra la base de datos desde las primeras etapas**, no solo al final.
  - **Revisar el enunciado frase por frase contra el código** al terminar cada etapa, para no descubrir tarde las reglas que faltan.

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
