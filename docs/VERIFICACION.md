# Verificación de Portfolio

Fecha local: 6 de diciembre de 2026. Referencia original: `ea1e79f3b55e9021ef4d224a221b690fe7cf5ff9`.

| Comprobación local | Resultado |
| --- | --- |
| Django sobre PostgreSQL 18 | 270 pruebas aprobadas; 267 originales conservadas y 3 para seguridad/idempotencia de la carga demo |
| Inscripción, correo, sesión, votación, resultados, privacidad y administración en navegador | 8 recorridos aprobados: cuatro en escritorio y cuatro en móvil, API real sin mocks |
| Accesibilidad automática de siete pantallas públicas | Sin infracciones graves ni críticas en escritorio y móvil según axe; no equivale a certificación WCAG ni sustituye revisión manual completa |
| Responsive, imágenes y errores JavaScript | Sin desbordamiento horizontal, imágenes rotas ni errores en las pantallas examinadas |
| ESLint, compilación TypeScript/Vite | Aprobados |
| Migraciones | Sin cambios de modelo pendientes; migraciones originales conservadas |
| Dependencias npm | 0 vulnerabilidades reportadas tras parches transitivos cross-spawn 7.1.1 y minimatch 11.0.10 |
| Paquetes Python instalados | 14 paquetes cotejados con metadatos de avisos PyPI de su versión exacta; sin avisos reportados en esa consulta |
| Compose y workflow | Configuración válida; actionlint aprobado; sin despliegues externos |

Las pruebas originales de correo sin configuración explicitan ahora `CORREO_CONFIGURADO=False`, porque la instalación demo sí configura Mailpit; se conservan sus resultados esperados y no se eliminó ningún caso. Tres pruebas nuevas comprueban que `seed_demo` rechaza producción y bases ajenas y preserva cuentas, claves y votos al repetirse.

## Comparación visual

Se capturaron **28 imágenes reales**: siete pantallas, dos tamaños y dos ediciones. Escritorio: 1440 × 1000; móvil: 390 × 1000, con captura de página completa. La referencia ejecuta el frontend original sin modificar contra la misma API local y los mismos datos ficticios. No se usó el despliegue ni la base de datos original. Esto compara el frontend, no demuestra equivalencia de todos los estados posibles del backend.

Pantallas: inicio, catálogo, ficha, acceso, inscripción, conteo y resultados. Coinciden los rectángulos de sidebar, cabecera, contenido, título y formulario cuando están presentes, y la altura total de cada una de las 14 parejas. No se modificaron distribución, tipografías, animaciones ni tamaños.

Diferencias intencionales:

- Logo neutral con las mismas dimensiones y proporción; enlace y texto del pie académicos; dominio de inscripción ficticio. También se sustituyó el favicon institucional por un icono académico neutral y se retiró su alternancia aleatoria con una fotografía sin procedencia acreditada.
- Invitaciones con identidad y ubicación neutrales; se conservan variables, credenciales temporales y reglas de confirmación.
- Etiquetas accesibles del enlace de marca y de acceso incluyen ahora el texto visible, sin efecto visual.
- Una declaración CSS cambia el gris de `.pe-project-link-label` de `#7b838d` a `#68717c`: corrige contraste 3.83:1 del texto «Demostración» sobre blanco. Es la única modificación de estilos.
- Los datos y las imágenes de contenido son ficticios; la comparación utiliza exactamente los mismos datos en ambas ediciones.

Al excluir las áreas declaradas de identidad (logo, pie y párrafos del dominio), 12 parejas tienen 0 píxeles diferentes. En las fichas cambia el 0.01822% de píxeles de escritorio y el 0.04279% de móvil, correspondiente al ajuste de contraste. No se afirma identidad total de píxeles.

Las capturas neutrales de esta edición están en [capturas](capturas/). Las capturas institucionales, las mediciones, el comparador lado a lado y el informe detallado permanecen fuera del repositorio, en el archivo privado de preparación.

## Alcance y límites

Los modelos, migraciones y servicios de votación, papeleta, resultados y control de votos mantienen su contenido original. La inscripción conserva la restricción de dominio exacto y la confirmación de correo; solo se configura un dominio demostrativo independiente. Las cookies y los secretos se separan por instalación.

No se ensayó carga en producción ni se envió correo externo. Las pruebas de navegador crean cuentas y votos ficticios en el volumen demo. El historial nuevo comienza sin el historial del equipo. El job de migración entre commits se omite en el primer commit por ausencia de base anterior; los demás comprueban la instalación desde cero.

Los resultados remotos se consultan en la pestaña [Actions](https://github.com/MarianelaP9/ProyectoElegidos-Portfolio/actions). La evidencia local completa y los controles de secretos permanecen en el informe privado de entrega.
