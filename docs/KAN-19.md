# KAN-19 / UA-16 — Voto transaccional por cuenta y evento

Implementación del motor de voto siguiendo [KAN-5, API-19 y §8](KAN-5.md), las reglas de [KAN-4](KAN-4.md) y la selección académica de [KAN-12](KAN-12.md).

## API

`POST /api/events/<event_id>/votes/` requiere sesión, CSRF, `Content-Type: application/json`, encabezado `Idempotency-Key` con UUID y exactamente este cuerpo:

```json
{"project_id": "<UUID del proyecto>"}
```

La cuenta proviene de la sesión. Se rechazan parámetros de consulta, campos adicionales, IDs inválidos y claves ausentes. No se aceptan `user_id` ni `vote_id` enviados por el cliente.

- `201`: voto creado y transacción confirmada. El recibo contiene `vote_id`, `event_id`, `vote_status: registered` y `registered_at`.
- `200`: misma clave y proyecto; se recupera el mismo recibo, incluso después del cierre o de retirar la habilitación/elegibilidad. El evento debe seguir publicado y la sesión debe ser válida.
- `409 IDEMPOTENCY_CONFLICT`: misma clave con otro proyecto.
- `409 ALREADY_VOTED`: la cuenta ya votó en ese evento usando otra clave.
- `403 NOT_ENABLED`: no existe habilitación expresa vigente para el evento. Ser staff o superusuario no la reemplaza.
- `403 PROFILE_REQUIRED`: al estudiante le falta perfil confirmado, carrera o ramo del período, o la relación ramo–carrera–período es inconsistente.
- `409 EVENT_CLOSED`: antes de la apertura o desde el instante exacto del cierre.
- `404 NOT_FOUND`: evento sin publicar o proyecto inexistente, sin publicar o de otro evento.
- `422 PROJECT_NOT_ELIGIBLE`: proyecto publicado sin elegibilidad.

Se conservan los errores transversales de sesión, CSRF, JSON y método del proyecto. Las respuestas llevan `Cache-Control: no-store` y el recibo no expone la cuenta ni su elección. El cliente debe conservar la misma clave/carga cuando la respuesta sea incierta.

## Persistencia y concurrencia

La migración `0006_voto_transaccional` crea `Voto` con restricción de base de datos `UNIQUE(evento, cuenta)`. La unicidad también implica que una clave no puede repetirse dentro del alcance cuenta/evento. Una misma clave en otro evento o cuenta tiene alcance independiente.

La transacción bloquea filas en orden: cuenta, evento publicado, habilitación, perfil si corresponde y proyecto. Revisa primero un voto previo para resolver reintentos; para votos nuevos valida habilitación, perfil, ventana, publicación y elegibilidad. Revisa otra vez el reloj después de bloquear el proyecto. Guarda voto, clave, proyecto y fecha en una sola fila; cualquier excepción revierte la escritura. Solo se convierte en respuesta de duplicado una colisión de la restricción única conocida; los demás errores se propagan y revierten.

Los cambios de evento en Django Admin leen la fila con bloqueo dentro de su transacción; los proyectos ya seguían esa convención. Las actualizaciones normales de esas filas esperan al voto en curso o quedan visibles cuando este obtiene el bloqueo. El bloqueo exclusivo del evento serializa brevemente los votos del mismo evento para coordinarlos con el cierre; no se realiza trabajo externo dentro de la transacción. La capacidad bajo carga corresponde a la prueba operativa de KAN-29.

Las fechas se almacenan como instantes con zona y se comparan con el reloj del backend, con ventana `[apertura, cierre)`. Se conserva la convención existente: ingreso UTC en Admin y presentación en la zona IANA del evento, por defecto `America/Santiago`. No se usa el reloj ni una zona enviada por el votante.

Para estudiantes se exige el perfil del período del evento. No se exige que el ramo del proyecto coincida con el declarado. Las cuentas externas habilitadas no necesitan perfil académico.

## Conservación y administración

La restricción usa el UUID estable de la cuenta, sin rol ni ramo. Corregir el perfil, cambiar el rol, recuperar acceso o volver a habilitar la cuenta no restituye su participación. Dos cuentas distintas conservan participaciones independientes; esta garantía no identifica personas físicas.

El modelo rechaza guardar modificaciones o eliminar una instancia existente. Django Admin no permite listar, consultar, crear, editar ni eliminar votos, incluso al superusuario. La API solo admite POST; no hay rutas de edición o eliminación. Las relaciones con cuenta, evento y proyecto usan `PROTECT`, por lo que esas entidades con votos no se pueden borrar. Las herramientas con acceso directo al ORM o SQL siguen siendo privilegiadas y quedan fuera de las interfaces habituales.

La consulta de habilitación existente ahora devuelve `participation_status: voted`, `can_vote: false` y `ALREADY_VOTED` cuando corresponde; además entrega `profile_status` como cadena conforme al contrato.

## Verificación

`backend/core/tests_votacion.py` comprueba:

- Cuatro solicitudes simultáneas con claves distintas: un `201`, tres `409 ALREADY_VOTED` y exactamente una fila.
- Cuatro solicitudes con la misma clave/carga: un `201`, tres `200` y el mismo recibo.
- Clave compartida con proyectos diferentes: un voto y un conflicto de idempotencia.
- Cierre, ocultación y retirada de elegibilidad concurrentes: revalidación después de esperar el bloqueo.
- Sesión, expiración, cuenta inactiva, CSRF, habilitación, perfil, pertenencia y publicación del proyecto.
- Apertura inclusiva y cierre exclusivo en verano e invierno de Santiago, comparando instantes UTC.
- Fallo inyectado después del INSERT: cero votos y reintento posterior válido.
- Restricción única directa, protección de relaciones y bloqueo de edición/eliminación en las interfaces.
- Corrección administrativa real del perfil, recuperación real del acceso y cambio de rol con el voto conservado.

Las pruebas de concurrencia exigen PostgreSQL y se omiten en SQLite. El flujo de CI existente ejecuta toda la suite en PostgreSQL 18. La verificación local utiliza PostgreSQL 17 temporal, sin datos de producción.

Verificación local del 8 de noviembre de 2026: **87 pruebas aprobadas**, sin omisiones, incluidas 25 del módulo de voto (seis de concurrencia). `check` no reportó problemas y `makemigrations --check --dry-run` no detectó cambios pendientes.

Para instalar en el entorno correspondiente: `python backend/manage.py migrate`. Las pruebas se ejecutan con `python backend/manage.py test core --noinput`; también corresponde ejecutar `check` y `makemigrations --check --dry-run`. La migración se entrega en el repositorio; el despliegue y la prueba de carga en VPS quedan para el flujo operativo del proyecto.
