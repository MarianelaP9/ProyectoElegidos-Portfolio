# ProyectoElegidos — KAN-6 / UA-03

## Comprobar arranque reproducible y compatibilidad de dependencias

**Responsable:** Vicente Rojas  
**Fecha de comprobación local:** 5 de noviembre de 2026  
**Estado:** **VALIDADO EN UN EQUIPO / PENDIENTE DE REPRODUCCIÓN POR OTRO INTEGRANTE**  
**Alcance:** entorno local Windows. No se accedió al VPS ni se realizaron despliegues.  
**Base revisada:** copia local de `ProyectoElegidos` contrastada con `ProyectoElegidos-main.zip`. **Commit exacto de la copia local:** pendiente de registrar mediante `git rev-parse --short HEAD` (no inferirlo de una captura anterior del repositorio).

> Las comprobaciones de esta sección se sustentan en las salidas y capturas obtenidas durante la ejecución local de Vicente. No equivalen a una validación en otros equipos, en producción ni a pruebas funcionales del módulo de votación.

## 1. Objetivo

Comprobar que el repositorio puede instalarse y arrancar localmente con frontend React/Vite, backend Django y PostgreSQL; documentar versiones, comandos, errores encontrados y solución; y dejar instrucciones que otro integrante pueda repetir.

## 2. Entorno probado

| Componente | Versión / configuración comprobada |
|---|---|
| Sistema operativo | Windows 10, compilación 19045.6466 (según terminal) |
| Docker Engine | 28.4.0; Docker Desktop activo |
| PostgreSQL | Contenedor `postgres:18`, servicio `db`, estado `healthy` |
| Python | 3.13.5 en entorno virtual `backend/.venv` |
| Django | 6.1.3 |
| Django REST Framework | 3.18.3 |
| Node.js | 24.11.1 |
| Vite | 8.3.5, según salida de compilación |
| Ruta raíz local | `C:\Users\Acer\ProyectoElegidos` |
| Puerto PostgreSQL **en este equipo** | 5433 en Windows → 5432 dentro del contenedor |
| Puerto Django **en este equipo** | 8001 (`127.0.0.1`) |
| Puerto Vite | 5173 |

**Nota de versiones:** el frontend se instala con `npm ci` y su lockfile. El `backend/requirements.txt` declara rangos de dependencias, así que otra instalación podría resolver versiones más nuevas; si ocurre, registrar el resultado de `python -m pip freeze`.

## 3. Resultados obtenidos

| Comprobación | Resultado local | Evidencia observada |
|---|---|---|
| `docker --version` y `docker info` | **OK** | Motor 28.4.0 responde luego de iniciar Docker Desktop |
| `docker compose up -d db` | **OK** | Contenedor `proyectoelegidos-db` iniciado |
| `docker compose ps` | **OK** | PostgreSQL 18 `healthy`; publicación final `5433:5432` |
| Entorno virtual Python 3.13 | **OK** | Se crea y activa `backend/.venv` |
| `pip install -r backend\requirements.txt` | **OK** | `Successfully installed` |
| `python backend\manage.py check` | **OK** | `System check identified no issues (0 silenced)` |
| `python backend\manage.py migrate` | **OK** | Migraciones `admin`, `auth`, `contenttypes` y `sessions` terminan en `OK` |
| `python backend\manage.py runserver 127.0.0.1:8001` | **OK** | Servidor WSGI de desarrollo iniciado |
| `GET http://127.0.0.1:8001/api/health/` | **OK** | `{"status": "ok"}` |
| `npm ci` | **OK, con advertencia** | 160 paquetes instalados; auditoría reportó 10 vulnerabilidades moderadas |
| `npm run lint` | **OK** | ESLint termina sin errores |
| `npm run build` | **OK** | `tsc -b && vite build`; 17 módulos transformados; archivos en `dist/` |
| `npm run dev` y portada `localhost:5173` | **OK** | Portada de la muestra visible en el navegador |
| `GET http://localhost:5173/api/health/` | **OK** | `{"status": "ok"}` a través del proxy Vite → Django |
| `python backend\manage.py makemigrations --check --dry-run` | **OK** | `No changes detected`; no se requieren nuevas migraciones |
| `python backend\manage.py test` | **SIN PRUEBAS AUTOMATIZADAS** | `Found 0 test(s)` / `Ran 0 tests` / `NO TESTS RAN`; verificación de sistema sin errores, pero sin cobertura de tests |
| Segundo integrante reproduce desde cero | **PENDIENTE** | Aún no hay evidencia de un segundo equipo |
| Verificación final de `.env.example` y configuración sin secretos reales | **REVISIÓN PENDIENTE DE CIERRE** | No se subió `.env` en esta sesión; confirmar estado en el commit final |

## 4. Incidencias detectadas y solución

### 4.1 Docker Desktop estaba instalado, pero su motor detenido

- `docker --version` respondía, pero `docker info` daba error de conexión con `dockerDesktopLinuxEngine`.
- **Solución:** iniciar Docker Desktop y repetir `docker info`. Después devolvió versión del motor 28.4.0.

### 4.2 Falló la autenticación de Django contra PostgreSQL en el puerto 5432

- PostgreSQL del contenedor aparecía `healthy`, pero `migrate` devolvía `password authentication failed` al conectar con `localhost:5432`.
- Se comprobó que Django estaba leyendo los valores esperados de `.env`.
- `netstat` y `tasklist` identificaron **dos servicios** vinculados a `5432`: `postgres.exe` (PostgreSQL de Windows) y `com.docker.backend.exe` (Docker Desktop). Esto era compatible con que Django alcanzara la instancia equivocada.
- **Solución local probada:** publicar el contenedor Docker en el **puerto 5433** del anfitrión, añadir `POSTGRES_PORT=5433` al `.env` local y ejecutar `docker compose up -d db`. Después `migrate` terminó correctamente.

### 4.3 El puerto 8000 de Django no estaba disponible

- `runserver` en el puerto predeterminado produjo `You don't have permission to access that port`.
- **Solución local probada:** `python backend\manage.py runserver 127.0.0.1:8001`.

### 4.4 Error 502 en la ruta del proxy de Vite

- Se ajustó el destino del proxy local de Vite a `http://127.0.0.1:8001`.
- La primera prueba arrojó error 502; la comprobación directa de `127.0.0.1:8001` mostró que Django **ya no estaba corriendo**.
- **Solución:** volver a iniciar Django en una terminal separada, sin detener Vite. La petición a `http://localhost:5173/api/health/` respondió `{"status": "ok"}`.

## 5. Guía de arranque desde cero (Windows, CMD en VS Code)

> Estos pasos parten de la carpeta principal del repositorio. **No usar la base de datos de producción.** Mantener el `.env` privado y fuera de Git. Si el puerto 5432 está libre, se puede usar la configuración original del repositorio (5432 y Django 8000); los puertos 5433 y 8001 fueron una adaptación necesaria en el equipo de Vicente.

### A. Preparar herramientas y base de datos

1. Tener Docker Desktop abierto y comprobar `docker info --format "{{.ServerVersion}}"`.
2. Abrir la carpeta `ProyectoElegidos` en VS Code y una terminal CMD.
3. Comprobar versiones con `py -3.13 --version` y `node --version`.
4. Crear variables locales (sin sobrescribir un `.env` existente):

```cmd
if not exist .env copy .env.example .env
```

5. Si Windows ya tiene otro PostgreSQL escuchando en 5432, usar **solo para este equipo** `"5433:5432"` en `docker-compose.yml` y `POSTGRES_PORT=5433` en `.env`. En otro equipo sin conflicto, no se requiere ese ajuste.
6. Arrancar PostgreSQL y comprobar su salud:

```cmd
docker compose up -d db
docker compose ps
```

### B. Preparar Django

Desde la raíz del repositorio:

```cmd
py -3.13 -m venv backend\.venv
backend\.venv\Scripts\activate.bat
python -m pip install -r backend\requirements.txt
python backend\manage.py check
python backend\manage.py makemigrations --check --dry-run
python backend\manage.py migrate
python backend\manage.py shell -c "from django.db import connection; print(connection.vendor)"
python backend\manage.py test
```

La consulta `connection.vendor` debe indicar `postgresql`. Para iniciar el servidor, utilizar **una** de las alternativas:

```cmd
python backend\manage.py runserver
```

O, si el puerto 8000 está ocupado:

```cmd
python backend\manage.py runserver 127.0.0.1:8001
```

Dejar abierta esta terminal; no es un proceso en segundo plano.

### C. Preparar React/Vite

En **otra terminal** de VS Code:

```cmd
cd frontend
npm ci
npm run lint
npm run build
npm run dev
```

Si Django está en 8001, el proxy `/api` de `frontend/vite.config.ts` necesita apuntar localmente a `http://127.0.0.1:8001` (el valor original del repositorio apunta a `http://localhost:8000`). Mantener abiertos **ambos** procesos para probar la integración.

Abrir `http://localhost:5173/` y `http://localhost:5173/api/health/`.

### D. Comprobar que no se publican cambios del computador

En una tercera terminal, desde la raíz del repositorio:

```cmd
git status --short
git diff -- docker-compose.yml frontend/vite.config.ts
```

Durante la comprobación local se detectaron **dos archivos de código/configuración modificados**: `docker-compose.yml` (5432→5433) y `frontend/vite.config.ts` (8000→8001). **No incluir esos ajustes locales en el commit de KAN-6 sin acordarlo con el equipo.** El archivo `.env` es privado y no debe subirse. Si se desea conservar un arranque configurable para todos, definirlo por variables de entorno en una tarea coordinada, sin imponer los puertos de este computador al resto.

## 6. Pendientes para cerrar Jira

1. **Ya ejecutado:** `makemigrations --check --dry-run` devolvió `No changes detected`. **Ya ejecutado:** `manage.py test` detectó **0 pruebas**. Anotar esta ausencia como limitación; preparar o programar pruebas automatizadas posteriores, sin presentar su inexistencia como pruebas aprobadas.
2. Revisar los archivos de ejemplo y el commit propuesto para confirmar que no contienen credenciales ni secretos reales.
3. Pedir a **otro integrante** que siga esta guía desde una copia limpia y documente si logró arrancar PostgreSQL, Django y React; registrar su nombre, versión del sistema operativo y errores encontrados.
4. Registrar el commit de `main` realmente probado y vincular `docs/KAN-6.md` en Jira. Coordinar el turno de publicación, ya que un push a `main` puede activar el despliegue del VPS. Avisar a Jose Luis Moris del resultado.
5. Registrar como incidencia técnica o revisión de dependencias las **10 vulnerabilidades moderadas** notificadas por `npm ci`; no aplicar automáticamente `npm audit fix --force` sin probar compatibilidad.

**Criterio de aceptación:** el arranque local ya fue validado en el equipo de Vicente, incluidos los chequeos adicionales ejecutables, pero la tarea **todavía no está lista para marcarse como completada**: falta que otro integrante siga las instrucciones desde cero y registre su resultado. Las 0 pruebas automatizadas detectadas son una limitación explícita que debe comunicarse.
