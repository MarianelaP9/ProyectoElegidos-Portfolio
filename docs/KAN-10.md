# ProyectoElegidos — KAN-10 / UA-07
## Login local, sesiones y evaluación documental de correo

### Estado de implementación

Implementado sobre el usuario personalizado `core.Cuenta` y las sesiones nativas de Django. No se creó un sistema paralelo de tokens ni se activó envío de códigos por correo.

### Contrato implementado

| API | Método | Resultado |
| --- | --- | --- |
| `/api/auth/csrf/` | GET | Entrega `csrf_token` y fija la cookie CSRF. |
| `/api/auth/login/` | POST | Recibe `login` y `password`; devuelve `Session`. |
| `/api/auth/logout/` | POST | Recibe `{}`; invalida la sesión y devuelve sesión anónima. |
| `/api/auth/session/` | GET | Devuelve sesión autenticada o anónima. |
| `/api/me/` | GET | Requiere sesión y devuelve usuario público más `permissions`. |

Los nombres JSON de KAN-5 se mantienen en inglés. El mapeo hacia `Cuenta.correo`, `Cuenta.nombre_visible` y `Cuenta.rol` ocurre en la capa API.

### Seguridad

- Cookie de sesión `HttpOnly`, `SameSite=Lax`, `Secure` en producción.
- Cookie CSRF separada, `SameSite=Lax`, `Secure` en producción.
- Sesión absoluta de 8 horas, aprobada como parámetro de implementación de KAN-5; las lecturas no renuevan la sesión.
- Login y logout requieren CSRF válido.
- Errores uniformes sin trazas, contraseñas, correos ni existencia de cuentas.
- Los permisos administrativos no habilitan el voto por evento.
- Las respuestas de sesión no exponen correo, contraseña, RUT ni identificadores de sesión.

### Límites de intentos

Los contadores se almacenan en PostgreSQL mediante `VentanaIntentosAcceso`, con:

- clave HMAC, sin guardar correo ni IP en texto plano;
- contador protegido por transacción y `select_for_update`;
- ventana temporal configurable;
- bloqueo temporal y desbloqueo automático;
- limpieza de registros antiguos;
- prueba de concurrencia preparada para PostgreSQL.

La prueba concurrente queda pendiente de ejecución hasta disponer de PostgreSQL real. SQLite no se considera evidencia suficiente para esa garantía.

### Recuperación manual

`recuperar_acceso_manual` exige:

- actor autenticado y autorizado;
- verificación de identidad confirmada;
- motivo obligatorio;
- validación de la nueva contraseña;
- conservación del UUID original;
- invalidación de sesiones anteriores;
- registro en `RegistroRecuperacionCuenta`;
- huella HMAC en lugar de IP en texto plano.

No existe endpoint público de recuperación porque KAN-5 define este proceso como manual/administrativo.

### Evaluación de correo institucional

Comprobado en el repositorio:

- No existen credenciales SMTP de producción.
- No existe flujo de códigos por correo.
- El archivo `.env.prod.example` no define proveedor, dominio remitente, cuotas ni costos.
- La configuración actual contiene un backend de consola histórico, no un envío productivo habilitado.

No comprobado:

- autorización del dominio remitente;
- DNS, SPF, DKIM y DMARC;
- cuotas o costos del proveedor;
- reenvíos;
- recepción real en Outlook;
- reputación o entregabilidad del dominio UA.

Conclusión: KAN-10 conserva el procedimiento manual y no incorpora códigos a producción.

### Verificación de cierre

Ejecutado:

```text
python backend\manage.py check
python backend\manage.py makemigrations --check --dry-run
python backend\manage.py test core --verbosity 1
```

Resultado: `34 tests OK`, con una prueba de concurrencia omitida por requerir PostgreSQL real.

El entorno local actual no tiene instalado `whitenoise`, aunque está declarado en `backend/requirements.txt`. Las pruebas de autenticación excluyen únicamente ese middleware para poder verificar sesiones y CSRF; la configuración de producción no fue alterada. Antes de arrancar la aplicación completa en este entorno se debe instalar exactamente `backend/requirements.txt`.
