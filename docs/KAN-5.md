# ProyectoElegidos — KAN-5 / UA-02 · Contrato de integración v1.0

**Responsable documental:** Marianela Pareja. **Fecha:** 4 de noviembre de 2026. **Estado:** versión inicial preparada para compartir; todavía no publicada. Referencia de código: commit `4c390ea`.

## 1. Objetivo, alcance y uso

Definir rutas, campos, permisos, respuestas y pantallas comunes para que frontend y backend avancen en paralelo durante el proyecto universitario de una a dos semanas. Este documento consolida los seis documentos locales de KAN-5 y es autónomo: no requiere compartirlos ni acceder a ellos.

La v1.0 es la referencia inicial de implementación; su redacción no exige aprobación individual previa de todos los desarrolladores. Los cambios se coordinan entre autor y consumidores y se registran en §12. No se afirma aprobación docente, implementación ni pruebas funcionales realizadas. Solo se entrega documentación, sin desarrollar módulos de otras tareas.

### Decisiones vigentes y prioridades

- Cuentas propias administradas por Django. Integración universitaria, SSO y verificación automática de matrícula quedan fuera del alcance actual; una conexión universitaria futura no bloquea el MVP.
- Cada persona habilitada elige **un solo proyecto y emite un voto total por evento**. Propuesta técnica: `UNIQUE(user_id, event_id)`. Su ratificación docente sigue pendiente; un voto por cada proyecto no es una alternativa de esta versión. Evitar cuentas duplicadas de la misma persona requiere una política de identidad adicional (§11).
- El estudiante declara carrera y una asignatura que cursa en el semestre vigente. **No se exige coincidencia entre su ramo y el del proyecto elegido**. La selección persiste al reingresar y su corrección no restablece votos.
- Emprendedores y clientes son creados exclusivamente por administración. No hay registro público externo. El alta/verificación estudiantil queda por definir. RUT, si se usa, es identificación privada validada, nunca contraseña.
- Estar autenticado, ser administrador y estar habilitado para votar son condiciones diferentes. Publicación y elegibilidad del proyecto también son independientes.
- Solo enlaces autorizados; distinguir `link_type: real | demo`. Omitir URLs privadas del cliente. Resultados privados hasta autorización; no inferir publicación por cierre de votación.

| Prioridad | Alcance de implementación |
| --- | --- |
| MVP: recorrido principal | API-01 a API-15, API-19 y API-20; P01–P10. Presentación mínima, evento, catálogo/ficha, acceso, perfil cuando corresponda, selección, confirmación y participación. API-14 puede iniciar con listado paginado básico. |
| MVP: soporte operativo | P12 mediante Django Admin: cuentas, habilitación, contenido y apertura/cierre con permisos. No requiere una segunda API administrativa ni panel React propio. |
| Complementarias | API-16 galería independiente, API-17 noticias, API-18 stands/horarios y búsqueda/filtros avanzados de API-14. La ficha admite arrays vacíos y stand null. |
| Complementarias sujetas a reglas | API-21 y P11 resultados: publicación, ponderación y empates por validar. Si se postergan, no mostrar datos ni ganadores; si se implementan, aplicar los permisos desde el inicio. |

CSRF, privacidad, permisos, persistencia y unicidad del voto forman parte del mínimo; no se postergan como complementos.

## 2. Tecnología y estado real del repositorio

| Componente | Declarado en archivos |
| --- | --- |
| Backend | Django >=6.1,<6.2; Django REST Framework >=3.18,<4; psycopg >=3.3,<4. |
| Frontend | React ^19.3.1, TypeScript ~5.9.3 y Vite ^8.3.5. Proxy de desarrollo /api a localhost:8000. |
| Datos y administración | PostgreSQL con POSTGRES_DB configurado; fallback SQLite. Django Admin, auth/sessions y middleware CSRF disponibles. |

Fuentes de código: backend/requirements.txt, backend/config/{urls,settings}.py, backend/core/ y frontend/{package.json,vite.config.ts,src/App.tsx}. Son versiones declaradas; no se comprobaron paquetes instalados.

**Existentes por lectura:** `GET /api/health/` responde 200 con el siguiente JSON si PostgreSQL responde, y 503 con `status: error` si no (detalle en [KAN-25](KAN-25.md)). El código no limita explícitamente sus métodos. `/admin/` son rutas HTML, no API JSON. Hay medios condicionales en desarrollo. **Las 21 operaciones de §5 son contratos iniciales aún no implementados**: core conserva las plantillas y la portada React es estática.

```json
{"status": "ok", "checks": {"api": "ok", "database": "ok"}, "database_ms": 3.2, "commit": "31832a0", "started_at": "2026-11-08T02:00:00Z", "time": "2026-11-08T02:20:00Z"}
```

**Observaciones sin modificar archivos:** la ERS anterior aún menciona autenticación institucional según la aclaración recibida, sin revisión independiente de esa ERS. frontend/src/App.tsx contiene «Acceso institucional requerido». Vicente Rojas y el responsable de la ERS deben alinear el documento; Franccesco/Marianela coordinan el texto frontend con Samuel. La decisión vigente sigue siendo cuentas propias Django.

## 3. Convenciones y sesión

| Aspecto | Convención v1.0 |
| --- | --- |
| Rutas y nombres | Base relativa /api/, recursos en plural y barra final; JSON snake_case en inglés. Interfaz y mensajes en español; decidir por code/estados, no por message. |
| Transporte | Accept: application/json; POST/PUT con Content-Type: application/json. GET sin cuerpo. Solo admitir entradas indicadas por operación. |
| Identificadores | ID = string opaco estable de 1..128 caracteres `[A-Za-z0-9_-]`. Puede mapear a entero/UUID interno; serialización siempre string. |
| Fechas | ISO 8601 con zona; ejemplos UTC Z. Reloj backend autoritativo; presentar en timezone del evento. Período de voto [voting_opens_at,voting_closes_at). |
| Éxito | Objeto directo para recurso; listas con count, next, previous y results. Campos de respuesta obligatorios salvo indicación expresa; null solo donde se define. |
| Paginación | Query opcional page >=1 (1 por defecto), page_size 1..100 (20). count total filtrado; next/previous URL relativa del mismo origen o null; results array. Primera página vacía 200; posterior fuera de rango 404 PAGE_NOT_FOUND. |
| Validación | Campo/query extra, JSON o tipo inválido: 400 INVALID_REQUEST. Selección semántica inválida: 422. Clientes toleran nuevos campos de lectura compatibles. |
| Cookies/CSRF | Base inicial: cookie de sesión HttpOnly, Secure en HTTPS, SameSite=Lax para mismo origen; cookie CSRF separada. API-01 fija cookie CSRF y devuelve token enmascarado. Enviar cookies y X-CSRFToken en POST/PUT, incluido login anónimo y logout. |
| Ciclo de sesión | Login rota sesión/CSRF; renovar API-01 antes de la siguiente escritura. Logout invalida sesión en servidor/cookie y conserva perfil/votos. No guardar clave ni sesión en localStorage; no cachear respuestas personales/CSRF/resultados privados. |

Parámetros técnicos iniciales a ajustar con Samuel durante implementación: identificador `login` administrado (correo por confirmar), duración propuesta de 8 horas absolutas, sin renovación por lectura y cookie no persistente al cerrar navegador; umbral de intentos, revocación y canal de recuperación por coordinar. expires_at siempre refleja la expiración efectiva del servidor. No crear otra cuenta al recuperar acceso.

API-04 devuelve 200 anonymous al no existir sesión o expirar; recursos protegidos devuelven 401 AUTH_REQUIRED. Un 403 corresponde a falta de permiso o CSRF fallido, que puede comprobarse antes de la sesión. Django/DRF deberán adaptar sus errores a §6; no se presupone este formato por defecto. Si se requiere otro origen, coordinar credenciales, CORS y orígenes CSRF explícitos con Samuel/Franccesco; el MVP usa llamadas relativas.

## 4. Campos y estados comunes

Todos los campos enumerados se incluyen en su recurso. ID y fecha usan §3. Arrays vacíos permitidos. `permissions` orienta la interfaz; cada operación revalida permisos en servidor.

| Recurso | Campos y tipos |
| --- | --- |
| User | user_id: ID; display_name: string; role: student / entrepreneur / client; is_staff: boolean independiente. API-05 agrega permissions: array de strings, inicialmente view_own_profile, view_own_participation, manage_accounts, manage_content, view_event_results. Los permisos administrativos/resultados requieren concesión expresa y alcance por objeto/evento. |
| Session | session_status: authenticated / anonymous; expires_at: fecha o null anónimo; user: User o null anónimo. Nunca session_id ni contraseña. |
| AcademicProfile | academic_term_id: ID; career_id/course_id: ID o null pendiente; profile_status: pending / confirmed; confirmed_at: fecha o null; editable: boolean. Un perfil por cuenta/semestre. course_id es la asignatura cursada por el estudiante. |
| ProfileStatus | academic_term_id: ID; requires_academic_profile: boolean; profile_status: pending / confirmed / not_required; editable: boolean. Base inicial: externos not_required, estudiantes pending/confirmed; requisito final según docentes. |
| Career / Course | Career: career_id: ID, code/name: strings no vacíos, is_active: boolean. Course: course_id/career_id/academic_term_id: ID, code/name: strings no vacíos, is_active: boolean. Catálogo validado por Eidan. |
| Event | event_id: ID; title/description: string; academic_term_id: ID; publication_status: draft / published / hidden; voting_status: scheduled / open / closed; voting_opens_at/voting_closes_at: fecha; timezone: zona IANA; venue: string o null; results_visibility: private / published. |
| ProjectSummary | project_id/event_id: ID; title/summary: string; career_id/course_id: ID o null si no aplica, metadatos del proyecto; publication_status como Event; is_eligible: boolean; cover_image_url: URL autorizada o null. |
| ProjectDetail | ProjectSummary más description: texto plano; team_members: array de {display_name: string}; links: array de {label: string,url: URL http/https autorizada,link_type: real / demo}; images: array de Image; stand: Stand o null. |
| Image / News | Image: image_id: ID, url: URL autorizada, alt_text: string, position: entero >=0. News: news_id/event_id: ID, title/body: texto plano, published_at: fecha, image_url: URL o null. |
| Stand | stand_id/event_id/project_id: ID; label/location: string; presentation_starts_at/presentation_ends_at: fecha o ambos null; inicio < fin cuando definidos. |
| Eligibility | event_id: ID; is_enabled: boolean de cuenta/evento; requires_academic_profile: boolean; profile_status como ProfileStatus; participation_status: not_voted / voted; can_vote: boolean calculado; reason_codes: array de NOT_ENABLED, PROFILE_REQUIRED, ALREADY_VOTED, EVENT_CLOSED; varios posibles, vacío si puede votar. |
| VoteReceipt | vote_id/event_id: ID; vote_status: registered; registered_at: fecha. Sin proyecto elegido ni identidad de votante en el recibo. |
| Participation | event_id: ID; participation_status: not_voted / voted; has_voted: boolean derivado; vote: VoteReceipt o null sin voto. No aceptar user_id como entrada. |
| Results | event_id: ID; results_visibility: private / published; calculated_at: fecha; methodology: {weighting_rule: string o null,tie_rule: string o null}; results: array de {project_id: ID,vote_count: entero >=0,weighted_score: número o null,rank: entero >=1 o null}. Estructura inicial condicionada a reglas docentes; null no significa cero ni empate resuelto. |

El selector toma Event.academic_term_id correspondiente al semestre vigente; la relación carrera/ramo/semestre se valida dentro del perfil. AcademicProfile.course_id y ProjectSummary.course_id **no se comparan para autorizar voto**. Los filtros del catálogo no son requisitos de habilitación.

is_enabled no se deriva de role/is_staff. can_vote exige habilitación, perfil confirmado si aplica, evento abierto dentro de fechas y ninguna participación previa; no valida un proyecto particular, que se comprueba en API-19.

**Enlaces:** real indica entorno real autorizado; demo indica demostración con datos ficticios o anonimizados. El frontend etiqueta según link_type, sin inferirlo del dominio o label. El backend omite por completo URLs privadas o sin consentimiento; marcarlas demo u ocultarlas con CSS no las vuelve publicables. No exponer RUT, contactos privados, credenciales, conteos privados ni votantes en contenido público.

## 5. Catálogo de operaciones

Todas son **contrato v1.0 por implementar**. Los paths entre llaves son obligatorios. En GET no hay cuerpo; query ausente salvo lo indicado. En escrituras todos los campos indicados son obligatorios; sin campos opcionales adicionales. Paginación: §3. Respuestas completas: recursos de §4 y ejemplos de §7.

Permisos: **P** público (contenidos solo publicados); **A** sesión autenticada; **E** estudiante autenticado; **C** CSRF válido en escritura; **V** requisitos de voto; **R** resultados públicos solo si published, mientras private exige sesión y permiso view_event_results del evento. Todas pueden devolver los errores transversales de §6, además de los específicos de cada fila.

### Sesión e identidad — Samuel

| ID | Método y ruta | Permiso | Entrada | Éxito | Errores específicos |
| --- | --- | --- | --- | --- | --- |
| API-01 | GET /api/auth/csrf/ | P | Ninguna | 200 {csrf_token: string} | 503 SERVICE_UNAVAILABLE |
| API-02 | POST /api/auth/login/ | P+C | JSON login: string 1..254, password: string 1..1024 | 200 Session | 401 INVALID_CREDENTIALS; 403 CSRF_FAILED; 429 RATE_LIMITED |
| API-03 | POST /api/auth/logout/ | C; admite sesión ausente para repetición | JSON vacío {} | 200 Session anónima | 403 CSRF_FAILED |
| API-04 | GET /api/auth/session/ | P | Ninguna | 200 Session, también anonymous | 503 SERVICE_UNAVAILABLE |
| API-05 | GET /api/me/ | A | Ninguna | 200 User + permissions | 401 AUTH_REQUIRED |

Cuenta inexistente/inactiva/clave incorrecta: mismo 401 y mensaje genérico. Logout repetido con CSRF válido: 200. Si CSRF expiró, renovar API-01.

### Perfil, carreras y ramos — Vicente Bustamante; catálogo Eidan

| ID | Método y ruta | Permiso | Entrada | Éxito | Errores específicos |
| --- | --- | --- | --- | --- | --- |
| API-06 | GET /api/events/{event_id}/eligibility/ | A, evento publicado | Solo path | 200 Eligibility | 401 AUTH_REQUIRED; 404 NOT_FOUND |
| API-07 | GET /api/me/academic-profiles/{academic_term_id}/ | E | Solo path | 200 AcademicProfile, también pending | 401 AUTH_REQUIRED; 403 PROFILE_NOT_APPLICABLE; 404 NOT_FOUND |
| API-08 | PUT /api/me/academic-profiles/{academic_term_id}/ | E+C | JSON career_id y course_id: ID | 200 AcademicProfile confirmed | 401 AUTH_REQUIRED; 403 CSRF_FAILED / PROFILE_NOT_APPLICABLE; 404 NOT_FOUND; 409 PROFILE_LOCKED; 422 ACADEMIC_SELECTION_INVALID |
| API-09 | GET /api/me/academic-profiles/{academic_term_id}/status/ | A | Solo path | 200 ProfileStatus | 401 AUTH_REQUIRED; 404 NOT_FOUND |
| API-10 | GET /api/careers/ | A | Query page/page_size opcionales | 200 página de Career | 401 AUTH_REQUIRED; 404 PAGE_NOT_FOUND |
| API-11 | GET /api/courses/ | A | Query career_id y academic_term_id obligatorios; page/page_size opcionales | 200 página de Course | 401 AUTH_REQUIRED; 404 NOT_FOUND / PAGE_NOT_FOUND |

API-07: semestre válido sin selección devuelve pending, IDs/confirmed_at null y editable true. Externos usan API-09 not_required, editable false, y omiten formulario según base inicial. API-08 valida carrera/ramo activos y relacionados con semestre; declaración no equivale a matrícula verificada. Mismo PUT tras confirmar: 200; cambiar selección: 409 PROFILE_LOCKED. Correcciones solo por administración, conservando cuenta y participación. Catálogos válidos sin coincidencias: 200 vacío; carrera/semestre inexistentes en API-11: 404.

### Eventos y proyectos — Bastián Zamora

| ID | Método y ruta | Permiso | Entrada | Éxito | Errores específicos |
| --- | --- | --- | --- | --- | --- |
| API-12 | GET /api/events/ | P | Query page/page_size opcionales | 200 página de Event | 404 PAGE_NOT_FOUND |
| API-13 | GET /api/events/{event_id}/ | P | Solo path | 200 Event | 404 NOT_FOUND |
| API-14 | GET /api/events/{event_id}/projects/ | P | Query opcional search: string 1..100, career_id/course_id: ID, is_eligible: true/false, page/page_size | 200 página de ProjectSummary | 404 NOT_FOUND / PAGE_NOT_FOUND |
| API-15 | GET /api/events/{event_id}/projects/{project_id}/ | P | Solo paths | 200 ProjectDetail | 404 NOT_FOUND |
| API-16 | GET /api/events/{event_id}/projects/{project_id}/images/ | P; complementaria | Paths; query page/page_size opcionales | 200 página de Image | 404 NOT_FOUND / PAGE_NOT_FOUND |
| API-17 | GET /api/events/{event_id}/news/ | P; complementaria | Path; query page/page_size opcionales | 200 página de News | 404 NOT_FOUND / PAGE_NOT_FOUND |
| API-18 | GET /api/events/{event_id}/stands/ | P; complementaria | Path; query project_id opcional, page/page_size opcionales | 200 página de Stand | 404 NOT_FOUND / PAGE_NOT_FOUND |

Solo eventos/proyectos publicados; oculto/inexistente/proyecto de otro evento dan el mismo 404. Stands no revelan proyectos ocultos. Filtros de API-14 por AND; search sin distinción de mayúsculas en title/summary. Filtro bien formado sin coincidencias: 200 vacío. Carrera/ramo públicos son metadatos de proyectos; API-10/11 siguen autenticadas para el selector, no inventar catálogos públicos adicionales.

Orden estable: carreras/ramos por code ascendente; eventos por voting_opens_at descendente y event_id ascendente; proyectos por title y project_id ascendentes; imágenes por position e image_id ascendentes; noticias por published_at descendente y news_id ascendente; stands por label y stand_id ascendentes. images en API-15 ofrece el conjunto de galería sin paginación para ficha mínima; API-16 permite consultarlo separadamente.

### Votación y resultados — Álvaro Farfán

| ID | Método y ruta | Permiso | Entrada | Éxito | Errores específicos |
| --- | --- | --- | --- | --- | --- |
| API-19 | POST /api/events/{event_id}/votes/ | A+C+V | Path; header Idempotency-Key UUID obligatorio; JSON project_id: ID | 201 VoteReceipt al crear; 200 mismo recibo al repetir clave/carga confirmada | 401 AUTH_REQUIRED; 403 CSRF_FAILED / NOT_ENABLED / PROFILE_REQUIRED; 404 NOT_FOUND; 409 ALREADY_VOTED / EVENT_CLOSED / IDEMPOTENCY_CONFLICT; 422 PROJECT_NOT_ELIGIBLE |
| API-20 | GET /api/events/{event_id}/participation/ | A, evento publicado | Solo path; no user_id | 200 Participation | 401 AUTH_REQUIRED; 404 NOT_FOUND |
| API-21 | GET /api/events/{event_id}/results/ | R; complementaria | Solo path | 200 Results | 401 AUTH_REQUIRED; 403 RESULTS_PRIVATE; 404 NOT_FOUND; 409 RESULTS_NOT_READY |

V = cuenta habilitada, perfil requerido confirmado, evento abierto en fechas y proyecto publicado/elegible. No incluir user_id ni vote_id del cliente: 400 INVALID_REQUEST. Identidad siempre desde sesión. API-21 privada: anónimo 401; autenticado sin permiso 403; autorizado 200 si agregado listo. Publicada: lectura pública. Nunca votos individuales; sin reglas aprobadas no inferir pesos, desempate ni ranking.

### Soporte mínimo con Django Admin

/admin/ usa formularios HTML y permisos de staff por modelo/objeto; no aplica el envoltorio JSON. Las funciones de dominio aún se deben implementar: crear externo con login/display_name/role y credenciales por canal acordado; habilitar cuenta por user_id/event_id/is_enabled; corregir perfil con motivo conservando user_id/votos; editar/publicar contenidos autorizados; abrir/cerrar evento y autorizar resultados. Samuel/Vicente Bustamante gestionan cuentas, Bastián contenidos y Álvaro voto/resultados. Un editor solo modifica fichas autorizadas; is_staff no concede habilitación para votar. No se agrega API administrativa de escritura en v1.0.

## 6. Errores y códigos HTTP

Formato de todas las API propuestas: error obligatorio con code/message strings; details opcional (objeto de campo a array de mensajes) y request_id opcional string de soporte. No devolver trazas, SQL ni datos sensibles.

```json
{
  "error": {
    "code": "ACADEMIC_SELECTION_INVALID",
    "message": "El ramo no corresponde a la carrera o al semestre.",
    "details": {
      "course_id": [
        "Seleccione un ramo válido del catálogo."
      ]
    }
  }
}
```

| HTTP | code | Uso |
| --- | --- | --- |
| 200 / 201 | — | Lectura/escritura correcta o replay confirmado / voto creado tras commit. |
| 400 | INVALID_REQUEST | JSON, tipos, campos requeridos/extra, query o clave idempotente mal formados. |
| 401 | AUTH_REQUIRED / INVALID_CREDENTIALS | Sin sesión válida / acceso incorrecto con mensaje genérico. |
| 403 | CSRF_FAILED / FORBIDDEN | CSRF ausente/inválido / permiso insuficiente. |
| 403 | PROFILE_NOT_APPLICABLE / PROFILE_REQUIRED | Perfil completo no aplica a la cuenta / falta perfil confirmado requerido. |
| 403 | NOT_ENABLED / RESULTS_PRIVATE | Sin habilitación de evento / sin acceso a resultados privados. |
| 404 | NOT_FOUND / PAGE_NOT_FOUND | Recurso inexistente/oculto/fuera de evento / página posterior fuera de rango. |
| 409 | PROFILE_LOCKED | Intento de modificar selección confirmada; misma selección es 200. |
| 409 | ALREADY_VOTED / EVENT_CLOSED | Voto previo con otra clave / evento aún no abierto o cerrado. |
| 409 | IDEMPOTENCY_CONFLICT / RESULTS_NOT_READY | Misma clave con otra carga / consulta autorizada, agregado no listo. |
| 422 | ACADEMIC_SELECTION_INVALID / PROJECT_NOT_ELIGIBLE | Relación académica inválida/inactiva / proyecto publicado no elegible. |
| 405 / 415 | METHOD_NOT_ALLOWED / UNSUPPORTED_MEDIA_TYPE | Método o formato de escritura no admitido. |
| 429 | RATE_LIMITED | Límite de intentos/frecuencia, Retry-After en segundos. |
| 500 / 503 | INTERNAL_ERROR / SERVICE_UNAVAILABLE | Fallo interno sin detalles privados / indisponibilidad temporal. |

400, 405, 415, 429, 500 y 503 son transversales según el caso. 422 es decisión de este contrato que debe adaptar backend; no se asume como respuesta nativa DRF. Fallo de red en navegador no es un error.code recibido del servidor.

## 7. Ejemplos JSON reutilizables

Todos son ficticios. Los objetos de recurso se usan directamente en detalle o dentro de results en listas; ningún ejemplo acredita implementación. GET no envía JSON. No utilizar las credenciales ilustrativas.

### E01 — CSRF, login, sesión y usuario

API-01, respuesta 200:
```json
{"csrf_token": "token_ficticio_no_utilizable"}
```

API-02, solicitud:

```json
{"login": "cuenta_demo","password": "clave_ficticia_no_utilizable"}
```

API-02/API-04, respuesta 200 autenticada:

```json
{
  "session_status": "authenticated",
  "expires_at": "2026-11-06T00:00:00Z",
  "user": {
    "user_id": "usr_demo_01",
    "display_name": "Estudiante de ejemplo",
    "role": "student",
    "is_staff": false
  }
}
```

API-03, solicitud:

```json
{}
```

API-03 o API-04 sin sesión, respuesta 200:

```json
{"session_status": "anonymous","expires_at": null,"user": null}
```

API-05, respuesta 200:

```json
{
  "user_id": "usr_demo_01",
  "display_name": "Estudiante de ejemplo",
  "role": "student",
  "is_staff": false,
  "permissions": [
    "view_own_profile",
    "view_own_participation"
  ]
}
```

### E02 — Perfil y catálogos académicos

API-08, solicitud (path academic_term_id = term_demo_2026_2):

```json
{"career_id": "car_demo_01","course_id": "cur_demo_01"}
```

API-07/API-08, respuesta 200 confirmada:

```json
{
  "academic_term_id": "term_demo_2026_2",
  "career_id": "car_demo_01",
  "course_id": "cur_demo_01",
  "profile_status": "confirmed",
  "confirmed_at": "2026-11-04T23:00:00Z",
  "editable": false
}
```

API-07, respuesta 200 pendiente:

```json
{"academic_term_id": "term_demo_2026_2","career_id": null,"course_id": null,"profile_status": "pending","confirmed_at": null,"editable": true}
```

API-09, respuesta 200 de estudiante confirmado:

```json
{"academic_term_id": "term_demo_2026_2","requires_academic_profile": true,"profile_status": "confirmed","editable": false}
```

API-09, respuesta 200 para externo:

```json
{"academic_term_id": "term_demo_2026_2","requires_academic_profile": false,"profile_status": "not_required","editable": false}
```

API-10, respuesta 200:

```json
{"count": 1,"next": null,"previous": null,"results": [{"career_id": "car_demo_01","code": "DEMO-CAR","name": "Carrera ficticia","is_active": true}]}
```

API-11, solicitud sin cuerpo: `GET /api/courses/?career_id=car_demo_01&academic_term_id=term_demo_2026_2`; respuesta 200:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "course_id": "cur_demo_01",
      "career_id": "car_demo_01",
      "academic_term_id": "term_demo_2026_2",
      "code": "DEMO-RAM",
      "name": "Ramo ficticio",
      "is_active": true
    }
  ]
}
```

### E03 — Evento, catálogo y ficha

API-12, respuesta 200; cada objeto results es también la respuesta de API-13:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "event_id": "evt_demo_01",
      "title": "Muestra de ejemplo",
      "description": "Contenido ficticio.",
      "academic_term_id": "term_demo_2026_2",
      "publication_status": "published",
      "voting_status": "open",
      "voting_opens_at": "2026-11-04T12:00:00Z",
      "voting_closes_at": "2026-11-07T00:00:00Z",
      "timezone": "America/Santiago",
      "venue": null,
      "results_visibility": "private"
    }
  ]
}
```

API-14, respuesta 200:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "project_id": "prj_demo_01",
      "event_id": "evt_demo_01",
      "title": "Proyecto de ejemplo",
      "summary": "Resumen ficticio.",
      "career_id": "car_demo_01",
      "course_id": "cur_demo_01",
      "publication_status": "published",
      "is_eligible": true,
      "cover_image_url": null
    }
  ]
}
```

API-15, respuesta 200; ambos enlaces son ficticios y de publicación autorizada en el ejemplo:

```json
{
  "project_id": "prj_demo_01",
  "event_id": "evt_demo_01",
  "title": "Proyecto de ejemplo",
  "summary": "Resumen ficticio.",
  "career_id": "car_demo_01",
  "course_id": "cur_demo_01",
  "publication_status": "published",
  "is_eligible": true,
  "cover_image_url": null,
  "description": "Descripción ficticia.",
  "team_members": [
    {
      "display_name": "Integrante autorizado"
    }
  ],
  "links": [
    {
      "label": "Entorno real autorizado (ejemplo ficticio)",
      "url": "https://example.org/entorno-autorizado",
      "link_type": "real"
    },
    {
      "label": "Demostración con datos ficticios",
      "url": "https://example.org/demo",
      "link_type": "demo"
    }
  ],
  "images": [],
  "stand": {
    "stand_id": "std_demo_01",
    "event_id": "evt_demo_01",
    "project_id": "prj_demo_01",
    "label": "Stand de ejemplo",
    "location": "Sector por confirmar",
    "presentation_starts_at": null,
    "presentation_ends_at": null
  }
}
```

Sin imágenes: images []; sin enlaces: links []; sin stand: stand null. No inventar datos. Ficha y lista comparten ProjectSummary; la diferencia de ramo del estudiante se prueba en CI-38 (§10).

### E04 — Habilitación, voto y participación

API-06, respuesta 200 habilitada:

```json
{
  "event_id": "evt_demo_01",
  "is_enabled": true,
  "requires_academic_profile": true,
  "profile_status": "confirmed",
  "participation_status": "not_voted",
  "can_vote": true,
  "reason_codes": []
}
```

API-06, respuesta 200 sin habilitación ni ramo requerido:

```json
{
  "event_id": "evt_demo_01",
  "is_enabled": false,
  "requires_academic_profile": true,
  "profile_status": "pending",
  "participation_status": "not_voted",
  "can_vote": false,
  "reason_codes": [
    "NOT_ENABLED",
    "PROFILE_REQUIRED"
  ]
}
```

API-19, headers además de cookies/JSON: `X-CSRFToken: token_ficticio_no_utilizable` e `Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000`. Solicitud:

```json
{"project_id": "prj_demo_01"}
```

API-19, respuesta 201 al crear o 200 al repetir misma clave/carga confirmada:

```json
{"vote_id": "vot_demo_01","event_id": "evt_demo_01","vote_status": "registered","registered_at": "2026-11-04T23:05:00Z"}
```

API-20, respuesta 200 con voto:

```json
{
  "event_id": "evt_demo_01",
  "participation_status": "voted",
  "has_voted": true,
  "vote": {
    "vote_id": "vot_demo_01",
    "event_id": "evt_demo_01",
    "vote_status": "registered",
    "registered_at": "2026-11-04T23:05:00Z"
  }
}
```

API-20, respuesta 200 sin voto:

```json
{"event_id": "evt_demo_01","participation_status": "not_voted","has_voted": false,"vote": null}
```

API-19, segunda intención con otra clave, respuesta 409:

```json
{"error": {"code": "ALREADY_VOTED","message": "Ya existe una participación registrada para este evento."}}
```

### E05 — Complementos y resultados condicionados

API-16, respuesta 200 de galería:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "image_id": "img_demo_01",
      "url": "https://media.example.org/demo.jpg",
      "alt_text": "Vista del prototipo ficticio",
      "position": 1
    }
  ]
}
```

API-17, respuesta 200 de noticias:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "news_id": "new_demo_01",
      "event_id": "evt_demo_01",
      "title": "Noticia ficticia",
      "body": "Contenido público de ejemplo.",
      "published_at": "2026-11-04T12:00:00Z",
      "image_url": null
    }
  ]
}
```

API-18, respuesta 200 de stands:

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "stand_id": "std_demo_01",
      "event_id": "evt_demo_01",
      "project_id": "prj_demo_01",
      "label": "Stand de ejemplo",
      "location": "Sector por confirmar",
      "presentation_starts_at": null,
      "presentation_ends_at": null
    }
  ]
}
```

API-21, respuesta 200 **solo bajo autorización de publicación de conteos simples**; ejemplo de estructura, sin ponderación ni ranking inferidos:

```json
{
  "event_id": "evt_demo_01",
  "results_visibility": "published",
  "calculated_at": "2026-11-07T00:01:00Z",
  "methodology": {
    "weighting_rule": null,
    "tie_rule": null
  },
  "results": [
    {
      "project_id": "prj_demo_01",
      "vote_count": 10,
      "weighted_score": null,
      "rank": null
    }
  ]
}
```

API-21, sesión válida sin permiso mientras resultados privados, respuesta 403:

```json
{"error": {"code": "RESULTS_PRIVATE","message": "Los resultados aún no están disponibles para su cuenta."}}
```

## 8. Garantía de voto único y recuperación de respuestas inciertas

1. Validar formato, CSRF y sesión; resolver evento publicado. Rechazar user_id/vote_id enviados por cliente; el votante sale de sesión. Comprobar forma de Idempotency-Key y project_id.
2. En transacción, serializar solicitudes de la misma cuenta/evento. Alcance de clave: (user_id,event_id,key). Misma clave/carga ya confirmada: 200 con recibo original, incluso después del cierre; misma clave con otro project_id: 409 IDEMPOTENCY_CONFLICT. Recuperar recibo propio no exige habilitar un voto nuevo.
3. Si existe voto con otra clave: 409 ALREADY_VOTED. Para intención nueva, aplicar en orden: habilitación (403 NOT_ENABLED), perfil requerido (403 PROFILE_REQUIRED), apertura/fechas (409 EVENT_CLOSED), proyecto publicado perteneciente al evento (404 NOT_FOUND), elegibilidad (422 PROJECT_NOT_ELIGIBLE). No comparar ramo del perfil con ramo del proyecto.
4. Revalidar apertura/elegibilidad dentro de la transacción, con bloqueo coordinado con cierre/edición. Proponer PostgreSQL, `UNIQUE(user_id, event_id)` y unicidad de clave en su alcance. Persistir voto, clave/huella de carga y recibo juntos; 201 solo después del commit. Una carrera de unicidad conocida se traduce a replay o ALREADY_VOTED, no a un 500.
5. Conservar la clave mientras exista el voto; retención definitiva y auditoría por coordinar. No registrar contraseñas, cookies ni votos individuales en logs generales. La restricción por cuenta no resuelve cuentas distintas de una misma persona.

Solo confirmar hace POST. Seleccionar, abrir ficha, cancelar, volver atrás o recargar no vota. El frontend deshabilita doble clic mientras envía, pero la garantía reside en backend. Conservar misma clave/carga para la misma intención, incluso al reingresar.

Ante timeout/corte de red: mostrar «Verificando participación» y consultar API-20. voted confirma el registro; not_voted puede ser provisional mientras sigue un POST en curso. Reconsultar con espera limitada (base 1/2/4 segundos), después ofrecer consulta manual. No generar otra clave ni reenviar automáticamente; si se reintenta escritura, usar misma clave/carga y sesión válida. Si se perdió la clave, consultar primero y evitar reenvío automático. Tras 401, volver a acceso y reconsultar perfil/participación antes de cualquier confirmación.

## 9. Pantallas, navegación y matriz API

Las rutas UI son referencias para implementar, no rutas React existentes. Las API de esta tabla remiten al método/ruta exactos de §5. API-04 es estado común al iniciar la app; API-05 identidad/permisos cuando hay sesión. API-01 se renueva antes de escrituras cuando corresponda; API-03 permite cerrar sesión en las pantallas autenticadas. Evitar llamadas protegidas sin sesión.

| ID / pantalla | Ruta UI | Usuario, contenido y acciones | API específicas |
| --- | --- | --- | --- |
| P01 Portada | / | Público. Presentación, elegir evento, acceso y catálogo. Noticias complementarias. | API-12, API-13; API-17 complementaria |
| P02 Evento | /eventos/:event_id | Público. Fechas/zona/lugar, estado y acceso al catálogo; stands/noticias complementarios. | API-13; API-17, API-18 complementarias |
| P03 Catálogo | /eventos/:event_id/proyectos | Público. Lista paginada; abrir ficha. Búsqueda/filtros complementarios, sin restricciones académicas del votante. | API-14 |
| P04 Ficha | /eventos/:event_id/proyectos/:project_id | Público. Contenido autorizado, enlaces real/demo etiquetados, imágenes o alternativa; votar tras comprobar sesión/estado. | API-13, API-15; API-06 si autenticado; API-16, API-18 complementarias |
| P05 Acceso | /acceso | Cuenta propia. login/password, ayuda administrativa y retorno interno. Sin autorregistro de externos. | API-01, API-02, API-03, API-04, API-05 |
| P06 Selector académico | /perfil/:academic_term_id | Estudiante autenticado. Carrera y asignatura cursada en semestre vigente, confirmar una vez. Externo omite formulario según estado not_required. | API-07, API-08, API-09, API-10, API-11; API-06 al continuar |
| P07 Selección de proyecto | /eventos/:event_id/votar | Autenticado. Estado de participación/habilitación, elegir un proyecto elegible y continuar; todavía no vota. | API-06, API-09, API-13, API-14, API-20 |
| P08 Confirmación | /eventos/:event_id/confirmar/:project_id | Autenticado. Proyecto, evento y advertencia de voto total único; cancelar, confirmar o verificar respuesta incierta. | API-06, API-09, API-13, API-15, API-19, API-20 |
| P09 Registrado | /eventos/:event_id/voto-registrado | Autenticado con voted. Recibo/fecha, volver o salir; no repetir POST al recargar. | API-20 |
| P10 Ya votó | /eventos/:event_id/participacion | Autenticado. Informar voto previo con recibo propio, sin nueva confirmación. | API-06, API-20 |
| P11 Resultados | /eventos/:event_id/resultados | Público solo published; privado exige permiso del evento. Agregados/metodología autorizados; volver. Complementaria. | API-13, API-21 |
| P12 Administración | /admin/ | Staff con permisos de modelo/objeto. Gestión mínima y revisión de contenidos; sin facultad automática de votar. | Formularios HTML Admin; API-05 si identidad en UI y API-21 solo para lectura autorizada de resultados |

### Recorrido principal

P01 → elegir evento → P02/P03 → P04. Para votar: P05 si no hay sesión → consultar habilitación/participación → P06 solo si perfil requerido pendiente → P07 elegir un proyecto → P08 confirmar → P09 con recibo o participación confirmada. Si ya votó, P10; cancelar en P08 regresa a P07 sin voto. Con selección conservada después del login se puede volver a P04/P08, revalidando requisitos. P11 se abre únicamente según publicación/permiso; P12 es soporte administrativo separado.

Estudiante recurrente conserva perfil y voto; externo administrado requiere habilitación expresa y omite selector académico según base inicial. Usuario autenticado no habilitado ve explicación, sin confirmar. Los resultados no se vuelven públicos por cerrar evento.

### Estados comunes de interfaz

- **Carga:** esqueleto/indicador por sección; bloquear acciones hasta resolver estado; confirmar deshabilitado durante envío. Ignorar respuestas antiguas de búsquedas.
- **Vacío:** lista sin coincidencias permite limpiar filtros; sin carreras/ramos no inventar opciones ni confirmar perfil; images/links vacíos y stand null no rompen la ficha; fechas/lugar null se presentan como por confirmar.
- **Error:** 401 vuelve a acceso con retorno interno; 403 distingue CSRF/habilitación/perfil/resultados; 404 oculta e inexistente se presentan igual; 409 voto previo lleva P10, cierre/conflicto se informa sin reenviar; 422 permite corregir selección o elegir proyecto elegible; red incierta verifica API-20. Imágenes fallidas usan alternativa accesible.
- **Privacidad/accesibilidad:** no mostrar datos de sesión anterior ni caché privada al salir; etiquetas y foco de error, navegación por teclado, imágenes con alternativa y estados que no dependan solo del color.

## 10. Criterios principales de aceptación e integración

Escenarios preparados, **no ejecutados**. Mantienen los identificadores CI originales para coordinar con los autores; cada fila agrupa casos relacionados. Los responsables son los dueños de API/cliente en §12, con Eidan en pruebas. Usar cuentas/eventos ficticios aislados; sesión y CSRF válidos en pruebas de dominio. Concurrencia en PostgreSQL con conexiones independientes, nunca validar esta garantía solo con SQLite o el botón deshabilitado.

| CI | Dado que | Cuando | Entonces |
| --- | --- | --- | --- |
| CI-01, CI-02 | Cuenta propia activa/inexistente/inactiva y CSRF válido | Iniciar sesión con datos válidos o inválidos | 200 authenticated con identidad propia, o 401 INVALID_CREDENTIALS genérico sin filtrar existencia de cuenta. |
| CI-03, CI-04 | Sesión expirada o ausente | Consultar sesión y recursos protegidos | API-04 200 anonymous; protegidos 401 AUTH_REQUIRED. Volver a acceso sin reenviar voto. |
| CI-05 | Estudiante habilitado, perfil pending | Consultar estado e intentar voto directo | can_vote false, PROFILE_REQUIRED; POST 403 sin voto. |
| CI-06, CI-07 | Perfil pendiente y catálogo del semestre vigente | Confirmar par académico válido o relación inválida/inactiva | 200 confirmed persistente al reingresar, o 422 ACADEMIC_SELECTION_INVALID con details; no acreditar matrícula automática. |
| CI-08 | Perfil ya confirmado | Reingresar, repetir mismo PUT o cambiar selección | No pedir ramo otra vez; mismo PUT 200, cambio distinto 409 PROFILE_LOCKED. |
| CI-09, CI-34 | Evento y catálogo publicados | Listar/paginar/filtrar; enviar query inválida | Solo publicados y orden estable; vacío inicial 200, página posterior fuera de rango 404 PAGE_NOT_FOUND, estructura inválida 400. |
| CI-10, CI-11 | Proyecto inexistente, oculto o de otro evento | Abrir ficha/galería o votar directamente | 404 NOT_FOUND indistinguible; ocultos no aparecen en listados/stands ni reciben voto. |
| CI-12 | Proyecto publicado sin imágenes | Abrir ficha/galería | 200 con arrays vacíos y alternativa accesible; sin error general ni imágenes inventadas. |
| CI-13 | Proyecto seleccionado y cuenta válida | Abrir confirmación, cancelar o volver | Ningún POST ni voto; solo confirmación explícita registra. |
| CI-14 | Cuenta habilitada, perfil válido si aplica, evento abierto y proyecto elegible | Confirmar con clave nueva | 201 registered después del commit; API-20 voted y mismo vote_id; mostrar P09. |
| CI-15 | Cuenta ya votó en ese evento | Enviar otra clave, incluso con otro proyecto | 409 ALREADY_VOTED y mismo único voto, P10. |
| CI-16, CI-29 | Misma cuenta/evento y clave | Repetir misma carga o cambiar project_id | Misma carga: un 201 y replay 200 con mismo recibo; carga distinta: 409 IDEMPOTENCY_CONFLICT sin modificar voto. |
| CI-17 | PostgreSQL; misma cuenta/evento, dos claves y proyectos | Enviar simultáneamente | Un único voto, un 201 y otro 409 ALREADY_VOTED; no 500 por unicidad conocida. |
| CI-18, CI-31 | Evento cerrado/scheduled o cierre concurrente | Emitir intención nueva | 409 EVENT_CLOSED fuera del período; cierre/voto serializados y validados en transacción, no sobre caché previa. |
| CI-19, CI-35 | Proyecto publicado no elegible o cambio concurrente de elegibilidad | Votar después del cambio efectivo | 422 PROJECT_NOT_ELIGIBLE sin voto; si oculto, 404; controlar carreras con edición. |
| CI-20 | Cuenta autenticada pero no habilitada, incluso is_staff true | Consultar habilitación e intentar votar | can_vote false, NOT_ENABLED y 403 sin voto. |
| CI-21, CI-22 | Respuesta de POST perdida o todavía en vuelo | Consultar participación y reconsultar/repetir misma clave si procede | voted confirma; not_voted provisional no demuestra fallo. No crear otra clave ni otro voto. |
| CI-23 | Resultados private, cliente anónimo/sin permiso/autorizado | Consultar API-21 | 401 / 403 RESULTS_PRIVATE / 200 si agregado listo, respectivamente; sin filtración en API ni UI. |
| CI-24 | Estudiante, externo, editor limitado y administrador | Acceder a Admin u operar fuera de permiso | Validación HTML y permisos por modelo/objeto; editor no modifica cuentas ni fichas ajenas. |
| CI-25 | Externo creado por administración | Ingresar y votar antes/después de habilitación | Sin registro público ni RUT como clave; no habilitado 403; habilitado cumple demás condiciones y puede votar. |
| CI-26, CI-27 | Cuenta con voto/perfil y corrección o recuperación autorizada | Corregir perfil/recuperar acceso y reconsultar | Mismo user_id, selección vigente y voto conservado; no restituir derecho a voto. Revocar sesiones según política acordada. |
| CI-28, CI-30 | Login o voto sin CSRF, o carga con user_id ajeno | Enviar escritura | 403 CSRF_FAILED o 400 INVALID_REQUEST por campo extra; sin efectos ni acceso a participación ajena. |
| CI-32 | Publicación y metodología autorizadas | Consultar resultados, incluidos empates/cero votos | Agregados sin votantes y según regla validada; sin metodología no inferir ranking; 409 RESULTS_NOT_READY si agregado no listo. |
| CI-33, CI-36 | Cuenta habilitada en dos eventos; voto previo antes de cierre | Votar en otro evento o repetir clave confirmada tras cierre | Un voto por evento; replay del primero 200 mismo recibo aunque cerrado. No otro registro en el primero. |
| CI-37 | Enlaces real/demo autorizados y URL privada no autorizada | Consultar ficha pública | links incluye link_type en cada enlace público y etiqueta correcta; URL privada ausente incluso del JSON. |
| CI-38 | Ramo cursado distinto del ramo del proyecto, demás requisitos válidos | Elegir ese proyecto y confirmar | can_vote true, POST 201 y Participation voted. No exigir coincidencia académica ni imponer filtro como condición de voto. |

Para registrar ejecución futura: commit/versión, entorno, fecha, autor, petición saneada, HTTP/code y resultado esperado/obtenido. No guardar claves, cookies ni elección individual vinculada a una persona en logs generales. Casos de resultados/galería/stands/filtros avanzados se ejecutan al incorporar esos complementos; privacidad, permisos y voto del MVP no se postergan.

### Correspondencia con KAN-5 en ClickUp

| Requisito de la tarea | Evidencia documental v1.0 |
| --- | --- |
| Rutas, campos, permisos, éxito y errores para sesión, perfil, proyectos y voto | §3–§7: catálogo de 21 operaciones, diccionario, HTTP/code y JSON. |
| Definir portada, catálogo, ficha, acceso, selector, confirmación y resultados | §9: pantallas P01–P12, estados, recorrido y matriz de API. |
| Ejemplos JSON para desarrollo paralelo y mismos nombres/estados | §4, §5 y §7: tipos comunes y ejemplos para todos los recursos, incluidas variantes anónima/pendiente/sin voto. |
| Recorrido completo y criterios de integración | §8–§10: confirmación/cancelación, duplicados, concurrencia, respuesta incierta y resultados protegidos. |

La entrega documental v1.0 cubre esos requisitos; no certifica que los módulos ya usen el contrato, que el equipo lo haya aprobado individualmente ni que los CI hayan pasado. La adopción y sus ajustes se coordinan durante implementación, sin bloquear la redacción/publicación documental por unanimidad previa. No se actualizó el estado de ClickUp.

## 11. Consultas docentes y coordinación pendiente

Las siguientes consultas no se resuelven inventando reglas; se puede preparar código/tipos/pantallas con esta base y datos de prueba mientras Vicente Rojas coordina respuestas. Antes de habilitar una votación real deben estar resueltas las reglas de población/identidad/período; antes de publicar resultados, su metodología y autorización.

| Referencia | Consulta pendiente | A quién consultar / módulo afectado |
| --- | --- | --- |
| DP-A01 | Ratificar un solo proyecto y un voto total por persona habilitada/evento. No cambiarlo por voto a cada proyecto. | Profesores, vía Vicente Rojas y Álvaro; voto/confirmación. |
| DP-B01, DP-B02 | Quién está habilitado; participación de otras carreras y alcance, sin exigir coincidencia de ramo con proyecto. | Profesores; Vicente Bustamante/Álvaro/Eidan; habilitación. |
| DP-B03 | Si la declaración de carrera/ramo cursado basta o requiere validación manual y evidencia permitida. | Profesores; Vicente Bustamante/Eidan; perfil. |
| DP-B04 | Método de alta/verificación estudiantil y prevención de múltiples cuentas de una misma persona. | Profesores; Samuel/Vicente Bustamante; identidad y voto. UNIQUE por cuenta no resuelve esta identidad por sí solo. |
| DP-B05 | Qué emprendedores/clientes participan y quién autoriza su habilitación. | Profesores/organización; Samuel/Vicente Bustamante; alta administrativa. |
| DP-B06, DP-B07 | Solicitante, 8 de noviembre de 2026: cada voto vale uno y no hay desempate. Quedan por coordinar responsables, momento y público de publicación. | Profesores; Álvaro/David/Vicente Rojas; resultados. |
| DP-B08 | Apertura/cierre, zona horaria, posibles extensiones y operación al límite. | Profesores/organización; Bastián/Álvaro/Vicente Rojas; eventos/voto. |
| DP-B09 | Posible integración universitaria en otra fase, permisos y datos. | Profesores/responsables institucionales; Samuel/Vicente Rojas. Fuera del MVP y sin dependencia actual. |

**Coordinación técnica durante implementación:** Samuel/Franccesco ajustan identificador de acceso, duración/intentos de sesión, CSRF y canal de recuperación; Vicente Bustamante/Eidan/Bastián coordinan IDs, semestre y catálogo; Álvaro/Bastián/Samuel coordinan transacción/bloqueos/retención; Bastián/Marianela acuerdan límites de imágenes y contenido autorizado. La organización valida imágenes/enlaces, datos privados, fechas/stands y aprobación de contenidos con Vicente Rojas. No crear endpoints alternativos ni renombrar campos unilateralmente; registrar cambios en este documento.

## 12. Responsables, mantenimiento e incorporación

| Responsable | Tareas relacionadas | Entrega / consumidor principal |
| --- | --- | --- |
| Marianela Pareja | KAN-5; KAN-16/17 después | Este contrato; posteriormente portada y fichas. Esta entrega no implementa KAN-16/17/39. |
| Samuel | KAN-7/10 | Cuenta estable, roles, sesión/CSRF, expiración y recuperación; consumen perfil, voto y cliente. |
| Vicente Bustamante | KAN-11/12/24 | Gestión/habilitación, perfil y corrección auditada; consumen selector y motor de voto. |
| Eidan Huiscan | KAN-9/27/28 | Catálogo contrastado y pruebas API/recorrido; coordinación con todos los autores. |
| Bastián Zamora | KAN-8/13/14 | Eventos, proyectos, galerías/noticias/stands, Admin y API pública; consumen Marianela, Franccesco y Álvaro. |
| Álvaro Farfán | KAN-19/20/22 | Voto transaccional, participación, apertura/cierre y resultados; consume David. |
| Franccesco Castillo | KAN-15/18 | Navegación, cliente, acceso, selector y estado común; consumen Marianela y David. |
| David Ovando | KAN-21/23 | Confirmación, consulta ante incertidumbre y resultados; integra con Franccesco/Álvaro. |
| Vicente Rojas | KAN-4 y coordinación técnica | Reglas con docentes, contenido aprobado y turnos de publicación. |
| Jose Luis Moris | Operación/despliegue del equipo | Confirma eventual publicación y despliegue; esta tarea no opera el VPS. |

Este archivo es la referencia compartible de integración desde v1.0; los seis documentos privados quedan como antecedentes sin cambios y no se requieren para usarlo. Cada modificación identifica motivo, autor/consumidor afectado, campos/rutas/CI cambiados y versión/fecha. Mantener respuestas compatibles o coordinar explícitamente el cambio con frontend/backend antes de integrarlo; no exigir aprobación individual de todos para cada corrección.

| Versión | Fecha | Cambio |
| --- | --- | --- |
| 1.0 | 2026-11-04 | Consolidación inicial para el equipo: MVP, contratos, ejemplos, pantallas, CI, reglas pendientes y responsables. |
| 1.1 | 2026-11-07 | `/api/health/` consulta PostgreSQL (503 si no responde) y agrega `checks`, `database_ms`, `commit`, `started_at` y `time`. Cambio compatible: `status` se mantiene. Autor: Jose Luis Moris (KAN-25). |

**Incorporación futura a main:** archivo listo para revisión documental e integración según el procedimiento del equipo. Revisar solo docs/KAN-5.md, coordinar con Vicente Rojas el tratamiento de la rama actual y el turno; un push a main puede activar despliegue. No incluir documentacion_local/. Esta entrega no cambia de rama, prepara índice, crea commits, hace push ni publica en servicios externos. La incorporación documental no requiere implementar todas las API ni obtener unanimidad previa; las reglas docentes y la validación funcional siguen abiertas explícitamente.

### Aclaración del solicitante — 8 de noviembre de 2026

Todos los votos tienen el mismo valor: un voto suma uno. No se aplica desempate; los proyectos con el mismo total muestran la misma cantidad de votos. La interfaz presenta proyecto y votos. Para conservar el contrato, `weighted_score` coincide con `vote_count` y `rank` conserva posiciones compartidas para totales positivos; es nulo con cero votos. No se habilita publicación automática: se conserva la autorización explícita del administrador del evento. Los votos históricos con tipo desconocido también suman uno.
