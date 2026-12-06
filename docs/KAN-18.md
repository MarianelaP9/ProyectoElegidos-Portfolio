# KAN-18 / UA-15 — Acceso y selección académica

## Flujo de acceso

- El formulario utiliza el `SessionProvider` y el cliente API existente para iniciar sesión.
- Después del acceso, estudiantes permanecen en la página para consultar o declarar su carrera y ramo. Cuentas externas mantienen la redirección existente y no consultan el perfil académico.
- La pantalla informa que no hay autorregistro y describe la recuperación manual de cuenta, sin ofrecer una ruta pública de recuperación automática.
- Los estados de sesión y de habilitación para votar se presentan por separado. La sesión iniciada no se presenta como habilitación para votar; esta última se evalúa por convocatoria.

## Perfil académico

- La lógica de carga y confirmación está en `frontend/src/academic/useAcademicProfile.ts`; la interfaz está en `frontend/src/components/AcademicProfileSelector.tsx`.
- Para determinar el período, se consulta el listado de eventos públicos y se usa el único evento con votación abierta; si no hay exactamente uno, se usa el primer evento de la lista.
- El catálogo se obtiene desde `GET /api/careers/` y `GET /api/courses/?career_id=...&academic_term_id=...`. Cambiar la carrera borra la selección de ramo y vuelve a cargar sus opciones válidas.
- El estudiante confirma con `PUT /api/me/academic-profiles/<academic_term_id>/`, enviando únicamente `career_id` y `course_id`. Una selección confirmada se muestra como solo lectura.
- La interfaz identifica el ramo como declarado: no acredita matrícula ni habilita por sí solo el voto.

## Incidencia: catálogo de ramos no carga

En `frontend/src/academic/useAcademicProfile.ts`, `selectCareer` llama a `apiClient.listCourses` con la carrera y el período académico seleccionados. El cliente construye la consulta con `career_id`, `academic_term_id` y `page_size`, que son los parámetros requeridos por el contrato de `GET /api/courses/`.

El mensaje **«La consulta contiene parámetros no permitidos.»** no indica que falten ramos ni que la carrera esté mal asociada. La causa está en `backend/core/vistas_academicas.py`: `ramos` valida correctamente `career_id` y `academic_term_id`, pero luego pasa la consulta completa a `_pagina`, que solo permite `page` y `page_size`. Al recibir los filtros obligatorios, `_pagina` rechaza la petición y la interfaz no recibe opciones para mostrar.

La corrección debe hacerse en el backend para que la paginación de ramos permita esos filtros ya validados o reciba una consulta sin ellos. No se recomienda alterar `useAcademicProfile.ts` para omitir parámetros requeridos ni sustituir permanentemente la respuesta por datos simulados; eso ocultaría el defecto y no comprobaría el catálogo real. Una vez corregido el endpoint, verificar que cambiar de carrera cargue los ramos asociados y limpie la selección anterior.

Los controles tienen etiquetas visibles, foco de teclado y errores anunciados mediante `role="alert"`. Verificación: `npm run build`, `npm run lint` y `git diff --check`.
