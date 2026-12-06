# ProyectoElegidos · Portafolio

Plataforma académica para exhibir proyectos, organizar eventos y realizar votaciones con resultados auditables. Reúne catálogo, fichas con galerías, stands, noticias, inscripción, acceso y administración en una misma aplicación.

Esta es una instalación independiente del proyecto colaborativo original. Conserva React, Django, PostgreSQL, las pantallas y las reglas de negocio; utiliza identidad académica neutral y datos ficticios. [Créditos y contribuciones verificables](CREDITS.md).

![Portada real de la demostración](docs/capturas/inicio-1440.png)

## Qué permite hacer

- Explorar y filtrar proyectos; abrir fichas, galerías, enlaces y agenda de stands.
- Inscribir estudiantes de un dominio académico configurado, confirmar su correo e iniciar sesión. Clientes y emprendedores se administran mediante Django.
- Votar por evento individualmente o en conjunto por las categorías de una papeleta. Se conserva **un voto inmutable por cuenta y evento**, con transacciones, idempotencia y protección frente a envíos concurrentes.
- Consultar resultados según permisos de publicación; el cierre no hace públicos automáticamente los resultados. Se conservan empates y el mismo peso para todos los votos.
- Gestionar contenido, cuentas, invitados y apertura/cierre; consultar auditoría con los permisos correspondientes. El administrador de demostración también tiene rol auditor y por ello no vota.

## Tecnologías y arquitectura

React 19, TypeScript 5.9, React Router 7 y Vite 8; Django 6.1, Django REST Framework 3.18, Gunicorn y PostgreSQL 18. Docker usa Node 24 y Python 3.13, conforme al proyecto de referencia. Las versiones resueltas están en los archivos de dependencias.

```mermaid
flowchart LR
    B[Navegador] --> N[Nginx y React]
    N --> D[Django y API real]
    D --> P[(PostgreSQL 18)]
    D --> M[Volúmenes de medios]
    D --> C[Mailpit local]
```

Nginx sirve la SPA y reenvía `/api`, `/admin`, `/static` y `/media`. Base, backend y Mailpit usan una red interna propia. Cada instalación tiene contenedores, volúmenes, cookies y credenciales independientes. PostgreSQL no publica un puerto al host. No hay conexión con servicios del equipo original ni despliegues externos.

## Clonar y ejecutar desde cero

Requisitos: Git, Python 3.10 o posterior para el generador y Docker Desktop con Compose v2 y contenedores Linux. Node 24 solo es necesario para ejecutar herramientas de frontend fuera de Docker.

```sh
git clone https://github.com/MarianelaP9/ProyectoElegidos-Portfolio.git
cd ProyectoElegidos-Portfolio
```

En Windows PowerShell:

```powershell
python scripts/init_env.py
docker compose up -d --build --wait
docker compose exec -T backend python manage.py seed_demo
```

En Linux/macOS:

```sh
python3 scripts/init_env.py
docker compose up -d --build --wait
docker compose exec -T backend python manage.py seed_demo
```

También existen `scripts/start.ps1` y `sh scripts/start.sh` para esos mismos pasos. Las migraciones se aplican al iniciar el backend. El generador crea `.env` con seis secretos aleatorios y se niega a sobrescribirlo. **No copie las claves de `.env.example`**: sus marcadores no son credenciales funcionales.

Si los puertos están ocupados, antes de generar `.env` use, por ejemplo:

```sh
python scripts/init_env.py --name elegidos-personal --frontend-port 5192 --backend-port 8092 --mailpit-port 8029
```

El frontend se compila con el mismo dominio académico del backend; si cambia `STUDENT_EMAIL_DOMAIN`, ajuste las cuentas demo correspondientes y reconstruya el frontend. La demo predeterminada usa exclusivamente `campus.example.test` para inscripción.

## Acceso a la demostración local

| Servicio | Dirección predeterminada |
| --- | --- |
| Aplicación completa | http://localhost:5190 |
| API y comprobación de salud | http://localhost:8090/api/health/ |
| Django Admin | http://localhost:5190/admin/ |
| Bandeja local de confirmaciones e invitaciones | http://localhost:8028 |

**Administrador:** `admin@portfolio.example.test`. Abra su archivo local `.env` en un editor y use el valor de `DEMO_ADMIN_PASSWORD`. No existe una contraseña compartida en el repositorio. El usuario estudiante es `estudiante@campus.example.test` y utiliza `DEMO_STUDENT_PASSWORD`; cliente y emprendedor usan `cliente@portfolio.example.test` y `emprendedor@portfolio.example.test`, con sus respectivas variables `DEMO_CLIENT_PASSWORD` y `DEMO_ENTREPRENEUR_PASSWORD`.

La demo incluye seis eventos, catorce proyectos, stands, imágenes generadas localmente, noticias y dos votos históricos ficticios en un evento cerrado, con empate visible. Los eventos abiertos permiten probar nuevas votaciones. Repetir `seed_demo` conserva cuentas, claves y votos; se rechaza una base ajena o un entorno sin `DEBUG` y `PORTFOLIO_DEMO=1`.

Mailpit captura el correo local: al inscribirse, abra la bandeja y siga el enlace de confirmación. No se envía correo a estudiantes ni proveedores reales. No hay una demo alojada en internet.

Para detener sin perder datos: `docker compose down`. Para volver a iniciar: `docker compose up -d --wait`. Los volúmenes persisten. Nunca use una base con datos reales para esta demostración. La configuración local tiene `DEBUG=True` y queda vinculada a loopback; no es una receta de publicación de producción. El override `.env.prod.example` exige infraestructura y HTTPS propios y desactiva la carga demo.

## Verificación

```sh
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py test core --noinput --verbosity 2
cd frontend
npm ci
npm run lint
npm run build
npx playwright install chromium
npm run test:e2e
```

En Windows con Edge instalado puede usar `$env:BROWSER_CHANNEL='msedge'` antes de las pruebas. Prepare primero Docker y los datos ficticios. Playwright prueba la API real, la confirmación de correo, sesión, papeleta conjunta, reintentos, votos concurrentes, privacidad, administración y accesibilidad en escritorio y móvil. Las cuentas QA y sus votos son ficticios y persisten en el volumen local; no reutilice este entorno como producción.

El backend aprobó **270 pruebas locales** sin omitir casos originales. El resumen detallado, diferencias visuales y alcance de la revisión están en [VERIFICACION](docs/VERIFICACION.md). GitHub Actions verifica el sistema completo, seguridad y actualización de migraciones sin desplegar. El job de actualización se omite justificadamente en el primer commit, porque no hay una versión anterior en este historial independiente.

## Seguridad y publicación

`.env`, dependencias instaladas, bases, medios privados, respaldos, logs y evidencias privadas no se distribuyen. Los secretos se exigen por entorno; no hay clave Django local compartida. Se retiraron las automatizaciones que operaban sobre la VPS original. Gitleaks y una comprobación de coincidencias con los seis secretos locales preceden cada push. Dos dependencias transitivas recibieron parches de seguridad, sin cambiar React, Django, Vite ni las tecnologías del proyecto.

La identidad institucional se sustituyó conservando dimensiones y estructura. El único cambio de estilo es un gris más oscuro en la etiqueta de enlaces de las fichas para corregir un fallo comprobado de contraste. Las reglas de votos, modelos y migraciones se conservan. [Contrato de instalación independiente](docs/CONTRATO_INSTALACION_INDEPENDIENTE.md).

## Participación y equipo

Marianela Pareja participó en **KAN-5**, contratos API, pantallas y criterios de integración; en la integración y presentación de portada, catálogo, noticias, fichas, modales, filtros y galería; y en la ficha inicial del Stand 06. Los commits verificables y la atribución del equipo completo están en [CREDITS.md](CREDITS.md). Este es un trabajo colaborativo: no se presenta como desarrollo individual.

La publicación como portafolio se basa en la conformidad del equipo comunicada por su publicadora. No se agrega una licencia abierta que el proyecto original no tenía. Los derechos de autores y dependencias se mantienen.
