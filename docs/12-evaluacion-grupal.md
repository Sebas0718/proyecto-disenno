# 12. Evaluación grupal

La evaluación se apoya en evidencia que cualquiera puede revisar: el historial de commits
y los *pull requests* del repositorio (`git log --all` y los PR desde el #1). Cuando una decisión
se tomó entre varios pero el commit lo hizo una sola persona, se indica quién
**participó en la decisión** además de quién hizo el commit.

Las valoraciones (coevaluación, porcentaje de esfuerzo acordado y firmas) solo las puede
dar el propio equipo y se completan entre los tres.

## 12.1 Integrantes y responsabilidades

| Integrante | Carné | Responsabilidades principales | Entregables a su cargo |
|------------|-------|-------------------------------|------------------------|
| Sebastián Andrés Chaves Rojas (GitHub `Sebas0718`) | 2025121975 | Arquitectura y dominio; los tres casos de uso del núcleo con sus contratos y pruebas; persistencia en PostgreSQL; funciones de aptitud; integración de las ramas del equipo y revisión final | Documento de diseño (secciones 1 a 11, 14 y 15, y los ADR); núcleo ejecutable (dominio, aplicación, infraestructura, API, despliegue); integración de las fases 5 a 8 (PR #3) |
| Emmanuel Blanco Alfaro (GitHub `EmmanuelBlancoAlfaro`, commits como `Susket`) | 2025077600 | Pantallas: componentes reutilizables, usabilidad y accesibilidad; pruebas en Docker | Refactorización de `web/` en `dom.js`, `formatos.js` y `componentes.js`; pestañas accesibles e íconos; servicio `pruebas` del `docker-compose.yml`; PR #1 y #2 |
| Fabricio Hernández Ramírez (GitHub `MechaBort`) | 2025106763 | Casos de uso breves: reclutamiento, tope y bajas, cambios de turno, asistencia, máquinas, reporte de uso y tarifas | CU-01 a CU-06, CU-09 a CU-14, CU-17, CU-18 y CU-20, con sus pruebas, tablas y pantallas (ramas `fase-5` a `fase-8`) |

## 12.2 Línea de tiempo del desarrollo

| Periodo | Qué se hizo | Commits de | Participaron en las decisiones |
|---------|-------------|------------|--------------------------------|
| 13 nov | Análisis del enunciado. Decisiones iniciales: alcance (A y B), Python con HTML/JS sin framework y PostgreSQL 14, recargo una sola vez (I-3), últimas horas sin pagar (I-5), turno pendiente de aceptación (I-6), archivo CSV para Becas (I-10) | Sebastián (`05cbae3`) | Sebastián, Emmanuel |
| 14 nov | Arquitectura hexagonal, dominio, los tres casos de uso con contratos y pruebas, PostgreSQL con restricciones, FF-1 y FF-2, API, pantallas, contenedores y documento de diseño con 16 ADR | Sebastián (`fad21d4` a `11de054`, 6 commits) | Sebastián |
| 24 nov | Revisión contra la guía del proyecto: registrar llegada (CU-16b), constancia de corrección (CU-22), diseño del reclutamiento, interpretaciones I-14 e I-16, pruebas por poscondición completas | Sebastián (`4daabfe`, `17d737c`, `0cd51b9`) | Sebastián, Fabricio |
| 27 nov | Pantallas: componentes, descarga del CSV en Firefox, pestañas accesibles, avisos que se pueden cerrar, íconos; reserva solo dentro de la franja abierta; pruebas solo con Docker | Emmanuel (8 commits, `bf9dcf3` a `1c4af81`; PR #1 y #2) | Emmanuel |
| 30 nov, madrugada | Implementación de los casos de uso breves (fases 5 a 8) | Fabricio (`6e73671` a `1140873`, 4 commits) | Fabricio |
| 30 nov | Integración de las fases 5 a 8 (PR #3). Corrección de brechas frente al enunciado: RF-20 (turno caído y bajas cancelan reservas), RF-21 (asistente de turno). Revisión final: datos de demostración coherentes, tarifario abierto (CU-20), interpretaciones I-17, I-18 e I-19 | Sebastián (`bba7cfc` a `6ce6abe`) | Sebastián, Emmanuel, Fabricio |

## 12.3 Distribución del esfuerzo

Evidencia del historial (sin contar los *merges*). Las líneas cambiadas **no** miden el
esfuerzo por sí solas: un archivo de documentación pesa más que una corrección difícil.
Por eso el porcentaje se acuerda entre los tres.

| Integrante | Commits | Líneas agregadas / borradas | Días con commits | Horas estimadas | % del trabajo total (acordado) | Acordado por todos (sí/no) |
|------------|:-------:|:---------------------------:|------------------|:---------------:|:------------------------------:|:--------------------------:|
| Sebastián Chaves | 15 | +12 396 / −484 | 13, 14, 24 y 30 nov | 15 | 60 % | Sí |
| Emmanuel Blanco | 8 | +757 / −287 | 27 nov | 9 | 22 % | Sí |
| Fabricio Hernández | 4 | +3 721 / −50 | 30 nov | 10 (3 el 24 nov; 1 de planeación, 4 de implementación y 2 de integración el 30 nov) | 18 % | Sí |

## 12.4 Coevaluación

Escala del 1 (deficiente) al 5 (excelente). Cada integrante evalúa a **los otros dos**,
así que hay una tabla por evaluador (seis evaluaciones en total). Al final se promedia
lo que recibió cada uno.

Criterios:
- **C1.** Cumplimiento de compromisos y plazos.
- **C2.** Calidad técnica del aporte.
- **C3.** Comunicación y disponibilidad.
- **C4.** Capacidad de explicar y defender las decisiones de diseño.
- **C5.** Colaboración (ayuda a otros, revisa el trabajo ajeno).

**Evalúa: Sebastián Chaves**

| Evaluado | C1 | C2 | C3 | C4 | C5 | Comentario |
|----------|:--:|:--:|:--:|:--:|:--:|------------|
| Emmanuel Blanco | 5 | 5 | 5 | 5 | 5 | Excelente. |
| Fabricio Hernández | 5 | 5 | 5 | 5 | 5 | Excelente. |

**Evalúa: Emmanuel Blanco**

| Evaluado | C1 | C2 | C3 | C4 | C5 | Comentario |
|----------|:--:|:--:|:--:|:--:|:--:|------------|
| Sebastián Chaves | 5 | 5 | 5 | 5 | 5 | Excelente trabajo. |
| Fabricio Hernández | 5 | 5 | 5 | 5 | 5 | Excelente trabajo. |

**Evalúa: Fabricio Hernández**

| Evaluado | C1 | C2 | C3 | C4 | C5 | Comentario |
|----------|:--:|:--:|:--:|:--:|:--:|------------|
| Sebastián Chaves | 5 | 5 | 5 | 5 | 5 | Todo excelente. |
| Emmanuel Blanco | 5 | 5 | 5 | 5 | 5 | Todo excelente. |

**Promedio recibido**

| Integrante | Promedio (1 a 5) |
|------------|:----------------:|
| Sebastián Chaves | 5,0 |
| Emmanuel Blanco | 5,0 |
| Fabricio Hernández | 5,0 |

## 12.5 Reflexión del equipo

- **¿Qué funcionó bien en la forma de trabajar?** Trabajar por ramas (`fase-2` a `fase-8`) y fusionar con *pull requests*. El CI de GitHub corrió las pruebas, las dos funciones de aptitud y las pruebas contra PostgreSQL 14 en cada rama, así que ningún cambio entró a `main` con el build en rojo. La arquitectura hexagonal permitió que cada uno trabajara en una capa distinta (pantallas, casos de uso breves, núcleo) sin pisarse.
- **¿Qué cambiaríamos en un próximo proyecto?** Integrar más seguido. Las fases 5 a 8 llegaron juntas el día de la entrega y produjeron conflictos en el esquema SQL, la API y la trazabilidad. Además, tres brechas frente al enunciado (RF-20, RF-21 y las ofertas por laboratorio) se detectaron recién al integrar. Con fusiones más frecuentes y una revisión del PR por otra persona se habrían visto antes.
- **¿Qué decisión de diseño fue la más difícil de tomar y por qué?** Cuándo se considera que un turno "se cayó" y qué pasa con el laboratorio en ese momento (I-17, ADR-0008). Fue la que más trabajo llevó: salió al integrar las fases 5 a 8, el día de la entrega, y ocupó tres commits entre el dominio, las pruebas y el documento (`7b62291`, `64bc657` y `6ce6abe`). El enunciado solo dice "si el turno se cae [...] hay que avisarle a quien reservó", y las dos lecturas obvias fallaban:
  - esperar a que el turno termine avisa tarde, porque el estudiante ya llegó y encontró el laboratorio cerrado;
  - cancelar apenas empieza el turno sin marca de entrada castiga un atraso de un minuto.

  Se eligió la misma tolerancia de 15 minutos que tiene un estudiante con su reserva. Mientras el turno está caído, el laboratorio se considera cerrado y no acepta reservas nuevas. También se decidió corregirlo en el código, con pruebas, en lugar de documentarlo como una limitación, porque el enunciado lo pide explícitamente (RF-20).
- **¿Qué parte del sistema entiende cada uno con más profundidad?** Sebastián, el dominio, la arquitectura, la base de datos y el cierre de mes; Emmanuel, las pantallas, la usabilidad y la accesibilidad; Fabricio, el reclutamiento, los cambios de turno y la asistencia.
- **Uso de herramientas de IA:**
  - *Sebastián:* usó Claude Code (asistente de programación) para generar código, pruebas y documentación a partir de las decisiones que tomaba en cada etapa. Lo verificó con las pruebas automáticas (una por poscondición y por extensión), las funciones de aptitud, el CI, un recorrido de punta a punta contra PostgreSQL y la revisión de cada cambio antes de hacer el commit.
  - *Emmanuel:* usó Claude Code (asistente de programación) para revisar el proyecto, armar un plan de mejoras por fases e implementar cada paso de las pantallas y de las pruebas en Docker. Él decidía qué pasos hacer y cómo agruparlos en commits, e hizo cada commit. Lo verificó con las pruebas corridas solo con Docker, el CI de cada PR, la comparación del HTML de cada pantalla antes y después de cada refactorización, y la repetición de las mismas acciones con la versión anterior y la nueva contra la API en memoria.
  - *Fabricio:* usó un asistente de programación con IA para generar código, pruebas y pantallas por etapas (`fase-5` a `fase-9`) y validar que cumplieran las mejores prácticas y la arquitectura hexagonal del proyecto; revisó cada entrega, contrastó las decisiones con fuentes técnicas externas y verificó cada fase con las pruebas automáticas y las funciones de aptitud antes de hacer commit.

## 12.6 Firmas

| Integrante | Firma | Fecha |
|------------|-------|-------|
| Sebastián Andrés Chaves Rojas | Sebastián Andrés Chaves Rojas | 2026-11-30 |
| Emmanuel Blanco Alfaro | Emmanuel Blanco Alfaro | 2026-11-30 |
| Fabricio Hernández Ramírez | Fabricio Hernández Ramírez | 2026-11-30 |
