# Papeleta de la muestra

Cada estudiante o invitado con cuenta validada puede elegir un proyecto por convocatoria. La pantalla reúne las convocatorias publicadas del mismo período y permite votar por separado o en conjunto.

## Recorrido

- Las fichas y las tarjetas del catálogo llevan a la misma papeleta. La papeleta preselecciona el proyecto de origen. Si la persona inicia sesión desde esa ruta, vuelve a su selección.
- **Votar en este evento** registra la elección de ese evento cuando su votación está abierta y el proyecto es elegible. La papeleta muestra el voto registrado y conserva las selecciones de los demás eventos.
- **Votar en conjunto** se habilita cuando hay al menos dos eventos pendientes, todos están abiertos y la persona ha elegido un proyecto en cada uno. El servidor valida las elecciones y guarda los votos pendientes en una sola transacción.
- Cada voto registrado es definitivo. La restricción única de cuenta y evento y el bloqueo de la cuenta impiden duplicados, incluso si coinciden un envío individual y uno conjunto.
- Si se pierde la respuesta, la pantalla consulta las elecciones guardadas. Cuando la consulta también falla, la opción de reintentar conserva la clave y las elecciones originales.

## Convocatorias y operación

Se reconocen **Consultoría** con o sin tilde, **Especialidad III**, **Especialidad 03** o **Especialidad 3**, y **Fundamentos de IoT**, **Feria IoT** o **Feria de Proyectos IoT**. La papeleta muestra las convocatorias publicadas de estas categorías en el mismo período. Una categoría con más de una convocatoria publicada requiere que la organización resuelva la duplicidad.

Votación Config permite iniciar o cerrar cada convocatoria por separado. En la papeleta, **Actualizar estado** consulta la disponibilidad y conserva las selecciones que sigan vigentes. Las convocatorias de otras categorías usan su pantalla de voto individual.

## API autenticada

- `GET /api/events/{event_id}/ballot/` devuelve el estado y los proyectos elegibles por convocatoria. Cada convocatoria indica si acepta un voto individual. El campo global `can_vote` indica si todas las convocatorias pendientes permiten votar.
- `POST /api/events/{event_id}/votes/` recibe `project_id` y devuelve el comprobante del voto individual.
- `POST /api/events/{event_id}/ballot/votes/` recibe un UUID de proyecto por cada categoría de la papeleta, incluidas las elecciones ya registradas. Comprueba que estas coincidan antes de guardar los votos pendientes.

Los envíos requieren CSRF e `Idempotency-Key` con UUID. La creación responde `201` y el reintento confirmado responde `200`. Un intento de modificar una elección registrada responde `409`.
