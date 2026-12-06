# Envío de invitaciones por correo

Desde **Gestión de invitados** (`/gestion-invitados`), un auditor u operador puede enviar a cada invitado el correo de invitación aprobado por la organización, con sus datos de acceso a la plataforma.

## Qué hace cada envío

1. Genera una contraseña nueva y aleatoria para el invitado. Vence una hora después del envío. Esta duración se fija en el código y no depende del entorno.
2. Envía el correo con fecha (viernes 20 de noviembre de 2026), lugar, enlace (`URL_PLATAFORMA/acceso`), usuario (su correo) y contraseña.
3. Registra el intento (`EnvioInvitacion`) y la auditoría `invitacion_enviada`. La contraseña se guarda como hash.
4. El primer acceso exitoso con la contraseña vigente valida al invitado para votar y elimina el vencimiento de su contraseña.

Si el servidor de correo rechaza el envío, se revierte el cambio de contraseña y el intento queda como **Falló el envío**.

**Reenviar ahora** está disponible para invitados activos que aún no han ingresado ni están validados. Un reenvío exitoso reemplaza la contraseña anterior por una nueva y le da una hora de vigencia para el primer acceso.

**Enviar a todos los disponibles** incluye invitados nuevos, fallidos y aquellos cuyo último envío exitoso ocurrió hace al menos una hora. Omite cuentas deshabilitadas y bloqueadas. Envía en lotes de `LOTE_INVITACIONES` (20); la interfaz conserva los identificadores intentados mediante `exclude_ids` para no repetir fallos durante la misma operación. Un fallo no inicia ni extiende el bloqueo.

## Configuración (`.env.prod`)

| Variable | Uso |
|---|---|
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | SMTP de Brevo: `smtp-relay.brevo.com`, `587`, `True`. Sin `EMAIL_HOST` no se envía nada. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Usuario SMTP de Brevo y su **clave SMTP** (no la contraseña de la cuenta). |
| `EMAIL_FROM` | Remitente; su dominio debe estar autenticado en Brevo (DKIM y DMARC). |
| `URL_PLATAFORMA` | Dirección pública del sitio, sin barra final. |

Tras cambiar `.env.prod` hay que recrear el backend: `docker compose -p elegidos -f docker-compose.prod.yml up -d --force-recreate backend`.

El plan gratuito de Brevo permite 300 correos diarios en total, contando invitaciones y reenvíos. Conviene enviar las invitaciones con días de anticipación.

## API

- `GET /api/gestion-invitados/` incluye `email_enabled`, `not_invited` y, por invitado, `status` (`pending`, `sent`, `failed`), `invited_at` y `resend_available_at`, que indica la próxima fecha habilitada para el envío masivo tras un envío exitoso.
- `POST /api/gestion-invitados/{id}/invitar/` envía o reenvía la invitación individual de inmediato. Responde `200`, `404` si no es un invitado activo, `409 EMAIL_DISABLED` sin configuración, `409 GUEST_ALREADY_LOGGED_IN` si ya ingresó o está validado y `502 EMAIL_FAILED` si el servidor rechazó el correo.
- `POST /api/gestion-invitados/invitar-pendientes/` envía un lote y responde `{"sent", "failed", "remaining"}`.

Ambos `POST` exigen sesión con permiso de gestión de invitados y token CSRF.

## Validación

`core/tests_correos.py` cubre el envío, la credencial que permite iniciar sesión, la vigencia, el reenvío, el fallo SMTP con reversión, los permisos y el envío por lotes. También se probó de punta a punta con un servidor SMTP local: la página envió tres invitaciones y la contraseña recibida permitió iniciar sesión.
