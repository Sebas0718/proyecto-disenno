# 13. Bitácora individual · Fabricio Hernández

**Integrante:** Fabricio Hernández Ramírez (GitHub `MechaBort`)  **Carné:** 2025092314

## Registro de sesiones

| Fecha | Horas | Actividad | Resultado / evidencia (archivo, commit, PR) | Dificultades y cómo se resolvieron |
|-------|-------|-----------|----------------------------------------------|------------------------------------|
| 2026-11-24 | 3 | Participación en la revisión del diseño contra la guía del proyecto: registrar llegada (CU-16b), constancia de corrección (CU-22) y diseño del reclutamiento | Commits `4daabfe`, `17d737c` y `0cd51b9` (de Sebastián); `docs/02-casos-de-uso.md`, sección 2.6 |  |
| 2026-11-30 | 1 | Planeación de las fases 5 a 8: qué casos de uso iban en cada una y en qué orden implementarlas | Ramas `fase-5-tarifas-y-bajas`, `fase-6-reclutamiento`, `fase-7-cambios-y-asistencia` y `fase-8-maquinas-y-reportes` |  |
| 2026-11-30 | 4 | Implementación de las cuatro fases, cada una con sus pruebas, tablas y pantallas:<br>• CU-05 (corregir tope), CU-06 (renunciar o dar de baja) y CU-20 (configurar tarifas)<br>• reclutamiento, CU-01 a CU-04 (paquete `dominio/reclutamiento`)<br>• cambios de turno, marcas de asistencia y turnos sin cubrir, CU-09 a CU-14<br>• estado de las máquinas y reporte de uso, CU-17 y CU-18 | `6e73671` (22 archivos, +696 líneas), `c2553a2` (25 archivos, +1377), `563c563` (22 archivos, +1284), `1140873` (14 archivos, +364) | No tenía claro cómo hacer los **permisos de los usuarios**. Investigué en otras fuentes la manera correcta de implementarlos en nuestra arquitectura, para mantener una solución integral. Quedaron en `Usuario` (`puede_configurar_tarifas`, `puede_corregir_tope`, `puede_dar_de_baja`, `puede_administrar_reclutamiento`). También me costó el **traspaso de turnos**: tenía que asegurarme de que se mantuviera la consistencia de lo que se estaba verificando. |
| 2026-11-30 | 2 | Integración: participación en las decisiones sobre las brechas RF-20 y RF-21 de mi código (I-17, I-18) y las ofertas por laboratorio (I-19) | PR #3 a PR #5 |  |
| 2026-11-30 | 2 | Correcciones de la revisión técnica final (`fase-9-correcciones-revision`): ventana de entrada/salida, bloqueo de concurrencia en reservas y ofertas, cierre de salidas olvidadas, vencimiento de turnos pendientes, cancelación de turnos y reservas, avisos e historial de máquinas y topes en BD, endurecimiento de FF-1/FF-2 y ajustes UX | Rama `fase-9-correcciones-revision`; `tests/aplicacion/test_reglas_operativas.py` (273 pruebas en verde) | Se detectaron carreras de concurrencia en PostgreSQL y huecos en la lista negra de FF-2; se reemplazó FF-2 por una lista blanca estricta, se agregó contrato `forbidden` en FF-1 y se agregaron bloqueos transaccionales y restricciones `EXCLUDE`. |

## Decisiones en las que participé

| Decisión (ADR) | Mi aporte | Alternativa que yo defendía | ¿Cómo la explicaría en la defensa? |
|----------------|-----------|------------------------------|------------------------------------|
| Al renunciar o ser dado de baja, los turnos futuros pasan a SIN_ASIGNAR y conservan quién los tenía (I-16, ADR-0008) | La implementé en `Turno.marcar_sin_asignar` y `BajaAsistente` | Conservar el turno con un estado nuevo, una especie de *soft delete*, en vez de borrarlo | Borrar el turno va en contra de la auditoría. Siempre debe quedar control de qué pasó, qué hubo y quién lo hizo, para que las siguientes personas puedan comprender lo que ocurrió y no repetirlo. Si se borra, se pierde la evidencia de que ese turno existió para el administrador y el coordinador. |
| Registrar la entrevista (quién la hizo, cuándo y con qué resultado) junto con la postulación (CU-03) | La implementé en `Postulacion.registrar_entrevista` y en la tabla `postulacion` | Guardar la entrevista y tenerla disponible al decidir | Es información necesaria: permite contrastar lo que dice la postulación con lo que el estudiante mostró en la entrevista, y decidir con más precisión quién es adecuado según su experiencia y sus capacidades. No guardarla iría contra la idea de que el coordinador tenga toda la información posible para decidir. |
| Al aprobar un cambio de turno se vuelven a verificar el asistente activo, el traslape y el tope (CU-11) | La implementé en `ResolverCambioTurno`, reutilizando las reglas de la `PoliticaDeAsignacion` | Volver a verificar todo contra la base de datos al aprobar | Así se asegura que siempre se cumplan los requisitos y restricciones del programa, y que nada quede en contra de lo que dicen la base de datos y la lógica del negocio. Se sacrifica un poco de disponibilidad, porque el traspaso tarda más, a cambio de consistencia: lo que se aprobó siempre cumple lo que se validó. |

## Uso de herramientas de IA

Usé un asistente de programación con IA para generar código, pruebas y vistas por etapas
(ramas `fase-5` a `fase-9`) y para validar que la implementación respetara las buenas
prácticas y la arquitectura hexagonal del proyecto. Yo definí el orden de las etapas,
revisé cada cambio contra el código existente y el documento de diseño, contrasté las
decisiones con fuentes técnicas externas, y ejecuté `ruff`, `lint-imports` y `pytest`
antes de cada commit.

## Aprendizajes

- **Conceptos nuevos que aprendí:** validar contra la base de datos; gestión de sistemas de administración; validación de condiciones de carrera; Python aplicado a la programación diaria de soluciones a problemas reales.
- **Lo que me costó más entender:**
  - Había muchas funciones de Python y de SQL que no conocía, y tuve que aprender bastante.
  - Tuve varios problemas al implementar el traspaso de turnos, porque debía asegurar la consistencia de lo que se verificaba.
  - Tuve que aprender a hacer pruebas automáticas, tanto en el código como en el CI de GitHub, para probar las funcionalidades.
- **Lo que haría distinto:**
  - Repartir los requerimientos funcionales entre los miembros del equipo desde el inicio, para que todo quedara dividido y no avanzar poco a poco entre todos.
  - Buscar maneras nuevas de implementar lo que desarrollé en mis commits: pruebas, validaciones, programas e interfaz de usuario.

## Preparación para la defensa

Marque lo que puede explicar sin mirar el código:

- [ ] Por qué el dominio no importa nada de la infraestructura (FF-1, ADR-0001)
- [ ] Cómo se detecta un traslape, también entre laboratorios y campus
- [ ] Cómo se calcula el tope semanal en una semana partida entre dos meses (ADR-0007)
- [ ] Qué es un doble de prueba y cuáles se usaron
- [ ] Qué pasa con los turnos y las reservas cuando un asistente renuncia o lo dan de baja (CU-06, I-16)
- [ ] Por qué aprobar un cambio de turno vuelve a verificar el traslape y el tope (CU-11)
- [ ] Cuándo vence una oferta y quién la puede tomar (CU-12, I-19)
- [ ] Qué pasa cuando un turno se cae a los 15 minutos y cuando termina sin entrada (I-17, CU-13)
- [ ] Cómo una postulación admitida crea el `Asistente` (CU-04)
