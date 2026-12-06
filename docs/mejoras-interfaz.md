# Ajustes de interfaz y experiencia de uso

Se revisaron Inicio, Agenda, Votación, convocatorias, catálogo, fichas, galería ampliada, acceso, inscripción, cuenta, conteo, resultados y estados sin contenido. Se conserva la identidad roja y gris, el logo y la ilustración de la plataforma.

## Cambios

- Botones compartidos con tipografía, relleno, estados y altura mínima de 44 px. Los enlaces de acción ya no se dibujan como texto en línea con rellenos que invaden otros elementos. Las acciones de una misma tarjeta se alinean y en móvil se adaptan al ancho disponible.
- Menú móvil completo sin opciones ocultas por desplazamiento horizontal. La cabecera evita duplicar un menú comprimido en tabletas. Agenda y Votación muestran la sección activa y la cuenta distingue entre acceso anónimo y sesión iniciada.
- Se acota el enlace expandido de la tarjeta a su propia superficie para que no intercepte el botón de votar. Las vistas previas del inicio tienen un solo enlace de ficha, evitando controles duplicados superpuestos.
- Formularios agrupados, campos de 48 px y textos legibles en pantallas pequeñas. Se puede mostrar u ocultar cada contraseña a petición, sin cambiar su valor ni enviar el formulario.
- Ficha con contenido principal y paneles laterales separados. Un acceso a la votación está visible en el encabezado. Las imágenes y diagramas usan ajuste completo para evitar recortes.
- La papeleta muestra el progreso y el nombre completo del proyecto seleccionado debajo del selector; el resumen agrupa las dos elecciones. Los errores del envío reciben foco para navegación con teclado.
- Resultados mantiene encabezado y navegación durante la carga, en estados privados y ante errores. La tabla tiene encabezados accesibles y un contenedor adaptable. Se eliminan instrucciones técnicas de administración de las pantallas públicas.
- Avisos de conexión dentro del flujo de la página, sin cubrir botones. Foco visible, estados de pulsación y transiciones discretas que respetan la preferencia de movimiento reducido.

## Comprobación

La auditoría automatizada con contenido público real recorrió diez pantallas a 1440, 1024, 768, 390 y 320 px: no se detectaron desbordes horizontales ni controles tapados en las áreas comprobadas después del ajuste. Se inspeccionaron capturas de las pantallas de escritorio y móvil.

`frontend/e2e/interfaz.spec.ts` incorpora comprobaciones de tamaños táctiles y navegación, clic del botón de voto dentro de una tarjeta, galería ampliada, contraseña visible a petición, foco, movimiento reducido, cuenta autenticada y accesibilidad. Se mantiene la cobertura de la papeleta y los recorridos anteriores. Las pruebas con cuentas se ejecutan con datos ficticios y PostgreSQL local aislado, sin emitir votos reales en producción.
