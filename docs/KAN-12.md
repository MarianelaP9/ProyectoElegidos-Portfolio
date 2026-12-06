# KAN-12 / UA-09 — Selección académica y bloqueo del perfil

## Flujo de estudiante

1. Con sesión iniciada, consultar `GET /api/careers/` y luego `GET /api/courses/?career_id=<id>&academic_term_id=<id>`.
2. Consultar `GET /api/me/academic-profiles/<academic_term_id>/`. Si no existe selección, devuelve `pending`, IDs nulos y `editable: true`.
3. Confirmar una única selección mediante `PUT` en esa misma ruta con exactamente `career_id` y `course_id`. El backend valida que ambos registros estén activos, que el ramo pertenezca a la carrera y que ambos correspondan al período.
4. La selección confirmada queda asociada a la misma cuenta y período. Repetir el mismo PUT es idempotente; cambiar o borrar la selección devuelve `409 PROFILE_LOCKED`.
5. `GET /api/me/academic-profiles/<academic_term_id>/status/` conserva el estado al volver a ingresar. Las cuentas externas reciben `not_required` y no necesitan perfil académico.

Una selección es una declaración del estudiante: el catálogo no acredita matrícula. No se compara el ramo declarado con el ramo de un proyecto para autorizar el voto.

## Corrección administrativa

Un operador con permiso `change_perfilacademico` puede seleccionar un perfil en Django Admin y usar la acción **Abrir corrección administrativa**. Debe elegir una carrera y ramo activos relacionados con el período y escribir un motivo. La operación conserva el UUID de la cuenta, el perfil y cualquier voto; no reinicia habilitaciones ni participación.

Cada corrección crea un registro en **Correcciones de perfiles académicos** con actor, fecha, motivo, carrera anterior/nueva y ramo anterior/nuevo. El estudiante no puede ejecutar esa corrección por API.

## Errores relevantes

- `422 ACADEMIC_SELECTION_INVALID`: código inexistente, inactivo o relación carrera–ramo–período inválida.
- `409 PROFILE_LOCKED`: intento de cambiar o borrar una selección confirmada.
- `403 PROFILE_NOT_APPLICABLE`: una cuenta externa intenta usar el selector académico.
- `403 PROFILE_REQUIRED`: la elegibilidad de un estudiante todavía no tiene perfil confirmado.
