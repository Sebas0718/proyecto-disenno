# 13. Bitácora individual · Emmanuel Blanco

**Integrante:** Emmanuel Blanco Alfaro (GitHub `EmmanuelBlancoAlfaro`, commits como `Susket`)  **Carné:** 2025077600

## Registro de sesiones

| Fecha | Horas | Actividad | Resultado / evidencia (archivo, commit, PR) | Dificultades y cómo se resolvieron |
|-------|-------|-----------|----------------------------------------------|------------------------------------|
| 2026-11-13 | 1 | Análisis del enunciado y decisiones iniciales con el equipo: alcance (entregables A y B), tecnología e interpretaciones de las reglas ambiguas (I-3, I-5, I-6, I-10) | `05cbae3` (de Sebastián); `docs/01-requerimientos.md` |  |
| 2026-11-27 | 1 | Revisión completa del proyecto: levantar la pila en Docker, correr las pruebas y la regla de capas, y revisar las pantallas contra el enunciado. Con eso armé una lista de mejoras y un plan por fases, con un commit pequeño por paso | Plan de mejoras por fases (archivo de trabajo, no versionado); 153 pruebas unitarias y 7 de integración en verde | No tenía `uv` instalado, así que el README no se podía seguir tal cual. Corrí las pruebas dentro de un contenedor con `uv`, y de ahí salió la fase 1. |
| 2026-11-27 | 1 | Fase 1: pruebas solo con Docker | `bf9dcf3`: servicio `pruebas` en `docker-compose.yml` (perfil aparte), paso 7 del README y FF-2 que prohíbe `httpx2`, con su prueba plantada | La dependencia `httpx2` parecía un error de tipeo. Comprobé que es la que exige Starlette 1.10, y al revisarla vi que FF-2 prohibía `httpx` en el dominio pero no `httpx2`. |
| 2026-11-27 | 1,5 | Fase 2 (rama `fase-2-errores-web`): errores de las pantallas | `ed6fa48`: la reserva solo ofrece horas dentro de una franja abierta y que no hayan pasado; `d7211f4`: descarga del CSV en Firefox y fecha de cierre con `Intl.DateTimeFormat` | Limitar la hora con `min`/`max` no alcanzaba, porque entre franjas puede haber huecos: la hora pasó a ser una lista de horas válidas. El formato de fecha de `es-CR` daba "12:05 a. m.", distinto del resto de la interfaz, y se fijó en 24 h. Al probar el cierre en una instancia aparte salió un error 500: la imagen no tiene una carpeta por defecto donde escribir el CSV (con el compose no pasa). Quedó anotado como mejora pendiente. |
| 2026-11-27 | 2,5 | Fase 3 (rama `fase-3-componentes`): componentes reutilizables, sin cambios visibles | `61f6cdb`: `ui.js` separado en `dom.js` y `formatos.js`, sin aritmética de horas repetida; `f23e0cb`: `campo`, `encabezado`, `tarjeta`, `vacio` y `lista`; `27cd2a3`: `selectorLaboratorio`, `navegacionSemana` y `botonAccion`; PR #1 | Había que demostrar que la refactorización no cambiaba nada en pantalla. Comparé el HTML de cada vista antes y después con los mismos datos reales (idéntico en los 8 casos), y repetí las mismas acciones contra dos instancias de la API en memoria. A cada comparador le planté una diferencia para confirmar que la detectaba. Así apareció un error: el botón "Cerrar mes" no se habilitaba al elegir otro mes. |
| 2026-11-27 | 2 | Fase 4 (rama `fase-4-ux-accesibilidad`): usabilidad y accesibilidad | `a975e79`: el botón "Cerrar mes" se habilita al elegir un mes, y elegir una máquina ya no recarga la vista (0 llamadas a la API en vez de 3, sin perder el foco); `1c4af81`: pestañas con el patrón ARIA, avisos y mensajes que se pueden cerrar, e íconos Lucide; PR #2 | El contador de avisos mostraba "0" aunque estuviera oculto, porque el `display` de `.insignia` le ganaba al atributo `hidden`; se arregló con una regla global. Los íconos no podían venir de un CDN (ADR-0013): los copié al repo después de revisar que los SVG no tuvieran scripts, y se pintan con una máscara CSS para que tomen el color del texto, también en modo oscuro. |

## Decisiones en las que participé

| Decisión (ADR) | Mi aporte | Alternativa que yo defendía | ¿Cómo la explicaría en la defensa? |
|----------------|-----------|------------------------------|------------------------------------|
| No usar Tailwind: mantener el CSS propio con variables y agregar íconos Lucide copiados al repo (ADR-0013) | Propuse sumar una biblioteca de diseño y evalué las opciones | Al inicio, Tailwind | El ADR-0013 decidió "sin npm, sin compilación y sin CDN". Tailwind necesita un paso de compilación y obligaba a reescribir todas las clases, cuando ya había un sistema de diseño con tokens y modo oscuro. Los íconos dan la mejora visual más notoria sin agregar dependencias. |
| Trabajar por fases: una rama por fase y un commit pequeño por paso | Definí qué pasos hacer y cómo agruparlos en commits (por ejemplo, el paso 10 solo y el 11 junto con el 12) | Commits pequeños que dejan el proyecto funcionando | Cada commit toca un solo tema y se puede revisar o revertir por separado. Los arreglos no se mezclan con las refactorizaciones: el error del botón "Cerrar mes" se encontró en la fase 3, pero se corrigió aparte, en la fase 4. |
| Servicio `pruebas` en `docker compose`, con un perfil aparte (README, paso 7) | Lo pedí al ver que sin `uv` no se podía seguir el README | Que cualquiera pueda correr todo solo con Docker | "Si no corre siguiendo el README, no corre." Corre lo mismo que el CI: estilo, capas, pruebas e integración. El perfil evita que se levante con `docker compose up`, y las pruebas de integración usan un esquema temporal, así que no tocan los datos de la demo. |
| Mantener `httpx2` y prohibirlo en el dominio con FF-2 (ADR-0014) | Pedí verificar la dependencia antes de cambiarla | Confirmar antes de cambiar una dependencia | Starlette 1.10 exige `httpx2` para su `TestClient`. FF-2 prohibía `httpx` pero no `httpx2`, así que el dominio podía importar un cliente HTTP sin que el build fallara. Se agregó a la lista y se probó con una violación plantada. |
| La hora de inicio de la reserva se elige de una lista de horas válidas (CU-15) | Aprobé el cambio frente a lo que decía el plan (`min`/`max`) | Que el error no se pueda cometer desde la pantalla | Prevención de errores (H5), igual que con la duración. Solo se ofrecen horas dentro de una franja abierta, cada 15 minutos y que no hayan pasado según la hora del servidor (ADR-0009). Así una reserva nunca pasa de medianoche ni cae con el laboratorio cerrado. |
| Componentes reutilizables sin framework: `dom.js`, `formatos.js` y `componentes.js` | Pedí extraer los componentes y decidí el orden | Refactorizar sin cambiar nada visible | Las cuatro vistas repetían el mismo marcado a mano. `formatos.js` no toca el DOM, así que se puede probar con Node. `campo()` toma el `for` de la etiqueta del `id` del control, para que no se puedan desincronizar (WCAG 1.3.1). |
| Pestañas con activación manual y panel dentro de `<main>` | Aprobé el patrón | Seguir la guía de WAI-ARIA | Las flechas mueven el foco y Enter abre la pestaña, porque abrir una pestaña pide datos al servidor. El panel va dentro de `<main>` para que el enlace "Saltar al contenido" siga funcionando. |
| Los mensajes de error se quedan hasta que se cierran | Aprobé el cambio | Dar tiempo para leer el error | Antes desaparecían a los 9 s. Con el botón de cerrar, el error queda hasta que la persona lo lee (H9, WCAG 2.2.1). Los de éxito se siguen yendo solos. |

## Uso de herramientas de IA

Usé Claude Code (asistente de programación con IA) para revisar el proyecto completo,
armar el plan de mejoras por fases e implementar cada paso. Yo decidía qué pasos hacer
en cada momento y cómo agruparlos en commits, y hacía cada commit yo mismo. Lo verifiqué
así:

- con las pruebas del proyecto, corridas solo con Docker (`docker compose run --rm pruebas`), y con el CI de GitHub en cada PR;
- comparando el HTML de cada pantalla antes y después de cada refactorización, con los mismos datos reales;
- repitiendo las mismas acciones (reservar, asignar un turno, aceptar turnos y cerrar el mes) con la versión anterior y con la nueva, cada una contra su propia instancia de la API en memoria;
- plantándole una diferencia a cada comparador, para confirmar que sí la detecta.

## Aprendizajes

- **Conceptos nuevos que aprendí**
  - **Patrón de pestañas de WAI-ARIA** (`tablist`, `tab`, `tabpanel`): solo la pestaña abierta entra en el orden del Tab, y entre pestañas se pasa con las flechas. La activación puede ser automática o manual, y la manual conviene cuando abrir una pestaña pide datos al servidor.
  - **Criterios de WCAG aplicados a pantallas reales:** etiquetas asociadas a cada campo (1.3.1), estados que no se indican solo con color (1.4.1), tiempo suficiente para leer un mensaje (2.2.1), áreas táctiles de 44 × 44 px (2.5.5) y mensajes de estado con `role="status"` o `role="alert"` (4.1.3).
  - **La cascada de CSS:** cualquier `display` escrito en una clase le gana a la regla del navegador para `hidden`. Por eso el contador de avisos se veía aunque estuviera oculto.
  - **Íconos sin dependencias:** un SVG usado como máscara CSS y pintado con `currentColor` toma el color del texto, también en modo oscuro.
  - **Refactorizar con evidencia:** comparar la salida antes y después del cambio, y confirmar que la comparación detecta una diferencia plantada a propósito.
  - **Perfiles de `docker compose`** y **funciones de aptitud**: FF-2 rompe el build si el dominio importa algo de red, archivos o reloj.
- **Lo que me costó más entender:**
  - **Cómo demostrar que una refactorización no cambió nada en pantalla** sin poder abrir un navegador en cada paso.
  - **Las ramas que dependen de otra que todavía no está integrada:** la fase 3 salió de la fase 2 antes de que esta llegara a `main`. Había que integrarlas en orden y con un *merge* normal; con *squash*, la segunda habría tenido conflictos.
  - **Que Git Bash en Windows convierte las rutas que empiezan con `/`.** Al pasarle `/datos/archivos` a un contenedor la cambió por `C:/Program Files/Git/datos/archivos`, y el cierre de mes falló en la prueba.
- **Lo que haría distinto:**
  - **Integrar cada fase a `main` al terminarla**, antes de empezar la siguiente.
  - **Guardar en el repositorio las verificaciones del front end** (los comparadores de HTML y de acciones), como pruebas que corran en el CI. Se quedaron en una carpeta de trabajo.
  - **Pedir que otra persona revise mis pull requests** antes de fusionarlos, y coordinar antes con el equipo los archivos que tocábamos varios a la vez (`cierre.js` y `reservas.js` generaron conflictos al integrar).
  - **Probar en el navegador real desde el inicio**, en modo claro y oscuro y con el teclado, además de las verificaciones automáticas.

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
- [ ] Cómo correr todas las pruebas solo con Docker, y por qué FF-2 también prohíbe `httpx2`
- [ ] Cómo calcula la pantalla de reservas las horas de inicio que ofrece (franjas, pasos de 15 minutos y hora del servidor)
- [ ] Cómo se comprobó que la refactorización de componentes no cambió nada en pantalla
- [ ] Cómo se usan las pestañas con el teclado y por qué la activación es manual
- [ ] Por qué los íconos son decorativos y cómo se muestran sin CDN
