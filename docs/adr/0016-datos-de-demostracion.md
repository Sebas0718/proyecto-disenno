# ADR-0016 · Datos de demostración relativos a hoy, cargados con los repositorios

- **Estado:** aceptada

## Contexto
La demo se presentará en una fecha desconocida. Si los datos tuvieran fechas fijas, a
la semana siguiente no habría turnos futuros para reservar.

## Decisión
`infraestructura/datos_demo.py` genera los datos a partir de **hoy**:
- turnos desde la semana del día 1 del mes anterior hasta la próxima semana;
- asistencias reales del mes anterior, con casos interesantes:
  - una hora de más por encima del tope;
  - un turno no cubierto;
  - turnos nocturnos y de fin de semana;
- un turno pendiente de aceptación.

Los turnos que ya pasaron (clasificados con la hora exacta `ahora`, no solo la fecha) quedan **coherentes con las tareas periódicas**: los que ya terminaron (`intervalo.fin <= ahora`) quedan CUBIERTOS, con su marca de entrada, el que nadie cubrió queda NO_CUBIERTO y el turno en curso en ese instante (`inicio <= ahora < fin`) queda CONFIRMADO con su marca de entrada para no aparecer caído ni cerrar el laboratorio. Si quedaran CONFIRMADOS sin entrada, la tarea de CU-13 los marcaría como no cubiertos al arrancar y llenaría de avisos falsos a los coordinadores (lo comprueba `tests/aplicacion/test_datos_demo.py`, incluso arrancando en la tarde a las 16:00). Los identificadores de la demo usan prefijos que no usan las secuencias de la base (`TS-`, `AS-`, `TAR-DEMO`), para que lo que se cree después no choque con ellos.

Se cargan **con los mismos repositorios** del sistema, tanto en memoria como en
PostgreSQL, así que hay una sola fuente de verdad para los datos de ejemplo.

## Alternativas consideradas
| Alternativa | Por qué no |
|-------------|------------|
| Un script SQL con fechas fijas | A la semana siguiente ya no hay turnos futuros; habría que editarlo antes de cada demo. |
| Cargar los datos solo en memoria | No probaría el adaptador de PostgreSQL ni sus restricciones. |

## Consecuencias
- **A favor:** la demo siempre tiene sentido, y cargarla también prueba los repositorios.
- **Cuidado:** en PostgreSQL los datos se cargan solo si la base está vacía. Si el volumen `datos-postgres` es de otra semana, los turnos quedan en esa semana y hoy todos los laboratorios aparecen cerrados. Antes de presentar: `docker compose down -v && docker compose up -d`.
- **En contra:** las cifras exactas del cierre cambian según el mes en que se presente. Las pruebas automáticas usan datos fijos.
