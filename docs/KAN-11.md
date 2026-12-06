# KAN-11 / UA-08 — Gestión manual de cuentas

## Procedimiento en Django Admin

1. Ingresar a `/admin/` con un operador `is_staff` que tenga el permiso de cambio de `Cuenta`, o con un superusuario. Ser `is_staff` por sí solo no autoriza estas operaciones.
2. Buscar la cuenta por correo o nombre y revisar posibles duplicados antes de crear otra. Registrar la decisión en `RevisionDuplicado` y sus notas.
3. Para crear una cuenta, usar **Cuentas > Añadir**. Django genera una credencial aleatoria temporal y la muestra una sola vez en el resultado de la operación. Entregarla únicamente por el canal controlado definido por el equipo; no copiarla a tickets, logs ni correo no autorizado.
4. Habilitar o deshabilitar desde las acciones masivas. Deshabilitar invalida sesiones activas; no elimina perfiles, habilitaciones ni votos.
5. Para recuperar acceso, abrir la cuenta y usar **Recuperar acceso**. Completar motivo e identidad verificada. La recuperación conserva el UUID y los datos asociados, invalida sesiones y credenciales anteriores, y genera una credencial temporal nueva. No reactiva una cuenta deshabilitada ni concede elegibilidad para votar.
6. La persona debe cambiar la credencial en `/api/auth/change-password/` con su clave temporal y una nueva clave. La credencial expira por defecto en 24 horas (configurable mediante `DURACION_CREDENCIAL_TEMPORAL`).

Cada alta, habilitación, deshabilitación, rotación y recuperación crea un registro en **Auditorías de cuentas**. Los registros guardan motivo, actor y huella HMAC de acceso; nunca guardan la credencial en claro.

La elegibilidad para votar continúa separada de `is_staff`, `is_active` y de la recuperación: requiere la habilitación explícita del evento y los demás requisitos académicos y del evento.
