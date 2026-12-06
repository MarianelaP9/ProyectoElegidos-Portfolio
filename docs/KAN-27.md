# KAN-27 / UA-24 - Unicidad, concurrencia, permisos y privacidad

Responsable: Eidan Huiscan. Validación: **9 de noviembre de 2026**.
Referencia histórica de tarea del equipo. Base: `a1a23f0`.

**Implementación y validación local listas para revisión y push.** El criterio
«las pruebas críticas pasan en CI» queda pendiente de la ejecución en GitHub
Actions de estos commits. No se ha publicado ni se da por completado ese criterio.

## Entrega

| Archivo | Contenido |
| --- | --- |
| `backend/core/tests_kan27_permisos_privacidad.py` | 18 pruebas de identidad, sesión, permisos de editor, API pública, imágenes privadas y logs de rechazo. |
| `backend/core/tests_kan27_cuentas_perfiles.py` | 19 pruebas de cuentas/perfil y 2 de selección académica simultánea. |
| `backend/core/tests_kan27_voto_integracion.py` | 10 recorridos de voto/administración/privacidad y 3 de voto simultáneo. |
| `backend/core/admin.py` | `is_superuser` en solo lectura en el formulario de cuentas, junto a `is_staff`. |

**52 pruebas propias**, además de las del equipo: **182 en total**. No se añaden
migraciones, dependencias, otro framework QA ni un workflow paralelo. El único
cambio productivo de esta entrega protege el campo de superusuario del Admin.

Se reprodujo antes de corregirlo que un operador con `change_cuenta` podía
editarse y enviar `is_superuser=on`. La regresión comprueba que aún puede editar
su nombre, pero no concederse ese privilegio. La corrección se limita al campo;
no acredita una revisión completa de todas las facultades administrativas.

## Criterios de ClickUp y evidencia

| Criterio | Comprobación |
| --- | --- |
| Dos votos simultáneos de la misma cuenta/evento dejan uno | Tres casos de `PruebasConcurrenciaVotoKAN27`: intenciones distintas, misma intención repetida y misma clave con proyectos distintos. Un solo voto; respuestas 201/409 o 201/200 según corresponda. |
| Cambiar perfil, recuperar acceso o reintentar no permite otro voto | Recuperación real desde Admin, revocación de sesión, login con temporal, cambio de clave y nuevo login; corrección de ramo y cambio de rol desde Admin; deshabilitación/rehabilitación. Se conserva la fila completa del voto y la cuenta; otra clave devuelve `ALREADY_VOTED`. |
| Cuenta no habilitada no vota, aunque sea administradora | POST con sesión/CSRF reales para estudiante, cliente, emprendedor, editor, operador y superusuario: `403 NOT_ENABLED` y cero votos. Los externos habilitados votan sin perfil académico. |
| Editor no accede a fichas ajenas, cuentas ni votos | Casos de contenidos/permisos anteriores y recorrido nuevo: sin participación ajena, sin conteos privados y sin lectura/escritura de votos por URL directa de Admin. |
| API pública y logs sin datos privados | Contenidos consultados con votos existentes no incluyen borradores, UUID de votante/voto, claves ni conteos. Resultados privados exigen permiso y asignación por evento; al publicar solo se entregan agregados. Logs de rechazos Django no contienen credenciales, cookies, clave idempotente ni elección. |
| Pruebas críticas pasan en CI | El workflow existente ejecuta `test core` sobre PostgreSQL 18 y descubre los 52 casos automáticamente. Comprobación local equivalente aprobada; ejecución de estos commits en GitHub pendiente de push autorizado. |

Se reutiliza la cobertura del equipo, sin copiar sus pruebas: `tests_votacion.py`
y `tests_api_votacion.py` ya cubren límites exactos de apertura/cierre, cambios
concurrentes de evento/proyecto, rollback tras INSERT, consulta antes/después de
commit y formato de errores. `tests_resultados.py` cubre permisos, auditoría,
publicación, consistencia de agregados y conservación en migraciones. Todos esos
casos también se ejecutaron en la suite completa.

## Qué se probó realmente

Los recorridos HTTP propios utilizan login real por API y CSRF, middleware, sesiones,
permisos y ORM. No usan `force_login` ni sustituyen respuestas o votos. En los
casos de imágenes solo se cambia el destino del almacenamiento por una carpeta
temporal, conservando la validación real.

La concurrencia de voto usa `TransactionTestCase`, clientes e hilos separados.
Un observador de SQL sincroniza las solicitudes antes del bloqueo de la cuenta,
dentro de sus transacciones. Lee `pg_backend_pid()` y `txid_current()` y exige
conexiones y transacciones distintas. El observador ejecuta el SQL original:
no simula bloqueos, INSERT ni respuestas. Las clases concurrentes propias fallan
en otro motor; no pueden dar un resultado favorable por omitir casos en SQLite.
Las dos pruebas académicas también comprueban conexiones PostgreSQL distintas.

Se verificaron **182/182 pruebas sobre PostgreSQL 18, sin omisiones**, con
`DJANGO_DEBUG=False` y los hosts del job de CI. También pasan `check`, revisión
de migraciones, lint y build. La advertencia existente de `/app/staticfiles/`
aparece en la suite y no altera el resultado.

En navegador real se comprobó, con datos ficticios y otra base PostgreSQL:

1. Resultados publicados consultables sin sesión: dos proyectos con un voto
   cada uno, sin desempate ni datos de votantes en la pantalla.
2. Resultados privados sin sesión: solicitud de acceso, sin conteos.
3. Login de estudiante, carrera/ramo confirmados y bloqueo visible del perfil.
4. Resultados privados con ese estudiante: acceso denegado, sin conteos.

El servidor temporal usó `127.0.0.1:8002`; Vite usó `127.0.0.1:5174` con proxy
al primero y ese origen CSRF exacto en el backend temporal. No se versionó esa
configuración. Servidores, base y credenciales temporales fueron retirados.
La base habitual conserva la carrera y sus 61 ramos, sin cuentas QA de KAN-27.
No se usó la base de la VPS, un túnel SSH ni datos reales para probar escrituras.

## Repetir en el entorno local preparado

Desde la raíz, con Docker Desktop y los contenedores locales activos. Confirmar
antes que el destino sea `postgresql db proyectoelegidos`; el comando no imprime
claves. Django crea y destruye `test_proyectoelegidos` durante las pruebas.

```powershell
docker exec proyectoelegidos-backend-local python manage.py shell -c "from django.db import connection; print(connection.vendor, connection.settings_dict['HOST'], connection.settings_dict['NAME'])"
# Solo KAN-27: 52 pruebas
docker exec proyectoelegidos-backend-local python manage.py test core --tag kan27 --noinput
# Suite completa con ajustes de seguridad equivalentes al job de backend: 182 pruebas
docker exec -e DJANGO_DEBUG=False -e DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,testserver proyectoelegidos-backend-local python manage.py test core --noinput
docker exec -e DJANGO_DEBUG=False proyectoelegidos-backend-local python manage.py check
docker exec -e DJANGO_DEBUG=False proyectoelegidos-backend-local python manage.py makemigrations --check --dry-run
```

En `frontend`, ejecutar `npm run lint` y `npm run build`. Las cuentas de prueba
usan `example.invalid`; las claves se generan al ejecutar. No se conservan
capturas, logs voluminosos, credenciales ni medios generados en el repositorio.

## Integración y cierre

Las dependencias escritas son KAN-11/12/14/20/26, ya implementadas; los enlaces
de dependencia de ClickUp solo registran KAN-11/12/14. KAN-18 permite el selector
visual; la confirmación visual de KAN-21 pertenece al recorrido de KAN-28 y no
impide validar el backend por API. La auditoría general de KAN-24 sigue pendiente;
aquí se comprobaron los registros de cuentas, perfiles y eventos que existen.

Se actualizó la comprobación de habilitación a `profile_status` como cadena:
la discrepancia anterior quedó resuelta al integrar KAN-19/20. Resultados siguen
la regla documentada de votos iguales y empates conservados; cerrar no publica.

La incidencia de cambio obligatorio de clave temporal de KAN-11/acceso sigue
fuera de este alcance: el backend permite acceder al perfil antes de cambiarla y
el frontend no guía ese cambio. Los recorridos nuevos sí cambian la temporal
mediante el endpoint real antes de comprobar el voto conservado. No se presenta
esa incidencia de autenticación como resuelta ni se modifica el flujo de su autor.

Después del push autorizado, revisar el CI **del SHA publicado**, incluidos
backend/PostgreSQL, frontend y actualización de base existente. Solo entonces
queda acreditado el último criterio para marcar KAN-27 completada en ClickUp.
El éxito del deploy, `/api/health/` o un CI de otro commit no lo reemplazan.
