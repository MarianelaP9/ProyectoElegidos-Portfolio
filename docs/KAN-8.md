# ProyectoElegidos — KAN-8 / UA-05

## Crear modelo de evento, proyectos, galería y noticias

- **Responsable** Bastián Zamora
- **Estado** Implementado y validado en PostgreSQL local.
- **Dependencias** [KAN-5](KAN-5.md) y [KAN-6](KAN-6.md).
- **Base revisada** `19c1985` en `main`, también comprobada en GitHub.

### Alcance y estructura

| Modelo | Datos y relaciones |
| --- | --- |
| `Evento` | Período académico, título, descripción, lugar opcional, publicación, apertura y cierre de votación y zona horaria IANA. |
| `Proyecto` | Evento, título, resumen, descripción, integrantes autorizados y editor interno. Carrera y ramo son opcionales. |
| `ImagenProyecto` | Archivo, texto alternativo, posición y autorización de publicación. La galería se ordena por posición e ID. |
| `EnlaceProyecto` | Enlace `real` o `demo` con etiqueta y autorización. Una ficha puede tener cero o más enlaces. |
| `Stand` | Registro opcional por proyecto, con nombre y ubicación. Los horarios de inicio y fin son opcionales en conjunto. |
| `Noticia` | Evento, título, cuerpo, publicación, fecha e imagen opcional con autorización. |

### Reglas del modelo

- El estado de publicación (`draft`, `published`, `hidden`) y la elegibilidad se guardan por separado.
- La ventana de votación usa el reloj del backend. Incluye la apertura y excluye el cierre. PostgreSQL impide guardar un cierre anterior o igual a la apertura y horarios incompletos o invertidos en un stand.
- Cuando se informa un ramo, debe corresponder al período del evento y a la carrera si también se informa.
- La API usa una lista explícita de campos públicos. Los datos internos del editor, el material sin autorización y los conteos privados quedan fuera de la ficha pública. Ver [KAN-14](KAN-14.md).

### Migración e integración

La migración [`0003_contenidos`](../backend/core/migrations/0003_contenidos.py) agrega tablas y restricciones sobre la base de `0002`. `Evento.id` y `Proyecto.id` son UUID que la API devuelve como strings. Las habilitaciones nuevas pueden guardar `str(evento.pk)` en `HabilitacionVotoEvento.evento_id`. Los registros de habilitación preexistentes se conservan. Si se cargaron IDs provisionales, acordar su correspondencia con los eventos reales antes de habilitar la votación.

La edición administrativa de una ficha existente conserva el evento y actualiza la elegibilidad sobre el mismo proyecto. Con el módulo de votos integrado, queda por verificar la conservación de votos históricos y coordinar con Álvaro el bloqueo de filas de evento y proyecto. Ver [KAN-13](KAN-13.md).

### Verificación de cierre

Comandos para repetir la comprobación desde la raíz, con el entorno virtual y una base local o aislada según [KAN-6](KAN-6.md).

```powershell
$elegidosPython = '.\backend\.venv\Scripts\python.exe'
& $elegidosPython -m pip install -r backend\requirements.txt
& $elegidosPython backend\manage.py check
& $elegidosPython backend\manage.py makemigrations --check --dry-run
& $elegidosPython backend\manage.py migrate --noinput
& $elegidosPython backend\manage.py test core
```

| Comprobación del 6 de noviembre de 2026 | Resultado |
| --- | --- |
| PostgreSQL 18.6 temporal | Migración limpia y actualización desde `0002` verificadas. Se conservó una habilitación creada antes de migrar. Pasaron las 44 pruebas de `core`. |
| SQLite en memoria | Pasaron 43 pruebas. Se omitió la prueba de concurrencia que requiere PostgreSQL. |
| Comprobaciones de entorno | `manage.py check`, `makemigrations --check --dry-run`, `collectstatic` y `pip check` completados. |

La prueba previa de concurrencia de autenticación quedó aislada en `TransactionTestCase` para evitar que los registros escritos por los hilos afecten otros casos de PostgreSQL.

La integración local con el frontend consumió estos modelos a través de la API pública. Las comprobaciones para publicar conjuntamente la migración, el backend y el frontend están en [KAN-14](KAN-14.md#turno-de-publicación).
