# KAN-22 / UA-19 — Calendario, conteos privados y publicación de resultados

Implementación sobre [KAN-19](KAN-19.md) y [KAN-20](KAN-20.md), siguiendo los permisos, privacidad y contrato `Results` de [KAN-5](KAN-5.md).

## Regla confirmada

El solicitante aclaró el 8 de noviembre de 2026: **todos los votos valen uno y no hay desempate**. Los proyectos empatados aparecen con la misma cantidad de votos. La aclaración queda registrada también en [KAN-4](KAN-4.md), sin atribuirle una aprobación docente no documentada.

La regla es fija. No hay configuración de pesos por rol, fórmula ni mecanismo de desempate. Los conteos por tipo de votante son informativos y privados; no alteran el total ni el orden por cantidad de votos.

## Operación en Django Admin

1. Aplicar `python backend/manage.py migrate`. La migración `0007_administracion_resultados_evento` introduce administración, auditoría y tipo de votante; `0008_votos_iguales_sin_desempate` retira las opciones anteriores de ponderación y desempate. Conserva eventos, votos, asignaciones, publicación y registros de auditoría.
2. En **Eventos**, configurar apertura y cierre en UTC. Se conserva la presentación pública en la zona IANA del evento, por defecto `America/Santiago`, y la ventana `[apertura, cierre)`.
3. Un superusuario asigna **Administradores resultados** al evento. Un operador no puede agregarse a sí mismo por editar un evento.
4. Para consultar conteos privados, la cuenta debe estar activa, tener `is_staff`, `core.ver_resultados_evento` y estar asignada al evento. Con `core.view_evento` puede acceder desde la lista de eventos. El superusuario tiene acceso a todos.
5. **Consultar conteos privados** abre `/admin/core/evento/<id>/conteos/`. Incluye proyectos con cero votos u ocultos y columnas por tipo, tipo desconocido y total. No muestra votantes ni elecciones individuales.
6. Para activar **Resultados publicados**, el operador necesita además `core.change_evento`, `core.publicar_resultados_evento` y la asignación al evento. Sin ese permiso, la publicación es de solo lectura; puede gestionar el calendario si tiene permiso de editar eventos.
7. Publicar exige evento publicado y votación cerrada. Cerrar no publica automáticamente. Para reabrir hay que retirar la publicación, lo que puede hacerse en el mismo guardado.

El permiso `view_event_results` en `/api/me/` orienta a la interfaz cuando la cuenta tiene permisos y alguna asignación. Cada consulta vuelve a comprobar el alcance del evento solicitado.

## Cálculo y conservación

El cálculo realiza dos consultas: proyectos y agregación SQL por proyecto/tipo. Solo incorpora votos cuyo evento coincide con el del proyecto. No consulta cuentas ni carga votos individuales en Python. Cada registro válido suma exactamente uno, con independencia de rol, habilitación actual o tipo histórico conocido/desconocido.

Los votos nuevos conservan `tipo_votante` al emitirse. Cambiar después el rol o perfil no reclasifica los conteos informativos. Los votos anteriores sin tipo verificable permanecen como **tipo desconocido** y se incluyen normalmente en el total y en la publicación; no requieren una reclasificación ficticia.

Los proyectos ocultos conservan sus votos en el conteo administrativo. Los cambios posteriores de elegibilidad o fechas no eliminan votos. Si existen votos asociados a proyectos sin publicar o a otro evento, la publicación se bloquea hasta revisar los datos; no se entrega un resultado público parcial.

Los resultados se ordenan por votos descendentes. El título y UUID solo estabilizan la presentación de filas empatadas; no rompen el empate. La pantalla pública muestra **Proyecto** y **Votos**, sin puntajes alternativos, puestos distintos para un empate ni un ganador impuesto.

## API

`GET /api/events/<event_id>/results/` conserva el contrato de KAN-5:

- Evento inexistente o sin publicar: `404 NOT_FOUND`.
- Resultados privados: anónimo `401 AUTH_REQUIRED`; autenticado sin autorización por evento `403 RESULTS_PRIVATE`; administrador autorizado `200`.
- Resultados publicados y consistentes: lectura pública `200`.
- Publicación marcada pero datos inconsistentes: `409 RESULTS_NOT_READY`.
- Query o cuerpo extra: `400 INVALID_REQUEST`; método incorrecto: `405 METHOD_NOT_ALLOWED`.
- Fallos internos o de base de datos: JSON genérico `500 INTERNAL_ERROR` / `503 SERVICE_UNAVAILABLE`.

La respuesta incluye `event_id`, `results_visibility`, `calculated_at`, `methodology` y `results`. Cada fila contiene `project_id`, `title`, `vote_count`, `weighted_score` y `rank`. Por compatibilidad, `weighted_score` es un entero idéntico a `vote_count`; `rank` comparte posición para totales positivos iguales (`1, 1, 3`) y es nulo con cero votos. La interfaz muestra únicamente los conteos. `methodology` informa que cada voto vale uno y que no hay desempate.

No se incluyen cuentas, correos, claves idempotentes, recibos ni votos individuales. Los recuentos por tipo quedan en la administración. Las respuestas no se cachean y la pantalla cancela consultas anteriores al cambiar de evento.

## Auditoría y concurrencia

`RegistroCambioEvento` guarda evento, actor, fecha y valores anteriores/nuevos de apertura, cierre, zona, publicación del evento y publicación de resultados. Los cambios de administradores asignados también se auditan. Los registros históricos sobre los pesos anteriores se conservan como evidencia de las operaciones anteriores a la aclaración.

Configuración y auditoría se guardan juntas: si falla la auditoría, se revierte el cambio. El formulario Admin engloba también las asignaciones. No se generan registros vacíos. La auditoría es de solo lectura en Admin; con `core.view_registrocambioevento`, los operadores ven solo la de sus eventos asignados.

El calendario, la publicación y las consultas agregadas bloquean la fila del evento y se coordinan con el motor de voto. La cuenta usa `FOR NO KEY UPDATE` en PostgreSQL para serializar votos y cambios de rol/actividad sin bloquear las referencias por clave foránea de auditoría. Se comprueba el cierre concurrente mientras la misma cuenta administradora intenta votar.

El SQL directo o los scripts privilegiados no sustituyen al servicio auditado.

## Verificación

`backend/core/tests_resultados.py` comprueba igualdad entre tipos de votantes, empates, proyectos con cero votos, publicación de votos con tipo desconocido, permisos, privacidad, calendario, auditoría y concurrencia. Las pruebas de migración verifican tanto la actualización desde `0006` como la retirada de pesos desde `0007`, preservando votos y auditorías. También se ejecuta la suite de KAN-19/KAN-20 y la validación del frontend.

La migración y la publicación real en VPS corresponden al flujo de despliegue del proyecto.

Verificación local del 8 de noviembre de 2026: **130 pruebas aprobadas en PostgreSQL 17, sin omisiones**. Pasaron los controles de Django, `makemigrations --check --dry-run`, `git diff --check`, `npm run lint` y `npm run build`.
