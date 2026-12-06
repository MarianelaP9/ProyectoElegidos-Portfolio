# ProyectoElegidos — KAN-13 / UA-10

## Habilitar administración de contenidos y carga segura de imágenes

- **Responsable** Bastián Zamora
- **Estado** Implementado y probado en el entorno local. Persistencia en VPS e integración con votos pendientes de comprobar.
- **Dependencia** [KAN-8](KAN-8.md).

### Alcance

Django Admin permite administrar eventos, fichas, galería, enlaces, stands y noticias. La ficha se guarda como borrador y se puede previsualizar desde el Admin. La publicación y la elegibilidad se gestionan por separado.

### Permisos y flujo de carga

1. Con una cuenta administradora, selecciona o crea el período académico y el evento. Abre **Proyectos** y crea la ficha en **Borrador**. Para una carga individual, asigna la cuenta activa de la persona en **Editor**.
2. Habilita `is_staff` y asigna `core.view_proyecto` y `core.change_proyecto`, directamente o mediante un grupo. Conserva `is_superuser` desactivado y revisa los demás permisos de la cuenta. La carga acompañada por un administrador también está prevista.
3. El editor puede guardar cambios de su borrador y cargar sus imágenes, stand y enlaces. **Previsualizar ficha guardada** abre una vista privada con el material pendiente de autorización. Una vez publicada la ficha, el editor conserva la lectura y las modificaciones pasan a un operador autorizado.
4. Un superusuario o un operador con `core.publicar_proyecto` y los permisos de proyecto correspondientes revisa el texto, aprueba imágenes y enlaces y cambia el estado a **Publicado**. **Es elegible** se ajusta por separado. Usa **Oculto** para retirar una ficha de circulación conservando el registro.

Las fechas se ingresan en UTC en el Admin. La previsualización presenta el horario del stand en la zona del evento.

### Validación y almacenamiento de imágenes

- Se comprueba el formato real del archivo. Se aceptan JPEG, PNG y WebP estáticos de hasta 5 MiB y 4000 píxeles por lado.
- El servidor recodifica el archivo, descarta metadatos y genera un nombre de almacenamiento. La galería exige texto alternativo. Si un editor cambia una imagen o enlace, vuelve a quedar pendiente de autorización.
- Omitir o anonimizar el material privado visible en la imagen o el texto antes de cargarlo.
- En desarrollo, las imágenes se guardan en `backend/media-privada`. En producción se configuró el volumen `contenidos_privados`, montado en `/app/media-privada`. Las descargas públicas pasan por `/api/content/images/` y verifican publicación y autorización. Las imágenes de la previsualización requieren acceso al Admin y permiso sobre la ficha.

### Verificación de cierre

En la [suite local documentada en KAN-8](KAN-8.md#verificación-de-cierre) se comprobó que el administrador puede publicar una ficha con galería, que el editor puede cargar y previsualizar su borrador y que quedan restringidos el acceso a fichas ajenas, cuentas y habilitaciones. Los archivos con formato falso o tamaño excesivo se rechazaron con un mensaje. También se verificó el saneamiento de archivos y la pérdida de acceso público a sus imágenes al ocultar el contenido.

El recorrido local de [KAN-14](KAN-14.md) comprobó que la compilación de React carga una imagen autorizada de la galería a través de `/api/content/images/` y excluye la imagen sin autorización.

### Pendientes

- Con Jose Luis, comprobar en la VPS que el backend escriba en el volumen, que el proxy enrute tanto la vista pública como el Admin y que una imagen permanezca accesible después de reconstruir el contenedor. Incluir el volumen en los respaldos junto con PostgreSQL.
- Con Álvaro, verificar que un cambio de elegibilidad conserve los votos históricos una vez integrado el módulo de votación. La operación actual actualiza el mismo proyecto.
- El procedimiento para entregar la ficha real está en [KAN-36](KAN-36.md).
