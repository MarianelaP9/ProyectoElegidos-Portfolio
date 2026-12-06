# Confirmación del correo de estudiantes

La inscripción pública en `/inscripcion` admite exclusivamente correos cuyo dominio sea exactamente `campus.example.test`. Se normalizan espacios exteriores y mayúsculas. Otros dominios y subdominios se rechazan en el formulario y en la API antes de crear la cuenta.

La cuenta nace como estudiante, inactiva y sin validar. Conserva la contraseña elegida por la persona y no permite iniciar sesión. Se envía la invitación del evento en texto y HTML, con un enlace firmado de confirmación en lugar de una contraseña temporal.

El enlace abre `/confirmar-inscripcion` y requiere pulsar **Confirmar mi cuenta**. La página envía `POST /api/auth/confirm-registration/` con `token` y CSRF. El token vence a los 30 minutos (`VIGENCIA_ENLACE_CONFIRMACION`) y puede utilizarse una sola vez. La confirmación activa la cuenta, la valida para participar y registra `correo_estudiante_confirmado` en auditoría. El voto sigue sujeto al calendario y demás reglas del evento.

`POST /api/auth/register/` responde `201 {"registration_status": "pending_email_confirmation"}`. Si falta configuración SMTP o falla el envío, responde `503 EMAIL_UNAVAILABLE` y revierte la cuenta, el perfil y la auditoría; se puede volver a intentar la inscripción. Las cuentas existentes no se migran ni desactivan automáticamente.

Si se vuelve a inscribir un estudiante pendiente de confirmación antes de 5 minutos desde el último correo (`ESPERA_REENVIO_CONFIRMACION`), la API responde `429 EMAIL_COOLDOWN` con `Retry-After` y la interfaz no ofrece reenvío. Tras inscribirse, la página muestra de inmediato el aviso de revisar el correo y la carpeta de spam, con el botón **Reenviar correo** y un contador que lo habilita al cumplirse la espera (el contador usa `Retry-After` cuando el servidor lo informa). Cumplida la espera, la API responde `409 EMAIL_CONFIRMATION_PENDING` y la interfaz ofrece **Reenviar correo**. `POST /api/auth/resend-registration/` recibe `email` y exige CSRF. Conserva la contraseña y los datos originales. Cada enlace nuevo reemplaza al anterior y dura 30 minutos. Se exigen 5 minutos entre envíos, además del límite por IP. Si falla SMTP, el enlace anterior permanece vigente hasta su vencimiento. Las cuentas ya confirmadas, validadas o deshabilitadas después de confirmar no pueden usar este flujo para reactivarse.

La importación y el envío de invitaciones a invitados conservan sus reglas actuales y admiten cualquier dominio válido.
