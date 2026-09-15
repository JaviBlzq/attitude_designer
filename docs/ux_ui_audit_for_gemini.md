# Auditoría UX/UI y flujo de producto — STK Attitude Designer

**Fecha:** 11 de septiembre de 2026. **Destinatario:** Gemini / equipo de implementación. **Estado:** auditoría y especificación; no implementada.

## Cómo usar este documento

Leer primero las decisiones de producto (§1), los P0 (§3), el contrato Básico/Avanzado (§5) y la semántica temporal (§6). Implementar por entregas siguiendo §12. El [catálogo de ayudas](ux_ui_parameter_help_catalog.md) es parte normativa de esta propuesta: asigna campos, widgets, unidades y microcopy. Las [observaciones reproducidas](ux_audit_evidence/native/observations.json) y las capturas enlazadas son evidencia de la aplicación actual, no mockups de la propuesta.

Convenciones de evidencia: **R** = reproducido ejecutando la aplicación o un caso numérico; **C** = confirmado por lectura del código; **H** = hipótesis o evaluación heurística que requiere prueba con usuarios. Las recomendaciones no se presentan como funcionalidades existentes. P0 significa riesgo de pérdida/inconsistencia de datos o de interpretar/exportar resultados incorrectos; P1 bloquea tareas centrales; P2 dificulta tareas frecuentes; P3 es refinamiento.

## 1. Resumen ejecutivo y decisiones de producto

El producto ya contiene un motor de diseño de perfiles, análisis cinemático, ADCS preliminar, restricciones de payload, estudios y exportación. Su interfaz no hace evidente esa capacidad: distribuye una misma tarea entre paneles de configuración, una lista pequeña, tres niveles de pestañas, métricas densas y controles de reproducción. La apariencia de simulador y los mensajes verdes generales dificultan responder a las preguntas de ingeniería: **qué he programado, qué se va a ejecutar, qué requisitos cumple y qué datos estoy exportando**.

El 3D no es actualmente la superficie mayor: en la prueba nativa ocupó 428 de 1.973 píxeles útiles del splitter, frente a 1.090 del centro. El problema es su presencia permanente, su abundancia de controles y la escasa jerarquía del resumen analítico. Reducirlo por sí solo no resolverá el flujo.

Decisiones recomendadas:

1. Crear dos pestañas de primer nivel, **Análisis Básico** y **Análisis Avanzado**, con un único proyecto, una única selección de segmento y una única revisión de resultados.
2. Básico debe permitir crear/editar un programa sencillo, leer gráficas y métricas, revisar incidencias y exportar una revisión calculada. No será un visor de solo lectura.
3. Avanzado debe permitir modificar todos los parámetros funcionales. Debe usar navegación por categorías e inspector, evitando una sola página enorme y los toggles «Advanced» duplicados.
4. Separar **nivel de interfaz** de **alcance del cálculo**: «Cinemática» / «Cinemática + ADCS preliminar». Abrir Avanzado no activa ADCS ni cambia valores físicos.
5. Elevar la **Cronología de maniobras / Attitude Program** a objeto principal. Distinguir una secuencia explícita de los comandos absolutos/superpuestos del formato heredado.
6. Separar **Hold ordenado**, **dwell en extremos**, **criterio de estabilización** y **pausa de reproducción**. Hoy son conceptos demasiado fáciles de confundir.
7. Vincular validación, gráficas, métricas y exportación a la revisión del proyecto. Ningún verde debe sobrevivir sin indicar que pertenece a un resultado anterior.
8. Incorporar una ayuda contextual `ⓘ` junto a cada parámetro visible, también accesible por teclado y clic. Las instrucciones necesarias para completar una tarea no deben existir únicamente en hover.

La primera entrega debe corregir confianza y trazabilidad; la segunda reorganizar la interfaz; la tercera introducir programación secuencial con migración explícita. El objetivo no requiere reescribir los perfiles científicos ni optimizar rendimiento.

## 2. Alcance, método y evidencia

### 2.1 Trabajo realizado

- Inspección de los paneles Qt, modelos persistidos, composición temporal, validación, visor, gráficos, exportadores y estudios.
- Ejecución de `MainWindow` con proyecto «EO Roll + Pitch Combined» mediante una sonda local y eventos Qt, primero offscreen y después con backend nativo Windows.
- Capturas de Básico, Avanzado, ruedas, resultados ADCS, error de cálculo, scan con Hold y diálogo previo a exportar.
- Pruebas de cambio de modo/fidelidad, edición inválida de ruedas, exportación con entrada inválida, error por referencia Custom incompleta, persistencia de campos de geometría y semántica Scan + Hold.
- Suite existente: `.\.venv\Scripts\python.exe -m pytest -q` → **94 passed, 1 skipped in 4.29s**. Cubre también carga/guardado, edición, creación, presets, archivo STK, ruedas y estudios numéricos.

No se modificó código de producción. La sonda usa proyectos desechables en memoria, sustituye QSettings para no cambiar las preferencias del usuario e intercepta el selector de exportación del caso inválido sin escribir un archivo incorrecto. Los únicos entregables son documentos y evidencia local; la sonda de diagnóstico se encuentra en `.tmp/ux_audit_probe.py`.

### 2.2 Limitaciones explícitas

La inspección nativa y el ejercicio de widgets no equivalen a una prueba moderada con operadores reales. No se verificó uso prolongado, lector de pantalla, todos los DPI ni un STK en ejecución. La integración STK está omitida por falta de su API; la estructura del archivo sí está cubierta por tests. Las capturas offscreen presentan problemas de fuentes y 3D, por lo que **las conclusiones visuales utilizan las capturas nativas**. La captura del diálogo previo se obtuvo instanciándolo sin ventana padre; no usar su fondo exterior claro como evidencia de un fallo de tema en el flujo normal.

### 2.3 Evidencia visual

| Evidencia | Qué muestra |
|---|---|
| [E01 — Básico actual](ux_audit_evidence/native/01_basic_default.png) | Lista, inspector, dos tarjetas métricas, múltiples selectores de gráficas y visor permanente. |
| [E02 — solicitud 1366×768](ux_audit_evidence/native/02_requested_1366x768.png) | La ventana no admite ese tamaño: mínimo observado 1991×800, en coordenadas Qt. |
| [E03 — Avanzado / nave](ux_audit_evidence/native/03_advanced_spacecraft.png) | Mode: Advanced convive con Kinematics Only y otro checkbox Advanced; geometría y manual simultáneos. |
| [E04 — ruedas](ux_audit_evidence/native/04_reaction_wheels.png) | Tabla ancha, sizing extenso, seis acciones alineadas y más configuración bajo scroll. |
| [E05 — ADCS](ux_audit_evidence/native/05_adcs_results.png) | Resumen en párrafo largo, pestañas anidadas y colores diferentes a las gráficas de actitud. |
| [E06 — error](ux_audit_evidence/native/06_error_previous_results.png) | Resultado previo visible después de fallo de cálculo. |
| [E07 — Scan + Hold](ux_audit_evidence/native/07_scan_hold_timeline.png) | Hold presente en la lista, ausente en las pistas; el scan continúa. |
| [E08 — preexport](ux_audit_evidence/native/08_preexport.png) | Checklist y afirmación «100% compliant» sin representar todos los ámbitos de validación. |
| [E09 — registro numérico y de widgets](ux_audit_evidence/native/observations.json) | Reproducciones y medidas sin depender de interpretación de píxeles. |

### 2.4 Recorridos evaluados

| Tarea | Evidencia / resultado actual | Criterio de éxito propuesto |
|---|---|---|
| Abrir app, entender perfil y leer resultados | R: preset calculado; modelo y plots presentes, mínimos de tamaño elevados. | En 10 s identificar proyecto, duración, secuencia, alcance del cálculo y estado. |
| Crear/cargar/guardar proyecto | Tests pasan; C: New/Open/preset sustituyen proyecto sin dirty guard. | Guardar/Descartar/Cancelar antes de reemplazar cambios; preset explicado como reemplazo o inserción. |
| Añadir scan/hold/slew | R/C: lista independiente, tiempos absolutos; duplicar conserva inicio. | Insertar después del seleccionado, ver inicio y final resueltos; deshacer. |
| Scan que se detiene y continúa | R: Hold solapado no detiene scan. | Secuencia visible y ejecutable con parada compatible con continuidad. |
| Básico ↔ Avanzado | R: inicial Basic con 15 columnas de ruedas; tras ida/vuelta oculta 5; checkbox ADCS desincroniza estado. | Dos pestañas estables, una sola fuente de estado, valores preservados. |
| Ajustar nave/ruedas/payload | R/C: acceso disponible, validación y opciones condicionales insuficientes. | Campo inválido localizado; parámetros sin efecto explicados; fuente de inercia visible. |
| Reproducir y localizar un evento | R/C: scrub mueve cursor/3D; no selecciona segmento ni navega a error; ADCS no recibe cursor global. | Un tiempo de inspección común y enlace incidencia → segmento → instante → gráfica. |
| Exportar STK / CSV | Tests de archivo pasan; R: entrada inválida permite llegar al selector STK con solución anterior. | Exportar revisión calculada exacta; mismo gate desde menú, toolbar y botón. |
| Monte Carlo y optimización | Tests numéricos pasan; C: objetivo sin selección de maniobra; resultados sin revisión visible. | Configuración y origen identificados, cancelar explicado, resultado obsoleto no aplicable. |

## 3. Findings priorizados

### P0 — integridad del resultado y del trabajo

| ID | Hallazgo, evidencia y reproducción | Acción concreta | Aceptación |
|---|---|---|---|
| UX-01 | **Exportación disponible con entrada inválida** (R/C). Calcular preset; escribir `invalid` en Max Torque de RW1. Aparece «Invalid ADCS configuration», pero el botón sigue habilitado y `export_stk` llega al selector de archivo. `_ui_changed` retorna antes de invalidar. | Estado de borrador inválido transaccional, revisión del proyecto, gate único en la acción de exportar, no solo en el widget. Mantener la última solución como anterior y rotulada. | AC-01, AC-02. |
| UX-02 | **Verdes y curvas anteriores tras error o desactivar ADCS** (R/C). Elegir Custom sin ejes deja `solution=None`, pero `plots.solution`, `viewer.solution` y «All Kinematic Constraints Met» anteriores. Desactivar ADCS conserva sus curvas y resumen payload. | Estado por ámbito: no calculado / anterior / actual / error / desactivado. Ocultar o sombrear resultados anteriores con su revisión; limpiar badges. | AC-03. |
| UX-03 | **Propiedades no expuestas se sobrescriben** (R/C). Geometría cargada con espesor 0,077 m y eje -X; editar duración devuelve 0,02 m y +Z. `InertiaPanel.geometry()` fija ambos valores. | Preservar todo campo no editado; exponer los funcionales en Avanzado y separar el eje visual del físico. No reconstruir configuración con defaults de campos ocultos. | AC-04. |
| UX-04 | **Sustitución del trabajo sin protección** (C). New/Open/Load Preset reemplazan el proyecto; Delete no tiene undo; no hay dirty-state/QUndoStack. | Guardar/Descartar/Cancelar para reemplazos; deshacer/rehacer para edición de programa y borrado; indicar modificaciones sin guardar. | AC-05. |
| UX-05 | **Estudios aplicables a un proyecto distinto** (C, escenario concurrente pendiente de reproducción específica). Cambiar proyecto o parámetros no invalida `optimization_result`/`monte_carlo_result`; Apply Optimized Result reemplaza el proyecto completo. | Guardar project_id + revision + configuración del estudio; deshabilitar Aplicar al cambiar origen; mostrar diferencia y preservar ediciones ajenas a la propuesta. | AC-06. |

### P1 — tareas centrales y comprensión científica

| ID | Hallazgo y evidencia | Propuesta | Aceptación |
|---|---|---|---|
| UX-06 | **Básico no simplifica el producto** (R/C). Solo se alteran columnas 10–14 y productos cruzados de inercia; avanzado STK, estudios y resto de parámetros permanecen. Estado inicial y toggle no equivalentes. | Dos pestañas de primer nivel y matriz de exposición §5; eliminar toggles duplicados. | AC-07. |
| UX-07 | **Hold no significa pausa del scan** (R/C). Scan ±10°, T=20 s; Hold 30–40 s a 0°: diferencia frente a scan solo = 0°, excursión durante Hold = 20°, sin error. Holds son baseline y comandos posteriores los sobreescriben. | Programación secuencial explícita; etiquetar semántica legacy; no cambiar proyectos existentes al abrirlos. | AC-08, AC-09. |
| UX-08 | **Cronología incompleta y no editable** (R/C). 76–88 px de alto; solo Scan/Slew; no nombre de bloque, selección, zoom, orden, duración editable ni Hold/CSV. | Timeline accesible y tabla sincronizada, todos los tipos y estados; §6. | AC-10. |
| UX-09 | **Ventana superior al espacio de uso habitual** (R). Solicitudes 1520×920 y 1366×768 producen anchura 1991 px; mínimo 1991×800 en backend nativo. | Reorganizar controles en filas adaptables; resumen multilínea; 3D plegable; inspector con scroll propio. No reducir fuentes como solución. | AC-11. |
| UX-10 | **Verificación expresada como certificación general** (C/R). «STK 13 Ready» es estático; «100% compliant» en preexport; verdes cinemáticos sin ADCS; métricas de perfil usan mensajes positivos basados en el tipo. | Estados acotados: «Cinemática: sin incidencias detectadas», «ADCS: no calculado», «Archivo STK: verificaciones locales superadas» y API conectada separada. | AC-12. |
| UX-11 | **Confusión entre derivadas Euler y velocidades físicas** (C). «Roll / p / X» aparenta equivalencia; límite de norma se dibuja como ±límite sobre componentes; resumen de perfil se calcula aparte. | Series inequívocas φ̇/θ̇/ψ̇ y p/q/r; añadir ‖ω‖/‖α‖ para validar normas; distinguir parámetros, estimaciones y picos calculados. | AC-13. |
| UX-12 | **Sin ayudas en parámetros esenciales** (R/C). Sonda: 141 widgets de entrada, solo 2 con `toolTip`; Mission y editor Scan: 0. No se cuentan botones ni celdas como parámetros independientes en esta cifra. | Catálogo completo + `ⓘ` junto a cada label/componente/cabecera editable. | AC-14. |
| UX-13 | **Off-nadir, boresight y cámara pueden inducir una interpretación orbital excesiva** (C). Payload compara R·b con b nominal; no recibe trayectoria orbital. Payload View es cámara fija en (0,0,4). Alineación visual también se aplica a ejes Body/RW. | Nombrar «Desviación respecto al apuntamiento nominal» salvo referencia nadir verificada; ayuda de supuestos; cámara vinculada a LOS o nombre literal; distinguir ejes físicos de alineación de malla. | AC-15. |
| UX-14 | **Duración/orden visual no son los resueltos** (C). Lista conserva inserción, engine ordena comandos; duración de slew por restricciones no es necesariamente `duration_s`; timeline usa ese campo; ciclos con inicio parcial/dwell requieren resolución. | Mostrar inicio/fin calculados por un resolvedor común y diferencia con objetivo; no derivar duración solo multiplicando ciclos en UI. | AC-09, AC-16. |

### P2 — fricción, discoverability y legibilidad

| ID | Problema actual | Mejora concreta |
|---|---|---|
| UX-15 | C: «Load Preset» global reemplaza proyecto; «Presets» local inserta maniobras. Duplicar conserva tiempos y genera solapamiento. | «Nuevo desde plantilla…» / «Insertar plantilla…» / «Duplicar después» y opción avanzada «Copiar en tiempo absoluto». |
| UX-16 | C/R: toolbar con seis pasos más tres grupos de pestañas; número 6 repetido; pasos no son un proceso de avance. | Cabecera de proyecto + dos modos; en Avanzado índice de categorías con estados. Retirar numeración de falsa secuencia. |
| UX-17 | C: parámetros inactivos siguen editables: settling fijo/umbrales, payload desactivado, potencia desactivada, targets de ejes no elegidos; combos con una opción. | Visibilidad condicional por dependencia, resumen de valor conservado y motivo; convertir formatos fijos a texto informativo. |
| UX-18 | C/R: tabla RW ancha, texto libre numérico, coma decimal nativa frente a `float()` de celdas, selección débil. | Tabla de resumen + inspector de rueda; delegados numéricos con locale, validación inline e identidad estable. |
| UX-19 | C: gráficas ADCS sin cursor común; Off-nadir y jitter comparten eje «Value» pese a unidades distintas; bandas de margen fijas 20% aunque cambia warning_margin. | Ejes separados y unidades; cursor común; umbral real configurado; color consistente X/Y/Z y por rueda. |
| UX-20 | C: incidencias en QMessageBox largo, sin navegación ni filtro; se mezclan duplicados de eventos/violaciones. | Panel persistente con severidad, instante, segmento/rueda, valor/límite y «Ir al problema». |
| UX-21 | C/R: texto 7–12 px, HUD minúsculo, etiquetas largas y glyphs variables; contraste no medido como certificación. | Escala tipográfica §8, SVG/íconos nativos, foco claro, color + texto/patrón; verificar DPI y contraste. |
| UX-22 | C: Monte Carlo mezcla nombres internos, σ/rango no explicados, fijo permite spread, Median/P50 duplicados; restricciones de variable no evidentes. | Tabla de incertidumbres con unidad y efecto, etiquetas semánticas, resumen de supuestos y variable no efectiva deshabilitada/explicada. |
| UX-23 | C: optimización no pide maniobra (usa primera elegible); Apply sustituye proyecto; cancelar abandona resultado sin detener CPU ni actualizar claramente el texto. | Selector de segmento, antes/después con unidades, cancelación con estado explícito y alcance real, revisión de origen. |
| UX-24 | C: Reset View sin herramienta visible de zoom/pan en plots; controles de Rate/Accel/Body siempre arriba. | Barra mínima de inspección, ajuste al programa/segmento, zoom temporal y restablecer; controles contextuales de la gráfica activa. |
| UX-25 | C: preexport no incluye resumen ADCS, referencia/época efectivas ni procedencia; avisos truncados a cinco. Botón Proceed no está vinculado a norm/time checks. | Preview export con resumen de todos los ámbitos, lista expandible, archivo frente a conexión STK separados; gate reutilizado. |
| UX-26 | C: cantidad de decimales fija oculta dt pequeños en resumen; «0.00 s» puede representar valor positivo. | Precisión significativa dependiente de escala, unidad siempre visible; no redondear límites pequeños a cero. |
| UX-27 | C: edición en cada tecla revalida proyecto; nombre del editor no refresca inmediatamente label de lista; se aplica todo el formulario. | Borrador de campo, commit definido y transacción agrupada; actualizar todos los nombres por ID; no perder selección. |

### P3 — refinamientos

| ID | Mejora | Justificación |
|---|---|---|
| UX-28 | Guardar layout por modo, sección e inspector; botón «Restablecer espacio de trabajo». | Actualmente solo geometría de ventana se persiste. |
| UX-29 | Plantillas con miniatura de curva y descripción del resultado, favoritos y nombres editables. | Facilita comenzar sin conocer nombres matemáticos de perfiles. |
| UX-30 | Recorrido opcional «Crear → Revisar → Exportar» y búsqueda de parámetros en Avanzado. | Acelera descubrimiento sin convertirse en un wizard obligatorio. |
| UX-31 | Exportación de vista de análisis y snapshot de configuración/revisión en informe. | Facilita review y colaboración; implementar después de arreglar procedencia. |

## 4. Arquitectura de información propuesta

Objeto central: **Proyecto → Programa de actitud → Segmentos → Resultado calculado → Validación → Exportación**. Nave, límites y payload son contexto del análisis del programa; el modelo 3D es una representación auxiliar.

```text
STK Attitude Designer — [Proyecto] [modificado] [Guardar] [Exportar…]
├─ Análisis Básico
│  ├─ Resumen del programa / alcance del cálculo / revisión
│  ├─ Gráficas + métricas clave + cronología
│  ├─ Inspector esencial del segmento seleccionado
│  └─ Incidencias + vista 3D plegable
└─ Análisis Avanzado
   ├─ Programa y perfiles
   ├─ Misión y referencia
   ├─ Límites cinemáticos
   ├─ Nave: geometría e inercia
   ├─ Actuadores: ruedas, perturbaciones, desaturación
   ├─ Payload: estabilización, exposición, pointing, jitter
   ├─ Potencia
   ├─ Estudios: robustez / optimización
   ├─ Exportación e integración STK
   └─ Visualización y convenciones
```

No crear proyectos separados por modo ni duplicar formularios con estados locales independientes. Una navegación lateral en Avanzado expone categorías con avisos, conservando a la derecha un resumen/gráfica contextual. En pantallas compactas, el inspector es un drawer o panel conmutado; el selector de modo nunca desaparece en un menú de overflow.

Acciones globales: Nuevo, Abrir, Guardar, Deshacer/Rehacer, Exportar. «Plantillas» distingue reemplazar proyecto e insertar segmentos. El acceso a export básico abre el mismo diálogo de validación; la configuración detallada pertenece a Avanzado.

## 5. Contrato de Análisis Básico vs Análisis Avanzado

### 5.1 Qué se ve en Básico

Primer viewport: nombre y estado de guardado; resumen textual del programa; selector de alcance del cálculo y etiqueta de revisión; curvas de ángulo y velocidad física; cuatro tarjetas; cronología; inspector esencial; estado principal de validación. 3D cerrado por defecto, con botón «Vista 3D» y tamaño recordado cuando el usuario lo abre.

Tarjetas principales: duración resuelta [s], pico ‖ω‖ [°/s], pico ‖α‖ [°/s²], incidencias por ámbito. Si ADCS está activo, una segunda fila contextual muestra margen mínimo de actuadores [%] y ventana útil payload [s / %]; potencia/jitter adicionales por expansión. No mostrar margen 0% ni energía 0 Wh cuando ese análisis no se ejecutó: mostrar «No calculado» o «Desactivado».

Inspector básico con máximo aproximado de 6–8 filas por tipo, como objetivo de diseño y no umbral científico:

| Grupo | Básico | Avanzado |
|---|---|---|
| Proyecto | Nombre editable; duración del programa resuelta; referencia y dt en resumen de solo lectura. Horizonte editable si la secuencia usa «Hasta el final». | Época UTC, horizonte, dt, cuerpo central, referencia, ejes STK. |
| Alcance del cálculo | Selector Cinemática / Cinemática + ADCS preliminar con ayuda; vínculo «Revisar nave y supuestos». | Mismo selector, sin cambiar por la pestaña. |
| Segmento común | Nombre, tipo, habilitado, duración/ciclos; «Después del anterior» implícito y fin resuelto. | Inicio absoluto, ancla, offset, pertenencia a grupo, política de repetición/fin y overrides. |
| Scan | Eje, mínimo, máximo, forma sencilla, definir por período o velocidad, duración/ciclos; detenerse en extremos mediante opción contextual. | Todas las formas, restricciones de rate/accel/jerk, estado inicial, dirección, dwell mínimo/máximo, semántica de repetición y diagnóstico. |
| Slew | Ejes activos, objetivos de esos ejes, duración o «Automática», forma preseleccionada explicada. | Perfil completo, modo temporal, límites locales, sincronización y duración resuelta por eje. |
| Hold | Duración, «Mantener actitud de entrada» por defecto; actitud resultante en lectura. | Actitud explícita, ejes/grupo y diagnóstico de transición. Si cambia actitud, proponer Slew previo. |
| CSV | Segmento visible, nombre/origen y estado; abrir inspector avanzado para reemplazar. | Archivo, columnas, unidades, referencia, rango temporal y ejes importados; validación antes de aplicar. |
| Gráficas | Ángulo y velocidad física como elección rápida; aceleración expandible; cursor y selección temporal. | Todas las series, derivadas Euler, p/q/r, jerk, torque, ruedas, márgenes, payload y potencia. |
| Límites | Estado, umbral que falla, pico y «Editar límite…». | Seis límites, enabled/valor y política de severidad/export explícita. |
| Nave y ADCS | Resumen de origen de inercia, configuración RW, supuestos; resultados si se calcularon. | Masa, geometría completa, seis términos de inercia, todos los campos de ruedas y modelos de carga. |
| Payload/potencia | Usabilidad/ventanas y energía cuando proceda; ayuda sobre supuestos. | Todos los parámetros de settling, exposición, RSS, jitter y potencia. |
| Estudios | Último resultado actual resumido y enlace, sin controles de incertidumbre. | Configurar, lanzar, cancelar, comparar y aplicar; selección de maniobra y revisión. |
| Exportación | Botón global + revisión previa + formato de salida habitual. | Configuración STK, interpolación, metadatos, CSV/JSON/Markdown, ruta del objeto STK. |
| Visor | Mostrar/ocultar, reset de cámara, orientación actual y leyenda compacta. | Modelo, alineación visual, ejes, boresight, escala, grid, preferencias FPS. |

### 5.2 Intercambio entre modos

Cambiar de pestaña conserva proyecto/revisión, tiempo del cursor, segmento seleccionado, scroll, zoom temporal y valores no visibles. No genera un cambio físico ni un nuevo análisis. Si hay un campo a medio escribir, validar su borrador y mantenerlo identificado; no convertirlo silenciosamente en cero ni descartar texto. Errores de Avanzado siguen visibles como incidencia resumida en Básico.

«Editar límite» desde Básico abre Avanzado en el parámetro exacto, con foco y resalte temporal. «Volver al análisis» devuelve a la gráfica y segmento previos. Configuraciones personalizadas se resumen como «Ajustes avanzados activos: inercia manual, 4 ruedas, payload…». No se restablecen defaults por ocultarlos.

Hay tres dimensiones distintas: interfaz Básico/Avanzado; alcance Cinemática/ADCS; fuente de inercia Manual/Geometría. Cambiar cualquiera debe explicar solo su efecto correspondiente. Desaparecen «Mode A», «Mode B» y los dos checkboxes «Advanced» genéricos.

### 5.3 Dependencias visibles

En «Definir por período», período es input y velocidad pico es resultado; en «Definir por velocidad», ocurre lo inverso. Restricciones locales visibles solo si el perfil/modo las utiliza. Un valor preservado pero inactivo se muestra al expandir «Valores no utilizados», con explicación; nunca se presenta como restricción aplicada.

Settling fijo muestra su tiempo; settling por umbrales muestra rate, accel y ventana. Payload/potencia desactivados contraen parámetros y mantienen un resumen. Targets de ejes no activos se ocultan en Básico y se deshabilitan con explicación en Avanzado. Los tres valores de una terna llevan X/Y/Z o Roll/Pitch/Yaw explícitos.

## 6. Attitude Program / Cronología de Maniobras

### 6.1 Modelo conceptual

Un **programa** expresa qué actitud se desea a lo largo del tiempo. Un **segmento** es Scan, Slew, Hold o CSV; tiene ID estable, nombre, estado habilitado, referencia, ejes afectados y parámetros. Un **grupo de repetición** repite una subsecuencia. Un **grupo paralelo** coordina comandos de ejes distintos. Un **intervalo resuelto** contiene inicio, final, duración real, actitud/velocidad de entrada y salida, incidencias y origen segment_id. Una **revisión calculada** reúne programa resuelto, arrays y validación.

El orden de la lista debe coincidir con el orden temporal en secuencia; no basta con ordenar tarjetas visualmente. Inicio por defecto = fin del anterior. Avanzado permite anclar a un instante absoluto, después de un segmento o dentro de un grupo, con offset [s]. Rechazar ciclos de dependencias. Cada segmento muestra inicio/fin absolutos resueltos aunque se configure de forma relativa.

La secuencia principal gobierna la actitud completa. El grupo paralelo permite Roll + Pitch simultáneos, sin sumar arbitrariamente rotaciones ni dos comandos sobre el mismo eje. En Básico un paralelo existente aparece como bloque «Movimiento combinado» editable en Avanzado; los ejes no comandados mantienen la actitud de entrada.

### 6.2 Diferenciar cuatro conceptos

| Concepto | Semántica y microcopy |
|---|---|
| Hold | «Mantener una actitud constante durante este segmento». No corrige instantáneamente una actitud distinta ni simula un controlador. |
| Dwell de scan | «Permanecer en un extremo antes de invertir el sentido». Forma parte del período del patrón, no es un Hold global sobrepuesto. |
| Estabilización (settling) | «Evaluar desde cuándo se cumplen las condiciones de estabilidad». Es un resultado/modelo de criterio; no añade frenado ni modifica la orden de actitud. |
| Pausa de reproducción | «Detener la animación en este instante». Solo visual, nunca crea un segmento. |

No denominar Hold «Station-keeping», término que sugiere mantenimiento orbital. No llamar «Estabilizar» a una pausa que oculta que faltan trayectoria de frenado y condiciones de entrada.

### 6.3 Flujo principal: programar scan / hold / slew / scan

1. Nuevo programa → plantilla «Barrido periódico con pausas» o «Secuencia vacía».
2. Insertar Scan; elegir eje, rango, forma y período/velocidad. Mostrar una miniatura de ciclo y los valores calculados.
3. Elegir «Repetir 3 ciclos completos». El panel informa dónde finaliza y en qué actitud/velocidad.
4. «Añadir después → Hold» hereda la actitud final y pide duración. Validar continuidad antes de aprobar la inserción.
5. Añadir Slew a nueva actitud; elegir duración o «Resolver con restricciones». Mostrar fin provisional → resuelto.
6. Añadir Scan posterior, con inicio compatible y sentido elegido. No reiniciar a mínimo si eso crea un salto.
7. Revisar cronología, curvas y estados; navegar a cada frontera. Exportar la revisión actual.

Ejemplo verificable de referencia (propuesta; los perfiles deben comprobarse al resolver):

| Segmento | Intervalo | Orden | Estado esperado |
|---|---|---|---|
| S1 Scan | 0–60 s | Roll −10…+10°, sinusoidal, T=20 s, 3 ciclos, empieza en mínimo. | Termina en −10° con velocidad cero; continuidad de aceleración debe diagnosticarse. |
| S2 Hold | 60–70 s | Mantener actitud de entrada −10°. | Roll constante; velocidad/accel ordenadas cero en el interior. |
| S3 Slew | 70–90 s | Roll de −10° a +5°, duración 20 s, perfil suave. | Fin +5° y velocidad cero; límites aplicados verificados por cálculo. |
| S4 Scan | 90–150 s | Roll −5…+5°, T=20 s, 3 ciclos, empieza en máximo y decrece. | Primera actitud +5°; continuidad de velocidad; validar aceleración en la unión. |

Para detenerse cada cierto tiempo: grupo `[Scan 2 ciclos de 20 s → Hold 5 s] × 4`, duración base **180 s**, siempre que cada scan resuelto dure 40 s y las transiciones no requieran tiempo adicional. El resumen debe distinguir duración base, transiciones insertadas y duración final. Dwell interno y Hold del grupo no se contabilizan dos veces.

### 6.4 Pausar y reanudar sin falsificar la física

La primera entrega de programación soporta pausas en una **frontera de tramo compatible**: habitualmente extremo con velocidad cero. Sinusoidal garantiza cero velocidad en el extremo, pero no necesariamente cero aceleración para conectar un Hold; informar de ese salto y de la política aplicable. S-Curve/Quintic deben validarse con sus condiciones de contorno reales.

«Insertar pausa aquí» sobre un punto con velocidad no nula abre una propuesta: desplazar al siguiente punto de parada válido o crear una transición calculada. La transición arbitraria requiere un perfil capaz de respetar estado de entrada (actitud, velocidad y, según contrato, aceleración). Los perfiles rest-to-rest existentes no justifican asumir esa capacidad. Si no hay solver compatible, deshabilitar «Frenar aquí» explicando por qué; no fingir una solución mediante concatenación.

Al reanudar, ofrecer explícitamente «Continuar el patrón desde el estado de salida» o «Reiniciar ciclo con transición». La fase del patrón pausado queda congelada durante el Hold; una política de fase que avance con el tiempo global es opción avanzada futura y debe producir una transición si el estado no coincide. Distinguir parámetro de fase efectivo del `phase_deg` legacy que no gobierna `_scan_sample` actualmente.

### 6.5 Widgets e interacción temporal

- Tabla/lista de segmentos: tipo + nombre + ejes + inicio + duración + fin + estado. Selección por ID; renombrado coherente; multiselección opcional posterior.
- Timeline con regla superior [s], zoom, ajuste a programa/selección, desplazamiento horizontal y pistas de órdenes Roll/Pitch/Yaw. Fila de grupos/secuencia arriba; filas de resultados de estabilidad/usabilidad debajo, etiquetadas como calculadas.
- Todos los segmentos se representan: Hold de actitud completa ocupa tres pistas con un ID compartido; CSV sus ejes importados; deshabilitado aparece atenuado en la tabla con duración no ejecutada según política.
- Click en bloque selecciona; click/drag en regla mueve tiempo; drag del centro reordena o mueve según modo; handles editan inicio/final. No usar el mismo gesto para scrub y mover un segmento.
- En modo secuencia, reordenar desplaza segmentos posteriores (ripple) con preview de cambios. En modo absoluto, mover cambia solo el inicio y revela conflictos; un candado fija anclas.
- Snap a fronteras/instantes configurados; mostrar valor numérico exacto y permitir desactivar snap. El usuario puede completar todo por teclado/tabla sin arrastrar.
- Tooltip de bloque: tipo, nombre, ejes, [inicio, fin], duración resuelta, estado inicial/final, perfil y revisión. Doble click abre inspector.
- Estado visual por texto/ícono además de color: borrador, pendiente, calculado, advertencia, conflicto, deshabilitado, fuera del horizonte. Selección y cursor son estados distintos.
- Eventos de máximo/violación aparecen como marcadores con tiempo; seleccionar uno centra la gráfica y resalta campo o rueda causante.

### 6.6 Contrato de límites temporales y conflictos

| Situación | Comportamiento propuesto |
|---|---|
| Dos órdenes simultáneas sobre un eje | Conflicto bloqueante de composición. Mostrar ambos IDs e intervalo exacto; ofrecer mover/deshabilitar. |
| Órdenes en ejes diferentes | Permitidas dentro de grupo paralelo o en legacy; validar cinemática acoplada y límites de norma. |
| Contacto en frontera | Intervalos conceptuales [inicio, fin), muestra final del programa incluida una vez. Verificar continuidad de orientación mediante rotaciones, no restas Euler simples. |
| Hold que pide otra orientación | No saltar; proponer Slew antes del Hold y mostrar tiempo añadido, o registrar discontinuidad ideal explícita según política. |
| Hueco temporal | Política explícita «Mantener última actitud»; representar el intervalo implícito en gris, convertirlo en Hold si el usuario lo solicita. |
| Inicio sin predecesor | Actitud inicial del programa explícita; no asumir siempre 0° en ejes no definidos sin mostrarlo. |
| Scan hasta final seguido de segmento | Pedir acotar el scan por duración/ciclos o ubicar el nuevo segmento; no superponer automáticamente. |
| Segmento que excede horizonte | Avisar fin programado frente a fin analizado; extender horizonte o recortar de forma explícita. No ocultar la parte no simulada. |
| Duración por restricciones | Mostrar provisional y resuelta; recalcular dependientes; si choca con ancla fija, conflicto. |
| Deshabilitar un segmento secuencial | Por defecto sacar de ejecución y cerrar el hueco; preview de efecto y undo. Legacy mantiene tiempos absolutos existentes. |
| Ciclos fraccionarios / inicio central | Avanzado; mostrar número de tramos y fin real; no etiquetar «ciclo completo» a una fracción. |
| Repetición anidada/cíclica | Inicialmente limitar profundidad a un grupo; rechazar referencias recursivas. |
| CSV incompatible o ausente | Mantener bloque y fuente visibles con error reparable; no sustituir por una actitud cero. |
| Salto de orientación/velocidad/accel | Reportar magnitud, unidad, frontera y posible efecto; distinguir discontinuidad ideal permitida de conflicto estructural. |

### 6.7 Resolución y migración necesarias

Esta propuesta sí necesita una extensión puntual del contrato temporal; no es solo una nueva apariencia para `QListWidget`. El motor actual aplica Holds como baseline antes de todos los comandos y permite que un scan deje un valor constante posterior que sobreescribe Holds posteriores. **No compilar una secuencia nueva a la lista legacy y asumir que conserva la semántica del programa.**

Introducir un modelo de programa versionado y un resolvedor compartido para timeline, métricas, cálculo y export. Resolver duración real desde actitud de entrada y perfil, en orden de dependencias. Mantener los perfiles y operaciones numéricas existentes cuando sus condiciones sean compatibles. Añadir una composición secuencial explícita para segmentos nuevos, con ownership temporal, en una entrega separada y probada.

Lectura de v1/v2/v3 conserva modo «Comandos absolutos heredados»: tiempos, orden de aplicación de Holds, superposición por ejes y orientaciones calculadas idénticos. «Convertir a programa secuencial…» crea copia, muestra diferencias y pide confirmación de la transformación concreta. No convertir Holds baseline en pausas ni reordenar automáticamente segmentos con solapes. Un v4 o extensión versionada requiere actualizar validación/import/export de proyecto; no alterar las keys científicas o enums solo para traducir labels.

## 7. Validación, métricas y exportación como flujo único

### 7.1 Estado de resultado

```text
Edición → Borrador inválido ── corregir ──┐
       → Pendiente → Calculando → Actual válido / Actual con avisos / Fallo
                               └─ llega revisión anterior → descartar commit

Último resultado válido puede conservarse como «Anterior, revisión N».
Exportar actual exige proyecto/revisión/alcance iguales a los del resultado.
```

Separar validez estructural del programa, límites cinemáticos, capacidad de actuadores, usabilidad de payload y verificaciones del archivo. Un archivo exportable puede contener una trayectoria con avisos permitidos; no usar «feasible» como sinónimo de exportable. Actualmente los excesos cinemáticos se generan como WARNING: la propuesta debe reflejar esa política existente y cualquier endurecimiento requiere decisión explícita, no cambio silencioso en un label.

Panel de incidencias: `Severidad | Ámbito | Segmento/Rueda | t [s] | Medido | Umbral | Mensaje | Ir a`. Agrupar eventos repetidos por intervalo si la información existe; de lo contrario señalar que solo se reporta el pico. No inventar duración de exceso a partir de un evento puntual.

### 7.2 Métricas

Una tarjeta debe distinguir **orden configurada**, **estimación del perfil** y **pico medido en la solución**. Mostrar ámbito (segmento seleccionado/programa completo), revisión, unidades y enlace al instante del pico. El actual `MetricsPanel.set_maneuver` calcula fórmulas aparte y puede enseñar `max_rate_deg_s` en triángulo definido por período o `duration_s` en slew calculado por restricciones: no usar esos valores como verdad del timeline.

Las gráficas de norma deben compararse con límites de norma; las de componentes pueden mostrar referencias, pero sin sugerir que cumplir cada una garantiza cumplir la norma. Payload off-nadir [°] y jitter [arcsec] necesitan gráficas/ejes separados. Potencia [W] y energía [Wh] son magnitudes distintas. Distinguir porcentaje de tiempo usable de número de exposiciones efectivamente programadas.

### 7.3 Exportación

Un botón «Exportar…» ofrece STK .a y salidas analíticas; los accesos rápidos invocan la misma validación. Preview: nombre del proyecto, revisión, fecha de cálculo, rango temporal real, número de muestras, dt nominal y fronteras extra, referencia/cuerpo/época, formato y convención, alcance ADCS y avisos. Mostrar «API de STK no disponible; puede exportar el archivo» cuando proceda.

Errores de formato, datos no actuales o composición bloquean. Avisos físicos siguen la política visible; para actuar sobre ellos proporcionar «Revisar incidencias». No exigir aceptación ritual de todo; sí decisión explícita al exportar con avisos relevantes. Éxito: archivo, samples, frame y revisión, «Abrir carpeta» opcional. La conexión a una sesión de STK y carga en un satélite es una acción separada que identifica su destino.

## 8. Layout, labels y microinteracciones

### 8.1 Wireframe Básico, objetivo 1366×768

```text
┌ STK Attitude Designer · Programa EO [modificado] ─ [Deshacer] [Guardar] [Exportar…] ┐
│ [ ANÁLISIS BÁSICO ] [ Análisis Avanzado ]       Cálculo: [Cinemática v]  r12 actual │
├─────────────────────────────────────────────────────────────────────────────────┤
│ Scan 3 ciclos → Hold 10 s → Slew +5° → Scan 3 ciclos          [Vista 3D ▸]         │
│ Duración 150 s   Pico ‖ω‖ 3,14 °/s   Pico ‖α‖ … °/s²   [1 aviso · Revisar]        │
├───────────────────────────────────────────────────────┬─────────────────────────┤
│ Ángulo [°]         Roll —  Pitch --  Yaw ··             │ Segmento 2 · Hold       │
│              curvas + selección temporal              │ Nombre       [Pausa] ⓘ  │
│                                                       │ Duración     [10 s] ⓘ   │
│ Velocidad física [°/s]      ‖ω‖ + límite                │ Actitud: heredada ⓘ     │
│              cursor común t = 65,00 s                  │ Roll = −10° (lectura)   │
│ [Ajustar programa] [Ajustar selección] [Más gráficas]    │ [Editar en Avanzado]    │
├───────────────────────────────────────────────────────┴─────────────────────────┤
│ Cronología      [+ Segmento] [Repetir grupo] [− Zoom +] [Ajustar]                 │
│ 0                 60   70          90                              150 s         │
│ [      SCAN 1     ][HOLD][ SLEW 3   ][             SCAN 4             ]           │
│ [▶ Reproducir] [Inicio] [t: 65,00 s ⓘ] [1× ⓘ] [Bucle ⓘ]                        │
└─────────────────────────────────────────────────────────────────────────────────┘
```

Objetivos de reparto, adaptables: cabecera/resumen 15–20% alto, gráficas 45–55%, cronología 20–25%, estado/reproducción restante. Inspector 280–340 px cuando cabe; si no, conmutar con lista o abrir lateral sin comprimir gráficas por debajo de su legibilidad. No codificar estos porcentajes como tamaños mínimos fijos de widgets.

### 8.2 Wireframe Avanzado

```text
┌ Proyecto EO [Guardar] [Exportar…] ─ [Análisis Básico] [ ANÁLISIS AVANZADO ] ───────┐
│ [Buscar parámetro…]    Cálculo [Cinemática + ADCS preliminar]    Revisión 12       │
├────────────────────┬───────────────────────────────────────┬───────────────────┤
│ Programa y perfiles│ Actuadores > Rueda RW-2                │ Resultado actual  │
│ Misión y referencia│ [Resumen de ruedas] [Añadir] [Importar] │ Margen mínimo 12% │
│ Límites            │ Nombre           [RW-2] ⓘ              │ Torque / momentum │
│ Nave               │ Eje cuerpo       X [ ]ⓘ Y [ ]ⓘ Z [ ]ⓘ │ curva contextual  │
│ > Actuadores  ⚠1   │ Torque máximo    [0,08 N·m] ⓘ          │                   │
│ Payload            │ Momento máximo   [4 N·m·s] ⓘ           │ Aviso: RW-2, t=…  │
│ Potencia           │ Velocidad máx.   [6000 rpm] ⓘ          │ [Ir al instante]  │
│ Estudios           │ ▸ Asignación, derating y potencia      │ [Volver a Básico] │
│ Exportación STK    │ [Valores conservados no activos]       │                   │
│ Visualización      │                                        │                   │
├────────────────────┴───────────────────────────────────────┴───────────────────┤
│ Cronología compacta · mismo segmento/cursor       [Incidencias: 0 error, 1 aviso]│
└───────────────────────────────────────────────────────────────────────────────┘
```

En pantallas estrechas el gráfico contextual se sitúa debajo o se abre como vista conmutable; la navegación lateral no obliga a mantener tres columnas.

### 8.3 Wireframe programación de pausa

```text
Insertar pausa en Scan 1, t solicitado = 27,0 s
Estado: Roll = +5,88°; velocidad ≠ 0. No se puede conectar Hold sin transición.

(●) En siguiente punto de parada compatible: t = [resuelto] s
( ) Frenar desde este estado [no disponible si el perfil no soporta el contorno]

Hold [5,0 s] ⓘ    Reanudar [Continuar patrón desde salida v] ⓘ
Antes: [Scan continuo......................................................]
Después propuesto: [Scan A][transición si requerida][Hold][Scan B...........]
Cambios: fin de programa [anterior] → [resuelto]; [N] segmentos desplazados.
                         [Cancelar] [Insertar pausa]
```

### 8.4 Labels y microinteracciones concretas

| Actual | Propuesto |
|---|---|
| Mode: Basic / Advanced | Análisis Básico / Análisis Avanzado, siempre visibles. |
| Analysis Fidelity | Alcance del cálculo. |
| Kinematics Only | Cinemática; ayuda «Sin evaluación de actuadores». |
| Preliminary ADCS | Cinemática + ADCS preliminar. |
| Station-Keeping Attitude Hold | Mantener actitud (Hold). |
| Periodic Scan / Pendulum | Barrido periódico (Scan); plantilla «Péndulo». |
| Slew Maneuver | Reorientación (Slew). |
| Range Min / Max | Ángulo mínimo / Ángulo máximo [°]. |
| Angular Rate | Velocidad de barrido [°/s], «constante» o «pico» según perfil. |
| Timing Mode | Duración definida / Duración por restricciones. |
| Define By | Definir movimiento por: Período / Velocidad / Restricciones. |
| Entire Simulation | Hasta el final del programa; indicar tiempo restante. |
| Cross-Check | Resumen del segmento; estimado/calculado explícitos. |
| Feasible / ALL CONSTRAINTS VALID | Estado específico por ámbito y revisión. |
| Mode A / Mode B | Inercia manual / Estimada desde geometría. |
| Proxy base / Speed coefficient | Jitter base [arcsec] / Sensibilidad a velocidad normalizada [arcsec]. |
| STK 13 Ready | Exportación .a disponible; conexión STK en estado separado. |
| Playback playback rate multiplier | Velocidad de reproducción; no modifica la maniobra. |

Para campos numéricos usar unidades visibles, signo cuando aporta información, validación local al confirmar y soporte consistente de locale. La precisión visual no limita la precisión persistida; no normalizar ángulos a ±180° sin preservar la intención de múltiples vueltas. Escape revierte el borrador del campo; Enter confirma; Tab cambia de campo; Space/Home solo controlan reproducción fuera de editores que consumen esas teclas. Confirmaciones solo para sustituciones concretas y conversiones semánticas; operaciones rutinarias reversibles usan undo.

Tipografía objetivo: texto de formulario 13–14 px lógicos, notas al menos 12, encabezados 16–18; valores importantes 18–24 sin convertir todo el dashboard en tarjetas grandes. Validar a 100/125/150/200% DPI; evitar anchuras mínimas derivadas de párrafos sin wrap. La paleta diferencia canales y estados, pero canales y severidades no comparten significado exclusivamente por color.

## 9. Sistema de ayudas y catálogo

El [catálogo por parámetro](ux_ui_parameter_help_catalog.md) especifica labels, texto de hover, unidades, widget y modo. No usar un texto genérico «Introduce el valor» ni dejar los detalles físicos solo en el diálogo Conventions.

Contrato del componente de ayuda:

- `ⓘ` vectorial pequeño al lado derecho del label; superficie de interacción objetivo 24×24 px lógicos, ajustable por DPI. No usar glifos emoji como único recurso.
- Hover o foco muestra 1–3 frases: significado, efecto y unidad; para magnitudes proxy incluye alcance real. Clic/Enter fija una ayuda ampliada; Escape cierra sin cambiar el parámetro.
- Ayuda desplazable/seleccionable si es larga; no desaparecer al entrar con el puntero. Posición que no tape valor ni mensaje de error. Un error necesario permanece inline.
- Nombre accesible «Ayuda: [parámetro]» y relación con campo; grupo XYZ tiene ayuda por componente o nombre accesible y texto específico en cada input. En tabla: ayuda en cada cabecera y equivalente desde la celda enfocada.
- `field_id` estable identifica ayuda e input; textos visibles traducibles sin cambiar claves de archivos. Los toggles de activación también requieren ayuda sobre qué se omite al desactivar.
- Implementar una pequeña fuente central de metadatos (label, unit, help, applicability) y pruebas de cobertura de campos visibles; no generar todo el producto automáticamente desde dataclasses sin excepciones UX.

Las reglas de contenido al hover/foco se apoyan en la guía de [W3C sobre contenido al hover o foco](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html): debe poder descartarse y recorrerse, y permanecer mientras se interactúa. Se adopta como referencia de diseño, sin afirmar conformidad WCAG de la app desktop. La alternativa a codificar información solo por color sigue la [guía de uso de color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html). Para el componente Qt usar las capacidades descritas en [Accessibility de Qt](https://doc.qt.io/qt-6/accessible.html), con validación manual de la tecnología asistiva elegida.

## 10. Criterios de aceptación testables para Gemini

| ID | Dado / acción / resultado esperado | Validación sugerida |
|---|---|---|
| AC-01 | Dado resultado actual, escribir texto inválido en torque RW. Estado borrador inválido, campo identificado, ninguna exportación actual disponible. | Qt: botón, menú, toolbar y llamada a acción no llegan a selector/escritor. |
| AC-02 | Editar parámetro durante cálculo. Solo resultado de la revisión vigente puede marcarse actual/exportarse; comprobar también los 180 ms antes de lanzar el siguiente worker. | Worker controlado con barreras; revisiones y metadata del archivo coinciden. |
| AC-03 | Desactivar ADCS o provocar error con Custom vacío. Curvas/KPIs previos se ocultan o dicen «Anterior rN», no mantienen estado actual verde. | Comprobar referencias, labels y acciones; captura nativa. |
| AC-04 | Abrir proyecto con valores no predeterminados en todos los campos, cambiar nombre/duración/modo y guardar. Solo valores editados cambian; espesor 0,077 y eje -X se conservan. | Round-trip JSON por claves, con whitelist de cambios intencionales. |
| AC-05 | Modificar, borrar, New/Open/plantilla/cerrar. Undo recupera ID/orden/parámetros; Cancelar reemplazo mantiene proyecto; Guardar respeta destino. | Pruebas de secuencias de acciones Qt y comparación del proyecto. |
| AC-06 | Optimizar rN, editar otro parámetro o abrir proyecto B, intentar aplicar. Bloqueado con «Resultado de otra revisión»; no se reemplaza B. | Tests de project_id/revision; comparación antes/después autorizada. |
| AC-07 | Inicio, carga de proyecto avanzado, ida/vuelta de pestañas. Solo dos modos; Básico cumple matriz; todos los valores permanecen; fidelidad no cambia. | Visibilidad de widgets por field_id y hashes científicos invariantes. |
| AC-08 | Construir el ejemplo S1–S4. Duración 150 s si perfiles factibles; Hold constante; fases siguientes aparecen a tiempos resueltos; todos los bloques visibles. | Tests de programa/arrays + Qt; orientación y velocidad en fronteras. |
| AC-09 | Cambiar duración/restricciones de S1 en secuencia y con ancla absoluta posterior. Dependientes se desplazan o conflicto explícito; ningún fin visual usa un valor nominal obsoleto. | Comparar resolvedor, timeline, tabla y arrays por segmento. |
| AC-10 | Scan/Hold/Slew/CSV, paralelo y deshabilitado. Selección click y teclado sincroniza tabla/inspector/plots; regla mueve cursor sin editar. | Eventos de ratón/teclado y estados por IDs, no pixel-perfect. |
| AC-11 | Ventana 1366×768 y 1920×1080; DPI 100/125/150/200%. Exportar, modos, cronología y valores clave accesibles; scroll de formulario local; ningún mínimo fuerza >área disponible. | Matriz manual nativa, registro de geometrías y screenshots. |
| AC-12 | Cinemática válida con ADCS omitido, margen RW negativo y avisos permitidos, API ausente. Cada ámbito muestra su propio estado; no «100%» ni ready estático. | Fixtures de estados y pruebas textuales. |
| AC-13 | Rotación combinada con componentes bajo límite pero norma excedida. Gráfica de norma y aviso coinciden; Euler y body diferenciados. | Datos sintéticos y comparación con validación canónica. |
| AC-14 | Recorrer todos los parámetros visibles de ambos modos y tablas. Cada uno tiene ayuda específica con significado/unidad, accesible por hover y teclado; Escape no modifica valor. | Cobertura field_id/catálogo + revisión humana y teclado. |
| AC-15 | Cambiar boresight, frame, alineación visual y cámara. Labels reflejan referencia real; alineación no cambia arrays/export; ayudas no prometen geolocalización ni dinámica de control. | Tests de invariantes y comprobación de cámara/ejes en 3D. |
| AC-16 | Slew por restricciones con duración nominal distinta a real; scan desde centro con dwell/ciclos. Tabla/cronología/KPIs usan tiempos resueltos coincidentes con engine. | Fixtures de perfiles y fronteras, tolerancias científicas existentes. |
| AC-17 | Coma/punto decimal según locale, magnitudes pequeñas, ángulos >360°, edición parcial. No excepción ni truncado silencioso; valor persistido explicado. | Locale es_ES/en_US y tests de delegados; errores inline. |
| AC-18 | Límite de margen cambia a 35%. Badge y banda de gráfica usan 35%; off-nadir/jitter con ejes/unidades distintos. | Inspección de datos de gráficos y labels. |
| AC-19 | Cancelar estudio, concluir worker tardío y lanzar otro. Mostrar Cancelado; tardío no sustituye resultado; alcance de cancelación coincide con funcionamiento implementado. | Worker lento controlado y estado de UI. |
| AC-20 | Programa legacy con Hold baseline y comandos solapados en diferentes ejes. Abrir/guardar no modifica arrays; conversión secuencial crea copia y preview. | Fixtures v1/v2/v3, orientaciones físicas, tiempos y metadata. |
| AC-21 | Exportar revisión actual con avisos permitidos, cancelar diálogo y exportar CSV/JSON/Markdown. Estado y feedback coherentes; ningún resultado de estudio obsoleto aparece como actual en informe. | Archivos temporales y round-trip, sin requerir STK instalado. |
| AC-22 | Hold se inserta en scan con velocidad no cero. Mostrar transición necesaria o próximo punto compatible; no simular frenado instantáneo. | Condiciones de contorno/estado resuelto, no solo continuidad de posición. |
| AC-23 | Configurar perfil/modo con campos inactivos, cambiar y volver. Campos conservados pero no presentados como efectivos; no aparecen controles que no tengan efecto documentado. | Matriz de dependencias del catálogo y tests por perfil. |
| AC-24 | Seleccionar incidencia de rueda/segmento. Abrir ámbito, resaltar objeto, cursor en instante y gráfica pertinente; volver mantiene contexto. | Test Qt de navegación de extremo a extremo. |

Prueba con usuarios propuesta: 5–8 participantes de perfiles mixtos (ADCS experto, análisis de misión, usuario nuevo de la herramienta); tareas «explica el perfil», «scan con pausa», «localiza el límite», «cambia inercia y vuelve», «exporta la revisión correcta». Medir éxito sin ayuda, errores de interpretación, tiempo por tarea y confianza razonada. Objetivos iniciales: ≥80% completa scan–hold–scan sin asistencia; todos distinguen animación de programa y ADCS de cinemática. Son objetivos futuros, no resultados de esta auditoría.

## 11. Archivos/módulos probablemente afectados y riesgos

Las rutas de producción de esta sección son relativas a `src/stk_attitude_designer/`; las rutas `tests/` son relativas a la raíz del repositorio. Los nombres de componentes propuestos no implican que esos archivos existan ya.

| Archivo actual o módulo propuesto | Motivo / límite de intervención |
|---|---|
| `ui/main_window.py` | Dos espacios, navegación, revisión, gate de export, dirty-state y origen de estudios. Evitar duplicar Project. |
| `ui/maneuver_list.py`, `ui/maneuver_editor.py` | Tabla secuencial, selección por ID, inspector básico/avanzado, inserción y undo. |
| `ui/timeline_widget.py` | Pistas completas, selección, ruler/scrub, edición temporal y estados. |
| `ui/metrics_panel.py`, `ui/project_summary.py` | KPIs con alcance/revisión; eliminar indicadores derivados no confirmados. |
| `ui/plot_panel.py`, `ui/adcs_panel.py` | Comparación científica, unidades, cursor común, contexto y estado actual/anterior. Preservar mecanismos existentes de render. |
| `ui/mission_panel.py`, `ui/limits_panel.py` | Agrupación, labels, feedback y dependencia de campos. |
| `ui/inertia_panel.py`, `ui/wheel_panel.py`, `ui/payload_panel.py`, `ui/power_panel.py` | Ayudas, formulario condicional, persistencia íntegra y tablas numéricas. |
| `ui/monte_carlo_panel.py`, `ui/optimization_panel.py` | Campos significativos, revisión y selección, comparación/cancelación. |
| `ui/export_dialog.py` | Preview real, estados por ámbito y validación compartida. |
| `ui/theme.py`, componentes de ayuda nuevos | Jerarquía, tamaños adaptables, accesibilidad e iconos. |
| `viewer/viewer3d.py`, `viewer/model_alignment.py`, `viewer/playback.py` | Replegar visor, ayudas, cámara y distinción de ejes/tiempo; no tocar física por estética. |
| `domain/project.py`, `domain/maneuvers.py`, resolvedor de programa propuesto | Extensión temporal versionada; preservar legacy y condiciones de contorno. |
| `engine/timeline.py`, `engine/overlap.py`, `domain/solution.py` | Solo lo necesario para semántica secuencial y trazabilidad ID↔intervalo; mantener regresiones científicas. |
| `adcs/config.py`, serialización, exportadores | Preservar campos ocultos, origen de resultados y migración explícita. No cambiar formato .a por traducción UI. |
| `tests/test_gui.py`, `test_timeline.py`, `test_io_export.py`, nuevas pruebas de programa | Criterios AC anteriores; conservar los 94 tests existentes. |

Riesgos y mitigación:

- **Alto: confundir legacy y programa.** Usar modo/versión explícitos, fixtures de Holds baseline y comparación física antes/después. Conversión siempre a copia.
- **Alto: cambiar parámetros al ocultar widgets.** Binding parcial y round-trip exhaustivo; no usar defaults para campos no expuestos.
- **Alto: enlazar duraciones nominales.** Un único resolvedor, condiciones de entrada reales; manejo de anclas/dependencias y errores recuperables.
- **Alto: aplicar estudio obsoleto.** Identidad/revisión y preview de diferencia; nunca sustituir proyecto sin verificar origen.
- **Medio: dos interfaces divergen.** Compartir estado/comandos, no formularios autónomos. Cambio de modo no invalida físicamente.
- **Medio: títulos físicos sobredimensionados.** Toda ayuda se revisa contra la función efectiva, especialmente off-nadir, jitter, power, inercia estimada y estabilización.
- **Medio: traducción rompe archivos.** Traducir labels; mantener enums y claves de serialización, unidades internas y punto decimal en formatos de intercambio.
- **Medio: interacción gráfica inaccesible.** Tabla/teclado equivalente a drag y ayudas persistentes. Pruebas nativas de tamaño/DPI.
- **Medio: rangos/decimales del widget alteran proyectos cargados.** Detectar fuera de rango sin clamp silencioso; preservar original hasta cambio explícito.

## 12. Backlog priorizado y entregas

Estimaciones relativas: S = cambio localizado; M = varios componentes; L = flujo completo/semántica. No son estimaciones de calendario.

| Orden | Entrega | Prioridad / esfuerzo | Dependencias | Terminado cuando |
|---|---|---|---|---|
| 1 | Estado actual/anterior, validación de borrador, export gate común | P0 / L | Ninguna | AC-01/02/03/21. |
| 2 | Preservación de campos ocultos y round-trip | P0 / M | Ninguna | AC-04/17/20 legacy. |
| 3 | Dirty guard + comandos undo de edición/borrado | P0 / M | Identidad estable | AC-05. |
| 4 | Revisión/origen de estudios y aplicación segura | P0 / M | 1 | AC-06/19. |
| 5 | Dos pestañas y layout adaptable + semántica de alcance | P1 / L | 1–2 | AC-07/11/12. |
| 6 | Resumen analítico, labels de magnitudes y normas | P1 / M | 1, 5 | AC-13/18 y datos canónicos. |
| 7 | Ayuda contextual y catálogo parametrizado | P1 / M | 5 | AC-14/23; iniciar por Scan/tiempo/unidades. |
| 8 | Timeline fiel de legacy: incluir Hold/CSV y tiempos reales, sin cambiar composición | P1 / M | 1–2 | AC-10/16 para legacy. |
| 9 | Contrato de programa versionado y resolvedor | P1 / L | 2, 8 | AC-09/20; revisión científica previa. |
| 10 | Editor secuencial Scan–Hold–Slew–Scan, repetición básica | P1 / L | 3, 9 | AC-08/09/10/22 en puntos compatibles. |
| 11 | Navegación de incidencias y export preview ampliado | P1–P2 / M | 1, 5, 9 | AC-12/21/24. |
| 12 | RW inspector/locale, formularios condicionales, estudios comprensibles | P2 / M | 2, 4, 7 | AC-17/19/23. |
| 13 | 3D auxiliar, ejes/LOS, gráficos ADCS sincronizados | P2 / M | 5–6 | AC-15/18. |
| 14 | Persistencia del workspace, plantillas visuales, onboarding opcional | P3 / M | 5, 10 | Test de usuario y regresión de edición. |

No incluir en la primera implementación «parar en cualquier instante» sin soporte de condiciones de contorno, ni nested loops arbitrarios, ni un lenguaje de scripting. Cubrir primero programación visual con fronteras físicamente verificables. No sacrificar la semántica temporal por entregar un drag-and-drop que solo cambie la apariencia.

## 13. Instrucciones de handoff para Gemini

Antes de modificar código, reproducir E09 y guardar un conjunto de proyectos legacy representativos. Acordar el contrato de estados/revisión y el esquema de programa de §6.7 en el diseño técnico. Implementar entregas pequeñas; cada entrega debe indicar qué IDs UX corrige y qué AC verifica. No usar el paso de los tests actuales como prueba de que una nueva UX es comprensible: esta auditoría encontró problemas reproducibles con la suite completa en verde.

Revisar el [catálogo de parámetros y ayudas](ux_ui_parameter_help_catalog.md) junto a los módulos efectivos antes de añadir controles de campos legacy sin efecto. Mantener cálculos, formatos, precisión y orden de quaternion probados, y añadir regresiones solo donde cambia el contrato de interacción/composición. Entregar capturas nativas a los tamaños objetivo y una demo reproducible de «scan → hold → slew → scan», así como de exportación bloqueada con datos obsoletos. La aceptación final requiere comprender y comprobar el programa desde gráficas, cronología y resumen sin depender de la animación 3D.

## 14. Trazabilidad técnica y reproducción de la evidencia

Puntos de entrada comprobados en el árbol auditado. Los números de línea son orientativos para esta revisión y cambiarán al implementar; usar también los símbolos indicados.

| Hallazgos | Fuente y punto de entrada | Qué comprobar antes de implementar |
|---|---|---|
| UX-01, UX-02 | [main_window.py](../src/stk_attitude_designer/ui/main_window.py), `_ui_changed` (513), `schedule_regeneration` (530), `_calculated` (547), `export_stk` (686) | Retorno por entrada inválida, momento de invalidación y gate de todas las acciones. |
| UX-02, UX-19 | [adcs_panel.py](../src/stk_attitude_designer/ui/adcs_panel.py), `set_solution` (334) | Qué paneles permanecen con datos al recibir `None`; unidades y bandas de los gráficos. |
| UX-03 | [inertia_panel.py](../src/stk_attitude_designer/ui/inertia_panel.py), `geometry` (206), `load` | Reconstrucción con espesor y boresight constantes, frente a campos realmente cargados/editados. |
| UX-04, UX-05, UX-23 | [main_window.py](../src/stk_attitude_designer/ui/main_window.py), `load_preset` (490), `new_project` (641), `_load_path` (654), `_cancel_study` (812), `apply_optimization` (839), `closeEvent` (961) | Reemplazo del documento, ausencia de protección de modificaciones y revisión de origen del estudio. |
| UX-06, UX-09, UX-16 | [main_window.py](../src/stk_attitude_designer/ui/main_window.py), `_build_ui` (147), `_build_toolbar` (346), `_toggle_mode` (432) | Mínimos de layout, pestañas y efecto real del toggle; no confundir con fidelidad. |
| UX-07, UX-14 | [engine/timeline.py](../src/stk_attitude_designer/engine/timeline.py), `maneuver_active_duration` (152), aplicación de Holds (486) y ordenación de otros comandos (511) | Baseline legacy, escritura posterior de scans y duración nominal frente a resuelta. |
| UX-08 | [timeline_widget.py](../src/stk_attitude_designer/ui/timeline_widget.py), `TimelineWidget` (23), `_seek` (53), `paintEvent` (61) | Tipos dibujados y distinción entre scrubbing, selección y edición aún inexistente. |
| UX-10, UX-11, UX-14 | [metrics_panel.py](../src/stk_attitude_designer/ui/metrics_panel.py), `set_maneuver` (83), `set_solution` (168) | Fórmulas informativas independientes del resultado y textos de factibilidad. |
| UX-11, UX-24 | [plot_panel.py](../src/stk_attitude_designer/ui/plot_panel.py), `_datasets` (151), `_draw_limit` (274), `set_time` (300) | Definiciones de series, norma frente a componentes, selección de tiempo y herramientas visibles. |
| UX-13 | [adcs/payload.py](../src/stk_attitude_designer/adcs/payload.py), `off_nadir_timeline` (78); [viewer3d.py](../src/stk_attitude_designer/viewer/viewer3d.py), `set_payload_view` (290), `_update_actor_transforms` (407) | Referencia nominal del ángulo, cámara fija y transformaciones visuales de ejes. |
| UX-18 | [wheel_panel.py](../src/stk_attitude_designer/ui/wheel_panel.py), `_check_controllability` (115), `value` (228) | Parseo de celdas, excepción silenciosa del indicador y preservación por fila de valores no expuestos. |
| UX-25 | [export_dialog.py](../src/stk_attitude_designer/ui/export_dialog.py), `_build_ui` (33) | Checklist real, alcance de los mensajes y condiciones de Proceed. |
| Catálogo: jitter y estabilización | [adcs/pointing.py](../src/stk_attitude_designer/adcs/pointing.py), `pointing_budget` (14), `jitter_proxy` (33); [adcs/payload.py](../src/stk_attitude_designer/adcs/payload.py), `settling_timeline` (40) | Unidades y naturaleza de los proxies, diferencia entre criterio analítico y orden de Hold. |

Reproducción desde la raíz del workspace en PowerShell, con el entorno existente:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe .tmp/ux_audit_probe.py --native
```

La segunda orden abre ventanas Qt brevemente y regenera las capturas y `observations.json` bajo `docs/ux_audit_evidence/native/`. Es una sonda de diagnóstico, no una suite de aceptación de la propuesta ni una simulación de usuario humano. Leer su contenido antes de reutilizarla; no requiere conexión a STK. El modo sin `--native` sirve para comprobaciones de estado, pero sus capturas no son referencia tipográfica/3D. La sonda está en una ruta temporal: si se comparte solo `docs/`, conservar también el registro JSON y las capturas enlazadas; las reproducciones manuales de los hallazgos R están descritas en §3.
