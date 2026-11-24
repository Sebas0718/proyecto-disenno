# 13. Bitácora individual

> **Plantilla.** Cada integrante copia este archivo como
> `13-bitacora-<nombre>.md` y lo llena con su propio trabajo. Es personal: registra
> lo que *usted* hizo, aprendió y decidió. Después, agregue el enlace a su bitácora en
> la tabla del índice ([README.md](README.md), fila 13).

**Integrante:** ______________________  **Carné:** ____________

## Registro de sesiones

| Fecha | Horas | Actividad | Resultado / evidencia (archivo, commit, PR) | Dificultades y cómo se resolvieron |
|-------|-------|-----------|----------------------------------------------|------------------------------------|
| 2026-11-13 |  | Análisis del enunciado y decisiones iniciales con el equipo | `docs/01-requerimientos.md` |  |
|  |  |  |  |  |
|  |  |  |  |  |

## Decisiones en las que participé

| Decisión (ADR) | Mi aporte | Alternativa que yo defendía | ¿Cómo la explicaría en la defensa? |
|----------------|-----------|------------------------------|------------------------------------|
|  |  |  |  |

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
