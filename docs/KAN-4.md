# ProyectoElegidos — KAN-4 / UA-01
## Reglas internas, elegibilidad y alcance de entrega

**Responsable de coordinación:** Vicente Rojas  
**Versión:** 0.1 — borrador para revisión de equipo y validación docente  
**Fecha de preparación:** 4 de noviembre de 2026  
**Estado de KAN-4:** documentación preliminar elaborada; decisiones pendientes de acuerdo. **No declarar la tarea completada hasta registrar los acuerdos requeridos.**

> **Alcance y fuente de autoridad.** Este documento traduce los requerimientos y la coordinación inicial a reglas operativas para implementar la plataforma. No acredita aprobaciones de docentes, verificación universitaria ni funcionalidades implementadas. Se distingue deliberadamente entre **[BASE ERS]** (necesidad expresada en el borrador de requerimientos), **[BASE KAN-5]** (contrato técnico inicial compartible), **[PROPUESTA]** (recomendación para acordar) y **[PENDIENTE]** (decisión de equipo/organización/docentes). La ERS 0.1 también es un borrador sujeto a validación.

### 1. Objetivo de la tarea

Dejar documentado: (a) quién puede votar y qué significa estar habilitado; (b) cómo evitar duplicidades y manejar cuentas y ramos; (c) reglas de apertura, cierre, ponderación, empates y publicación de resultados; (d) operadores y tratamiento de datos; y (e) alcance del MVP y condiciones para aceptar la entrega. Las decisiones deben estar visibles para Samuel, Vicente Bustamante, Eidan, Bastián, Álvaro, Marianela, Franccesco, David y Jose Luis, sin que Vicente Rojas las imponga unilateralmente.

### 2. Reglas base que orientan el desarrollo

| ID | Regla | Estado / precisión | Referencia |
| --- | --- | --- | --- |
| R-01 | Una persona habilitada selecciona **un proyecto** y emite **un voto total por evento**; no un voto por proyecto. | [BASE ERS + BASE KAN-5] Es la regla funcional de partida; solicitar ratificación docente de la política final. | RN-01, RF-04.1, DP-A01 |
| R-02 | Una cuenta no puede registrar dos votos para el mismo evento. | [BASE ERS + BASE KAN-5] Se propone restricción única por `(event_id, user_id)` y transacción en PostgreSQL. Esto **no demuestra identidad única entre distintas cuentas**. | RNF-01, KAN-5 |
| R-03 | Estar autenticado, tener permisos administrativos y estar habilitado para votar son estados diferentes. | [BASE ERS + BASE KAN-5] El rol de administrador no concede derecho de voto automáticamente. | RN-02, matriz de roles |
| R-04 | Solo las personas habilitadas podrán votar; el público podrá ver el catálogo sin ingresar. | [BASE ERS] Los grupos exactos de estudiantes, carreras y asistentes siguen pendientes. | RF-02, RF-03, DP-B01/B02 |
| R-05 | Los clientes y emprendedores tienen cuentas creadas por administración; no existe autorregistro público para ese rol. | [BASE ERS + BASE KAN-5] La identificación y habilitación son acciones separadas. | RN-02, RF-03.4, DP-B05 |
| R-06 | Para el MVP se usan cuentas propias gestionadas en Django y habilitación manual/controlada, sin depender de validaciones operativas universitarias. | [BASE KAN-5] No depender de SSO, API académica ni matrícula verificada; definir quién efectúa la habilitación manual de estudiantes y externos. La ERS contempla integración institucional **solo si es autorizada**. | KAN-5 §1, RF-03.1/03.3 |
| R-07 | El estudiante declara su carrera y un ramo que cursa en el semestre vigente. | [BASE ERS + BASE KAN-5] La selección se conserva y no puede ser alterada unilateralmente tras confirmarse. **No se exige que el ramo coincida con el del proyecto votado.** | RN-03, RF-03.2 |
| R-08 | Una corrección de carrera/ramo o recuperación de acceso **no reinicia el derecho de voto**. | [BASE ERS + BASE KAN-5] Corregir datos exige un procedimiento autorizado y trazable. | RF-05.2, KAN-5 |
| R-09 | Los contenidos de proyectos y enlaces se publican solo con autorización. | [BASE ERS] Distinguir enlace real/demostrativo y ocultar materiales privados. Publicación de ficha ≠ habilitación para recibir votos. | RN-05, RF-02.3, KAN-5 |
| R-10 | Los resultados no se publican automáticamente al cerrar las votaciones. | [BASE ERS + BASE KAN-5] Pesos, ganadores, empates y visibilidad requieren autorización explícita. | RN-06, RF-04.4, DP-B06/B07 |
| R-11 | No se deben mostrar públicamente RUT, identidad de votantes, datos académicos privados ni resultados reservados. | [BASE ERS] El RUT de externos puede validarse formalmente, pero **no verifica por sí solo identidad** y nunca debe usarse como contraseña. | RN-04, RNF-02 |

### 3. Elegibilidad, identidad y cuentas duplicadas

**Definición de trabajo:** una cuenta estará habilitada para votar si (1) su identidad/acceso es aceptado por el procedimiento acordado; (2) existe habilitación expresa para el evento; (3) si es estudiante, completó el requisito académico que se haya autorizado; (4) no hay voto previo en ese evento; y (5) el período está abierto y el proyecto es elegible. Estas condiciones son una **propuesta operativa** para traducir reglas de ERS/KAN-5, no criterios institucionales ya aprobados.

- **Estudiantes:** [PENDIENTE] Definir si votan solamente estudiantes de Ingeniería Civil Informática UA, estudiantes de otras carreras o grupos adicionales; si deben asistir presencialmente; quién los crea/verifica y cómo se aprueba la habilitación. Una cuenta propia o correo institucional no acredita por sí solo matrícula vigente.
- **Clientes/emprendedores:** [BASE ERS] alta administrada y acceso seguro; [PENDIENTE] especificar quién verifica antecedentes, quién autoriza la habilitación y si hay otros tipos de externos que puedan participar.
- **Prevención de duplicados:** [PROPUESTA] revisar manualmente potenciales duplicados antes de habilitar, con un responsable designado, criterios limitados a la información autorizada y registro privado de la revisión. Ante una coincidencia dudosa, escalar al responsable; **no fusionar ni borrar votos por sospecha**. [PENDIENTE] aprobar datos/procedimiento de cotejo y tratamiento de cuentas estudiante+externo. La unicidad técnica por cuenta no equivale a «un voto por persona» si hay cuentas dobles.
- **Datos académicos:** [BASE KAN-5] registro declarado de carrera/ramo mediante catálogo. [PENDIENTE] determinar si es suficiente una declaración o si se exige evidencia o validación manual. No mostrar «matrícula verificada» sin fuente autorizada.

### 4. Votación, apertura, resultados y desempates

| Tema | Regla o propuesta operativa | Qué debe aprobarse |
| --- | --- | --- |
| Apertura/cierre | [BASE KAN-5] Backend usa hora oficial del evento y ventana `[apertura, cierre)`; fuera de ella se rechaza un nuevo voto. | [PENDIENTE] Fecha y hora exactas, zona horaria, autoridad para abrir/cerrar/prorrogar y manejo de incidencia. Se propone `America/Santiago` **solo si corresponde al lugar del evento**. |
| Confirmación | [BASE ERS/KAN-5] Elegir no registra voto hasta confirmar; una vez confirmado no se repite. | [PENDIENTE] Ratificar que no se permitirán cambios de voto posteriores. |
| Ponderación | [DEFINIDO por el solicitante, 8 de noviembre de 2026] Cada voto vale uno, sin distinción de tipo de votante. Los recuentos por tipo son informativos y privados. | No hay pesos configurables. |
| Empates | [DEFINIDO por el solicitante, 8 de noviembre de 2026] No hay desempate: ambos proyectos aparecen con la misma cantidad de votos. | No se usa jurado, segunda ronda, orden de llegada ni otro criterio para romper el empate. |
| Publicación | [BASE ERS/KAN-5] Conteos y ganadores permanecen privados hasta autorización, incluso si la ventana cerró. | [PENDIENTE] Quién autoriza, qué información se muestra, a quién y desde cuándo. |
| Proyecto elegible | [BASE KAN-5] La ficha puede ser pública sin estar habilitada para recibir votos. | [PENDIENTE] Quién aprueba o retira elegibilidad, y cómo se notifica a Álvaro/Bastián. |

**Regla vigente:** cada voto vale uno y los empates se conservan. Los resultados siguen privados hasta la publicación explícita por un administrador autorizado; cerrar el evento no los publica.

### 5. Operadores, permisos y datos personales

**Operación mínima propuesta para acordar:**

1. **Responsable académico/organización [PENDIENTE de nombre]:** autoriza población votante, calendario, ponderación, empates y publicación de resultados.
2. **Administrador(es) designado(s) [PENDIENTE de nombre]:** habilita/deshabilita cuentas, gestiona externos, revisa correcciones de perfil y controla contenidos, eventos y sus permisos; ninguna persona obtiene facultades por estar simplemente inscrita como estudiante.
3. **Equipo técnico:** implementa según responsabilidades, no modifica políticas de votación unilateralmente. Vicente Rojas consolida decisiones y las comunica; Samuel y Vicente Bustamante manejan cuentas/perfiles, Bastián eventos y proyectos, Álvaro votación/resultados, Jose Luis operación del VPS.
4. **Revisión/auditoría:** [PROPUESTA] guardar actor autorizado, fecha, acción y referencia a entidad en cambios críticos, sin revelar credenciales, RUT ni voto individual en logs públicos. Corregir datos no debe crear un nuevo usuario ni permitir un segundo voto.

**Conservación y tratamiento de datos — por aprobar:**

- Recabar los datos mínimos autorizados para rol, acceso, habilitación y auditoría; restringir consulta mediante permisos.
- Mantener RUT de externos protegido, si finalmente se decide recogerlo; validar formato/dígito y no usarlo como contraseña. No prometer verificación de identidad por usar RUT.
- [PENDIENTE] Definir responsable de los datos, base/autorización institucional aplicable, plazo de conservación, respaldos, eliminación/anonimización después del evento y cómo atender solicitudes de corrección.
- [PENDIENTE] Determinar qué personas pueden exportar conteos y evidencias de auditoría y quién autoriza su divulgación.

### 6. Alcance del MVP y límites de la entrega

**Base de trabajo del MVP [KAN-5 v1.0; requiere alineación con el equipo]:** portada e información de evento; catálogo y fichas públicas; cuentas propias y acceso; perfil académico declarado cuando corresponda; habilitación controlada; selección/confirmación y un voto total por evento; administración básica mediante Django Admin; protección de permisos, CSRF, privacidad y persistencia de voto. Los detalles de API/estados/pantallas se encuentran en `docs/KAN-5.md` y no se redefinen aquí.

**Complementos que no deben bloquear el recorrido principal:** noticias, galería independiente, detalles de stands/horarios no proporcionados y filtros avanzados. Los resultados públicos y el ganador dependen del acuerdo sobre pesos, desempates y visibilidad. Si esas reglas no están aprobadas, mantenerlos privados/no habilitados.

**Fuera del alcance del MVP actual [KAN-5]:** conexión a SSO universitario, consulta automática de matrícula/ramos, panel administrativo React independiente, garantía de unicidad por persona sin un mecanismo validado de identidad. No usar denominaciones oficiales que impliquen integración institucional inexistente.

**Alcance específico de KAN-4:** producir, consultar, aprobar y publicar **reglas documentadas**. Esta tarea no implementa autenticación, modelos, migraciones, API ni despliega la web. KAN-6 (arranque), KAN-26 (CI) y KAN-30 (fichas) son otras tareas de Vicente Rojas.

### 7. Matriz de decisiones pendientes

Estado inicial: **PENDIENTE**, salvo las aclaraciones del solicitante registradas expresamente en la tabla. Estas aclaraciones de implementación no se presentan como actas de aprobación docente. Los códigos DP se corresponden con `docs/KAN-5.md` §11 cuando existen.

| ID / referencia | Pregunta a resolver | Quién debe responder | Afecta a | Estado | Acuerdo/fecha/evidencia |
| --- | --- | --- | --- | --- | --- |
| D-01 / DP-A01 | ¿Se ratifica un voto total por persona habilitada y evento, sin cambio posterior? | Docentes | Álvaro, David | PENDIENTE | — |
| D-02 / DP-B01/B02 | ¿Qué carreras y perfiles votan? ¿Se requiere asistencia al evento? | Docentes/organización | Samuel, Vicente B., Eidan, Álvaro | PENDIENTE | — |
| D-03 / DP-B03 | ¿Basta declarar carrera/ramo o se exige comprobación? ¿Cómo se corrige? | Docentes | Vicente B., Eidan | PENDIENTE | — |
| D-04 / DP-B04 | ¿Cómo se identifican estudiantes y se evita doble cuenta estudiante/externo? | Docentes/organización, con Samuel | Samuel, Vicente B., Álvaro | PENDIENTE | — |
| D-05 / DP-B05 | ¿Qué externos participan y quién verifica/habilita su cuenta? | Docentes/organización | Samuel, Vicente B. | PENDIENTE | — |
| D-06 / DP-B06 | ¿Votos de estudiantes y externos tienen igual valor o distinto peso? | Docentes | Álvaro, David | DEFINIDO POR SOLICITANTE | Conversación del 8 de noviembre de 2026: todos los votos valen uno. |
| D-07 / DP-B07 | ¿Cómo se resuelven empates y cuándo/quién publica resultados? | Docentes/organización | Álvaro, David, Bastián | PARCIAL | Solicitante, 8 de noviembre de 2026: no hay desempate; se conserva la misma cantidad de votos. Responsables operativos y momento de publicación siguen por coordinar. |
| D-08 / DP-B08 | ¿Cuándo abre/cierra la votación y quién puede modificar los plazos? | Docentes/organización | Bastián, Álvaro, Jose | PENDIENTE | — |
| D-09 / DP-B09 | ¿Se posterga formalmente integración universitaria para otra fase? | Docentes/responsable institucional | Samuel, Franccesco | PENDIENTE | — |
| D-10 | ¿Quiénes serán administradores/operadores autorizados y aprobadores de contenidos? | Organización/equipo | Bastián, Vicente R., Jose | PENDIENTE | — |
| D-11 | ¿Qué datos mínimos, plazos de conservación y accesos a logs/exportaciones se aprueban? | Responsable académico/organización | Samuel, Vicente B., Jose | PENDIENTE | — |
| D-12 | ¿Qué campos, nombres de clientes, imágenes y links tienen autorización de publicación? | Organización/clientes | Bastián, Marianela, Vicente R. | PENDIENTE | — |
| D-13 | ¿Quién revisa duplicados, qué hacer con coincidencias y cómo registrar las decisiones? | Organización/docentes | Samuel, Vicente B., Álvaro | PENDIENTE | — |

**Plantilla de registro para cada acuerdo:** `ID | decisión concreta | alternativa descartada | aprobado por (nombre/rol) | fecha | evidencia (acta/Jira) | módulos notificados | documento/versión actualizados`.

### 8. Coordinación y entrega a integrantes

| Destinatario | Qué debe conocer de KAN-4 |
| --- | --- |
| Samuel (KAN-7/10) | Categorías de votantes, cuentas propias, alta y comprobación de duplicados; administrador ≠ votante. |
| Vicente Bustamante (KAN-11/12/24) | Política de habilitación, carrera/ramo declarado, bloqueo de edición, recuperación y auditoría. |
| Eidan (KAN-9/27/28) | Carreras admitidas, catálogo de ramos y escenarios de prueba para duplicados/permisos. |
| Bastián (KAN-8/13/14) | Calendario, quién opera el evento, elegibilidad de proyectos y autorización de publicación. |
| Álvaro (KAN-19/20/22) | Un voto por evento, controles de identidad/cuenta, vigencia, ponderación y desempates. |
| David (KAN-21/23) | Confirmación, voto previo, resultados privados y fecha/condición de publicación. |
| Marianela y Franccesco | Mantener consistente `docs/KAN-5.md`, mensajes de acceso y estados visibles; no afirmar inicio institucional. |
| Jose Luis (KAN-25) | No publicar cambios técnicos derivados de reglas sin revisión/turno; controlar despliegue y respaldo. |

**Inconsistencia detectada en el código entregado:** `frontend/src/App.tsx` todavía muestra el texto «Acceso institucional requerido», mientras `docs/KAN-5.md` define cuentas propias para el MVP. Solicitar a Franccesco/Marianela que acuerden una redacción correcta antes de publicar esa pantalla. No se ha cambiado la interfaz como parte de KAN-4.

### 9. Verificación de aceptación en Jira KAN-4

- [x] Existe borrador escrito que reúne elegibilidad, duplicados, ventana, pesos, empates, resultados, operadores, datos y alcance.
- [x] El borrador distingue reglas base de propuestas y acuerdos pendientes; no presenta matrícula ni identidad como verificadas.
- [x] El borrador es compatible con el contrato inicial KAN-5 y declara la discrepancia visual conocida.
- [ ] El equipo revisó el texto y acordó qué decisiones se elevan a los docentes.
- [ ] Los docentes/organización resolvieron o dejaron expresamente bloqueadas las decisiones necesarias para una votación real.
- [ ] Se completó la matriz con acuerdos, responsables y evidencia; se comunicaron cambios a los módulos dependientes.
- [ ] Se incorporó la versión revisada al repositorio compartido mediante el turno de publicación y se enlazó en Jira.

**Estado recomendado en Jira ahora:** `EN REVISIÓN` o `EN PROGRESO`, no `HECHO`, hasta cerrar las acciones no completadas. La documentación puede compartirse como versión 0.1 para desbloquear trabajo de diseño sin simular aprobaciones.

### 10. Fuentes del proyecto

- `Requerimientos_Web_UA.pdf`, ERS v0.1 del 3 de noviembre de 2026, especialmente reglas de negocio RN-01 a RN-06, RF-03/RF-04/RF-05, RNF-01/RNF-02 y §13 de preguntas docentes.
- `flujo_trabajo_ProyectoElegidos.pdf`, 4 de noviembre de 2026, ruta de Vicente Rojas (página 15), protocolo de main/VPS y mapa de dependencias.
- `docs/KAN-5.md`, contrato de integración v1.0 presente en el ZIP aportado, especialmente §§1, 3, 4 y 11.
- Código adjunto `ProyectoElegidos-main.zip`, inspección estática del 4 de noviembre de 2026; **no** se ejecutaron pruebas, commits, pushes ni despliegues.

---

**Historial:** v0.1 (2026-11-04): recopilación inicial y matriz para revisión por Vicente Rojas y su equipo.
