# STK Attitude Designer v3 — auditoría independiente final

Fecha de cierre: 2026-09-12. Entorno: Windows, Python 3.12 del `.venv`, PySide6/Qt nativo `windows`; suite Qt automatizada `offscreen`. Revisión de código, pruebas adversariales, ejecución nativa instrumentada y examen visual de capturas. No se ha realizado optimización de rendimiento.

## 1. Executive Summary

**Recomendación de cierre formal: NOT READY.** La aplicación es utilizable desde el árbol fuente para diseño preliminar, pero no debe confundirse ese resultado con aceptación completa del producto o certificación científica de misión.

La baseline de 107 pruebas no detectaba errores importantes. Se corrigieron la aceptación de paradas instantáneas al cortar S-Curve, periodos incoherentes en el primer tramo de Scan, ciclos fraccionarios redondeados de hecho a tramos completos, duración ignorada de Bang-Bang, errores de inercia de paneles, ejes físicos afectados por alineación visual, riesgos de exportación y guardado, estudios tardíos y pérdida de precisión en campos no editados.

Resultado final: **181 passed, 1 skipped**. Los flujos A–G pasan mediante callbacks reales sobre la aplicación Qt nativa. Se escribieron `.a`, CSV de actitud, CSV ADCS, JSON y Markdown. Se verificó la frontera Scan/Hold con derivadas comandadas y con derivadas físicas muestreadas, no solo mirando la animación.

No quedan reproducciones P0/P1 identificadas sin corrección en el alcance de código comprobado. La recomendación conservadora se debe a aceptación incompleta: clipping visible en resoluciones objetivo, hover nativo no confirmado, cobertura de DPI limitada por el escritorio disponible, ausencia de prueba real de importación STK y build del wheel no ejecutable en este entorno. Las secciones 6, 22, 23 y 29 distinguen problemas del producto de verificaciones pendientes.

## 2. Final release readiness assessment

| Ámbito | Resultado | Alcance de la afirmación |
|---|---|---|
| Motor temporal | PASS en matriz A–N | Casos concretos reproducibles; no prueba exhaustiva de todos los perfiles y fases |
| Estado y seguridad de salida | PASS en regresiones | Inputs inválidos, revisión anterior, arrays no válidos y diálogos con event loop anidado |
| Inercia / ruedas | PASS en casos analíticos y funcionales | Aproximación rígida preliminar; no dimensionado de vuelo |
| GUI nativa A–G | PASS instrumentado | Controles/callbacks reales; respuestas de archivos y confirmaciones automatizadas |
| 1366×768 y ventana pequeña | OBSERVACIONES ABIERTAS | Controles y métricas comprimidos; no aceptación visual limpia |
| DPI 150 % | PARCIAL | Una petición 1920×1080 fue limitada a 1709×947 lógicos por el escritorio |
| Tooltips | PARCIAL | Copy, IDs y bindings comprobados; hover automático no confirmó popup visible |
| STK externo | NO VERIFICADO | API ausente; escritura/parser local sí probado |
| Paquete wheel | NO VERIFICADO | Backend `setuptools.build_meta` ausente; fallback del catálogo probado unitariamente |

No se propone otra arquitectura ni nuevas funciones. El cierre requiere una ronda pequeña de aceptación visual y de distribución, no reescribir el motor.

## 3. Test baseline independiente

Baseline ejecutada antes de las correcciones de esta revisión: `107 passed, 1 skipped in 6.54s`. `compileall` de `src tests` terminó correctamente. Se arrancó la GUI nativa y se comprobó tamaño real 1366×768, DPR 1.0.

**La afirmación previa de que `ruff check` sin argumentos pasaba no se reprodujo:** aparecieron 8 errores de imports/no usados en tres probes antiguos de `.tmp`, además de un aviso de acceso al recorrer temporales. El alcance explícito de producto se informa por separado, sin ocultar este resultado.

Fuentes revisadas: README, auditoría UX para Gemini, catálogo de ayuda, informe de implementación, evidencia anterior y auditoría de performance como contexto. No se aceptaron sus conclusiones como evidencia nueva. Las capturas anteriores podían heredar ventana maximizada: el probe nuevo llama a `showNormal()` y registra tanto tamaño solicitado como real.

No existe metadata Git utilizable en esta carpeta. No hay commit/diff base con el que atribuir cambios ajenos; se preservaron archivos y trabajo previo. La lista de la sección 31 identifica las ediciones de esta revisión.

## 4. Findings P0/P1/P2/P3

Severidad según el contrato del encargo, no según dificultad de corrección. Un P0 científico en esta tabla significa resultado físicamente incorrecto dentro del modelo declarado, no evidencia de uso en vuelo.

| ID | Prioridad | Reproducción / impacto | Estado |
|---|---|---|---|
| F01 | P0 | Cortar S-Curve durante aceleración/crucero y añadir Hold: endpoint se ponía a rate cero antes de validar | Corregido: derivadas reales de frontera y rechazo de salto de velocidad |
| F02 | P0 | CSV recortado antes de última fila saltaba al valor final del archivo | Corregido: interpolar el instante real de corte |
| F03 | P0 | Fórmulas de panel solar confundían anchura X con espesor Z; distancia al centro omitía yoke del 3D | Corregido y test analítico exacto sustituye rangos permisivos |
| F04 | P0 | Periodo de Scan no gobernaba el primer tramo suave; Bang-Bang no escalaba a duración; ciclos fraccionarios incorrectos | Corregido; regresiones por perfil y fracción de ciclo |
| F05 | P1 | Recalculate tras input inválido podía calcular el modelo parcialmente anterior y habilitar export | Corregido: guard de inputs y aplicación transaccional |
| F06 | P1 | Resultado tardío de optimización/MC volvía a mostrarse tras editar | Corregido: IDs y revisión en recepción; retirar resultados previos |
| F07 | P1 | Editar durante selector de archivo dejaba exportar revisión obsoleta | Corregido: comprobar de nuevo después del selector |
| F08 | P0 | Guardado no atómico y fallo de Save As sin protección adecuada | Corregido: serialización previa, temporal local, fsync/replace y errores conservando dirty |
| F09 | P1 | Una edición ajena redondeaba todos los campos avanzados cargados | Corregido: aplicar únicamente diferencias respecto de la proyección visible |
| F10 | P0 | Optimización calculaba margen cinemático negativo pero podía devolver candidato feasible | Corregido: margen global forma parte de aceptación; jerk usa norma |
| F11 | P1 | Payload/power/plots/sizing anteriores sobrevivían a quitar ADCS o perder controlabilidad | Corregido: retirar vistas no válidas y sizing obsoleto |
| F12 | P1 | Timeline/lista usaban duración nominal para Slew limitado por restricciones | Corregido: consumir segmentos resueltos de AttitudeSolution |
| F13 | P1 | Alineación cosmética del mesh rotaba ejes de cuerpo y RW | Corregido: transformación física separada |
| F14 | P1 | Eje de geometría payload persistía pero el mesh siempre salía por +Z; pequeñas dimensiones se recortaban visualmente | Corregido: seis ejes y dimensiones compartidas |
| F15 | P0 | Incertidumbre de Ixx/Iyy/Izz no afectaba a MC en Geometry Inertia | Corregido: perturbar tensor efectivo en copia local de cada realización |
| F16 | P1 | Export podía recibir tiempo no finito o quaternion no unitario marcado current | Corregido: validación de arrays y guard de salida |
| F17 | P1 | Ayudas IN04/VI20 y otras dependían de `docs` externo al paquete | Corregido fallback empaquetado + prueba sin docs; build real aún no comprobado |
| F18 | P1 | QComboBox devolvía `inertia_mode` como str: guardar tras editar podía fallar en `.value` | Corregido: convertir explícitamente a InertiaMode |
| F19 | P1 | Fallo al cargar podía sustituir el documento antes de acabar de poblar UI | Corregido: restaurar documento/ruta/dirty ante fallo |
| F20 | P2 | IDs MC y EX significaban cosas distintas en catálogo y runtime | Corregido: bindings y microcopy coherentes |
| F21 | P2 | Cambio de modelo/alineación persistible no activaba dirty; fallback faltante era silencioso | Corregido |
| F22 | P2 | Leyenda llamaba “Velocity jump” a un salto de aceleración | Corregido: “Ideal derivative discontinuity” |
| F23 | P2 | Controles 3D, métricas y etiquetas se recortan en capturas nativas | Abierto: aceptación visual necesaria |
| F24 | P2 | Hover no confirmado; ayuda es glyph en QLabel, no botón de ayuda navegable | Abierto |
| F25 | P2 | Estado CURRENT con violations puede usar banner verde; CURRENT significa frescura, no factibilidad | Abierto: revisar semántica visual |
| F26 | P2 | Optimización toma primer segmento elegible; no puede arrancar desde ciertos diseños bloqueados por política estricta | Abierto; limitación de flujo, no false-feasible |
| F27 | P2 | GUI de estudios no persiste configuración de distribuciones; errores de configuración y saturación comparten FAIL | Abierto |
| F28 | P3 | Español/inglés mezclados, “failed” para estudio invalidado y título/status de preset antiguo | Abierto; polish |
| F29 | P2 | Preexport afirmaba “100% compliant” sin probar importación externa y omitía warnings de eventos en su banner | Corregido: checks locales, verificación independiente y todos los warnings |

## 5. Bugs fixed y cómo se comprobó

Las correcciones se prueban por comportamiento, no solo por existencia de clases:

- Corte S-Curve a 0.5 s y 5 s: `has_errors=True` al entrar en Hold/gap; ya no se presenta una parada instantánea como maniobra válida.
- Cut de CSV lineal 0→10° en 10 s a los 5 s: cola a 5°, no 10°; se diagnostica parada con velocidad no nula.
- Scan suave de 80 s: ángulos en 0/20/40/60/80 s = 0/10/20/10/0°. Fracción 0.25 termina a 20 s, no al final de una pierna completa.
- Bang-Bang Slew a 10° en 20 s: 5° a mitad y fin resuelto 20 s.
- Edición del nombre no cambia Ixx=18.123456789123 ni bus X=0.812345678912 cargados con mayor precisión que el widget.
- Save con fallo simulado de `os.replace`: bytes previos intactos y temporal retirado.
- Revisión obsoleta de MC/optimización: ningún resultado entregado al panel; Apply no usa candidato no feasible.
- Geometría default: tensor diagonal nuevo verificado en §13; ejes del mesh payload en las seis direcciones.
- Alineación del mesh: las matrices de body/RW siguen el quaternion físico, no el offset cosmético.
- Catálogo sin árbol `docs`: IN04 y VI20 continúan disponibles desde recurso del paquete.

El formato de proyecto sigue siendo v4. Las correcciones científicas pueden cambiar resultados de proyectos previos aunque no cambie su JSON: conservar resultados antiguos con su versión del motor para comparativas.

## 6. Bugs not fixed and rationale

| Pendiente | Razón para no ampliar implementación | Aceptación propuesta |
|---|---|---|
| F23 clipping/responsive | Requiere decisiones de layout; fuera de correcciones pequeñas de regresión | A 1366×768 deben leerse métricas, parámetros básicos y controles 3D sin texto truncado; overflow accesible |
| F24 ayuda por teclado/hover | No convertir todos los labels en botones en una auditoría final | Foco visible; ayuda accesible por teclado; hover real confirmado en ventana nativa |
| F25 current vs valid | No altera guard científico, pero sí puede confundir | CURRENT + errors usa estado visual rojo y motivo accionable; warning ámbar |
| F26 estudios | Añadir selector de segmento y un flujo de reparación es alcance funcional | Mostrar segmento/ID; impedir aplicar otra revisión; permitir análisis de infeasible con condiciones explícitas |
| F27 MC | Separar falla de configuración requiere extender presentación | Contar muestras inválidas por separado; percentiles solo de muestras numéricamente válidas, con N válido |
| F28 textos | Polish no bloqueante por sí solo | Terminología única, status del proyecto real y texto “invalidated” en vez de “failed” cuando corresponda |
| Build y STK | Dependencias externas ausentes | Construir/instalar wheel en entorno limpio e importar un `.a` en STK real |

No se tocaron `.tmp/ux_audit_probe.py`, `.tmp/help_coverage_probe.py` ni `.tmp/ux_implementation_acceptance.py` para hacer pasar artificialmente el lint global.

## 7. Basic/Advanced consistency results

Los modos comparten el mismo `Project` y los mismos controles; el cambio de modo altera visibilidad, no recalcula física. Pruebas existentes y nuevas comprueban identidad del proyecto, request ID y conservación de geometría/manual inertia. Los valores ocultos no se restablecen al alternar modos.

Se añadió una proyección de formulario únicamente para detectar qué valores editó el usuario. No es un segundo proyecto editable: el motor sigue recibiendo un snapshot del único Project confirmado. Si algún campo no se puede interpretar, no se confirma ninguno de los cambios del formulario ni se permite guardar/exportar el borrador como si fuera válido.

Comprobado: cambios en geometry Advanced reflejados en resumen Basic; vuelta a ambos modos; round-trip JSON con modo/estado avanzado; cambio de modo no físico; conservar campos ocultos con precisión completa. Las transiciones durante cálculo y con error están cubiertas por guards/revisión y por pruebas de cambio de modo; no se ha hecho una matriz manual exhaustiva de todos los tabs internos en cada estado.

El resumen muestra masa y origen de inercia, fidelidad y número de ruedas. No resume todas las perturbaciones, políticas de unloading o términos pointing activos. Añadir una indicación de “configuración avanzada activa” detallable sigue siendo recomendable.

## 8. Timeline semantics results — matriz A–N

Evidencia ejecutable: `tests/test_final_timeline_matrix.py`; los casos A–N verifican arrays, eventos/segmentos resueltos, fin temporal y ausencia de mutación del proyecto. No se afirma que cada celda de esta matriz se haya recorrido manualmente en 3D o exportado por separado.

| Caso | Construcción | Resultado |
|---|---|---|
| A | Scan 0–120, Hold 120–140, Scan 140–300 | Continuidad angular; patrón 140–260 igual a 0–120; Hold comandado constante |
| B | Hold en turning point a 60 s; reanudar desde máximo | Sin salto de velocidad; advertencia por salto de aceleración sinusoidal |
| C | S-Curve cortado a 0.5 s | Error de parada no modelada |
| D | S-Curve cortado a 5 s, en crucero | Error de parada no modelada |
| E | Dos Holds consecutivos | Constante y válido |
| F | Scan → Hold → Slew Quintic | Ángulo de entrada conservado; final mantenido |
| G | Slew a −30° → Hold → Scan desde mínimo | Continuidad y Hold válido |
| H | Roll Scan + Pitch Hold/Slew | Permitido; body rate difiere de derivadas YPR |
| I | Dos Scans solapados sobre Roll | Error de overlap; no export |
| J | Gap entre Scans que llegan a reposo | Hold implícito del último ángulo; no corre fase escondida |
| K | Slew termina antes del escenario | Mantiene objetivo hasta fin |
| L | Escenario corta un Slew a mitad | Conserva estado parcial; no inventa llegada ni parada |
| M | Entire Simulation + Hold posterior en mismo eje | Conflicto, no división automática del Scan |
| N | CSV constante → Hold → Slew | Import/continuidad válidos; casos CSV inválidos en otras regresiones |

**Semántica de gaps:** antes del primer comando se parte de actitud base cero salvo las condiciones iniciales explícitas de inicio de escenario; tras un comando se mantiene su último ángulo. Los gaps son Holds implícitos, no extrapolación. Si el comando llega con velocidad no nula a un gap/final anticipado, el programa secuencial se rechaza. Si velocidad es continua pero aceleración salta, existe warning de jerk ideal no acotado. Cortar el horizonte de análisis no equivale a ordenar un Hold después de él.

Los intervalos del motor gobiernan timeline/lista después de calcular. Mientras se recalcula puede mostrarse duración nominal junto al banner global de resultados pendientes; se recomienda marcar también cada duración provisional.

## 9. Scan/Hold/Resume physics

Política: no frenar automáticamente, no insertar un Slew oculto y no continuar la fase del Scan durante el Hold. Cada nuevo Scan arranca desde su Initial Position/Direction local. El usuario debe elegir una frontera compatible; un Scan iniciado desde centro con velocidad sinusoidal no nula después de Hold se rechaza.

Para la secuencia sinusoidal nativa ±30°, T=120 s: span angular del Hold = 0°. Derivadas **comandadas** YPR rate/accel son cero en [120,140). Las derivadas físicas se obtienen con diferencias SO(3): el stencil cruza fronteras. En esa banda se observaron máximos de aproximadamente 0.00205616°/s y 0.0411230°/s²; lejos de la frontera, ambos son cero a tolerancia 1e−10.

Eso no es fase escondida ni una desaceleración modelada: es una aproximación numérica de un salto de aceleración. Se emiten dos warnings explícitos de ±0.0822467°/s² y jerk ideal no acotado. No usar picos muestreados de jerk en una discontinuidad como cota física certificada. Un rest-to-rest S-Curve/Quintic con frontera compatible es la alternativa suave; no se ha añadido suavizado automático.

## 10. State machine audit

`CURRENT` significa “calculado para la revisión actual”, no “todos los límites cumplidos”. Un resultado current puede contener violations y entonces no exportarse.

Secuencias verificadas: CURRENT → edición → CALCULATING → CURRENT; input inválido → ERROR → corrección → CALCULATING → CURRENT; entrega de worker anterior ignorada; cambio Basic/Advanced sin nueva petición; masa/geometría con nueva revisión; visualización de la misma AttitudeSolution en plots/viewer.

`STALE` se usa al invalidar antes de parsear; puede durar solo el callback anterior a CALCULATING. `NO_SOLUTION` corresponde a no disponer aún de una solución. Recalculate no omite `_inputs_valid`. `_solution_revision` debe coincidir con `_project_revision` para cualquier salida.

Cambios de cámara/vector scale son visuales y no necesitan recálculo físico. Modelo/alineación visual sí deben marcar documento dirty si se persisten; se corrigió ese aspecto. Algunos metadatos de misión, export y preview FPS aún provocan recálculo genérico aunque no cambien la física: ineficiencia de flujo documentada, no optimización implementada.

## 11. Stale-result audit

Al editar se invalidan métricas/summary, se deshabilitan curvas/3D antiguos y se muestra banner de resultados previos. RW sizing se retira. Los estudios se asocian a request ID y revisión; editar o sustituir documento invalida ambos. MC limpia tabla/figura; optimización deshabilita Apply.

Quitar ADCS y perder rank ya no dejan payload/power anteriores aparentando ser resultados nuevos. El panel ADCS recibe la configuración confirmada actual para interpretar el warning margin, no una referencia anterior a una edición transaccional.

Pendiente visual: el mensaje de un estudio invalidado sigue usando “failed”, y el banner verde de CURRENT no distingue por sí solo violations. Los guards no dependen de ese color.

## 12. Export safety audit

| Salida | CURRENT válido | Invalid / stale / revisión antigua | Evidencia |
|---|---|---|---|
| STK `.a` | Generado; 3004 muestras para preset nativo | Bloqueado antes de selector y revalidado al volver | Probe A y pruebas de writer/parser |
| CSV actitud | Generado | Bloqueado | Probe final y test de event loop anidado |
| CSV ADCS | Generado con Preliminary ADCS | Requiere ADCS actual sin errores | Probe C/G y D |
| JSON ADCS | Generado | Mismo guard ADCS | Probe final |
| Markdown ingeniería | Generado | Mismo guard; MC anterior invalidado | Probe final |
| Send to STK | No ejecutado contra STK | Revalida tras diálogo de satélite | Inspección del guard; API externa ausente |

Se validan tiempo finito/creciente, dimensiones, finitud y norma del quaternion. No se intenta “reparar” automáticamente datos corruptos. La política actual bloquea también export de actitud si existe una solución ADCS con errores; es conservadora, aunque un formato puramente cinemático no dependa de todas sus métricas.

El diálogo real de preexportación fue mostrado/capturado a 680×620 y aceptado por temporizador. Los selectores de ruta se sustituyeron por rutas de evidencia para evitar sobrescribir archivos del usuario. No se afirma haber ensayado interacción humana completa con Windows File Dialog.

## 13. Geometry / mass / inertia audit

Fuente común: `AdcsConfig.geometry`; `spacecraft_mass_kg` es alias de compatibilidad. Manual inertia se conserva al cambiar geometría y modos. Geometry Inertia usa masa, bus y dos alas; payload/subsistemas dibujados no tienen masas separadas en esta aproximación.

Corrección analítica: bus 88 kg; alas 6 kg cada una; dimensiones del panel en XYZ = (0.4,0.8,0.02) m; centro de cada ala a |Y|=0.3+0.06+0.4=0.76 m. Para Ixx se integran y²+z², para Iyy x²+z² y para Izz x²+y²; añadir traslación paralela a Ixx/Izz.

Tensor default corregido [kg·m²]: diag(**13.8049333333, 8.4470666667, 15.0645333333**). El yoke de 0.06 m es compartido con la geometría del visor y se considera sin masa separada. La prueba anterior repetía fórmulas erróneas y aceptaba rangos anchos: se reemplazó por valores independientes exactos.

Se rechazan masa/dimensiones no positivas/no finitas y fracción solar fuera de [0,0.5], en vez de recortar silenciosamente. La malla ya no impone mínimos distintos de los datos físicos.

“Copy Estimated to Manual” copia el tensor a los campos manuales; **no cambia automáticamente el modo** en la implementación actual. Esto debe quedar explícito en ayuda/label. La matriz manual se valida finita, simétrica y SPD; no equivale a reconstruir una distribución física de masa ni comprobar flexibilidad o modos estructurales.

## 14. Reaction Wheel audit

Cubiertos: tres ruedas ortogonales, pirámide cuatro ruedas, ejes personalizados/pesos, rueda deshabilitada, reconstrucción de torque, rank y análisis de saturación. Convención: torque de ruedas con signo opuesto al torque solicitado al cuerpo. La asignación usa ejes normalizados.

Probe G: una rueda deshabilitada en pirámide → rank 3; dos deshabilitadas → rank 2 y export bloqueado. Sizing corresponde al resultado actual y no reutiliza un análisis anterior durante recálculo/rank insuficiente. Se rechazan capacidades NaN/Inf al construir la rueda.

Torque, momentum y RPM se revisan separadamente; no son capacidades intercambiables. La suite comprueba torque constante, momentum integrado, RPM inicial sobre límite y reparto ponderado. Condition number/poor conditioning se inspeccionan como diagnóstico: no se ha hecho un barrido nativo exhaustivo por configuraciones casi singulares.

## 15. Scientific regression results

| Caso | Referencia independiente | Resultado |
|---|---|---|
| Pure Roll | Ixx=10 kg·m²; αx=0.1 rad/s²; ω=0 → τx=1 N·m | PASS `test_rigid_body_zero_and_pure_roll_cases` |
| Orthogonal wheels | τbody=[0.1,0.2,0.3] → τw=[−0.1,−0.2,−0.3] | PASS convención de reacción |
| Torque constante | 0.01 N·m ×100 s → ΔH=1 N·m·s | PASS integración en suite ADCS |
| Sinusoidal | A=30°, T=120 s → peak rate=π/2=1.57079633°/s | PASS derivada analítica comandada |
| Sinusoidal accel | A(2π/T)²=π²/120=0.0822467033°/s² | PASS |
| Triangle ideal | Excursión 60° a 1°/s → half=60 s, period=120 s | PASS |
| Rotación combinada | Comparación SO(3) con fórmula analítica y no igualdad a derivadas Euler | PASS interior con tolerancia 1e−5°/s |
| Tensor geométrico | Integrales de prisma + ejes paralelos | PASS §13 |

Las aproximaciones de body acceleration/jerk dependen de dt y de fronteras. Ninguna prueba de “all finite” prueba por sí sola exactitud científica; por ello se añadieron objetivos numéricos y derivadas de frontera.

## 16. Tooltip / parameter help audit

El registry tiene **263 IDs**; catálogo parseado 260 más overrides/entradas runtime. En una sesión nativa se encontraron **124 IDs instalados** con la selección actual. No equivale a 263 widgets visibles ni a 263 ayudas revisadas manualmente.

Se contrastó la muestra siguiente con campos y código. El JSON de evidencia guarda microcopy realmente instalada; algunos registros capturados primero pertenecen a QLabel y tienen accessibleName pero no accessibleDescription, mientras el campo asociado sí recibe descripción.

| Categoría / IDs | Resultado de revisión semántica |
|---|---|
| Roll/Pitch/Yaw HO03–05, SC01–03 | Ángulos Euler [deg]; no llamarlos body rate |
| LI04–06, VI11–13 | Norma física ω/α/jerk frente a derivadas comandadas; jerk muestreado depende de dt |
| SC08/10/11 | Rate [deg/s], accel [deg/s²], jerk [deg/s³]; límites locales de perfil, no garantía global del cuerpo |
| SC05/06/09 | Entire/cycles/duration; periodo completo con dwells; fracciones corregidas |
| SC14–16 | Inicio/local direction; custom start debe estar dentro del rango, ahora se rechaza fuera |
| SC12/13, HO02 | Dwell de cada extremo no es Hold de programa; incoming Hold no inserta frenado |
| IN01–12 | Masa kg, dimensiones m, fracción adimensional; eje de payload geométrico no es orientación del quaternion |
| IN13–18 | Tensor del cuerpo kg·m² y signos de términos cruzados; manual distinto de rotor |
| RW05–09 | Torque N·m, momentum N·m·s, RPM, inercia del rotor kg·m², velocidad inicial con signo |
| Rank/condition/controllability (catálogo de resultados) | Rank=3 necesario para control triaxial; no suficiente para márgenes de actuación |
| PO01–06, JI02–04 | Presupuesto RSS [arcsec] distinto de proxy temporal de jitter; no certificación de pointing |
| SE01–05 | Modo fijo vs umbrales; ventana estable en segundos |
| PL02–09 | Usabilidad por umbrales/ventanas y exposure; off-nadir preliminar sin propagación orbital |
| PW02–05, RW13–15 | Potencias W y coeficientes por RPM/torque; proxies, no modelo eléctrico de hardware |
| PR02/04/06/09 | Epoch UTC, paso s, frame de referencia y boresight; no confundir FPS y dt |
| EX01–04 | Corregidos IDs de axes/interpolation/order/format; Lagrange no es Slerp del viewer |
| MC01/02/06–14 | Runs, seed, variación relativa; normal sigma, uniforme semiancho; cero × factor sigue cero |
| OP01–06 | Objetivo y propuesta ligada a revisión; falta selector real de segmento (§6) |

Fallo importante corregido: runtime MC03 significaba Ixx, mientras catálogo MC03 era tabla de incertidumbres; EX03 era axes en UI y order en catálogo. Ahora las asociaciones de campos coinciden. La ayuda MC de velocidad inicial deja de afirmar factor común: es independiente por rueda. MC de inercia documenta ahora tensor efectivo geométrico/manual.

Persisten labels agrupados amplios para algunos campos individuales (p. ej. Bus Dimensions); no es microcopy óptima por eje. El icono es un glyph ⓘ añadido al label, no una acción de ayuda con foco. `native_tooltip_visible` resultó false en el ensayo por movimiento: no se certifica hover hasta probarlo manualmente o con instrumentación de foco robusta. No se sustituyó esa evidencia negativa por el simple hecho de existir toolTip().

Se añadió recurso JSON empaquetado para evitar KeyError al ejecutar fuera del árbol fuente. Un test compara su copy con catálogo Markdown y otro camino lo lee sin `docs`; la prueba de construcción/instalación del wheel está pendiente (§27).

## 17. 3D coherence audit

El visor consume la misma AttitudeSolution; el quaternion almacenado es referencia→cuerpo, scalar-last, y para transformar la malla se usa la orientación cuerpo→referencia correspondiente. Las pruebas de rotaciones cubren identidad, ejes puros y combinación.

Cambio corregido: `model_alignment_ypr_deg` solo afecta al mesh. Body axes y RW axes siguen la rotación física; boresight sigue eje configurado + actitud; VVLH/nadir conservan orientación de referencia en esta representación sin órbita. El payload procedural sale ahora por cualquiera de ±X/±Y/±Z.

Se verificó representación nativa y matrices; no se realizó una inspección humana exhaustiva de cada botón de cámara con todos los frames. Para frames no orbitales no interpretar la guía “nadir” como vector Tierra calculado: no existe propagador orbital en esta capa. A 1366×768 la toolbar del 3D está demasiado comprimida, aunque el plot conserva más anchura.

## 18. Save/load/dirty-state audit

Matriz automatizada de 9 combinaciones: New/Open/Close × Save/Discard/Cancel. Cancel conserva documento/cancela close; Save llama guardado antes de seguir; Discard sigue sin guardar. En Close se activa explícitamente la rama nativa aunque Qt de tests use offscreen. El éxito de guardado real se comprueba además por round-trip y probe F, no solo por mock.

Save As fallido conserva dirty; borrador inválido no se guarda; guardado atómico preserva bytes anteriores si falla replace. Load JSON inválido conserva documento actual. Se mantiene compatibilidad con proyectos v1/v2/v3 y contrato legacy; no se convierten automáticamente los Holds legacy a comandos secuenciales.

Probe F guarda geometría, modo de inercia, ruedas, payload, misión y programa; hace New/Open y obtiene igualdad exacta de `to_dict`. **No fue un cierre/reapertura de proceso separado**. Los estudios y borradores inválidos no se serializan como resultado del proyecto; sus preferencias no tienen un round-trip completo.

## 19. Worker / race-condition audit

CalculationTask recibe deepcopy del proyecto. Request IDs y revisiones evitan que una tarea anterior haga CURRENT un proyecto nuevo. Se probaron entrega tardía directa y diez ediciones rápidas nativas; solo se aplica el horizonte final de 300 s.

MC/optimization se rechazan por ID **y** revisión. El guard que faltaba en `_study_complete` ya está en la recepción, no solo en Cancel. Al aplicar propuesta no feasible o de otra revisión no se sustituye el proyecto.

No se implementó cancelación cooperativa del cómputo: Cancel invalida resultado, no garantiza terminar inmediatamente la CPU usada por la tarea. El probe espera las tareas propias antes de salir. Queda por ensayar cierre humano del proceso con estudios largos en curso y cambios de proyecto repetidos; no se afirma ausencia universal de carreras.

## 20. Optimization regression

Los tres objetivos pasan pruebas funcionales: Minimize Slew Time, Maximize Scan Rate y Maximize Number of Cycles. El candidato final debe ser feasible, tener margen no negativo a tolerancia 1e−10 y ser aceptado al reevaluarlo. Se prueban diseños inviables por límite angular.

Corregido: evaluar norma de body jerk y límites angulares/globales, y hacer que el margen limitante forme parte de la decisión. Apply está bloqueado si `feasible=False`. Se conservó el algoritmo de búsqueda acotada; no se modificó por velocidad.

Limitaciones: hipótesis de factibilidad apropiada para búsqueda binaria, rejilla temporal y selección automática de primera maniobra elegible. No constituye optimización global de una cronología compleja ni retiming automático de segmentos vecinos. Con programa rígido, modificar duración puede crear conflicto y el candidato se rechaza; no se mueve el resto sin avisar.

## 21. Monte Carlo regression

Se ejecutaron 10 y 100 realizaciones para normal/uniform/fixed, dos veces con la misma semilla. Arrays de métricas y clasificaciones coinciden; P5≤P50≤P95; fracciones suman 1. En inercia geométrica, incertidumbre no fija produce variación real del torque y el proyecto nominal no cambia.

Trayectoria nominal reutilizada: no es simulación de lazo cerrado con errores de actitud. La inercia efectiva se copia a modo manual local para cada realización y después se perturba. Ruedas reciben factores por rueda; perturbación externa y ciertos grupos de presupuesto reciben factores comunes.

PASS/WARNING/FAIL siguen la política implementada: fallos de torque/speed/momentum y fallos numéricos/configuración producen FAIL; bajos márgenes, pointing proxy o warnings pueden producir WARNING. P5/P50/P95 se calculan con métricas válidas ignorando NaN. Si todas las muestras son inválidas, los percentiles no son informativos y pueden producir avisos NumPy; se debe mostrar N válido y separar causa en la siguiente mejora UX.

## 22. GUI resolution / DPI results

Evidencia: `final_regression_evidence/dpi_1/` y `dpi_1.5/`. Capturas realizadas sobre ventana nativa, no mockups.

| DPR | Petición | Tamaño real observado | Observación |
|---|---|---|---|
| 1.0 | 1366×768 | 1366×768 ambos modos | Plots Basic 763×348; 3D 251×471; timeline 1346×88 |
| 1.0 | 1920×1080 | 1920×1080 ambos | Plots Basic 1077×660; 3D 355×783; más legible, métricas aún comprimidas |
| 1.0 | 1100×700 | 1100×700 ambos | Plot Basic 612×280; controles 3D y botones con clipping |
| 1.5 | 1366×768 | 1366×768 lógicos | Flujo A–G completado; captura raster escalada |
| 1.5 | 1920×1080 | Basic 1709×947; Advanced 1920×1080 | No afirmar aceptación de 1920×1080 plenamente visible en monitor al 150 % |
| 1.5 | 1100×700 | 1100×700 | Capturado; persiste densidad elevada |

El 3D es secundario en anchura, pero no adapta su toolbar al ancho asignado. Los paneles de métricas de la izquierda se comprimen/recortan; la lista muestra pocos segmentos antes de scroll. Se observaron warnings Matplotlib `Tight layout not applied` durante resize: no es crash, sí evidencia de que las decoraciones no caben en algunas vistas.

No hay prueba pixel-perfect ni validación WCAG de contraste. Las capturas fueron examinadas visualmente; las pruebas de comportamiento no convierten los recortes en PASS visual.

## 23. Manual workflow results y límites del método

El encargo pedía flujos manuales. En esta ejecución se usó **instrumentación programática de GUI nativa y revisión de capturas**, no una persona haciendo todos los clicks. Se explicita para no atribuir al resultado una cobertura que no tiene.

| Workflow | Evidencia real | Resultado |
|---|---|---|
| A Basic | Preset Realistic Pendulum; Basic; plots; `.a`; diálogo real de preexportación | PASS instrumentado |
| B Timeline | Scan/Hold/Scan; hold angular, derivadas, resume, cursor a 130 s | PASS con warnings físicos documentados |
| C Advanced | Masa 175 kg, bus X 1.2 m, Geometry Inertia, cuatro ruedas, payload, Basic | PASS modelo/resumen |
| D Invalid input | Tabla RW inválida; 5 exports no abren selector; corregir y CURRENT | PASS |
| E Async | Diez cambios rápidos del horizonte; revisión final aplicada | PASS |
| F Persistence | Save As → New → Open, comparación completa | PASS mismo proceso; reapertura separada pendiente |
| G Wheel failure | Rank 3 con una rueda deshabilitada; rank 2 con dos; export bloqueado | PASS |

Diálogos de confirmación y rutas se contestaron mediante mocks; export verification sí se mostró. Tab movió foco en prueba nativa básica. No se ha completado recorrido de teclado por todos los campos, menú y tabla RW, ni lector de pantalla.

## 24. Automated tests added / test review

`tests/test_final_regression.py`: 59 casos tras parametrización. Incluye cortes de S-Curve, CSV recortado/inválido, finitud, guards de form/export/save, estudios tardíos, high precision, atomic save, MC10/100/distribuciones, mapping de ayudas, Bang-Bang, matriz dirty de 9 casos, tres objetivos de optimización, ciclos fraccionarios, fallback sin docs, matrices de ejes y payload en seis direcciones.

`tests/test_final_timeline_matrix.py`: 15 casos, matriz A–N y sinus/triangle analíticos. Se comprueba que el motor no muta el proyecto.

Se corrigió `test_spacecraft_geometry_inertia_estimation_analytical` en `test_v3_audit_improvements.py`: los rangos anteriores simplemente respaldaban la misma fórmula errónea. No se borraron tests anteriores para aumentar artificialmente el porcentaje de éxito.

Limitación de tests heredados: algunos son smoke/existencia, y los GUI offscreen no prueban OpenGL ni clipping. Por eso la evidencia nativa es separada y no se infiere calidad visual a partir de 181 tests.

## 25. Final pytest result

`181 passed, 1 skipped in 22.88s` en la última ejecución tras las correcciones.

Omitido: `tests/test_stk_optional.py`, porque no está instalada la API Python de STK. No es un PASS de importación real. Las pruebas locales del writer/parser y convenciones sí se ejecutan.

## 26. Ruff result

Alcance de producto: `python -m ruff check src tests scripts` devuelve **All checks passed!**. Durante edición aparecieron imports/estilo en archivos nuevos y se corrigieron con Ruff.

`python -m ruff check` sin argumentos sigue devolviendo 8 errores preexistentes en `.tmp` (I001/F401). No se cambió la configuración para esconderlos ni se atribuyen al código distribuible. Este resultado contradice la afirmación global de lint limpio de la implementación previa y debe mantenerse visible.

## 27. Compileall y distribución

`python -m compileall -q src tests scripts`: finaliza sin errores. No valida dependencias de ejecución ni equivalencia científica.

Se intentó construir wheel sin red ni aislamiento: `python -m pip wheel --no-deps --no-build-isolation . --wheel-dir docs/final_regression_evidence/wheel`. Falló con `BackendUnavailable: Cannot import 'setuptools.build_meta'`. No se instalaron dependencias ni se afirmó build exitoso. `pyproject.toml` declara el recurso del catálogo y el fallback pasa tests, pero falta verificar inclusión efectiva e inicio de GUI desde un wheel instalado limpio.

## 28. Remaining known limitations

- Hold dentro de un Scan Entire Simulation no lo divide. Usar segmentos separados y fronteras físicamente compatibles.
- Advertencia de jerk ideal en salto de aceleración no es garantía de que el actuador lo pueda ejecutar.
- Body kinematics es derivación muestreada SO(3); confirmar convergencia de dt antes de dimensionar con picos.
- Inercia estimada es prisma + alas simétricas rígidas; masas de payload/yokes/equipos y modos flexibles no se modelan por separado.
- Disturbance, unloading, pointing, jitter, power y payload son modelos preliminares, no validación de vuelo ni propagación orbital.
- No se prueba aquí reimportación STK, operación externa, pérdida de proceso durante guardado, unidades de red o antivirus bloqueando replace.
- No cancelación cooperativa de estudios largos; no barrido exhaustivo de condition number ni race stress prolongado.
- Instalación limpia, hover real, lector de pantalla y aceptación visual completa siguen pendientes.

## 29. Release recommendation y backlog de cierre

**NOT READY para declarar la aplicación funcionalmente cerrada bajo todos los criterios del encargo.** No significa que los flujos corregidos fallen: el motor y flujos instrumentados pasan. Significa que una revisión independiente no convierte cobertura parcial en aceptación completa.

Orden recomendado, sin performance:

1. Cerrar F23: layout en 1366×768 y 1100×700, textos de métricas y toolbar 3D; rerun de capturas sin warnings de layout visibles en vistas activas.
2. Validar F24: hover real y acceso a ayuda por teclado, foco y orden de navegación en formularios/tablas.
3. Construir e instalar wheel con backend disponible, sin `docs` del repositorio; abrir app, cargar/guardar y verificar ayudas y assets opcionales.
4. Repetir A–G por una persona, especialmente Save/Discard/Cancel con selectores nativos, cerrar/reabrir proceso y cerrar con estudio activo.
5. Si se comercializa integración STK, probar import `.a` y Send contra la versión objetivo; si no, declarar explícitamente export local sin certificación de integración.
6. Cerrar F25–27 en tickets acotados; F28 después. No mezclar con optimizaciones.

Se puede cambiar a **READY WITH MINOR ISSUES** cuando 1–4 tengan evidencia positiva, no haya P0/P1 nuevos y la limitación de STK sea aceptada explícitamente para una entrega solo de export local. `READY` requeriría además cerrar los problemas de aceptación relevantes, no solo conservar una suite verde.

## 30. Exact run/test commands

Desde la raíz del repositorio, PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest tests\test_final_regression.py tests\test_final_timeline_matrix.py -q
.\.venv\Scripts\python.exe -m ruff check src tests scripts
.\.venv\Scripts\python.exe -m ruff check
.\.venv\Scripts\python.exe -m compileall -q src tests scripts
```

La suite establece offscreen para Qt. Para el probe nativo, no definir `QT_QPA_PLATFORM=offscreen`. El proceso abre ventanas reales y escribe únicamente artefactos de evidencia/rutas predeterminadas del probe:

```powershell
.\.venv\Scripts\python.exe scripts\final_regression_probe.py
$env:QT_SCALE_FACTOR = '1.5'
.\.venv\Scripts\python.exe scripts\final_regression_probe.py
Remove-Item Env:QT_SCALE_FACTOR
```

El último comando retira solo la variable introducida para el ensayo en esa sesión; no borra archivos. El probe sustituye QSettings por un INI de evidencia para no alterar geometría de ventana del usuario.

Build intentado (fallido por backend ausente):

```powershell
.\.venv\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation . --wheel-dir docs\final_regression_evidence\wheel
```

## 31. Archivos modificados / nuevos y motivo

Prefijo de código: `src/stk_attitude_designer/`. Esta lista cubre las ediciones intencionales de la revisión; caches `.pyc`, `.pytest_cache`, `.ruff_cache` son artefactos de ejecución, no cambios de producto.

| Archivo | Motivo |
|---|---|
| `adcs/inertia.py` | Tensor de alas correcto, yoke compartido, validación geométrica |
| `adcs/monte_carlo.py` | Incertidumbre sobre inercia efectiva, también Geometry |
| `adcs/optimization.py` | Factibilidad integra límites cinemáticos y norma de jerk |
| `adcs/wheel.py` | Rechazar capacidades numéricas no finitas |
| `domain/project.py` | Finitud de configuración y boresight válido |
| `domain/solution.py` | ResolvedSegment y validación de tiempo/quaternions |
| `engine/timeline.py` | Semántica de frontera, periodos/ciclos/Bang-Bang, CSV y fin parcial |
| `exporters/project_serializer.py` | Guardado atómico y validación de carga finita |
| `ui/main_window.py` | Guards, revisiones, transacción de form, persistencia y estado |
| `ui/form_edits.py` (nuevo) | Merge de ediciones reales sin perder precisión oculta |
| `ui/export_dialog.py` | No prometer certificación STK externa y considerar warnings de eventos |
| `ui/adcs_panel.py` | Limpiar resultados inválidos, enum explícito y sizing |
| `ui/inertia_panel.py` | Label payload independiente de +Z |
| `ui/mission_panel.py` | IDs EX corregidos |
| `ui/monte_carlo_panel.py` | IDs MC correctos, limpiar resultado obsoleto |
| `ui/optimization_panel.py` | Deshabilitar Apply tras invalidación/error |
| `ui/parameter_help.py` | Microcopy/IDs corregidos y fallback empaquetado |
| `ui/parameter_help_catalog.json` (nuevo) | Snapshot del catálogo para ejecución instalada |
| `ui/plot_panel.py` | Leyenda de discontinuidad no confunde aceleración con velocidad |
| `ui/timeline_widget.py` | Consumir intervalos resueltos; nombres de segmentos |
| `ui/maneuver_list.py` | Duraciones del motor y fallback seguro |
| `viewer/model_loader.py` | Dimensiones compartidas, payload por eje y aviso de asset ausente |
| `viewer/viewer3d.py` | Alineación visual separada de ejes físicos |
| `tests/test_final_regression.py` (nuevo) | Regresiones adversariales de esta auditoría |
| `tests/test_final_timeline_matrix.py` (nuevo) | Matriz temporal A–N y casos analíticos |
| `tests/test_v3_audit_improvements.py` | Sustituir test analítico que repetía fórmula incorrecta |
| `scripts/final_regression_probe.py` (nuevo) | Reproducción nativa A–G, resoluciones, exports y evidencia |
| `pyproject.toml` | Incluir catálogo de ayuda como package-data |
| `docs/ux_ui_parameter_help_catalog.md` | Semántica MC de inercia efectiva actualizada |
| `docs/final_astra_regression_audit.md` (nuevo) | Este informe |

Artefactos nuevos de aceptación en `docs/final_regression_evidence/dpi_1/` y `dpi_1.5/`: seis capturas por tamaño/modo, `final_basic.png`, `observations.json`, `A_basic.a`, `F_complex.attproj.json`, `attitude.csv`, `adcs.csv`, `summary.json`, `engineering.md`, `probe_settings.ini`. En DPR 1 también se capturaron `pre_export_dialog.png` y `hover_help.png`; las capturas no prueban por sí mismas que haya aparecido el popup de tooltip.

No se modificaron algoritmos de performance, fast paths, multiprocessing, blitting o cachés por velocidad.
