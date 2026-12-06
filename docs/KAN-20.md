# KAN-20 / UA-17 — API de voto y participación propia

Implementación conforme a [KAN-5](KAN-5.md), API-06, API-19, API-20 y recuperación de respuestas inciertas (§8). Reutiliza el motor transaccional de [KAN-19](KAN-19.md).

## Endpoints

| Método y ruta | Entrada | Respuesta |
| --- | --- | --- |
| `POST /api/events/<event_id>/votes/` | JSON con solo `project_id`, `Idempotency-Key` UUID y CSRF | `201 VoteReceipt` al confirmar; `200` con el mismo recibo al repetir clave y proyecto. |
| `GET /api/events/<event_id>/participation/` | Solo evento en la ruta, sin query ni cuerpo | `200 Participation`, siempre de la cuenta de la sesión. |
| `GET /api/events/<event_id>/eligibility/` | Solo evento en la ruta, sin query ni cuerpo | `200 Eligibility`: habilitación, requisito académico, participación y posibilidad de votar. |

Los tres endpoints requieren sesión y evento publicado. Ninguno acepta una identidad de votante proporcionada por el cliente. No se agrega un endpoint para consultar votos por cuenta o recibo ajeno. Ser staff o superusuario tampoco habilita consultas de otras cuentas en estas rutas.

## Respuestas de participación

Sin voto registrado:

```json
{
  "event_id": "<UUID del evento>",
  "participation_status": "not_voted",
  "has_voted": false,
  "vote": null
}
```

Con voto confirmado:

```json
{
  "event_id": "<UUID del evento>",
  "participation_status": "voted",
  "has_voted": true,
  "vote": {
    "vote_id": "<UUID del voto>",
    "event_id": "<UUID del evento>",
    "vote_status": "registered",
    "registered_at": "2026-11-08T23:05:00Z"
  }
}
```

El recibo no incluye cuenta, correo, nombre, proyecto elegido ni clave de idempotencia. El estado se limita a la cuenta autenticada y al evento indicado. Todas las respuestas del módulo, incluidos los errores, llevan `Cache-Control: no-store`; las consultas correctas también llevan `Pragma: no-cache`.

La consulta de habilitación conserva el contrato `Eligibility`: `event_id`, `is_enabled`, `requires_academic_profile`, `profile_status`, `participation_status`, `can_vote` y `reason_codes`. El requisito de ramo se expresa mediante `requires_academic_profile` y `PROFILE_REQUIRED`; no se inventa otro campo ni se exige coincidencia con el ramo del proyecto. La comprobación de perfil válido se comparte con el POST para que un perfil incompleto o inconsistente no anuncie `can_vote: true`.

## Recuperación de respuestas inciertas

1. Conservar la clave y el proyecto de la intención original al enviar el POST.
2. Si se pierde la respuesta, consultar `participation/` con la sesión de la misma cuenta.
3. `voted` confirma el registro y devuelve el recibo guardado. La lectura funciona después del cierre, de revocar la habilitación o de ocultar el proyecto, mientras el evento siga publicado.
4. `not_voted` puede ser provisional si el POST todavía no confirmó su transacción. Volver a consultar o repetir el POST con la misma clave y proyecto. No generar otra clave para esa intención.
5. La repetición confirmada devuelve `200` con el recibo original. Otra clave devuelve `409 ALREADY_VOTED`; cambiar el proyecto con la misma clave devuelve `409 IDEMPOTENCY_CONFLICT`.

Las consultas son lecturas y nunca registran ni modifican votos.

## Errores y privacidad

- `401 AUTH_REQUIRED`: sin sesión válida, sesión expirada o cuenta inactiva.
- `400 INVALID_REQUEST`: campos de identidad o parámetros adicionales, cuerpo en GET, formato de solicitud inválido o clave inválida.
- `403 CSRF_FAILED`: escritura sin CSRF válido. La confirmación conserva `NOT_ENABLED` y `PROFILE_REQUIRED` según corresponda.
- `404 NOT_FOUND`: evento inexistente, sin publicar o ID de evento no reconocido. Las consultas devuelven el mismo error JSON para eventos ocultos e inexistentes.
- `409 EVENT_CLOSED`, `409 ALREADY_VOTED`, `409 IDEMPOTENCY_CONFLICT` y `422 PROJECT_NOT_ELIGIBLE`: reglas de confirmación conservadas de KAN-19.
- `405 METHOD_NOT_ALLOWED`: métodos distintos del admitido, con encabezado `Allow`.
- `503 SERVICE_UNAVAILABLE`: error de conexión u operación de base de datos. No se devuelve un falso `not_voted`.
- `500 INTERNAL_ERROR`: fallo interno con mensaje genérico. No se devuelven SQL, credenciales, detalles de excepciones ni páginas de depuración desde estas vistas.

Los fallos de escritura salen del bloque transaccional antes de convertirse en respuesta JSON. Una respuesta perdida o un error posterior a una confirmación se resuelve consultando la participación; el consumidor no debe interpretar un fallo de transporte como prueba de que el voto no existe.

## Verificación

`backend/core/tests_api_votacion.py` cubre el contrato exacto, aislamiento entre cuentas y eventos, identidad falsa en cuerpo/query/encabezados, consultas sin sesión, caducidad, cuenta inactiva, errores JSON, estados académicos, cierre, privacidad del recibo y recuperación tras respuesta perdida.

Incluye una prueba PostgreSQL que pausa el POST después del INSERT y antes del commit: la consulta inicial devuelve `not_voted`, la posterior devuelve el recibo confirmado y repetir la intención mantiene exactamente un voto. Se ejecutan además las pruebas transaccionales y de concurrencia de KAN-19 y la suite completa del backend.

Verificación local del 8 de noviembre de 2026 en PostgreSQL 17 temporal: **104 pruebas aprobadas, sin omisiones**, incluidas 17 nuevas de KAN-20. `check` no reportó problemas, `makemigrations --check --dry-run` no detectó cambios pendientes y `git diff --check` pasó. El CI existente ejecuta las pruebas con PostgreSQL 18.

No se requieren migraciones nuevas. Se necesita aplicada la migración `0006_voto_transaccional` de KAN-19. La implementación y las pruebas no despliegan cambios en la VPS.
