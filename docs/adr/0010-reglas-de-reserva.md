# ADR-0010 · Qué es una reserva "activa" y qué cuenta para las 6 horas

- **Estado:** aceptada

## Contexto
"Un estudiante no puede tener más de una reserva activa a la vez ni acumular más de
seis horas reservadas en una misma semana." El enunciado no define "activa" ni dice
si las reservas canceladas o liberadas cuentan.

## Decisión
- **Activa:**
  - su estado es ACTIVA o EN_USO;
  - todavía no terminó (`fin > ahora`).

  Por eso, un estudiante con una reserva para mañana no puede hacer otra para pasado mañana hasta que la de mañana termine.
- **Cuenta para las 6 h:** todas las reservas de la semana ISO, **menos las CANCELADAS**. Las **LIBERADAS** por no presentarse **sí** cuentan, para desincentivar el ausentismo.
- **Laboratorio abierto:** solo los turnos **CONFIRMADOS** abren el laboratorio, y no si ya **se cayeron** (15 minutos sin marca de entrada, I-17; `Turno.abre_el_laboratorio`). Varios turnos seguidos pueden cubrir una reserva (función `cubren`).
- **Llegada (I-15):** el propio estudiante la registra con el botón **"Ya llegué"** entre el inicio y los 15 minutos siguientes (CU-16b). La reserva pasa a EN_USO y ya no se libera. Si no lo hace, CU-16 la libera.
- **Cancelación voluntaria (CU-16c):** el estudiante puede cancelar su propia reserva `ACTIVA` antes de su hora de inicio, liberando la máquina y su cupo de "una reserva activa a la vez" sin que cuente para las 6 h semanales.
- **Verificación física de presencia (alcance del prototipo):** tanto en "Ya llegué" (reservas) como en las marcas de entrada/salida de asistentes (ventana `[inicio − 15 min, fin)` y salida hasta `fin + 15 min`), el prototipo confía en la sesión autenticada y declara fuera de alcance la verificación geográfica/física. Para producción, se prevé exigir el escaneo de un código QR rotativo en la puerta del laboratorio o restringir el endpoint a la subred Wi-Fi del campus (o confirmación del asistente de turno).

## Alternativas consideradas
- Que "activa" signifique solo "en curso ahora". Permitiría acaparar varias reservas futuras, que es justo lo que se quiere evitar.
- Que las liberadas no cuenten. Así, no presentarse no tendría ningún costo.
- Que la llegada la registre el asistente de turno. Da más control, pero le agrega trabajo en la puerta y una pantalla más; el estudiante ya está en el laboratorio con su celular.

## Consecuencias
Son reglas estrictas, pero justas. Cambiarlas toca un solo método de `Reserva`
(`esta_activa_en` o `cuenta_para_el_limite_semanal`).
