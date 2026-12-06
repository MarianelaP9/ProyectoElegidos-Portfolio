# Guía de navegación de la Muestra de Proyectos

Esta guía explica cómo se recorre la aplicación, qué hace cada pantalla y qué ocurre detrás de cada acción. Está escrita para que cualquier persona —visitante, estudiante con cuenta, o quien administra el evento— entienda el recorrido completo.

La aplicación es la plataforma pública de la **Muestra de Proyectos de Ingeniería Civil Informática**. Sirve para publicar convocatorias, noticias, fichas de proyectos y, cuando el equipo organizador lo habilita, para votar y mostrar resultados.

Hay dos lugares distintos:

| Lugar | Dirección típica | Quién lo usa |
| --- | --- | --- |
| Sitio público | La raíz del sitio, por ejemplo `http://localhost:5173` en desarrollo | Cualquier persona, con o sin cuenta |
| Administración | `/admin/` en el servidor Django, por ejemplo `http://localhost:8000/admin/` | El equipo que crea cuentas, publica contenido y cierra la votación |

El sitio público y la administración no comparten menú. Entrar al sitio no abre el panel de administración.

---

## 1. Quién usa la aplicación

Hay cuatro papeles. El papel lo asigna un administrador al crear la cuenta. Nadie se registra solo.

| Papel | Qué hace en el sitio |
| --- | --- |
| Visitante | Ve portada, noticias, agenda, catálogo y fichas. No vota. |
| Estudiante (`student`) | Inicia sesión y declara carrera y ramo. Esa declaración queda bloqueada. Votar exige, además, que un administrador lo habilite en esa convocatoria y que la ventana de votación esté abierta. |
| Emprendedor (`entrepreneur`) o cliente (`client`) | Inicia sesión. No declara carrera ni ramo. Votar exige la misma habilitación por convocatoria y la misma ventana abierta. |
| Equipo administrador (`is_staff`) | Trabaja en `/admin/`. Crea cuentas, publica eventos, proyectos y noticias, habilita votantes y publica resultados. Una cuenta de staff también puede entrar al sitio público con el botón **Acceder**. |

Iniciar sesión no abre la votación y no hace elegible a la cuenta. Son tres condiciones separadas: sesión, habilitación de esa cuenta en ese evento, y ventana de votación abierta.

---

## 2. Mapa de direcciones del sitio público

Todas estas pantallas comparten el mismo marco (barra lateral, barra superior y pie).

| Dirección | Pantalla | Qué muestra |
| --- | --- | --- |
| `/` | Inicio | Presentación, noticias, agenda, adelanto de proyectos y bloque de participación |
| `/catalogo` | Índice de convocatorias | Lista de eventos publicados. Si hay uno solo, salta directo a su catálogo |
| `/eventos/{id}` | Convocatoria | Título, descripción, lugar, estado y fechas de votación, noticias del evento |
| `/eventos/{id}/proyectos` | Catálogo | Búsqueda, filtro de elegibilidad y tarjetas de proyectos de ese evento |
| `/eventos/{id}/proyectos/{id}` | Ficha del proyecto | Descripción, integrantes, galería, stand y enlaces |
| `/eventos/{id}/resultados` | Resultados | Tabla de puntajes, solo si los resultados ya se publicaron |
| `/acceso` | Acceso | Formulario de ingreso o, si ya hay sesión de estudiante, la declaración académica |
| `/ficha/{id}` | Ficha antigua | Redirige a la ficha real si la dirección trae `?evento={id}`. Si no, pide abrir el proyecto desde el catálogo |
| Cualquier otra ruta | No encontrada | Mensaje 404 y enlace para volver al inicio |

`{id}` es el identificador del evento o del proyecto. Se copia de la dirección que abre el sitio al hacer clic en una convocatoria o en una ficha. No hace falta escribirlo a mano.

Los ítems **Noticias**, **Agenda** y **Votación** del menú no son páginas propias. Son anclas de la portada: `/#noticias`, `/#agenda` y `/#votacion`. Si estás en otra pantalla y pulsas uno de ellos, el sitio vuelve al inicio y baja hasta esa sección.

---

## 3. El marco que se ve en todas las pantallas

Al abrir el sitio aparece siempre la misma estructura.

### Barra lateral (escritorio)

De arriba hacia abajo:

1. **Logo académico neutral** y el título **Muestra de Proyectos**. Llevan al inicio.
2. El texto **Ingeniería Civil Informática · Exhibición académica**. Es una leyenda, no un enlace.
3. Menú principal:
   - **Inicio** → `/`. Queda marcado cuando estás en la portada.
   - **Proyectos** → `/catalogo`. Queda marcado en el catálogo, en una convocatoria, en una ficha y en resultados, porque todas esas rutas empiezan por `/catalogo`, `/eventos/` o `/ficha/`.
   - **Noticias** → sección de noticias de la portada.
   - **Agenda** → tarjeta de agenda de la portada.
   - **Votación** → bloque de participación de la portada.
4. **Accesos rápidos**:
   - **¿Cómo participar?** baja al bloque de votación de la portada.
   - **Ver catálogo** abre `/catalogo`.
5. El texto **Plataforma académica de proyectos**. Es una leyenda.

En la parte superior de la página hay un enlace **Saltar al contenido** para ir directo al cuerpo, pensado para teclado y lectores de pantalla.

### Barra superior

Repite el menú principal y, a la derecha, el botón **Acceder**. Ese botón siempre lleva a `/acceso`. No cambia de texto cuando ya hay una sesión iniciada: sigue diciendo **Acceder**.

Encima del contenido, y solo en dos casos, aparece un aviso de sesión:

- Mientras el sitio comprueba si hay sesión: **Comprobando sesión…**
- Si esa comprobación falla: el mensaje de error y un botón **Reintentar**.

Si no hay sesión, o si la sesión es válida, ese aviso no se muestra.

### Pie

Repite el nombre de la muestra y un enlace al apartado de participación de la muestra, que se abre en otra pestaña. El pie aclara que es un proyecto académico y que no implica aval oficial de la institución.

Mientras cambias de pantalla, el marco muestra **Cargando contenido** hasta que la página nueva tiene sus datos.

---

## 4. Recorrido de un visitante, paso a paso

No hace falta cuenta para este recorrido. Todo lo que se ve aquí ya fue publicado por el equipo administrador. Los borradores y el material sin autorizar no aparecen.

### Paso 1. Abrir el inicio

Dirección: `/`

La portada se arma en este orden.

**Cabecera de presentación**

- Un texto de bienvenida de la muestra.
- **Ver proyectos**. Si ya hay una convocatoria publicada, abre el catálogo de esa convocatoria. Si hay varias, abre el catálogo de la primera de la lista (la de apertura de votación más reciente). Si no hay ninguna, abre `/catalogo`.
- **Conocer la votación**. Baja al bloque final de la misma portada. No abre un formulario de voto.

**Aviso de la API**

Si el servidor no responde, la portada sigue visible y muestra: *No pudimos consultar los contenidos del evento. La portada permanece disponible*, con un botón **Reintentar**. En ese estado, noticias y proyectos se ven como tarjetas de espera, no como fichas reales.

**Selector de convocatoria**

Aparece solo cuando hay más de un evento publicado. El desplegable **Convocatoria que deseas explorar** cambia las noticias, la agenda y el adelanto de proyectos. El enlace **Ver todas las convocatorias** abre `/catalogo`.

Si hay un solo evento, no hay desplegable: la portada usa ese evento.

Si no hay eventos, la agenda dice que la información está por confirmar y las secciones de noticias y proyectos muestran tarjetas de espera.

**Noticias** (`#noticias`)

Muestra hasta 3 noticias publicadas del evento elegido, de la más reciente a la más antigua. Cada tarjeta trae imagen (o un recuadro de reserva si no hay imagen autorizada), la etiqueta **Noticia**, el título, la fecha en la zona horaria del evento y un extracto del texto.

- **Ver noticia** abre un cuadro sobre la página con el texto completo. Se cierra con la **×**, con la tecla Escape, o pulsando fuera del cuadro.
- **Ver convocatoria** abre la página del evento, donde está la lista completa de noticias.

Si las noticias fallan, las tarjetas de espera quedan en pantalla y aparece **Volver a consultar noticias**.

**Agenda** (`#agenda`)

Tarjeta del evento elegido:

| Dato | De dónde sale |
| --- | --- |
| Título y descripción | Los publicados en la convocatoria |
| Lugar informado | El lugar del evento, o *Lugar por confirmar* |
| Fecha de la muestra | Siempre *Por confirmar*. El sitio no tiene un campo separado de fecha del evento presencial |
| Horario de asistencia | Siempre *Por confirmar*, por la misma razón |
| Estado de votación | **Programada**, **Abierta** o **Cerrada** |
| Inicio y cierre de votación | Fechas reales, mostradas en la zona horaria del evento (por defecto `America/Santiago`) |

Una nota bajo la tarjeta aclara que las fechas de votación no son el horario de asistencia. **Ver detalles de la convocatoria** abre `/eventos/{id}`.

**Explora proyectos** (`#proyectos`)

Muestra hasta 3 proyectos publicados. Cada tarjeta tiene portada, título, resumen y una etiqueta:

- **Elegible para votación** si el proyecto puede recibir votos.
- **Proyecto publicado** si está visible pero no recibe votos.

El título y la flecha abren la ficha. **Ver todos los proyectos** abre el catálogo de esa convocatoria. Si la consulta falla, aparece **Volver a consultar proyectos**.

**Participación** (`#votacion`)

Explica que la portada y las fichas son públicas, y que votar exige una cuenta habilitada y las condiciones de la convocatoria. **Acceder a mi cuenta** abre `/acceso`. El texto pequeño de al lado recuerda que entrar no garantiza que la votación esté abierta ni que la cuenta pueda votar.

### Paso 2. Ver las convocatorias

Dirección: `/catalogo`, también desde **Proyectos** o **Ver catálogo**.

- Si no hay eventos publicados, la pantalla lo dice y ofrece **Volver al inicio**.
- Si hay un solo evento publicado, el sitio no se queda en esta lista: redirige al catálogo de ese evento.
- Si hay varios, cada tarjeta muestra el título (enlace a la convocatoria), la descripción y el lugar, si existe. Al final, si hay más de 20, aparecen **Anterior** y **Siguiente**. El tamaño de página por defecto es 20.

### Paso 3. Abrir una convocatoria

Dirección: `/eventos/{id}`

Se llega desde la agenda (**Ver detalles de la convocatoria**), desde **Ver convocatoria** en noticias, o desde una tarjeta del índice.

Arriba está **← Volver a las convocatorias**, que vuelve al inicio.

La página muestra:

- Título y descripción.
- Una tarjeta con el estado de la votación en texto largo: **Votación programada**, **Votación abierta** o **Votación cerrada**.
- Lugar, si fue cargado.
- Apertura de votación, cierre de votación y zona horaria. Las horas se muestran en la zona del evento.
- **Ver proyectos**, que abre el catálogo de esta convocatoria.
- La sección **Noticias** con todas las noticias publicadas del evento, paginadas de 20 en 20. Cada noticia muestra imagen autorizada, fecha, título y cuerpo completo. Aquí el cuerpo se lee en la página; el cuadro emergente de noticia es solo el de la portada.

El estado de votación se calcula en el servidor, con su reloj, no con la hora del navegador:

- **Programada**: aún no llega la apertura. La apertura cuenta (es inclusiva).
- **Abierta**: ya abrió, todavía no cierra, y el evento está publicado.
- **Cerrada**: ya llegó el cierre (el cierre no cuenta: es exclusivo), o el evento dejó de estar publicado.

### Paso 4. Recorrer el catálogo

Dirección: `/eventos/{id}/proyectos`

**← Volver a la convocatoria** regresa a la página del evento.

El buscador tiene dos controles:

1. **Buscar proyecto**. Busca en el título y en el resumen. Al escribir, espera un momento y actualiza la lista sin recargar toda la página. También se puede pulsar **Buscar**. El texto admite hasta 100 caracteres. Una búsqueda nueva vuelve a la primera página.
2. **Participación en votación**.
   - **Todos los proyectos**
   - **Elegibles para votación**
   - **Sin votación**

   El cambio se aplica al momento.

Si llegaste con un filtro de carrera o de ramo en la dirección (`career_id` o `course_id`), el catálogo lo conserva, aunque la pantalla no tiene desplegables para elegirlos. En ese caso aparece **Quitar filtro de carrera** o **Quitar filtro de ramo**. **Limpiar filtros** vuelve al catálogo completo.

Cada tarjeta es un enlace a la ficha. Muestra la portada autorizada (o un recuadro **Proyecto académico** si no hay imagen), la etiqueta **Elegible para votación** o **Sin votación**, el título y el resumen.

Si no hay resultados:

- Sin filtros: *Aún no hay proyectos publicados*.
- Con filtros: *No hay proyectos con estos filtros*, y un enlace **Ver todos los proyectos**.

La paginación aparece cuando hay más de una página. Conserva la búsqueda y los filtros al pasar de página.

Al abrir una ficha, el sitio recuerda los filtros. **Volver al catálogo** desde la ficha restaura esa misma búsqueda.

### Paso 5. Leer una ficha

Dirección: `/eventos/{id}/proyectos/{id}`

La miga de pan es **Catálogo / nombre de la convocatoria / Ficha del proyecto**. **Catálogo** vuelve al índice de convocatorias. El nombre de la convocatoria abre la página del evento. **← Volver al catálogo** y **Volver a los proyectos** regresan al catálogo con los filtros que tenías.

La cabecera muestra el título, el resumen y una de estas etiquetas:

- **Elegible para votación**
- **Sin votación**

**Sobre el proyecto** muestra la descripción completa y, si fueron cargados, los **Integrantes**. Cada integrante es un nombre público escrito por el equipo editor, uno por línea. No es la cuenta con la que esa persona entra al sitio.

**Galería del proyecto** lista solo las imágenes autorizadas. Cada imagen es un botón:

- La abre en grande.
- Si hay varias, **Anterior** y **Siguiente**, o las flechas del teclado, cambian de imagen.
- Se cierra con **×**, con Escape, o pulsando el fondo.
- Si no hay imágenes autorizadas, la sección dice que el proyecto todavía no tiene imágenes publicadas.

**Visita el stand**, a la derecha, muestra el nombre del stand, la ubicación y, si ambos horarios fueron cargados, el inicio y el fin de la presentación. Si no hay stand, dice *No hay información de stand publicada*.

**Enlaces del proyecto** lista solo los enlaces autorizados. Cada uno se abre en otra pestaña.

- Tipo `demo`: la etiqueta dice **Demostración**.
- Tipo `real`: la etiqueta dice **Enlace real**.

Si no hay enlaces autorizados, dice *No hay enlaces públicos disponibles*.

La ficha pública no tiene botón para votar. El voto se explica en la sección 6.

### Paso 6. Llegar a una dirección que no existe

Si la ruta no está en el mapa, la pantalla dice **No encontramos esta página** y ofrece **Volver a la portada**.

Si la ruta es válida pero el evento, el proyecto o la noticia ya no están publicados, aparece **Contenido no disponible**, con **← Ir al catálogo**. Si el fallo es de red, la misma pantalla ofrece reintentar.

### La dirección antigua `/ficha/{id}`

Algunos enlaces viejos usan `/ficha/{id}`.

- Con `?evento={id}` el sitio redirige a la ficha actual de ese evento.
- Sin ese dato, la pantalla pide abrir el proyecto desde el catálogo.

---

## 5. Recorrido de una persona con cuenta

### Paso 1. Entrar

Desde **Acceder**, **Acceder a mi cuenta**, o la dirección `/acceso`.

Si el sitio todavía está comprobando la sesión, se ve **Comprobando tu sesión**.

El formulario pide:

- **Correo o identificador**. Se compara sin distinguir mayúsculas y sin espacios de más.
- **Contraseña**.

**Ingresar** envía esos dos datos. Mientras espera, el botón dice **Ingresando…**.

Qué puede pasar:

| Resultado | Qué ve la persona |
| --- | --- |
| Datos correctos y la cuenta es de estudiante | Se queda en **Acceso** y aparece el saludo con su nombre, más la declaración académica |
| Datos correctos y la cuenta no es de estudiante | Vuelve a la pantalla desde la que se le pidió entrar o, si entró directo, al inicio |
| Datos incorrectos, cuenta deshabilitada, o credencial temporal vencida | *Las credenciales no son válidas.* El sitio no dice cuál de esos casos fue |
| Demasiados intentos fallidos | *Demasiados intentos. Intente nuevamente más tarde.* |

El límite, salvo que el servidor esté configurado de otro modo, es de 10 intentos fallidos en 15 minutos para la misma combinación de identificador y dirección de red. El bloqueo dura 15 minutos.

Quien sea estudiante UA y todavía no tenga cuenta puede abrir **Inscripción estudiante** en `/inscripcion`; debe indicar nombre, correo, contraseña y ramo activo. La cuenta queda pendiente de validación manual para votar. Las personas invitadas las carga un operador autorizado desde Cuentas → Importar invitados desde Excel en Django Admin. El recuadro **¿Problemas para acceder?** mantiene la recuperación manual con el equipo administrador; no envía códigos ni restablece la contraseña automáticamente.

### Paso 2. Lo que se ve con la sesión ya iniciada

En `/acceso`, con sesión activa:

- **Hola, {nombre}**.
- **Estado de sesión**: *Sesión iniciada*.
- **Habilitación para votar**: *No se determina por iniciar sesión*. Se verifica por convocatoria.

La sesión dura 8 horas desde el ingreso y también termina al cerrar el navegador. Consultar páginas no la alarga. Cuando vence, el sitio vuelve a preguntar al servidor y pasa a anónimo.

En `/acceso` se puede usar **Cerrar sesión** para salir antes de inscribir a otra persona. No hay formulario para cambiar la contraseña, aunque el servidor acepta el cambio en `POST /api/auth/change-password/`.

### Paso 3. Declarar carrera y ramo (solo estudiantes)

El bloque **Tu declaración académica** aparece en `/acceso` únicamente si el rol es estudiante.

El sitio elige el período académico así: si hay exactamente una convocatoria con votación abierta, usa el período de esa convocatoria. Si no, usa el período de la primera convocatoria publicada. Si no hay ninguna convocatoria publicada, el bloque muestra el error y un botón para reintentar.

Mientras el perfil no está confirmado, el formulario pide:

1. **Carrera**. Al elegirla, se vacía el ramo y se cargan los ramos activos de esa carrera en ese período.
2. **Ramo declarado**. Solo se puede elegir un ramo de la lista. Si la carrera no tiene ramos, el desplegable dice *No hay ramos disponibles*. Si la carga falla, aparece **Reintentar carga de ramos**.
3. **Confirmar declaración**. Se activa cuando hay carrera y ramo. Mientras guarda, dice **Confirmando…**.

El texto de la pantalla es explícito: el ramo lo declara la persona. Elegirlo no acredita matrícula y no decide por sí solo si puede votar.

Al confirmar, el perfil queda en estado **Confirmado y bloqueado para edición**. La pantalla pasa a mostrar carrera, ramo y ese estado, sin desplegables. La persona no puede cambiarlo desde el sitio. Una corrección posterior la hace un administrador y queda auditada.

Emprendedores y clientes no ven este bloque. Para ellos el perfil académico no aplica.

### Paso 4. Qué tiene que cumplirse para que un voto sea válido

El servidor acepta un voto solo si se cumplen todas estas condiciones, en este orden:

1. Hay una sesión de una cuenta activa.
2. El evento existe y está publicado.
3. Esa cuenta todavía no tiene un voto en ese evento. Una cuenta vota una sola vez por convocatoria. El voto no se edita y no se borra.
4. Existe una **habilitación de voto** de esa cuenta para ese evento, y está marcada como habilitada. La crea un administrador. No sale de la carrera ni del ramo.
5. Si la cuenta es de estudiante, el perfil académico de ese período está confirmado, con carrera y ramo coherentes.
6. La ventana de votación está abierta en el reloj del servidor.
7. El proyecto existe en ese evento, está publicado y está marcado como elegible.

Si algo falla, el servidor responde con un código concreto:

| Código | Significado |
| --- | --- |
| `AUTH_REQUIRED` | No hay sesión válida |
| `NOT_FOUND` | El evento o el proyecto no está publicado |
| `ALREADY_VOTED` | Esa cuenta ya votó en este evento |
| `NOT_ENABLED` | La cuenta no está habilitada para este evento |
| `PROFILE_REQUIRED` | Falta confirmar carrera y ramo de este período |
| `EVENT_CLOSED` | La votación no está abierta |
| `PROJECT_NOT_ELIGIBLE` | El proyecto no puede recibir votos |
| `IDEMPOTENCY_CONFLICT` | Se reintentó la misma solicitud apuntando a otro proyecto |

Cada voto vale 1. El tipo de cuenta (estudiante, emprendedor o cliente) se guarda junto al voto, pero no cambia el puntaje.

### Dónde está el voto en la interfaz de hoy

El servidor ya registra votos en `POST /api/events/{id}/votes/`. También responde si la cuenta ya participó (`GET /api/events/{id}/participation/`) y si podría votar (`GET /api/events/{id}/eligibility/`).

En el código del sitio existe un cuadro **Votar por este proyecto**, con confirmación, cancelación y los mensajes de la tabla anterior. Ese cuadro no está colocado en la ficha, ni en el catálogo, ni en la portada. Por eso, al recorrer el sitio con el navegador, no hay un botón de votar que pulsar.

La sección **Votación** de la portada explica las condiciones y lleva a **Acceder**. No emite un voto.

---

## 6. Resultados

Dirección: `/eventos/{id}/resultados`

No hay un ítem de menú que lleve aquí. Se abre escribiendo la dirección o siguiendo un enlace que alguien haya compartido.

La página pide los resultados al servidor y muestra una tabla con posición, nombre del proyecto y puntaje. El puntaje es la cantidad de votos, con dos decimales.

Si dos o más proyectos comparten el puntaje más alto, aparece el aviso **Hay un empate en la primera posición**. Cada fila empatada lleva la etiqueta **Empate**. El sistema no desempata: quien tiene los mismos votos comparte lugar.

Si los resultados todavía no están publicados, o la consulta falla, la página muestra: *Los resultados de este evento aún no están publicados o hubo un error.*

Publicar resultados es una acción del administrador, distinta de cerrar la votación. Cerrar la ventana no muestra la tabla. Para poder publicarlos, el evento tiene que estar publicado, la votación tiene que haber cerrado, y no puede haber votos colgando de proyectos que ya no están publicados.

Mientras los resultados siguen en privado, solo una cuenta de staff autorizada para ese evento puede consultar el conteo, y lo hace desde la administración, no desde esta tabla pública.

---

## 7. Recorrido del equipo administrador

La administración está en `/admin/`, en el servidor Django. Usa el usuario y la contraseña de una cuenta con acceso de staff. No es la misma pantalla que **Acceder** del sitio público.

El menú lista los modelos del sistema. Esto es lo que hace cada uno y en qué orden conviene usarlos para dejar una muestra lista.

### 7.1 Preparar el calendario académico

1. **Períodos académicos**. Crear el semestre, con código, nombre y la marca de activo. Cada convocatoria pertenece a un período.
2. **Carreras**. Código, nombre y si está activa. Solo las activas salen en la declaración del estudiante.
3. **Ramos**. Cada ramo pertenece a una carrera y a un período. Código, nombre y si está activo. El estudiante solo puede declarar un ramo activo de la carrera que eligió, dentro del período de la convocatoria.

También se puede cargar el catálogo académico con el comando de gestión `cargar_catalogo_academico`, que lee `backend/core/datos/catalogo_academico_ua.json`.

### 7.2 Crear las cuentas

En **Cuentas**:

- Inscripción pública en `/inscripcion` solo para estudiantes. Las personas invitadas se incorporan con **Importar invitados desde Excel**, usando la plantilla del Admin. Las cuentas importadas quedan sin contraseña utilizable y sin validar; genera credenciales temporales desde el listado y valida solo tras revisar la identidad.
- Alta manual disponible. Al guardar una cuenta nueva, el sistema genera una **credencial temporal**, la muestra una sola vez en el mensaje verde y pide entregarla por un canal controlado. No queda guardada en texto plano.
- Campos visibles: correo, nombre, rol (`student`, `entrepreneur` o `client`), y el estado de la cuenta.
- La cuenta nace con la clave inutilizable hasta que se genera esa credencial. La credencial temporal obliga a un cambio de clave; por defecto vence a las 24 horas. Si vence sin haberse cambiado, el ingreso del sitio público la rechaza como credencial inválida. El sitio público, hoy, no ofrece la pantalla para hacer ese cambio: el cambio existe en la API.

Acciones sobre las cuentas seleccionadas:

| Acción | Efecto |
| --- | --- |
| Validar para votar las cuentas seleccionadas | Aprueba manualmente las cuentas revisadas y registra al operador en auditoría. También se puede marcar Validado en cada ficha |
| Habilitar cuentas seleccionadas | La cuenta puede volver a entrar |
| Deshabilitar cuentas seleccionadas | La cuenta deja de poder entrar y se invalidan sus sesiones |
| Generar credencial temporal | Nueva clave de un solo uso, mostrada una vez |
| Abrir recuperación de acceso | Pide un motivo y la confirmación de que la identidad fue verificada. Genera otra credencial temporal y deja registro |

Las cuentas no se borran desde el administrador.

**Auditorías de cuentas** guarda quién hizo cada alta, cambio, habilitación, deshabilitación o recuperación, con una huella de la dirección de red. Es un historial de solo consulta.

**Registros de recuperación de cuentas** y **ventanas de intentos de acceso** son el rastro de las recuperaciones y de los bloqueos por demasiados intentos.

**Revisiones de duplicados** sirven para marcar dos cuentas como posible duplicado, confirmarlo o descartarlo. El par de cuentas se ordena solo y no se puede revisar una cuenta contra sí misma. Cada cambio queda en la auditoría.

### 7.3 Publicar la convocatoria

En **Eventos**, una convocatoria tiene tres bloques.

**Evento**

- Período académico. Si el evento ya tiene proyectos, el período queda bloqueado.
- Título, descripción y lugar.
- Estado de publicación: **Borrador**, **Publicado** u **Oculto**. El sitio público solo muestra los publicados.

**Ventana de votación**

- Apertura y cierre. El cierre tiene que ser posterior a la apertura.
- Las fechas se guardan en UTC y el público las ve en la zona horaria del evento. La zona por defecto es `America/Santiago`.
- Apertura inclusiva, cierre exclusivo.

**Resultados**

- **Consultar conteos privados**. Abre una página interna con el total de votos, el desglose por tipo de votante y el orden. No muestra quién votó por quién. Los votos individuales no aparecen en el administrador: el modelo de votos está oculto a propósito.
- **Administradores de resultados**. Lo asigna un superusuario. Además de estar en esa lista, la cuenta necesita el permiso de ver o de publicar resultados.
- **Resultados publicados**. Marcarlo hace visible la tabla pública. Solo se puede marcar si el evento está publicado, la votación ya cerró y no hay votos en proyectos sin publicar.

Cada cambio de apertura, cierre, zona, estado de publicación, publicación de resultados o lista de administradores queda en **Cambios administrativos de eventos**. Ese historial no se edita ni se borra. Quien no es superusuario solo ve los cambios de los eventos que tiene asignados.

### 7.4 Cargar los proyectos

En **Proyectos**:

- Evento, editor, carrera y ramo del proyecto (estos dos últimos sirven para filtrar el catálogo; no son el perfil del votante).
- Título, resumen (hasta 400 caracteres), descripción.
- **Integrantes públicos**: nombres autorizados, uno por línea. Esos nombres son los que ve la ficha.
- Estado de publicación: borrador, publicado u oculto.
- **Elegible**: si está marcado, el proyecto puede recibir votos y el catálogo lo etiqueta como elegible. Publicar un proyecto no lo hace elegible. Son dos marcas distintas.

Dentro del mismo formulario van tres bloques anidados:

| Bloque | Qué guarda | Qué ve el público |
| --- | --- | --- |
| Stand | Nombre, ubicación y, si se quieren, inicio y fin de la presentación. Los dos horarios van juntos o vacíos | La columna **Visita el stand** |
| Imágenes | Archivo, texto alternativo, posición y la marca **autorizada** | Solo las autorizadas, en la galería y como portada (la primera autorizada) |
| Enlaces | Etiqueta, URL `http` o `https`, tipo real o demo, y la marca **autorizado** | Solo los autorizados |

Las imágenes se sanean al subirlas. El límite práctico es 5 MiB y 4000 píxeles de lado.

Quién puede hacer qué:

- Quien tiene permiso de publicar ve todos los proyectos, puede crearlos, cambiar el estado, la elegibilidad y autorizar imágenes y enlaces.
- El **editor** asignado a una ficha puede editar el contenido de esa ficha. No puede cambiar el evento, el estado de publicación ni la elegibilidad. Si modifica una imagen o un enlace, la autorización se apaga y hay que volver a aprobarla antes de que el público la vea.
- Nadie borra proyectos desde el administrador.

**Previsualizar ficha guardada** abre una vista previa interna de lo que está guardado, incluidas las imágenes que el público todavía no puede ver. Esa vista previa no es la ficha pública.

### 7.5 Publicar noticias

En **Noticias**:

- Evento, título, cuerpo.
- Estado de publicación y fecha de publicación. El público solo ve una noticia publicada cuya fecha ya llegó, y solo si su evento también está publicado.
- Imagen opcional y la marca de imagen autorizada. Sin esa marca, la noticia sale sin foto.

En la portada se ven como máximo 3. En la página de la convocatoria se ven todas, paginadas.

### 7.6 Habilitar votantes

En **Habilitaciones de voto por evento** se crea una fila por cuenta y por evento:

- La cuenta.
- El identificador del evento (el UUID del evento, solo letras, números, guion y guion bajo).
- **Está habilitada**.

Sin esta fila marcada, el servidor rechaza el voto con `NOT_ENABLED`, aunque la persona haya entrado y haya confirmado su perfil.

Una fila por cuenta y evento. No se duplica.

### 7.7 Corregir un perfil ya confirmado

En **Perfiles académicos** se ve la cuenta, el período, la carrera, el ramo y el estado (`pending` o `confirmed`).

La acción **Abrir corrección administrativa** pide la carrera nueva, el ramo nuevo y un motivo. El ramo tiene que pertenecer a esa carrera y a ese período. La corrección queda en **Correcciones de perfiles académicos**, con el valor anterior, el nuevo, quién la hizo y cuándo. El estudiante no puede hacer este cambio desde `/acceso`.

### 7.8 Cerrar la muestra y publicar el resultado

Orden real de cierre:

1. Dejar que llegue el cierre de la ventana, o adelantar `votacion_cierra` si corresponde. A partir de ese instante el estado público pasa a **Votación cerrada** y el servidor deja de aceptar votos.
2. Revisar **Consultar conteos privados** en el evento.
3. Confirmar que todo proyecto que recibió votos sigue publicado.
4. Marcar **Resultados publicados**.
5. Compartir la dirección `/eventos/{id}/resultados`.

Desmarcar la publicación vuelve a ocultar la tabla pública. El historial del cambio queda en la auditoría del evento.

---

## 8. Qué publica el sitio y qué se queda guardado

El público solo recibe material en estado **Publicado**, con estas reglas extra:

| Material | Condición extra para verse |
| --- | --- |
| Evento | Estado publicado |
| Proyecto | Estado publicado y su evento publicado |
| Imagen de proyecto | Marcada como autorizada, y el proyecto y el evento publicados |
| Enlace | Marcado como autorizado |
| Noticia | Publicada, con fecha ya cumplida, y su evento publicado |
| Imagen de noticia | Marcada como autorizada |
| Stand | El proyecto está publicado. El stand no tiene estado propio |
| Integrantes | Líneas no vacías del campo de integrantes públicos |
| Resultados | El evento está publicado y la casilla de resultados publicados está activa |
| Votos individuales | Nunca se publican. Ni el sitio ni el administrador muestran quién votó qué |

Borrador y oculto se comportan igual de cara al público: no se listan. La diferencia es de trabajo interno. Borrador es material en preparación. Oculto es material que ya existió en público y se retiró.

---

## 9. Cuando algo no carga

| Lo que se ve | Qué significa | Qué hacer en la pantalla |
| --- | --- | --- |
| *Comprobando sesión…* que no desaparece, o el aviso con **Reintentar** | El sitio no pudo leer `/api/auth/session/` | **Reintentar**. Si sigue, el servidor de la API no está disponible |
| Portada visible con el aviso de que no se pudieron consultar los contenidos | La portada está hecha para seguir en pie aunque la API falle | **Reintentar** en el aviso |
| *Cargando noticias* / *Cargando proyectos* y luego **Volver a consultar** | Falló solo esa lista | El botón de esa sección |
| *Contenido no disponible* | El identificador no corresponde a algo publicado | Volver al catálogo |
| *No encontramos esta página* | La ruta no existe | **Volver a la portada** |
| *No hay eventos publicados para determinar el período académico vigente* | Un estudiante entró, pero no hay convocatoria publicada de la cual sacar el período | Publicar el evento, luego reintentar en la declaración |
| Resultados: *aún no están publicados o hubo un error* | La casilla de resultados sigue apagada, o la consulta falló | Publicarlos desde el evento en `/admin/`, o volver a abrir la página |

En desarrollo, el sitio de Vite (puerto 5173) reenvía todo lo que empieza por `/api` al Django de `http://localhost:8000`. Si Django no está corriendo, el marco y los textos fijos de la portada se ven, y los datos no.

---

## 10. Recorrido corto, en el orden en que se usa

**Quien visita**

1. Abre `/`.
2. Lee la presentación, baja a noticias y abre una con **Ver noticia**.
3. Mira la agenda y entra a **Ver detalles de la convocatoria**.
4. Pulsa **Ver proyectos**.
5. Busca o filtra por elegibilidad.
6. Abre una ficha, amplía una imagen, lee el stand y abre un enlace.
7. Vuelve al catálogo con los filtros intactos.
8. Si quiere participar, usa **Acceder**.

**Quien es estudiante**

1. Entra en `/acceso` con el correo y la clave que le entregaron.
2. Elige carrera y ramo del período de la convocatoria.
3. Confirma. La declaración queda bloqueada.
4. Espera a que el equipo lo habilite en el evento y a que la ventana esté abierta. Esas dos condiciones no se resuelven en esta pantalla.

**Quien organiza**

1. Crea período, carreras y ramos.
2. Crea las cuentas y entrega la credencial temporal por un canal controlado.
3. Crea el evento en borrador, con su ventana de votación.
4. Carga proyectos, stands, imágenes y enlaces. Autoriza el material que sí puede verse. Marca como elegibles solo los proyectos que reciben votos.
5. Publica el evento, los proyectos y las noticias.
6. Crea una habilitación de voto por cada cuenta que puede votar en ese evento.
7. Al cerrar, revisa los conteos privados y marca **Resultados publicados**.
8. Comparte `/eventos/{id}/resultados`.

---

## 11. Glosario de estados

| Término en pantalla o en el administrador | Significado |
| --- | --- |
| Borrador (`draft`) | Guardado, invisible para el público |
| Publicado (`published`) | Visible, si cumple el resto de condiciones de la sección 8 |
| Oculto (`hidden`) | Retirado del público |
| Votación programada (`scheduled`) | La apertura todavía no llega |
| Votación abierta (`open`) | Dentro de la ventana y el evento está publicado |
| Votación cerrada (`closed`) | Llegó el cierre, o el evento no está publicado |
| Elegible (`es_elegible`) | Ese proyecto puede recibir votos |
| Sin votación | Publicado, pero no recibe votos |
| Perfil pendiente (`pending`) | El estudiante aún no confirma carrera y ramo |
| Perfil confirmado (`confirmed`) | Declaración bloqueada. Solo un administrador la corrige |
| Habilitación de voto | Permiso, por cuenta y por evento, para que el servidor acepte un voto |
| Resultados privados | El conteo solo lo ve el staff autorizado, dentro de `/admin/` |
| Resultados publicados | La tabla de `/eventos/{id}/resultados` es pública |
| Empate | Misma cantidad de votos. Se conserva. No hay regla de desempate |
