# ProyectoElegidos — KAN-15 / UA-12 · Base de navegación y sesión frontend

## Alcance

KAN-15 preparó la base modular de navegación, sesión y estados de interfaz. La portada, el catálogo y la ficha de esa base se conectaron a los datos públicos en [KAN-14](KAN-14.md).

## Rutas y navegación

El enrutador React Router está definido en `frontend/src/app/router.tsx` y se monta desde `frontend/src/App.tsx`. Las rutas configuradas son:

| Ruta | Vista | Estado |
| --- | --- | --- |
| `/` | Portada | Presentación y convocatorias publicadas. |
| `/catalogo` | Catálogo | Entrada para elegir evento, con acceso directo si hay un único evento publicado. |
| `/eventos/:eventId` | Convocatoria | Datos del evento y noticias publicadas. |
| `/eventos/:eventId/proyectos` | Catálogo del evento | Búsqueda, filtros y paginación. |
| `/eventos/:eventId/proyectos/:id` | Ficha pública | Detalle del proyecto, galería, stand y enlaces autorizados. |
| `/ficha/:id` | Entrada anterior a la ficha | Redirige cuando se indica `?evento=<event_id>`. |
| `/acceso` | Acceso | Formulario conectado al flujo de sesión existente en backend. |
| Cualquier otra ruta | 404 | Vista con enlace para volver a la portada. |

`frontend/src/layouts/SiteLayout.tsx` contiene la navegación compartida y el pie de página. Los enlaces internos usan `Link` de React Router. El servidor de producción ya incluye fallback SPA en `frontend/nginx.conf` (`try_files ... /index.html`), necesario para abrir o recargar directamente las rutas.

`frontend/src/components/RequireSession.tsx` ofrece un guard reutilizable para páginas privadas. Las rutas de presentación, catálogo, ficha y acceso son públicas.

## Cliente API y contrato

El cliente centralizado está en `frontend/src/api/client.ts` y los tipos en `frontend/src/api/contracts.ts`.

- La base es `/api`; puede cambiarse mediante `VITE_API_BASE_URL`.
- Todas las peticiones incluyen `Accept: application/json` y `credentials: include`.
- Las solicitudes JSON incluyen `Content-Type`.
- Login y logout obtienen primero un token CSRF de `/auth/csrf/` y lo envían en `X-CSRFToken`.
- KAN-15 incorporó `getSession`, `login` y `logout`. KAN-14 añadió las lecturas de eventos, proyectos y noticias mediante el mismo cliente.
- Los errores HTTP, de red y de respuesta JSON inválida se exponen como `ApiError`, incluyendo código y estado cuando están disponibles.

El cliente usa las rutas y formas de respuesta implementadas por Django:

| Ruta | Método | Contrato usado |
| --- | --- | --- |
| `/api/auth/csrf/` | GET | `{ "csrf_token": "..." }` |
| `/api/auth/session/` | GET | Sesión autenticada o anónima. |
| `/api/auth/login/` | POST | `{ "login": "...", "password": "..." }`; devuelve la sesión. |
| `/api/auth/logout/` | POST | `{}`; devuelve sesión anónima. |

El usuario de sesión usa los campos `user_id`, `display_name`, `role` e `is_staff`. La sesión contiene `session_status`, `expires_at` y `user`. Estos tipos corresponden a `backend/core/views.py`. Las rutas y pruebas de contenido público se documentan en [KAN-14](KAN-14.md).

## Estado global de sesión

`frontend/src/session/SessionContext.tsx` implementa `SessionProvider` con Context API nativa de React, independiente de React Router. `frontend/src/session/useSession.ts` expone el hook de consumo y `frontend/src/session/session-context.ts` centraliza los tipos y el contexto.

El proveedor:

- consulta la sesión al inicializarse;
- expone los estados `loading`, `anonymous`, `authenticated` y `error`;
- publica perfil, fecha de expiración y métodos para actualizar sesión, iniciar/cerrar sesión y limpiar errores;
- actualiza el estado desde las respuestas de login/logout y vuelve a comprobarlo al alcanzar la expiración reportada por backend;
- muestra los errores de red/sesión a través de la interfaz, sin confundirlos con errores de renderizado.

`frontend/src/pages/AccessPage.tsx` presenta el formulario etiquetado y envía únicamente los campos definidos por el backend. Tras iniciar sesión, vuelve a la ruta desde la que se pidió acceso, si la hubiera.

## Estados de UI y accesibilidad

Los componentes reutilizables están en `frontend/src/components/AsyncState.tsx`:

- `LoadingState`: estado anunciado con `role="status"` y `aria-live`.
- `EmptyState`: mensaje para resultados vacíos.
- `ErrorState`: mensaje de error con acción opcional para reintentar.
- `AppErrorBoundary`: fallback para errores de renderizado no capturados, con opción para intentar renderizar de nuevo.
- `SessionNotice`: notifica estados de carga y error de sesión.

El Error Boundary no captura errores asíncronos ni de red; esos errores se manejan en el cliente API y el estado de sesión. Se añadieron etiquetas de formulario, regiones anunciables, foco visible, botones con altura mínima y soporte para `prefers-reduced-motion` en `frontend/src/state.css`.

Los estilos de esta base complementan los estilos existentes en `frontend/src/App.css` y `frontend/src/index.css`. Tailwind no se instaló ni reconfiguró como parte de esta tarea.

## Estructura añadida

```text
frontend/src/
├── api/
│   ├── client.ts
│   └── contracts.ts
├── app/
│   └── router.tsx
├── components/
│   ├── AppErrorBoundary.tsx
│   ├── AsyncState.tsx
│   ├── RequireSession.tsx
│   └── SessionNotice.tsx
├── layouts/
│   └── SiteLayout.tsx
├── pages/
│   ├── AccessPage.tsx
│   ├── CatalogPage.tsx
│   ├── HomePage.tsx
│   ├── NotFoundPage.tsx
│   └── ProjectPage.tsx
├── session/
│   ├── SessionContext.tsx
│   ├── session-context.ts
│   └── useSession.ts
└── state.css
```

`frontend/src/main.tsx` monta el Error Boundary, el `SessionProvider` y la aplicación. Se añadió `react-router-dom` a `frontend/package.json` y se actualizó `frontend/package-lock.json`. Tailwind no se modificó.

## Verificación

Ejecutado desde `frontend/`:

```powershell
npm run build
npm run lint
```

Ambos comandos finalizaron correctamente. También se ejecutó `git diff --check` sin errores.

## Mitigación de vulnerabilidad npm

La auditoría inicial reportó una vulnerabilidad moderada de denegación de servicio en la dependencia transitiva `minimatch` (`GHSA-g3hv-75wg-m249`), incluida en herramientas de desarrollo. Para corregirla sin cambiar las dependencias directas ni las tecnologías del proyecto, `frontend/package.json` declara un override de npm a `minimatch` `^11.0.1`; el lockfile resuelve `11.0.5`. El resto de dependencias directas y las versiones declaradas de React, TypeScript y Vite se conservaron.

Verificación posterior:

```powershell
npm ci
npm audit --audit-level=low
npm ls minimatch
npm run build
npm run lint
```

`npm ci` y `npm audit` reportaron cero vulnerabilidades; las versiones transitivas efectivas de `minimatch` quedaron en `11.0.5`. Build, lint y `git diff --check` finalizaron correctamente.


Desbloqueos:

Marianela: Tienes lista la navegación y los tipos base. Ya puedes avanzar diseñando la portada y las fichas en sus respectivas rutas.

David: Tienes disponible el SessionContext para consultar si el usuario está habilitado y construir el flujo de confirmación.

Eidan: Las rutas del recorrido (Portada -> Catálogo -> Ficha) ya están enlazadas para iniciar las pruebas de navegación.
