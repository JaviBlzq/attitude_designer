# Informe de implementación UX/UI — STK Attitude Designer

Fecha: 2026-09-11  
Entrada normativa: `docs/ux_ui_audit_for_gemini.md` y `docs/ux_ui_parameter_help_catalog.md`  
Alcance: implementación incremental de P0, P1 y P2 de alto valor, conservando el motor científico y los formatos existentes.

## 1. Executive summary

La aplicación ya presenta el producto como diseñador y analizador de programas de actitud, no como un visor 3D con formularios anexos. Hay dos espacios de primer nivel —**Basic Analysis / Análisis Básico** y **Advanced Analysis / Análisis Avanzado**— que comparten un único `Project`. Basic prioriza programa, resumen, plots, validación y export; Advanced conserva la configuración científica completa.

Se corrigieron los tres defectos funcionales críticos de la auditoría:

- una entrada inválida invalida inmediatamente la revisión, marca el resultado anterior y bloquea todas las rutas de exportación;
- workers o estudios de revisiones antiguas no pueden sustituir/aplicarse al proyecto vigente;
- `AdcsConfig.geometry` es la fuente de verdad de masa y geometría, incluida la persistencia de espesor de panel y eje de payload.

Se añadió un contrato temporal versionado. Los proyectos nuevos trabajan como `Sequential Attitude Program`; los proyectos v1–v3 conservan exactamente la semántica legacy. En modo secuencial, Hold/Slew/Scan/CSV son bloques explícitos por eje. El caso probado `Scan → Hold → Scan` congela actitud y derivadas durante el Hold y reanuda sin salto ni avance de fase oculto.

El sistema de ayudas contiene 263 IDs cargados del catálogo normativo, bindings reutilizables, `ⓘ`, nombres accesibles y tooltips para formularios, controles sueltos y cabeceras de reaction wheels. La suite final y la pasada nativa se documentan en las secciones 12 y 13.

## 2. Findings implementados y pospuestos

### P0

| Finding | Estado | Implementación / motivo |
|---|---|---|
| UX-01 export con input inválido | Implementado | State machine, revisión inmediata antes del debounce, gate común y comprobación dentro de cada función de export. |
| UX-02 resultados anteriores aparentan vigencia | Implementado | Banner por estado/revisión, plots y viewer atenuados/deshabilitados, KPIs limpiados y ADCS marcado stale. |
| UX-03 geometría sobrescrita | Implementado | Campos antes ocultos expuestos, round-trip y fuente única `geometry`; alias de masa legacy sincronizado. |
| UX-04 sustitución sin protección | Parcial | Dirty marker y Save/Discard/Cancel en New/Open/Preset/Example/close. `QUndoStack` para borrar/editar se pospone porque exige encapsular comandos mutables de todos los inspectores. |
| UX-05 estudios de otra revisión | Implementado | IDs y revisión de origen para Monte Carlo/optimización; resultado tardío u obsoleto se rechaza y Apply queda bloqueado. La cancelación invalida entrega; no detiene CPU cooperativamente. |

### P1

| Finding | Estado | Implementación / motivo |
|---|---|---|
| UX-06 Básico no simplificaba | Implementado | Dos tabs superiores, matriz de visibilidad estable, un modelo compartido y cambio de modo no físico. |
| UX-07 Hold no pausaba Scan | Implementado para programa secuencial | Pausa explícita con estado entrante y derivadas cero. Legacy no cambia. |
| UX-08 timeline incompleta | Implementado | Hold/Slew/Scan/CSV, pistas R/P/Y, nombres, selección por ID, conflicto tramado, cursor, zoom y fit; franja a ancho completo. |
| UX-09 tamaño no adaptable | Implementado en layout principal | Minimum hint Basic medido por sonda en 886×137; inspector local y 3D colapsable. Validación nativa hecha a 1366×768 lógico en el DPI actual. Falta matriz completa de DPI/monitores. |
| UX-10 claims de certificación | Parcial | Toolbar usa “STK .a export · local checks”; estados por ámbito y lenguaje “no issues”. La revisión editorial completa del diálogo preexport queda pendiente. |
| UX-11 Euler rates vs body rates | Implementado | Labels diferenciados y normas `‖ω‖`/`‖α‖` en plots físicos; el límite de norma se dibuja solo sobre la norma. |
| UX-12 falta de ayudas | Implementado | Registro central de 263 IDs, instalación recursiva, bindings explícitos y ayuda de tabla RW. |
| UX-13 interpretación orbital | Parcial | Tooltips de frame/boresight declaran supuestos; se pospone renombrar y separar completamente cámara, LOS y alineación visual. |
| UX-14 tiempos nominales vs resueltos | Parcial | Bordes, clipping y duración activa comunes para la mayoría de segmentos. Slews constraint-driven todavía pueden mostrar duración nominal en lista/timeline: requiere resolvedor público único con metadata por segmento. |

### P2/P3

Implementados o avanzados: UX-15 (nombres Add/Insert/Duplicate after), UX-16 (sin falsa toolbar por pasos ni numeración repetida), UX-17 (dependencias de profile, inertia, payload, settling, jitter, power, disturbances/desat), UX-18 (delegado numérico locale-aware y ayudas RW), UX-24 (controles plot contextuales en Basic), UX-26 (resumen con precisión significativa), UX-27 (debounce y refresco de nombre/tiempo por ID), UX-28 parcialmente (geometría de ventana persistida y reset existente).

Pospuestos por alcance/riesgo: UX-19 cursor y ejes ADCS unificados; UX-20/AC-24 navegador persistente de incidencias; UX-21 auditoría formal de contraste, teclado y todos los DPI; UX-22 rediseño profundo de Monte Carlo; UX-23 selector/diff completo de optimización y cancelación cooperativa; UX-25 preview de export enriquecido; UX-29–31 plantillas visuales, búsqueda/onboarding y snapshot exportable.

## 3. Basic Analysis final

Basic es la experiencia inicial y mantiene visibles:

- `Attitude Program`: lista, Add Segment, Insert Template, Duplicate/Delete/Move, inspector del segmento seleccionado y métricas;
- campos esenciales de Scan: Axis, rango, Start, Repeat/Duration, Profile, Define By y los límites efectivos de ese perfil;
- campos esenciales de Hold y Slew, con controles avanzados contextuales ocultos;
- resumen compacto de duración/dt, masa/modo de inercia, segmentos, `‖ω‖`, `‖α‖`, jerk, wheels y limiting constraint;
- plots Angle y Angular Rate como área dominante;
- banner de revisión y estado de validación, cronología completa, playback/scrub y export seguro;
- 3D auxiliar colapsable, con proporción menor que plots;
- selector de alcance `Kinematics Only` / `Preliminary ADCS` sincronizado con Advanced.

Mission/STK, límites y workspace ADCS completo no aparecen en Basic. Sus valores permanecen en el mismo `Project`; no existen copias “basic” de la configuración. El resumen muestra efectos relevantes de valores ocultos.

## 4. Advanced Analysis final

Advanced habilita `Mission & STK`, `Limits`, las cuatro gráficas cinemáticas, `ADCS / PAYLOAD / POWER` y sus pestañas existentes. Incluye:

- perfil completo, condiciones iniciales, dwells y constraints;
- masa, bus, solar wings, espesor, payload geometry y tensor manual completo;
- reaction wheels, ejes, torque, momentum, RPM, rotor inertia, allocation, derating y power;
- disturbances, desaturation, settling, payload, pointing/jitter y power proxy;
- resultados ADCS, Monte Carlo y optimización;
- configuración de proyecto, epoch, frame, STK axes, interpolación y límites.

El cambio Basic↔Advanced solo cambia presentación. No incrementa request ID, no recalcula y no resetea valores. Una edición física en cualquiera de los dos modos sí crea una nueva revisión y cálculo.

## 5. Attitude Program y semántica exacta del timeline

El schema v4 añade `program_mode`:

- `Sequential Attitude Program`: contrato de los proyectos nuevos y presets iniciados desde la UI;
- `Legacy Absolute Commands`: migración automática de v1/v2/v3, sin conversión semántica silenciosa.

En secuencial, los bloques enabled se resuelven por `start_time_s`. Cada segmento posee uno o más canales Roll/Pitch/Yaw:

- Scan posee su eje, perfil y ventana efectiva;
- Hold posee ejes y fuente `Incoming attitude` o `Explicit attitude`;
- Slew posee sus ejes y conecta el estado entrante con targets;
- CSV posee sus ejes importados;
- el estado del último comando persiste hasta el fin del escenario;
- segmentos en distintos ejes pueden ser simultáneos;
- dos segmentos del mismo eje que se solapan generan `ERROR` y bloquean export;
- bloques fuera del escenario se recortan/diagnostican según el contrato existente.

El timeline usa pistas por eje, color/tipo, nombre de bloque, borde de selección, trama de conflicto, regla temporal y cursor sincronizado. Click en bloque selecciona el mismo ID en lista e inspector. La edición temporal se hace con Start/Duration tipados; drag-and-drop no se incluyó para evitar una interacción visual que diverja del motor.

`Entire Simulation` ocupa hasta el final del escenario. Para insertar después otro bloque del mismo eje hay que dividir el scan en `Duration`/`Cycles`; de lo contrario se muestra conflicto explícito.

## 6. Hold / pause / resume

La política es inequívoca: un Hold secuencial con `Incoming attitude` congela el valor entrante de cada eje seleccionado y escribe rate/accel/jerk cero durante su ventana. El siguiente Scan es un nuevo bloque que comienza desde ese boundary; su estado inicial debe coincidir, por lo que no existe un scan oculto avanzando fase “por detrás”.

La aplicación no inventa frenado instantáneo. Si el Hold empieza con velocidad de eje no nula, genera error indicando que se necesita una transición de parada o mover el boundary. Un Hold explícito cuyo target no coincide con el estado entrante también genera error de salto. Esto implementa AC-22 sin falsificar la física.

La aceptación `0–120 Scan → 120–140 Hold → 140–200 Scan` obtuvo span durante Hold `0.0°`, salto de boundary `0.0°` y reanudación positiva tras el Hold.

## 7. Arquitectura de ayuda y tooltips

`ui/parameter_help.py` define:

- `ParameterHelp` y `ParameterHelpRegistry` con ID estable;
- parser del catálogo Markdown como fuente normativa en árbol de desarrollo;
- microcopy runtime explícita para campos críticos y fallback cuando docs no está disponible;
- `install_parameter_help` para `QFormLayout`, filas horizontales y checkboxes;
- `bind_parameter_help` para controles sin label formal;
- `install_table_header_help` para tablas.

La instalación añade `ⓘ`, tooltip, `accessibleName`/`accessibleDescription` y propiedad `field_id`. Un binding explícito tiene precedencia sobre labels ambiguos como `Ixx`, evitando confundir inercia física con incertidumbre Monte Carlo. La sonda final cargó 263 registros y encontró 0 inputs visibles/habilitados sin tooltip en la vista Advanced activa. La prueba nativa verificó SC02, SC08, SC11, IN01, IN13, PR06, PR04, RW05 y RW06.

## 8. State machine de validación, stale y export

Estados: `NO_SOLUTION → CALCULATING → CURRENT`, con transiciones a `STALE` o `ERROR` al editar/fallar. Cada cambio físico:

1. incrementa revisión e ID de request antes de parsear y antes del debounce de 180 ms;
2. invalida estudios y export;
3. conserva opcionalmente la solución anterior solo atenuada/deshabilitada y con banner inequívoco;
4. limpia KPIs que ya no representan el proyecto actual;
5. inicia cálculo solo si los inputs pueden aplicarse.

Un worker solo puede publicar si su request ID coincide con el vigente. `CURRENT` exige además `_solution_revision == _project_revision`. STK `.a`, result CSV, ADCS CSV, ADCS JSON, engineering summary y Send to STK usan el mismo gate; las funciones vuelven a comprobarlo para impedir bypass por llamada directa. Errores bloquean; warnings permitidos mantienen export disponible y visible.

## 9. Corrección de geometry source of truth

`AdcsConfig.geometry` contiene masa, dimensiones de bus, solar arrays (incluido espesor/fracción) y geometría/eje de payload. La masa escalar histórica se mantiene solo como alias de compatibilidad y se sincroniza en `__post_init__`, `from_dict`, `to_dict` y el panel.

- `Manual Inertia`: editar geometría actualiza el modelo visual, pero no modifica Ixx/Iyy/Izz.
- `Geometry Inertia`: `effective_inertia()` calcula exclusivamente desde la geometría actual.
- tabs, cambio Basic/Advanced, viewer reload, guardado/carga y edición de misión no reconstruyen valores con defaults.
- el estimado se rotula “Inactive estimate” cuando el tensor manual está activo.

Hay pruebas de JSON, modo, tabs, espesor `0.077`, eje `-X`, masa y actualización del viewer.

## 10. Schema y migraciones

La versión de proyecto aumenta de 3 a 4. v4 serializa `program_mode` y los nuevos campos de Hold (`axes`, `attitude_source`) mediante el mecanismo dataclass existente. Cargas v1/v2/v3 se asignan a `Legacy Absolute Commands`; sus Holds siguen siendo baseline y sus arrays no se reinterpretan. Cargas v4 usan su modo declarado. Los defaults de nuevos campos se aplican de forma compatible cuando no están presentes.

No cambia el formato STK `.a`, el orden de quaternion ni las unidades internas.

## 11. Tests añadidos o ampliados

`tests/test_ux_ui_implementation.py` cubre 13 contratos:

- round-trip v4 y migración v3 legacy;
- Scan→Hold→Scan, freeze, continuity y resume;
- Hold en boundary con rate no cero y overlap;
- concurrencia distinta por ejes y conflicto mismo eje;
- Roll Scan + Pitch Hold/Slew;
- Scan→Hold→Slew con último segmento parcial;
- persistencia del estado final hasta fin de escenario;
- modelo compartido Basic/Advanced, valores Advanced ocultos preservados y ausencia de recálculo por cambio visual;
- invalid input y todas las exportaciones bloqueadas;
- rechazo de worker antiguo;
- geometry/manual inertia/viewer;
- ayudas representativas y cabeceras RW;
- timeline con Scan/Hold/Slew/CSV y selección por ID.

También se actualizaron expectativas de schema en tests existentes y el smoke del título/estado export.

## 12. Resultado pytest y calidad final

Baseline reproducido antes de cambios: `94 passed, 1 skipped`.  
Resultado final: `107 passed, 1 skipped` (la única omisión es la integración opcional con STK Python API no instalada).  
`python -m ruff check src tests`: `All checks passed!`.  
`python -m compileall -q src tests`: correcto.  
Sonda de ayuda: `registry=263 missing=0` para inputs visibles/habilitados de la vista auditada.

La ejecución nativa emitió un warning no fatal de Matplotlib `tight_layout` durante cambios rápidos de geometría; no hubo crash ni afectó cálculos/capturas. Queda anotado como polish de layout de plots.

## 13. Aceptación manual/nativa

Se lanzó Qt con backend nativo, ventana solicitada a 1366×768 lógico y DPI actual de Windows. La prueba fue un recorrido operator-style instrumentado: interacción sobre widgets reales, espera de workers, inspección visual de capturas y comprobaciones numéricas.

| Workflow | Resultado |
|---|---|
| 1. Basic Realistic Pendulum | PASS: CURRENT, Angle/Rate visibles, ADCS avanzado oculto, 3D/playback disponible y export habilitado. |
| 2. Scan 0–120 / Hold 120–140 / Scan 140–200 | PASS: 3 bloques, sin errores, Hold span 0°, boundary jump 0°, reanuda tras t=140. |
| 3. Advanced → Basic | PASS: masa 275 kg, bus X 1.85 m, espesor 0.065 m y payload enabled se conservan; Basic muestra masa y oculta workspace avanzado. |
| 4. Input RW inválido y recuperación | PASS: estado ERROR, banner stale, STK/CSV disabled; al corregir vuelve a CURRENT y export se habilita. |
| 5. Hover/help representativo | PASS: tooltips con significado/unidades para rango, rate, jerk, masa, inercia, frame, dt, RW torque y momentum. |

Evidencia:

- [Basic Realistic Pendulum](ux_implementation_evidence/01_basic_realistic_pendulum.png)
- [Scan–Hold–Resume](ux_implementation_evidence/02_scan_hold_resume_timeline.png)
- [Advanced geometry/payload](ux_implementation_evidence/03_advanced_geometry_payload.png)
- [Basic tras Advanced y recuperación](ux_implementation_evidence/04_basic_after_advanced_and_recovery.png)
- [Observaciones estructuradas](ux_implementation_evidence/observations.json)

## 14. Archivos modificados

Producción:

- `domain/project.py`, `domain/maneuvers.py`;
- `engine/timeline.py`;
- `adcs/config.py`;
- `ui/main_window.py`, `solution_state.py`, `parameter_help.py`;
- `ui/timeline_widget.py`, `maneuver_list.py`, `maneuver_editor.py`;
- `ui/project_summary.py`, `plot_panel.py`;
- `ui/mission_panel.py`, `limits_panel.py`, `inertia_panel.py`, `wheel_panel.py`;
- `ui/adcs_panel.py`, `payload_panel.py`, `power_panel.py`, `monte_carlo_panel.py`, `optimization_panel.py`.

Pruebas/documentación:

- `tests/test_ux_ui_implementation.py`, `test_gui.py`, `test_io_export.py`, `test_adcs.py`, `test_v3_audit_improvements.py`;
- `README.md`;
- `docs/ux_ui_implementation_report.md` y `docs/ux_implementation_evidence/*`.

## 15. Limitaciones restantes y riesgos

- No hay undo/redo transaccional; sí hay dirty guard. Añadirlo requiere comandos por ID y snapshots limitados, sin copiar resultados grandes.
- No existe drag-and-drop temporal. La edición numérica es deliberadamente la fuente de verdad.
- Un Hold dentro de un único Scan `Entire Simulation` no lo parte automáticamente: se informa overlap. El usuario crea dos bloques Scan alrededor del Hold.
- La timeline/lista aún usa duración nominal para algunos slews constraint-driven; falta exponer el resolvedor común y metadata exacta de fin por segmento.
- Los plots ADCS no comparten todavía el cursor completo ni todos los ejes/unidades del finding UX-19.
- Falta navegador persistente “Go to issue”, preview export con procedencia completa y diff de optimización.
- La cancelación de estudios descarta resultados tardíos, pero no interrumpe el cómputo ya iniciado.
- Ayuda del catálogo se carga desde `docs` en source tree; el fallback cubre campos críticos, pero una distribución wheel debe incluir el catálogo o generar un recurso empaquetado.
- La pasada nativa cubrió el DPI/monitor disponible, no la matriz 100/125/150/200% ni tecnologías asistivas.
- No se realizó todavía estudio con 5–8 usuarios; la validación entregada es técnica y visual, no investigación de usabilidad.

## 16. Comandos exactos

Ejecutar la aplicación desde la raíz:

```powershell
.\.venv\Scripts\python.exe -m stk_attitude_designer
```

Ejecutar verificación:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src tests
```

Repetir la aceptación nativa y regenerar evidencia:

```powershell
.\.venv\Scripts\python.exe .tmp\ux_implementation_acceptance.py
```
