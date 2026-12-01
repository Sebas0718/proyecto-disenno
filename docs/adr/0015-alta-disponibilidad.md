# ADR-0015 · Alta disponibilidad y aislamiento de carga

- **Estado:** aceptada (diseño). El prototipo implementa lo básico.

## Contexto
"Debe de contar con alta disponibilidad, overhead como procesos de matrícula, finales
de semestre etc, no deben de afectar el funcionamiento." No hay presupuesto para una
nube externa.

## Decisión
1. **API sin estado.** Ningún dato vive en memoria del proceso entre peticiones:
   - las sesiones las da el directorio;
   - los avisos se persisten en PostgreSQL (tabla `aviso`, vía `NotificadorPersistente` y `RepositorioAvisos`);
   - los archivos se regeneran por el puerto `ExportadorPlanilla` (ADR-0012);
   - las tareas periódicas son idempotentes y usan un *advisory lock* no bloqueante (`pg_try_advisory_xact_lock`) para no duplicar avisos cuando corren varias réplicas.
   Por eso se puede correr **2 o más réplicas**.
2. **Balanceador** nginx con *health check* a `/api/salud`, y una IP virtual (keepalived) entre dos nodos.
3. **PostgreSQL 14 con replicación en streaming** a un nodo de respaldo y promoción manual o con Patroni. Además, respaldos diarios con `pg_dump` o `pgBackRest`.
4. **Aislamiento:** en producción, CompuLab corre en **nodos/VMs dedicados** y con su propio servidor PostgreSQL, separados de matrícula y finales. Las cuotas de cgroups (`limits` y `reservations` de CPU y memoria) acotan los contenedores, pero el aislamiento real frente a carga externa proviene del nodo dedicado y de no compartir la base de datos. La única dependencia en línea es el directorio al iniciar sesión.
5. **En el prototipo:** `restart: unless-stopped` en los dos servicios, `HEALTHCHECK` en la imagen, `depends_on: service_healthy` y límites/reservas de CPU y memoria en `docker-compose.yml` (`deploy.resources.limits` y `reservations`). En el modo opcional en memoria (sin Docker), `UnidadDeTrabajoEnMemoria` copia el almacén por petición y es solo para demostración local sin concurrencia.

## Alternativas consideradas
- Kubernetes con autoescalado. Es potente, pero no se sabe si la infraestructura del TEC lo ofrece, y el equipo no lo domina. Queda como evolución natural de las réplicas sin estado.
- Usar el servidor PostgreSQL institucional compartido. Va en contra del aislamiento de carga.

## Consecuencias
Se cumplen AC-02 y AC-03 sin servicios de pago. La conmutación de la base requiere un
procedimiento operativo (runbook) que debe documentar el equipo de infraestructura.
