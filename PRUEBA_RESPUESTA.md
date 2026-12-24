# Prueba de respuesta (paciente simulado)

Objetivo: medir cuánto tarda cada clínica en responder a una consulta real y si resuelve la duda. Es el dato que más pesa en el informe.

## Reglas
- Una sola consulta por canal y clínica. No insistas ni mandes más.
- Sé honesto si te preguntan: es un estudio de atención al paciente. No pidas cita real ni des datos médicos falsos.
- No pongas tu teléfono personal en los mensajes. Usa solo el correo `leadflow360@gmail.com`.
- Anota la hora exacta de envío y de la primera respuesta (formato `2026-12-28 10:15`).

## Qué enviar (adapta el texto)
**Formulario / correo / WhatsApp**
> Hola, buenas. Estoy valorando una limpieza dental y una revisión. ¿Qué precio aproximado tienen y qué días hay hueco la semana que viene? Gracias.

**Fuera de horario / fin de semana** (envía una en sábado o tras el cierre)
> Hola, ¿tenéis cita para esta semana? Soy nuevo en Murcia y busco dentista.

**Inglés** (solo si la clínica dice atender a extranjeros)
> Hi, I'm new in Murcia. Do you offer a check-up and cleaning, and how much is it?

**Llamada** (anota cuánto tardan en coger y si resuelven):
> "Buenas, ¿podríais decirme el precio de una limpieza y si tenéis hueco esta semana?"

## Cómo anotar
Rellena `respuestas.csv`:
`clinica,canal,enviado,respondido,idioma,resolvio`
- `respondido` vacío = sin respuesta.
- `resolvio`: `si`, `parcial` o `no` (¿dio precio/hueco?).
- Las filas sin `enviado` se ignoran.
Después vuelve a lanzar **Actions → Escanear clínicas**: el informe incluye la tabla y la oportunidad "Reducir el tiempo de respuesta".

## Cuándo dar por perdida una consulta
A las 48 h sin respuesta, déjala en blanco.
