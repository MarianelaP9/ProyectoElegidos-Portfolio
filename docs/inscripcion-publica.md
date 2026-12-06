# Inscripción pública y carga de invitados

La ruta `/inscripcion` está destinada únicamente a estudiantes de la muestra con correo `@campus.example.test`. Solicita nombre, correo, contraseña y confirmación, además de una asignatura activa del catálogo. La cuenta se crea como `student`, inactiva y sin validar hasta confirmar el correo mediante la invitación. El enlace firmado vence a los 30 minutos y es de un solo uso; se puede reenviar cada 5 minutos. Al confirmarlo se activa y valida la cuenta. El perfil académico queda pendiente; la declaración no acredita matrícula. Ver [confirmacion-estudiantes.md](confirmacion-estudiantes.md).

Las personas invitadas no pueden crear su cuenta desde el sitio público. Un operador autorizado las incorpora desde Django Admin, en **Cuentas → Importar invitados desde Excel**. Se puede descargar allí una plantilla `.xlsx` con las columnas `Nombre`, `Correo`, `Teléfono` e `Institución`; teléfono es opcional. Se admiten hasta 2.000 filas y archivos de 2 MB. La carga se valida completa antes de crear cuentas: los encabezados deben coincidir, no se aceptan fórmulas, correos repetidos ni cuentas ya existentes. Si alguna fila falla, se rechaza el archivo completo.

Las cuentas importadas usan el rol `client`, guardan teléfono e institución, quedan activas pero sin validar para votar y sin contraseña utilizable. Para dar acceso, el operador puede seleccionar las cuentas y usar **Generar credencial temporal**; la credencial se muestra una sola vez y debe entregarse por un canal controlado. La validación para votar sigue siendo una acción administrativa separada. El envío de invitaciones por correo, que entrega la credencial y valida la cuenta, se describe en [correos.md](correos.md).

## API pública

- `GET /api/auth/registration-options/`: catálogo académico activo y reglas de contraseña.
- `POST /api/auth/register/`: JSON con `display_name`, `email`, `academic_term_id`, `career_id`, `course_id`, `password` y `password_confirmation`. No admite selección de rol ni campos adicionales.
- Éxito: `201 {"registration_status":"pending_email_confirmation"}`. No devuelve credenciales ni crea una sesión. Sin SMTP disponible responde `503 EMAIL_UNAVAILABLE` y revierte la inscripción.
- Datos inválidos: `422`; tipos JSON incorrectos o campos adicionales: `400`; sesión iniciada: `409`. El POST exige CSRF y aplica el límite por IP.

## Importación administrativa

La vista y la plantilla Excel requieren permiso de gestión de cuentas. Cada cuenta creada y la fila de origen quedan registradas en auditoría. Una carga con errores no deja cuentas parcialmente creadas.
