# KAN-28 — Recorridos y accesibilidad

Responsable: Eidan Huiscan. Fecha del informe: 11 de noviembre de 2026.
Referencia histórica de tarea del equipo.

## Alcance y reglas comprobadas

React/Vite, Django y PostgreSQL 18 integrados; Chromium a 1440 × 1000 y
390 × 844 con emulación táctil. Los datos son ficticios. Las sesiones, CSRF,
permisos, inscripción, validación administrativa y votos usan el backend real.
No se realizan escrituras en la VPS ni en la base local habitual.

Las dependencias escritas KAN-16, 17, 18, 21 y 25 figuran completadas. El enlace
de dependencia de ClickUp solo menciona KAN-16. No quedan entregas de compañeros
que impidan ejecutar estos recorridos.

Se comprueba la regla vigente del README y de `0009_cuenta_validada_global`:
`is_active` permite acceder; `validado` autoriza el voto; ser administrador no
lo habilita. La validación es global. El estudiante declara período, carrera y
ramo y puede confirmar/bloquear su perfil; ese catálogo no acredita matrícula.
El externo no tiene ese requisito académico. Algunas guías anteriores describen
habilitación por evento y perfil confirmado obligatorio: no corresponden al
comportamiento actual. Esta entrega no cambia esa decisión ni el motor de voto.

## Cobertura

Cada recorrido se ejecuta en los dos tamaños de pantalla:

| Recorrido | Comprobación |
| --- | --- |
| Visitante | Portada, convocatoria, catálogo y ficha sin sesión; salto al contenido, foco al navegar, galería con Escape y retorno del foco. |
| Estudiante nuevo y administrador | Selección de carrera/ramo al inscribirse, error de contraseña, confirmación/bloqueo del perfil, cuenta pendiente sin voto, validación real desde Django Admin con otra sesión, selección de proyecto, confirmación con teclado y un voto en PostgreSQL. |
| Estudiante recurrente | Perfil bloqueado, cancelar sin voto, confirmar, recargar recibo y recuperarlo desde otra sesión; un voto. |
| Externo validado | Ausencia de selector académico, confirmación con teclado y voto sin perfil académico. |
| Invitado importado | Carga Excel por operador, sin contraseña utilizable hasta generar credencial temporal, aprobación pendiente. |
| Sesión vencida | Caducidad real en `django_session`, retorno al acceso y recuperación de la ruta de confirmación después del login. |
| Respuesta de voto perdida | Django guarda el voto; Playwright interrumpe su respuesta. La interfaz consulta participación y recupera el recibo; doble clic produce un solo POST y un voto. |
| Impedimentos | Cuenta no validada y evento cerrado sin botón de confirmación; cero votos. |

axe revisa reglas WCAG 2 A/AA y 2.1 AA en las pantallas públicas, selección,
confirmación, recibo, perfil y formularios con error. También se comprueba que
no haya desbordamiento horizontal en esas pantallas. La automatización no
equivale a una certificación WCAG ni a pruebas con lector de pantalla o teléfono
físico. La pérdida de respuesta es una simulación de red; el voto y su consulta
posterior sí son reales sobre PostgreSQL.

## Defectos reproducidos y corregidos

Todos tienen prioridad **media** y responsable de la corrección
**Eidan Huiscan** dentro de KAN-28.

| Defecto | Reproducción anterior | Corrección y regresión |
| --- | --- | --- |
| Foco del contenido | Abrir portada, Tab, activar «Saltar al contenido»: `main` no recibía foco. Al abrir una ficha tampoco se trasladaba el foco al contenido. | `main` admite foco programático, con indicador visible; el cambio de ruta lo enfoca. Se comprueban ambos casos con teclado. |
| Contraste insuficiente | axe en escritorio: subtítulo de cabecera. En ficha, ambos tamaños: ruta de navegación y contador de imágenes. | Texto secundario más oscuro; axe vuelve a revisar esas pantallas. |
| Enlaces solo distinguibles por color | En inscripción/acceso, los enlaces dentro de párrafos no tenían subrayado; axe indicaba `link-in-text-block`. | Subrayado en enlaces de párrafos; los botones conservan su presentación. |
| Foco del error de acceso | Ingresar contraseña incorrecta: el mensaje aparecía pero el foco no llegaba a él. | Mensaje enfocable al fallar acceso/cierre de sesión; prueba de acceso incorrecto y recuperación. |

Observación de prioridad **baja**, con corrección pendiente de asignación.
Responsable del seguimiento: Eidan Huiscan.
entrar en Acceso con una clave incorrecta muestra el mismo rechazo en el
formulario y en `SessionNotice`. Se comprobó que corregir la clave permite
continuar; no impide leer ni votar. No se modifica la gestión global de sesión
para resolver esa duplicación visual dentro de esta entrega.

## Repetir la automatización

Requisitos: Docker Desktop con contenedores Linux y Node.js 24. Desde `frontend`:

```powershell
npm ci
npx playwright install chromium
npm run test:e2e
npm run lint
npm run build
```

El comando construye la imagen del backend, crea una red y dos contenedores
`proyectoelegidos-kan28-*` etiquetados exclusivamente para esta prueba, aplica
migraciones y crea cuentas ficticias con una clave aleatoria. La base y los medios viven en
almacenamiento temporal del contenedor. No lee `.env` ni acepta una base remota.
Al terminar retira esos contenedores, su red y `frontend/.kan28-state.json`.
Los puertos 8002 y 5174 deben estar disponibles. Los reportes de fallo quedan
ignorados por Git. `npm run test:e2e -- --grep visitante` permite repetir un caso.

El job **Recorridos - navegador y accesibilidad** del CI ejecuta el mismo comando;
su ejecución remota requiere publicar los commits. No se presenta como realizada
antes de ese push.

## Comprobación manual aislada

1. En `frontend`, ejecutar `npm run qa:prepare`. Recrea solo el entorno KAN-28;
   descarta los ensayos anteriores de esta tarea. Después iniciar Vite:

   ```powershell
   $env:API_PROXY_TARGET = 'http://127.0.0.1:8002'
   npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
   ```

2. En otra terminal ubicada en `frontend`, leer los accesos temporales:

   ```powershell
   $qa = Get-Content .kan28-state.json -Raw | ConvertFrom-Json
   $qa.password
   $qa.admin
   $qa.escenarios.escritorio.cuentas
   "http://127.0.0.1:5174/eventos/$($qa.escenarios.escritorio.evento)"
   ```

3. Sin sesión, abrir esa convocatoria, catálogo y ficha. Recorrer con Tab;
   activar «Saltar al contenido» con Enter. Abrir imagen, cerrar con Escape y
   comprobar retorno del foco al botón. Repetir con ventana estrecha.
4. Inscribir un estudiante con correo ficticio único y el catálogo de ensayo.
   Probar contraseñas distintas y luego corregirlas. Ingresar y pulsar el icono
   de persona de la esquina superior derecha para abrir Acceso. Confirmar la
   declaración y comprobar el bloqueo del ramo. Aún no puede votar.
5. En una ventana privada, entrar en `http://127.0.0.1:8002/admin/` con `$qa.admin`
   y la clave temporal. Buscar la cuenta ficticia en Cuentas, marcar **Validado**
   y guardar. No basta con hacerla administradora.
6. En la sesión del estudiante, volver a la convocatoria y elegir proyecto.
   Cancelar una vez: aún no hay voto. Confirmar con Tab/Enter y recargar: conserva
   «Voto registrado». Volver a selección no permite otro voto.
7. Cerrar sesión e ingresar con `externo-escritorio@example.invalid` y la misma
   clave temporal. Debe poder votar sin carrera ni ramo. Con
   `nohabilitado-escritorio@example.invalid` no debe aparecer «Sí, confirmar voto».
8. Probar acceso con clave incorrecta: el foco llega al mensaje de error. La
   caducidad de sesión y la pérdida de respuesta se reproducen automáticamente;
   no hace falta manipular cookies ni interrumpir manualmente un voto.
9. Cerrar Vite con Ctrl+C y ejecutar `npm run qa:stop`. Ese comando solo retira
   recursos con la etiqueta de KAN-28; no elimina tus contenedores habituales.

## Resultado de la revisión

**16/16 recorridos aprobados**, sin omisiones, en Chromium de Playwright;
**206/206 pruebas de Django** aprobadas sobre PostgreSQL local en Docker.
También pasan ESLint, build de TypeScript/Vite y `git diff --check`.

En el navegador propio se comprobó visualmente la ficha y su galería, salto al
contenido y retorno del foco; confirmación/cancelación con teclado a 390 × 844;
recibo conservado tras recargar; acceso externo sin perfil; error de credenciales
con foco y acceso posterior correcto; perfil estudiantil confirmado/bloqueado
a 1440 × 1000. La consulta directa del PostgreSQL de ensayo confirmó un solo voto
del externo probado. No aparecieron errores o advertencias en la consola de ese
recorrido manual. Las capturas de revisión se conservan fuera del repositorio.

No se encontraron bloqueos para leer contenido o votar en los escenarios
probados. El job nuevo de GitHub Actions queda pendiente de su primer push;
la implementación y la revisión local no equivalen a haberlo ejecutado allí.
Los cambios de KAN-28 quedan locales para revisión.
