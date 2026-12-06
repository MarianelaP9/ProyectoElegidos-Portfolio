# ProyectoElegidos — KAN-14 / UA-11

## Publicar API de convocatoria, catálogo, ficha y noticias

- **Responsable** Bastián Zamora
- **Estado** API y pantallas públicas integradas y verificadas en local. Cambios preparados para revisión y turno de publicación.
- **Dependencias** [KAN-5](KAN-5.md) y [KAN-8](KAN-8.md).

### Contrato implementado

| API | Método | Ruta | Resultado |
| --- | --- | --- | --- |
| API-12 | GET | `/api/events/` | Eventos publicados con paginación. |
| API-13 | GET | `/api/events/{event_id}/` | Datos del evento y estado de la ventana de votación. |
| API-14 | GET | `/api/events/{event_id}/projects/` | Catálogo paginado. Admite `search`, `career_id`, `course_id` e `is_eligible`. |
| API-15 | GET | `/api/events/{event_id}/projects/{project_id}/` | Ficha con galería, stand opcional y enlaces autorizados. |
| API-16 | GET | `/api/events/{event_id}/projects/{project_id}/images/` | Galería pública paginada y ordenada. |
| API-17 | GET | `/api/events/{event_id}/news/` | Noticias publicadas cuya fecha ya llegó. Incluye título y `published_at`. |
| API-18 | GET | `/api/events/{event_id}/stands/` | Stands de proyectos públicos. Admite `project_id`. |

### Respuestas, filtros y privacidad

- Las listas usan `count`, `next`, `previous` y `results`. La primera página vacía devuelve `200`. Una página posterior inexistente devuelve `404 PAGE_NOT_FOUND`.
- Los borradores, contenidos ocultos y proyectos consultados desde otro evento devuelven `404 NOT_FOUND`, igual que un recurso inexistente. Los listados públicos excluyen el material privado.
- La búsqueda coincide con el título o el resumen sin distinguir mayúsculas según la base de datos. Carrera y ramo son los filtros académicos definidos en KAN-5. La categoría queda pendiente de definir en el contrato.
- Cuando falta un enlace autorizado, la ficha devuelve `links: []` y muestra «Enlace no disponible». Los enlaces se etiquetan como **Real** o **Demo**. Las URLs de imagen son relativas al origen de la API.
- El JSON público excluye el editor interno, los enlaces sin autorización y los conteos reservados. El acceso directo a las imágenes verifica publicación y autorización según [KAN-13](KAN-13.md).

### Integración con React

| Ruta pública | Comportamiento |
| --- | --- |
| `/` | Portada con las convocatorias publicadas y enlaces a cada evento. |
| `/catalogo` | Permite elegir una convocatoria. Con un único evento publicado, abre su catálogo directamente. |
| `/eventos/:eventId` | Convocatoria con lugar, ventana de votación en la zona del evento, noticias y acceso al catálogo. |
| `/eventos/:eventId/proyectos` | Catálogo paginado con búsqueda por título o resumen y filtro de elegibilidad. |
| `/eventos/:eventId/proyectos/:id` | Ficha con galería accesible, integrantes, stand y enlaces autorizados. Al volver desde una tarjeta se recuperan los filtros del catálogo. |
| `/ficha/:id` | Entrada anterior. Con `?evento=<event_id>` redirige a la ficha actual. Sin el evento, dirige al catálogo mediante un enlace. |

La búsqueda y la paginación se reflejan en la URL. `career_id` y `course_id` se pueden aplicar y quitar mediante la URL del catálogo. La interfaz muestra los filtros académicos activos, porque el contrato público actual solo entrega identificadores y los listados académicos requieren sesión. Los estados de carga, vacío, contenido no disponible y error se muestran por separado. Si falla la consulta de noticias, se conserva la convocatoria y se puede reintentar la consulta.

El cliente centralizado y el enrutador de [KAN-15](KAN-15.md) usan el [ejemplo E03 de KAN-5](KAN-5.md#e03--evento-catálogo-y-ficha). Las pantallas públicas consumen la galería y el stand incluidos en API-15.

### Verificación de cierre

La [suite local](KAN-8.md#verificación-de-cierre) comprobó la paginación, la búsqueda y los filtros, la exclusión de borradores y fichas ocultas o de otro evento, el orden de la galería, el etiquetado de enlaces demo y la selección de noticias por fecha de publicación.

Desde `frontend`, finalizaron correctamente `npm.cmd ci`, `npm.cmd run lint` y `npm.cmd run build`. Se recorrió la compilación de Vite contra Django local con una base temporal y contenido ficticio. En Edge se verificaron portada, convocatoria, catálogo, búsqueda, filtros, paginación, ficha, imágenes, noticias, enlaces directos, estados vacíos, `404` y reintentos. La ficha se comprobó a 390 × 844 y 1440 × 900 píxeles sin desplazamiento horizontal.

### Turno de publicación

1. Revisar el diff de frontend, backend, migración, volumen de medios y documentación. La base de trabajo y el `main` remoto coincidían en `19c1985` durante la revisión. Volver a comparar con `main` cuando corresponda el turno.
2. Incluir frontend y backend en el mismo turno, ya que las pantallas dependen de las rutas nuevas y de `0003_contenidos`. Repetir compilación y pruebas locales si se incorpora otro cambio a la base.
3. Con Jose Luis, comprobar la portada, una ruta de ficha abierta directamente, los endpoints públicos, el Admin y una imagen después de reconstruir el contenedor. La persistencia y el proxy de la VPS quedan pendientes de esa comprobación.
4. Mantener [KAN-36](KAN-36.md) pendiente hasta disponer del contenido autorizado del Stand 03 y del entorno de KAN-25.
