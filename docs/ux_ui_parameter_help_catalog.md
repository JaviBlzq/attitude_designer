# Catálogo de parámetros, widgets y ayudas — STK Attitude Designer

Anexo de la [auditoría UX/UI para Gemini](ux_ui_audit_for_gemini.md), 11-09-2026. **Especificación propuesta; no implementada.**

## Convenciones y contrato de cobertura

**B**: editable en Análisis Básico y también en Avanzado. **A**: editable solo en Avanzado, resumen de lectura cuando sea relevante en Básico. **R**: resultado o metadato de lectura. **V**: preferencia visual, no física. **N**: campo nuevo del programa propuesto. **L**: campo persistido legacy cuya edición necesita comprobar/definir efecto antes de exponerse.

Cada fila define una ayuda `ⓘ` junto al label. Los textos de la última columna son microcopy recomendado para hover/foco; detalles y condiciones de aplicabilidad se amplían por clic. Para controles comunes usados en varios tipos de segmento se reutiliza el ID semántico con contexto, no se repite una ayuda vaga. En ternas, cada componente conserva su nombre y unidad. Tablas RW y MC requieren ayuda de cabecera y de celda por teclado.

Widgets: **decimal** = editor numérico con locale y precisión conservada; **entero** = contador sin decimales; **selector** = combo o radio con opciones explicadas; **switch** = habilitación con efecto claro; **lectura** = etiqueta no editable; **archivo** = ruta + Examinar + validación; **tiempo** = decimal [s] o fecha UTC tipada, según caso. Los valores en porcentajes se convierten a fracciones solo en el binding, sin cambiar las unidades persistidas.

Fuentes inspeccionadas: `domain/project.py`, `domain/maneuvers.py`, `domain/limits.py`, `adcs/config.py`, `adcs/inertia.py`, `adcs/wheel.py`, `adcs/monte_carlo.py`, los paneles `ui/*_panel.py`, `ui/maneuver_editor.py`, `viewer/viewer3d.py`, `engine/timeline.py`, `adcs/payload.py`, `adcs/pointing.py`, `adcs/power.py` y `stk/frame_adapter.py`. No tratar textos de README como sustituto del comportamiento efectivo.

## 1. Proyecto, misión y referencia

Prefijo persistido `config.*`, salvo que se indique otro.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| PR01 `project_name` | Nombre del proyecto | B · texto | Identifica este diseño en el proyecto y en los nombres sugeridos de exportación. No modifica la actitud. |
| PR02 `scenario_epoch_utc` | Época de referencia [UTC] | A · fecha UTC | Fecha y hora UTC correspondientes a t = 0 del programa. Deben coincidir con la época utilizada al importar el archivo en STK. |
| PR03 `duration_s` | Horizonte de análisis [s] | B contextual/A · tiempo | Tiempo final que se analizará desde t = 0. Un scan «Hasta el final» ocupa el tiempo restante; mostrar aparte el fin programado si lo supera. |
| PR04 `calculation_dt_s` | Paso de cálculo nominal [s] | A · decimal | Separación nominal entre muestras de actitud. El motor puede añadir fronteras exactas de maniobra; no es el intervalo de actualización del visor. |
| PR05 `central_body` | Cuerpo central | A · selector editable | Cuerpo central declarado para la referencia y exportación, por ejemplo Earth. Este campo no añade una propagación orbital al diseño de actitud. |
| PR06 `reference_frame` | Sistema de referencia | A · selector | Marco respecto al que se interpretan y exportan las actitudes. Cambiarlo no convierte automáticamente una trayectoria ya diseñada entre marcos. |
| PR07 `ypr_sequence` | Convención Euler | R · lectura «STK 321» | Convención vigente: R = Rx(roll)·Ry(pitch)·Rz(yaw), transformación activa cuerpo a referencia. El archivo STK contiene la transformación inversa mediante quaternions. |
| PR08 `preview_fps` | Frecuencia de reproducción [fps] | V/A · entero | Actualizaciones por segundo de la vista previa. Cambia la animación, no las muestras científicas ni la velocidad física del programa. |
| PR09 `boresight_axis` | Eje de apuntamiento del payload | A · selector ±X/±Y/±Z | Dirección óptica expresada en ejes del cuerpo. Se utiliza para representar el apuntamiento y calcular su desviación respecto a la dirección nominal. |
| PR10 `adcs.fidelity` | Alcance del cálculo | B · selector | Cinemática calcula orientación y sus derivadas. ADCS preliminar añade cargas, ruedas, payload y potencia según configuración; no simula control en lazo cerrado. |
| PR11 `adcs.advanced_mode` | Pestaña de análisis | B/V · dos pestañas | Básico muestra controles esenciales; Avanzado da acceso al detalle. Cambiar de pestaña conserva parámetros y resultados, y no activa ADCS. |

Opciones de referencia: J2000, ICRF y Fixed corresponden a los nombres admitidos por el exportador; VVLH depende de la trayectoria del objeto importador; Custom necesita una declaración válida de ejes. Colocar explicación junto a cada opción sin introducir transformaciones orbitales que el motor no calcula.

## 2. Identidad, tiempo y programa de segmentos

Campos existentes `maneuvers[i].*`; los N son parte de la propuesta versionada, no del esquema actual.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| SG01 `name` | Nombre del segmento | B · texto | Nombre que permite reconocer este tramo en la tabla, la cronología y las incidencias. No define su orden temporal. |
| SG02 `enabled` | Incluir en el programa | B · switch | Incluye este segmento en el cálculo. Al desactivarlo, se muestra antes el efecto sobre la secuencia; sus parámetros se conservan. |
| SG03 `type` | Tipo de segmento | B · selector al crear | Scan repite un barrido, Slew cambia la orientación, Hold la mantiene y CSV importa una trayectoria. Cambiar de tipo requiere revisar los parámetros resultantes. |
| SG04 `id` | Identificador del segmento | R · detalle técnico | Identifica de forma estable este segmento aunque cambie su nombre u orden. Se utiliza para enlazar incidencias y dependencias; no tiene unidades. |
| SG05 `start_time_s` | Inicio absoluto [s] | A · tiempo | Instante de inicio medido desde la época del proyecto. En una secuencia enlazada se calcula a partir del segmento anterior; en legacy se edita como tiempo absoluto. |
| SG06 `duration_s` | Duración [s] | B · decimal contextual | Tiempo ocupado por el segmento cuando se define por duración. Si se resuelve por restricciones o ciclos, mostrar aquí la duración resultante en lectura. |
| SG07 N `start_rule` | Comenzar | A · selector | Elige si el segmento empieza después del anterior, tras otro segmento o en un instante absoluto. La cronología muestra siempre el inicio resuelto. |
| SG08 N `anchor_segment_id` | Después de | A · selector de segmento | Segmento cuyo final determina este inicio. No se permiten dependencias circulares ni referencias a segmentos inexistentes. |
| SG09 N `offset_s` | Separación temporal [s] | A · decimal | Tiempo añadido al final del segmento de referencia. Un valor negativo puede crear solapamientos que deben validarse. |
| SG10 N `resolved_end_s` | Fin calculado [s] | R · lectura | Instante final obtenido con el perfil y el estado de entrada reales. Es el valor utilizado por la cronología y los segmentos dependientes. |
| SG11 N `time_locked` | Fijar inicio absoluto | A · switch | Mantiene este instante al modificar segmentos anteriores. Si la secuencia deja de caber, se muestra un conflicto en lugar de desplazarlo silenciosamente. |
| SG12 N `repeat_group_count` | Repeticiones del grupo | B contextual · entero | Número de veces que se ejecuta la subsecuencia completa. La duración incluye todos sus scans, holds y transiciones. |
| SG13 N `group_type` | Secuencia / Movimiento combinado | A · selector | Una secuencia encadena tramos. Un movimiento combinado permite órdenes simultáneas en ejes distintos, sujetas a validación conjunta. |
| SG14 N `gap_policy` | Comportamiento en huecos | A · selector | Define qué actitud se mantiene cuando no hay orden explícita. La opción propuesta mantiene la última actitud y representa ese intervalo en la cronología. |
| SG15 N `initial_attitude` | Actitud inicial [°] | A · terna | Roll, Pitch y Yaw al comenzar el programa, con la convención y referencia indicadas. Establece el estado de entrada del primer segmento. |
| SG16 N `pause_time_s` | Instante de pausa solicitado [s] | B contextual · tiempo | Punto donde se desea detener el barrido. El programa debe comprobar si puede conectar con un Hold o necesita desplazarse a una parada compatible. |
| SG17 N `resume_policy` | Reanudar patrón | A/contextual B · selector | Continúa desde el estado de salida o reinicia el ciclo mediante una transición. No cambia de fase ni de actitud de forma instantánea. |
| SG18 N `execution_mode` | Programa secuencial / Comandos heredados | R/A conversión · lectura + acción | Indica qué reglas temporales usa el proyecto. Convertir comandos heredados a secuencia crea una copia y permite revisar diferencias antes de aceptarlas. |

La ayuda de SG02 debe ajustarse a secuencia frente a legacy: cierre de hueco explícito en secuencia; tiempos absolutos preservados en legacy. No reutilizar un tooltip que prometa ripple donde no existe.

## 3. Scan / barrido periódico

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| SC01 `axis` | Eje del barrido | B · selector | Ángulo Euler que varía durante este scan: Roll, Pitch o Yaw. En movimientos combinados su derivada no equivale necesariamente a una componente de velocidad física. |
| SC02 `min_angle_deg` | Ángulo mínimo [°] | B · decimal | Menor valor ordenado en el barrido. Debe ser inferior al máximo; ambos extremos se expresan en la referencia y convención del proyecto. |
| SC03 `max_angle_deg` | Ángulo máximo [°] | B · decimal | Mayor valor ordenado en el barrido. La excursión total es máximo menos mínimo, no la amplitud respecto al centro. |
| SC04 R `excursion_deg` | Excursión [°] | R · lectura | Diferencia entre los dos extremos del barrido. En un rango simétrico ±A, la excursión es 2A. |
| SC05 `profile` | Forma del barrido | B selección simple/A completa · selector | Define cómo varían ángulo, velocidad y aceleración entre extremos. Las formas ideales pueden presentar discontinuidades; las suaves deben comprobarse con sus límites. |
| SC06 `repeat_mode` | Repetir durante | B · selector | Limita la ejecución por ciclos, duración o tiempo restante del programa. «Hasta el final» no deja un final libre para añadir otro segmento después sin acotarlo. |
| SC07 `cycles` | Número de ciclos | B enteros/A fracciones · contador | Un ciclo completo recorre ida y vuelta. Inicio intermedio y fracciones alteran el punto de salida; consulta el número de tramos y fin resueltos. |
| SC08 `define_by` | Definir movimiento por | B período/velocidad; A restricciones · selector | Elige el dato que gobierna el scan: período, velocidad o restricciones cinemáticas. Los demás valores se calculan o se muestran como no utilizados. |
| SC09 `period_s` | Período completo [s] | B cuando gobierna · decimal | Tiempo de ida y vuelta, incluidas las permanencias en ambos extremos. Debe dejar tiempo positivo para el movimiento. |
| SC10 `max_rate_deg_s` | Velocidad de barrido [°/s] | B/A contextual · decimal | En triángulo ideal es la velocidad constante; en sinusoidal definida por velocidad es el pico. En perfiles limitados es una cota que puede no alcanzarse. |
| SC11 `max_accel_deg_s2` | Aceleración máxima local [°/s²] | A · decimal | Cota de la aceleración del perfil cuando el modo la utiliza. No es el límite global de la norma de aceleración física de la nave. |
| SC12 `max_jerk_deg_s3` | Jerk máximo local [°/s³] | A · decimal | Limita la rapidez de cambio de aceleración en los perfiles que admiten esa restricción. La ayuda debe indicar si el perfil y modo actuales realmente la aplican. |
| SC13 `dwell_at_min_s` | Permanencia en mínimo [s] | A; B contextual · decimal | Tiempo que se mantiene el extremo mínimo antes de continuar el ciclo. Forma parte del período; no pausa las órdenes independientes de otros ejes. |
| SC14 `dwell_at_max_s` | Permanencia en máximo [s] | A; B contextual · decimal | Tiempo que se mantiene el extremo máximo antes de invertir el sentido. No es un criterio de estabilización ni una pausa del visor. |
| SC15 `initial_position` | Posición inicial del patrón | A · selector | Elige mínimo, centro, máximo o ángulo personalizado para empezar el scan. Debe ser compatible con la actitud de entrada del segmento. |
| SC16 `custom_start_deg` | Ángulo inicial [°] | A condicional · decimal | Valor inicial del scan cuando se elige Personalizado. Debe estar dentro del rango; si no, indicar el error y evitar recortarlo silenciosamente. |
| SC17 `initial_direction` | Sentido inicial | A · selector | Creciente se dirige hacia el máximo; decreciente hacia el mínimo. Mostrar cómo se resuelve cuando el inicio ya está en uno de los extremos. |
| SC18 `timing_mode` | Modo temporal heredado | L · diagnóstico | Campo de compatibilidad que puede intervenir en la resolución junto a «Definir por». Debe normalizarse de forma explícita; no mostrar dos controles contradictorios. |
| SC19 `phase_deg` | Fase legacy [°] | L · lectura | Valor conservado de proyectos anteriores. El generador actual utiliza posición y dirección iniciales, y no consulta este campo; no presentarlo como control efectivo de fase. |
| SC20 R `leg_duration` | Duración de tramo [s] | R · lectura | Tiempo calculado para ir de un extremo al otro. El primer tramo puede ser parcial si el scan empieza en centro o posición personalizada. |

Ayuda de opciones de perfil, reutilizable en SC05 y SL05 donde proceda:

| Opción interna | Label recomendado | Ayuda de opción |
|---|---|---|
| `TRIANGLE` | Triangular ideal · velocidad constante | Barrido lineal con inversión brusca de velocidad. Útil como referencia ideal; no representa una inversión realizable con aceleración finita. |
| `LINEAR` | Lineal ideal | Interpolación de ángulo a velocidad constante en el tramo. Revisar los saltos de velocidad en la entrada y salida. |
| `SINUSOIDAL` | Sinusoidal | Movimiento armónico entre extremos con velocidad cero en la inversión. La velocidad indicada es pico; conectar con un Hold puede introducir un salto de aceleración. |
| `BANG_BANG` | Aceleración constante ±a | Alterna aceleración y frenado según el perfil. Puede tener cambios discontinuos de aceleración; no prometer limitación de jerk. |
| `BCB` | Acelerar · velocidad constante · frenar | Ajusta fases de aceleración, crucero y frenado según cotas de velocidad/aceleración. El crucero puede desaparecer en movimientos cortos. |
| `S_CURVE` | S-Curve · jerk limitado | Perfil con fases de cambio gradual de aceleración. La duración y los picos dependen de las cotas activas y del recorrido. |
| `QUINTIC` | Polinomio de quinto grado | Trayectoria polinómica con condiciones suaves de entrada y salida. Revisar los picos calculados; el generador por restricciones no utiliza una cota de jerk. |

Matriz de aplicabilidad que Gemini debe reflejar: `scan_computed_period` por RATE utiliza rate en triangular/sinusoidal/quintic, rate+accel en BCB, rate+accel+jerk en S-Curve y accel en Bang-Bang. Por CONSTRAINTS usa también accel/jerk en el caso sinusoidal. Por PERIOD se determina tiempo de movimiento descontando dwells; las restricciones adicionales dependen de `_scan_leg_profile`. No esconder jerk sinusoidal por restricciones si sigue activo en el motor, ni mostrar rate Bang-Bang como efectivo. Cualquier discrepancia entre estas funciones se muestra como problema pendiente de resolución científica, no se arregla cambiando solo etiquetas.

## 4. Slew, Hold y CSV

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| SL01 `axes` | Ejes a reorientar | B · selección múltiple | Ángulos Euler que cambian durante el Slew. Los ejes no seleccionados conservan su estado según el programa; sus objetivos no se aplican. |
| SL02 `target_roll_deg` | Roll objetivo [°] | B si activo · decimal | Valor de Roll al terminar la reorientación. Es un objetivo absoluto en la convención del proyecto, no el giro adicional desde la entrada. |
| SL03 `target_pitch_deg` | Pitch objetivo [°] | B si activo · decimal | Valor de Pitch al terminar la reorientación. Solo se aplica si Pitch está seleccionado como eje activo. |
| SL04 `target_yaw_deg` | Yaw objetivo [°] | B si activo · decimal | Valor de Yaw al terminar la reorientación. Las vueltas adicionales deben conservarse explícitamente, sin normalización silenciosa. |
| SL05 `profile` | Perfil de reorientación | B simple/A completo · selector | Forma temporal del cambio entre actitud inicial y objetivo. Consulta velocidad, aceleración y continuidad calculadas antes de aceptar la maniobra. |
| SL06 `timing_mode` | Resolver duración | B · selector | Duración definida usa el tiempo solicitado cuando el perfil lo admite; por restricciones calcula la duración necesaria. Mostrar siempre el tiempo realmente resuelto. |
| SL07 `duration_s` | Duración solicitada [s] | B condicional · decimal | Tiempo objetivo de la reorientación. Si no es compatible con el perfil y restricciones, se debe explicar el conflicto y mostrar el mínimo o resultado disponible. |
| SL08 `max_rate_deg_s` | Velocidad máxima local [°/s] | A · decimal | Cota de velocidad de los perfiles que la usan. En un Slew combinado no sustituye al límite de norma de velocidad física de toda la nave. |
| SL09 `max_accel_deg_s2` | Aceleración máxima local [°/s²] | A · decimal | Cota de aceleración usada para dimensionar el perfil de reorientación. Su efecto depende de la forma y el modo temporal seleccionados. |
| SL10 `max_jerk_deg_s3` | Jerk máximo local [°/s³] | A · decimal | Cota de cambio de aceleración utilizada por S-Curve. No se utiliza para limitar los otros perfiles actuales de Slew. |
| SL11 `synchronized_axes` | Terminar ejes a la vez | A · switch | Ajusta los ejes seleccionados a una duración común. Sin sincronización pueden llegar al objetivo en instantes distintos. |
| HO01 `duration_s` | Duración de Hold [s] | B · decimal | Tiempo durante el que el segmento mantiene la actitud. En proyectos heredados un Hold puede ser una actitud de base y no interrumpir un Scan. |
| HO02 N `attitude_source` | Actitud a mantener | B · selector | Mantener entrada conserva la actitud al inicio. Un objetivo diferente necesita una transición antes del Hold; no se consigue mediante un salto instantáneo. |
| HO03 `roll_deg` | Roll mantenido [°] | R heredado/A explícito · decimal | Valor constante de Roll durante el Hold según su semántica temporal. Comprobar coincidencia con el estado de entrada. |
| HO04 `pitch_deg` | Pitch mantenido [°] | R heredado/A explícito · decimal | Valor constante de Pitch durante el Hold. No implica que se hayan cumplido las condiciones de estabilidad del payload. |
| HO05 `yaw_deg` | Yaw mantenido [°] | R heredado/A explícito · decimal | Valor constante de Yaw durante el Hold. La referencia y convención son las del proyecto. |
| CU01 `csv_path` | Archivo de trayectoria CSV | A · archivo | Fuente con `time_s` y columnas de ángulo admitidas en grados. Validar existencia, tiempos y columnas antes de aplicar el segmento. |
| CU02 `duration_s` | Intervalo importado [s] | A · decimal + lectura resuelta | Tiempo solicitado del perfil importado. El motor actual lo limita por el final de `time_s`; revisar el intervalo efectivo y las muestras de salida. |
| CU03 `axes` | Ejes importados | A · selección múltiple | Ejes cuyas columnas de ángulo se tomarán del CSV. La ausencia de una columna debe mostrarse explícitamente, no confundirse con un comando de cero grados. |
| CU04 N `column_mapping` | Columnas de tiempo y ángulo | A · tabla | Asigna tiempo [s] y Roll/Pitch/Yaw [°] a las columnas del archivo. Es una mejora de importación propuesta; el lector actual utiliza nombres fijos. |
| CU05 N `time_origin` | Origen temporal del CSV | A · selector | Define si los tiempos del archivo son locales al segmento o absolutos. La primera entrega debe documentar la interpretación local actual, sin conversión implícita. |

Identidad e inicio comunes usan SG01–SG06. En CSV mostrar por separado «columna presente», «columna importada» y «columna ignorada»; no afirmar que una derivada opcional se usa sin comprobarlo en `_read_custom` y `generate_solution`.

## 5. Límites cinemáticos

Prefijo `limits.*`. Cada límite incluye `enabled` y `value`; la ayuda de ambos es distinta. El switch: «Comprobar este límite en la solución; desactivarlo conserva su valor y no acredita cumplimiento». El valor se deshabilita cuando el switch está apagado.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado para el valor |
|---|---|---|---|
| LI01 `max_abs_roll_deg` | Límite de valor absoluto Roll [°] | A · switch + decimal | Mayor magnitud permitida del ángulo Roll respecto a cero. Se comprueba sobre la serie de ángulo, no sobre una norma vectorial. |
| LI02 `max_abs_pitch_deg` | Límite de valor absoluto Pitch [°] | A · switch + decimal | Mayor magnitud permitida de Pitch. Es un requisito configurado; no modifica automáticamente el perfil ni su representación Euler. |
| LI03 `max_abs_yaw_deg` | Límite de valor absoluto Yaw [°] | A · switch + decimal | Mayor magnitud permitida de Yaw, incluidas las vueltas representadas en la serie. No equivale a una distancia angular mínima entre actitudes. |
| LI04 `max_body_rate_deg_s` | Límite ‖ω‖ [°/s] | A · switch + decimal | Cota de la norma de velocidad angular física del cuerpo, calculada a partir de las rotaciones. No es una cota independiente para cada derivada Euler. |
| LI05 `max_body_accel_deg_s2` | Límite ‖α‖ [°/s²] | A · switch + decimal | Cota de la norma de aceleración angular física. Se compara con la solución conjunta, incluidas las maniobras simultáneas. |
| LI06 `max_body_jerk_deg_s3` | Límite de norma de jerk [°/s³] | A · switch + decimal | Cota de la norma de la derivada de aceleración física calculada. Los cambios abruptos y el muestreo pueden influir en los picos. |

Actualmente los excesos de estos límites producen advertencias. La UI debe mostrar la severidad efectiva y la política de exportación, no presentar el checkbox como imposición de una restricción al sintetizador de perfiles.

## 6. Nave, geometría e inercia

Prefijos `adcs.*`, `adcs.geometry.*` (G) y `adcs.inertia.*` (I).

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| IN01 `spacecraft_mass_kg` / G `mass_kg` | Masa total de la nave [kg] | A · decimal | Masa usada en la estimación geométrica de inercia. En modo manual no escala automáticamente la matriz introducida; evitar dos campos de masa independientes. |
| IN02 `inertia_mode` | Fuente de inercia | A · selector | Manual usa la matriz indicada. Geometría estima una matriz a partir de masa, bus y paneles mediante un modelo rígido preliminar. |
| IN03 G `bus_x_m` | Longitud del bus en X [m] | A · decimal | Dimensión del prisma del bus a lo largo de X del cuerpo. Afecta a la geometría y a la inercia estimada. |
| IN04 G `bus_y_m` | Longitud del bus en Y [m] | A · decimal | Dimensión del bus a lo largo de Y del cuerpo. También interviene en la posición lateral de los paneles solares del modelo. |
| IN05 G `bus_z_m` | Longitud del bus en Z [m] | A · decimal | Dimensión del bus a lo largo de Z del cuerpo. Solo cambia la inercia efectiva si se selecciona estimación geométrica. |
| IN06 G `solar_array_length_m` | Longitud de cada ala solar [m] | A · decimal | Extensión de cada panel desde el bus en el modelo de dos alas simétricas en ±Y. Interviene en dimensiones y distancia al centro. |
| IN07 G `solar_array_width_m` | Anchura de cada ala solar [m] | A · decimal | Segunda dimensión del panel rectangular usada por el modelo geométrico y la estimación rígida. |
| IN08 G `solar_array_thickness_m` | Espesor de panel [m] | A · decimal, hoy no expuesto | Espesor utilizado por el modelo de panel solar. Preservar el valor del proyecto; actualmente la UI lo sustituye por 0,02 m en cualquier aplicación del formulario. |
| IN09 G `solar_array_mass_fraction` | Masa total de alas [% de nave] | A · porcentaje | Porcentaje de masa total asignado conjuntamente a las dos alas solares. El modelo reparte esa masa entre ambas; no es el porcentaje por ala. |
| IN10 G `payload_aperture_diameter_m` | Diámetro de abertura payload [m] | A · decimal | Dimensión geométrica de la abertura del modelo visible. El estimador actual de inercia no añade una masa independiente del payload con este dato. |
| IN11 G `payload_baffle_length_m` | Longitud del baffle [m] | A · decimal | Longitud visual del tubo o parasol del payload. No define campo de visión ni una respuesta óptica, y no añade masa al estimador actual. |
| IN12 G `payload_boresight_axis` | Eje del payload en la geometría | A · selector, hoy fijado | Dirección del payload en la geometría. Debe distinguirse o vincularse explícitamente al eje físico de apuntamiento; preservar el valor cargado. |
| IN13 I `ixx_kgm2` | Ixx [kg·m²] | A · decimal | Término diagonal del tensor de inercia referido a X del cuerpo. Se usa en el cálculo de torque cuando la fuente de inercia es Manual. |
| IN14 I `iyy_kgm2` | Iyy [kg·m²] | A · decimal | Término diagonal del tensor de inercia referido a Y del cuerpo. La matriz completa debe ser simétrica y definida positiva. |
| IN15 I `izz_kgm2` | Izz [kg·m²] | A · decimal | Término diagonal del tensor de inercia referido a Z del cuerpo. No se deduce de la masa introducida cuando se usa inercia manual. |
| IN16 I `ixy_kgm2` | Ixy = Iyx [kg·m²] | A · decimal con signo | Entrada cruzada XY que se inserta directamente, con su signo, en la matriz simétrica. Verifica la convención de signo de tu fuente de datos. |
| IN17 I `ixz_kgm2` | Ixz = Izx [kg·m²] | A · decimal con signo | Entrada cruzada XZ del tensor en ejes del cuerpo. Un valor demasiado grande puede hacer que la matriz deje de ser físicamente admisible. |
| IN18 I `iyz_kgm2` | Iyz = Izy [kg·m²] | A · decimal con signo | Entrada cruzada YZ insertada directamente en la matriz. No cambia al ocultar los parámetros avanzados. |
| IN19 acción | Copiar estimación a matriz manual | A · botón | Sustituye los seis valores manuales por la estimación actual, incluidos términos cruzados nulos. Mostrar qué cambiará; copiar no debe confundirse con cambiar la fuente activa. |
| IN20 R | Inercia efectiva [kg·m²] | R · matriz 3×3 | Matriz que realmente se usa en este análisis, con fuente Manual o Geometría. Es distinta de una estimación mostrada mientras está activa la fuente manual. |

La UI actual agrupa «Advanced off-diagonal products»; propuesta: acordeón «Términos cruzados del tensor» en Avanzado, sin otro modo Advanced global. Indicar su presencia en el resumen aunque estén contraídos.

## 7. Reaction wheels, configuración y sizing

Prefijo `adcs.wheels[i].*` salvo configuración global. Cada fila tiene ayuda por cabecera y por campo del inspector.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| RW01 `name` | Nombre de la rueda | A · texto | Identifica la rueda en gráficas, márgenes e incidencias. Mantener una identidad estable aunque se renombre o reordene. |
| RW02 `axis[0]` | Eje de giro · X | A · decimal | Componente X de la dirección positiva del eje de rueda en coordenadas del cuerpo. Es adimensional; se normaliza junto a Y y Z. |
| RW03 `axis[1]` | Eje de giro · Y | A · decimal | Componente Y del eje de rueda en el cuerpo. Las tres componentes deben formar un vector finito y no nulo. |
| RW04 `axis[2]` | Eje de giro · Z | A · decimal | Componente Z del eje de rueda en el cuerpo. Cambiar el eje modifica la capacidad y reparto de torque del conjunto. |
| RW05 `max_torque_Nm` | Torque máximo nominal [N·m] | A · decimal | Magnitud máxima nominal de torque de la rueda. La capacidad efectiva es este valor multiplicado por el factor de reducción. |
| RW06 `max_momentum_Nms` | Momento angular máximo [N·m·s] | A · decimal | Magnitud máxima de momento almacenado permitida para esta rueda. Superarla indica saturación de momento según la política configurada. |
| RW07 `max_speed_rpm` | Velocidad máxima [rpm] | A · decimal | Magnitud máxima de giro de la rueda. El cálculo relaciona velocidad y momento con la inercia del rotor. |
| RW08 `wheel_inertia_kgm2` | Inercia del rotor [kg·m²] | A · decimal | Inercia de la rueda alrededor de su eje de giro. Convierte velocidad en momento mediante H = I·Ω; no es la inercia de la nave. |
| RW09 `initial_speed_rpm` | Velocidad inicial con signo [rpm] | A · decimal | Velocidad al inicio del análisis respecto al eje positivo configurado. Su signo fija el sentido del momento angular inicial. |
| RW10 `enabled` | Rueda operativa | A · switch | Incluye la rueda en el reparto de torque. Desactivarla permite analizar su indisponibilidad y puede reducir rango o redundancia del conjunto. |
| RW11 `torque_derating_factor` | Factor de capacidad de torque | A · decimal | Multiplica el torque nominal para obtener la capacidad efectiva. Es adimensional; 1 significa capacidad nominal. No es un porcentaje de margen restante. |
| RW12 `allocation_weight` | Peso en reparto de torque | A · decimal | Penalización relativa de uso en la solución de reparto ponderado. Un peso mayor tiende a reducir carga en esa rueda; debe ser positivo. |
| RW13 `idle_power_W` | Potencia de rueda en reposo [W] | A · decimal | Contribución constante de potencia de esta rueda cuando está habilitada en el modelo de potencia preliminar. |
| RW14 `speed_power_W_per_rpm` | Coeficiente de potencia por giro [W/rpm] | A · decimal | Potencia añadida por unidad de magnitud de velocidad del rotor. Es un coeficiente lineal empírico, no un modelo eléctrico completo. |
| RW15 `torque_power_W_per_Nm` | Coeficiente de potencia por torque [W/(N·m)] | A · decimal | Potencia añadida por unidad de magnitud de torque asignado. Debe proceder del modelo preliminar elegido por el usuario. |
| RW16 `minimum_speed_rpm` | Velocidad mínima legacy [rpm] | L · lectura | Valor persistido que no es comprobado por la validación/dinámica actual. No mostrarlo como banda prohibida efectiva hasta implementar su contrato. |
| RW17 `adcs.pyramid_cant_angle_deg` | Inclinación de pirámide [°] | L/A acción explícita · decimal | Ángulo utilizado para generar una configuración piramidal si se conecta al generador. No modifica ejes ya editados solo por cambiar el valor persistido. |
| RW18 visual `custom_margin_spin` | Margen de dimensionamiento [%] | A · porcentaje | Incremento aplicado al pico requerido para mostrar una capacidad sugerida. No cambia la capacidad real de las ruedas ni el umbral de avisos. |
| RW19 acción | Sustituir por 3 ruedas ortogonales | A · botón | Reemplaza la configuración de ruedas por el ejemplo de tres ejes ortogonales. Revisar las capacidades genéricas y permitir deshacer. |
| RW20 acción | Sustituir por 4 ruedas en pirámide | A · botón | Reemplaza las ruedas por una configuración piramidal genérica. No son datos cualificados de un fabricante. |
| RW21 acción | Importar modelo de rueda | A · archivo | Lee capacidades de modelos CSV/JSON y añade ruedas. Revisar el eje asignado y los límites importados antes de calcular. |

La elección 3/4 ruedas no implica por sí sola controlabilidad. Mostrar rango, condicionamiento, capacidades y estado calculado. La propuesta no debe prometer que un envelope por eje garantiza simultáneamente un vector de torque arbitrario.

## 8. Perturbaciones, desaturación y política de límites

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| DY01 `disturbance.enabled` | Añadir torque perturbador | A · switch | Añade a la demanda de la nave un término constante y otro sinusoidal configurados. No estima automáticamente perturbaciones ambientales de una órbita. |
| DY02 `constant_Nm[0]` | Torque constante X [N·m] | A · decimal con signo | Componente constante del torque perturbador en X del cuerpo, añadida al torque requerido por la maniobra. |
| DY03 `constant_Nm[1]` | Torque constante Y [N·m] | A · decimal con signo | Componente constante del torque perturbador en Y del cuerpo. Su signo se refiere a los ejes físicos del modelo. |
| DY04 `constant_Nm[2]` | Torque constante Z [N·m] | A · decimal con signo | Componente constante del torque perturbador en Z del cuerpo. Se aplica durante el análisis cuando el modelo está habilitado. |
| DY05 `sinusoidal_amplitude_Nm[0]` | Amplitud sinusoidal X [N·m] | A · decimal con signo | Coeficiente de la perturbación sinusoidal en X. Comparte período y fase con las otras componentes del modelo. |
| DY06 `sinusoidal_amplitude_Nm[1]` | Amplitud sinusoidal Y [N·m] | A · decimal con signo | Coeficiente de la perturbación sinusoidal en Y, añadido al sesgo constante de ese eje. |
| DY07 `sinusoidal_amplitude_Nm[2]` | Amplitud sinusoidal Z [N·m] | A · decimal con signo | Coeficiente de la perturbación sinusoidal en Z. Una amplitud cero elimina solo este término del eje. |
| DY08 `disturbance.period_s` | Período de perturbación [s] | A · decimal | Tiempo de repetición de la carga sinusoidal. Debe ser positivo; no define el período orbital ni el del scan. |
| DY09 `disturbance.phase_deg` | Fase de perturbación [°] | A · decimal | Desplazamiento inicial del seno del torque perturbador respecto a t = 0. No es fase del patrón de actitud. |
| DS01 `desaturation.enabled` | Modelar descarga externa de momento | A · switch | Activa un modelo preliminar de reducción del momento almacenado. No calcula el actuador externo ni una ley de control cerrada. |
| DS02 `threshold_fraction` | Umbral de descarga [% de Hmáx] | A · porcentaje | Fracción de la capacidad de momento que dispara la descarga de una rueda. Debe superar el objetivo y no exceder el 100%. |
| DS03 `target_fraction` | Objetivo tras descarga [% de Hmáx] | A · porcentaje | Magnitud objetivo del momento tras descargar, como porcentaje de su capacidad. Debe ser inferior al umbral de activación. |
| DS04 `unload_rate_Nms_s` | Tasa de descarga [N·m·s/s] | A · decimal | Magnitud de cambio de momento por segundo aplicada por el modelo externo. Es dimensionalmente un torque; no es impulso acumulado. |
| DS05 `unload_duration_s` | Duración máxima de descarga [s] | A · decimal | Tiempo máximo de una activación del modelo de descarga; puede finalizar antes si se alcanza el objetivo. |
| DS06 `cooldown_s` | Espera entre descargas [s] | A · decimal | Tiempo durante el que una rueda no vuelve a activar una descarga después de terminar la anterior. |
| DY10 `warning_margin_fraction` | Umbral de margen restante [%] | A · porcentaje | Genera aviso cuando el margen restante cae por debajo de este porcentaje. 20% corresponde a estar por encima de aproximadamente el 80% de un límite. |
| DY11 `strict_actuator_limits` | Bloquear exportación por exceso de actuadores | A · switch | Decide si exceder límites de ruedas se trata como error bloqueante de exportación. Desactivarlo no convierte el perfil en físicamente factible. |

En tipos `disturbance.*`, `desaturation.*` con modelo apagado, mantener valores pero marcar «No utilizado». No usar DY10 para etiquetar el margen de sizing RW18: tienen significados distintos.

## 9. Estabilización, payload y exposición

Prefijos `adcs.settling.*` (SE), `adcs.payload.*` (PL).

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| SE01 `mode` | Criterio de estabilización | A · selector | Evalúa estabilidad por espera fija tras eventos o por umbrales de velocidad/aceleración. No añade un Hold ni modifica la trayectoria ordenada. |
| SE02 `fixed_time_s` | Espera de estabilización [s] | A condicional · decimal | Intervalo marcado como no estable tras los eventos previstos por el modelo fijo, como fin de maniobra o inversión de scan. No garantiza asentamiento de un controlador real. |
| SE03 `rate_threshold_deg_s` | Umbral de velocidad estable [°/s] | A condicional · decimal | Máxima norma de velocidad física aceptada para considerar estabilidad en modo por umbrales. Debe cumplirse junto al umbral de aceleración. |
| SE04 `accel_threshold_deg_s2` | Umbral de aceleración estable [°/s²] | A condicional · decimal | Máxima norma de aceleración física aceptada para el estado estable. No modifica el límite local del perfil de movimiento. |
| SE05 `stable_window_s` | Tiempo continuo bajo umbrales [s] | A condicional · decimal | Tiempo durante el que deben mantenerse las condiciones de estabilidad antes de marcar el estado como estable. Una interrupción reinicia la espera. |
| PL01 `enabled` | Evaluar restricciones de payload | A · switch | Comprueba si la actitud satisface las condiciones de operación del payload. Al desactivarlo, indicar que su usabilidad no se ha evaluado. |
| PL02 `max_off_nadir_deg` | Desviación máxima del apuntamiento nominal [°] | A · decimal | Máximo ángulo permitido entre el eje óptico rotado y su dirección nominal de referencia. Solo denominarlo off-nadir si esa referencia representa realmente el nadir. |
| PL03 `max_body_rate_deg_s` | Velocidad máxima para uso [°/s] | A · decimal | Máxima norma de velocidad física aceptada para considerar utilizable el payload. Es independiente del límite global de la nave. |
| PL04 `max_body_accel_deg_s2` | Aceleración máxima para uso [°/s²] | A · decimal | Máxima norma de aceleración física compatible con el uso del payload según este modelo preliminar. |
| PL05 `max_jitter_arcsec` | Jitter máximo para uso [arcsec] | A · decimal | Máximo jitter del proxy aceptado por el payload. No es una certificación de estabilidad óptica ni el RSS total del presupuesto de pointing. |
| PL06 `minimum_stable_duration_s` | Duración mínima de ventana útil [s] | A · decimal | Duración mínima al identificar ventanas utilizables; también determina la espera previa cuando se exige permanencia. Explicar ambos efectos del parámetro compartido. |
| PL07 `require_dwell` | Exigir permanencia antes de uso | A · switch | Retrasa el uso hasta mantener la condición usable durante el tiempo mínimo. Evalúa una condición; no crea dwell en un scan ni Hold en el programa. |
| PL08 `exposure_time_s` | Tiempo de exposición [s] | A · decimal | Duración que debe caber dentro de una ventana compatible para permitir el inicio de exposición. No programa automáticamente una adquisición real. |
| PL09 `max_rate_during_exposure_deg_s` | Velocidad máxima en exposición [°/s] | A · decimal | Umbral de norma de velocidad aplicado a la condición de exposición, además de los límites generales de usabilidad. |
| PL10 `max_accel_during_exposure_deg_s2` | Aceleración máxima en exposición [°/s²] | A · decimal | Umbral de norma de aceleración para permitir exposición. Puede ser más estricto que el de utilización general. |

SE02 necesita detalle sobre qué eventos gatillan la espera, especialmente fin de Hold, inversión no ideal y discontinuidad ideal. El motor actual usa MANEUVER_END/SCAN_REVERSAL, no toda posible discontinuidad. Las ayudas no deben ampliar ese alcance sin una modificación científica explícita.

## 10. Presupuesto de pointing y jitter

Prefijos `adcs.pointing.*` (PO) y `adcs.jitter.*` (JI).

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| PO01 `star_tracker_arcsec` | Contribución del sensor estelar [arcsec] | A · decimal | Término angular del sensor estelar en el presupuesto preliminar de conocimiento de actitud. Se combina por raíz de suma de cuadrados. |
| PO02 `gyro_arcsec` | Contribución del giróscopo [arcsec] | A · decimal | Término angular agregado del giróscopo para el presupuesto RSS. No se introduce una deriva en °/h ni se simula su integración temporal. |
| PO03 `control_arcsec` | Error de control [arcsec] | A · decimal | Contribución de error de control asumida para el presupuesto. No procede de simular un controlador. |
| PO04 `alignment_arcsec` | Error de alineación [arcsec] | A · decimal | Incertidumbre angular de alineación en el presupuesto. Es distinta de los offsets visuales de la malla 3D. |
| PO05 `thermoelastic_arcsec` | Contribución termoelástica [arcsec] | A · decimal | Error angular termoelástico supuesto, agregado al RSS. No activa un modelo térmico o flexible de la nave. |
| PO06 `jitter_rms_arcsec` | Jitter RMS del presupuesto [arcsec] | A · decimal | Término de estabilidad del presupuesto de pointing. Es independiente del jitter temporal calculado a partir de velocidad y torque de ruedas. |
| PO07 `user_terms_arcsec` | Otros términos RSS [arcsec] | A · tabla nombre/valor, hoy no expuesta | Contribuciones adicionales que se suman cuadráticamente al error de conocimiento. Identificar cada fuente y mantener una convención estadística coherente. |
| JI01 `enabled` | Jitter dependiente de ruedas | A · switch | Añade contribuciones por velocidad y torque normalizados al jitter base. Al desactivarlo, el código actual conserva el jitter base constante. |
| JI02 `base_jitter_arcsec` | Jitter base [arcsec] | A · decimal | Valor constante del proxy de jitter. También se utiliza cuando la dependencia de ruedas está desactivada. |
| JI03 `speed_coefficient_arcsec` | Sensibilidad a velocidad normalizada [arcsec] | A condicional · decimal | Jitter añadido al alcanzar una fracción unitaria de la velocidad límite de la rueda más exigida. El factor multiplicado es adimensional. |
| JI04 `torque_coefficient_arcsec` | Sensibilidad a torque normalizado [arcsec] | A condicional · decimal | Jitter añadido al alcanzar una fracción unitaria del torque efectivo límite de la rueda más exigida. No tiene unidades arcsec/(N·m). |

No asignar automáticamente «1σ» a PO01–PO07: el modelo no codifica una convención estadística de entrada. La UI debe pedir/documentar una convención común si se pretende interpretar el RSS como incertidumbre estadística.

## 11. Potencia preliminar

Prefijo `adcs.power.*`; coeficientes por rueda en RW13–RW15.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| PW01 `enabled` | Evaluar potencia preliminar | A · switch | Calcula consumo con términos constantes y coeficientes de ruedas/payload. Desactivado significa no evaluado; no afirmar consumo físico cero. |
| PW02 `base_spacecraft_power_W` | Potencia base de nave [W] | A · decimal | Consumo constante al que el modelo suma ruedas y payload. Evita incluir esas contribuciones dos veces en este valor. |
| PW03 `payload_off_power_W` | Potencia payload no estable/inactivo [W] | A · decimal | Término utilizado cuando el modelo no marca payload activo ni estable. El estado actual procede de la lógica de usabilidad, no de una orden eléctrica real. |
| PW04 `payload_standby_power_W` | Potencia payload en espera [W] | A · decimal | Término usado cuando hay estabilidad y no hay estado activo de payload en el modelo. |
| PW05 `payload_imaging_power_W` | Potencia payload activo [W] | A · decimal | Término usado cuando se permite el estado activo según la lógica preliminar de exposición. No representa una lista de adquisiciones comandadas. |

No proponer batería, SOC, iluminación o generación solar como campos actuales. Serían ampliaciones de producto fuera de esta auditoría.

## 12. Monte Carlo y optimización

Campos de `MonteCarloConfig`, `DistributionSpec` y widgets de estudios. Cada variable MC tiene **dos ayudas**, distribución y dispersión, especializadas con su nombre según MC04/MC05.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| MC01 `runs` | Número de realizaciones | A · selector entero | Cantidad de análisis con parámetros perturbados: 10, 50, 100, 500 o 1000 en la versión actual. Afecta al tamaño de la muestra estadística. |
| MC02 `seed` | Semilla aleatoria | A · entero | Inicializa el generador aleatorio para reproducir el estudio con la misma configuración y versión del cálculo. No tiene unidades físicas. |
| MC03 `uncertainties` | Variables con incertidumbre | A · tabla | Parámetros que se perturban en cada realización. Los no seleccionados permanecen iguales; la trayectoria de actitud actual se reutiliza. |
| MC04 `distribution` por variable | Distribución de [variable] | A · selector | Fija conserva el valor; normal aplica variación multiplicativa gaussiana; uniforme aplica variación multiplicativa dentro de un intervalo simétrico. |
| MC05 `fractional_spread` por variable | Dispersión de [variable] [%] | A · porcentaje | En normal es la desviación estándar relativa; en uniforme es la semiamplitud relativa del intervalo. No es un intervalo de confianza del resultado. |
| MC06 `Ixx` | Incertidumbre de Ixx [%] | A · pareja MC04/05 | Perturba Ixx efectivo, manual o estimado por geometría, sin modificar el proyecto nominal. Normal: desviación estándar relativa; uniforme: semiamplitud relativa. |
| MC07 `Iyy` | Incertidumbre de Iyy [%] | A · pareja | Perturba Iyy efectivo; no cambia geometría ni masa nominal. Su dispersión es relativa al tensor efectivo base. |
| MC08 `Izz` | Incertidumbre de Izz [%] | A · pareja | Perturba Izz efectivo. Las muestras físicamente inválidas se contabilizan como FAIL, sin métricas numéricas válidas. |
| MC09 `initial_wheel_speed` | Incertidumbre de velocidad inicial RW [%] | A · pareja | Multiplica la velocidad inicial de cada rueda por su factor aleatorio. Si el valor inicial es cero, esta perturbación multiplicativa seguirá dando cero. |
| MC10 `wheel_torque_capability` | Incertidumbre de capacidad de torque [%] | A · pareja | Perturba el torque nominal de cada rueda. No modifica la orientación de sus ejes ni su peso de reparto. |
| MC11 `wheel_inertia` | Incertidumbre de inercia del rotor [%] | A · pareja | Perturba la inercia de cada rueda y, por tanto, la relación entre velocidad y momento almacenado. |
| MC12 `disturbance_torque` | Incertidumbre del torque perturbador [%] | A · pareja | Aplica un factor común al sesgo y amplitudes de perturbación por realización. Si la perturbación está desactivada, no cambia la carga efectiva. |
| MC13 `settling_threshold` | Incertidumbre de umbrales de estabilidad [%] | A · pareja | Perturba juntos los umbrales de velocidad y aceleración. No cambia el tiempo fijo ni la ventana estable; solo tiene efecto en modo por umbrales. |
| MC14 `pointing_error_terms` | Incertidumbre de términos pointing [%] | A · pareja | Escala los términos RSS principales del presupuesto. No modifica el jitter temporal de ruedas ni necesariamente las clasificaciones actuales del estudio. |
| MC15 R | Fracción PASS / WARNING / FAIL [%] | R · tres valores | Proporción de realizaciones según las reglas de clasificación implementadas. Diferenciar fallo de configuración de una realización que excede un límite físico. |
| MC16 R | Percentiles P5 / P50 / P95 | R · tabla con unidades | Valores bajo los que cae aproximadamente el 5%, 50% y 95% de resultados válidos. P50 es la mediana; no duplicarla en otra columna sin motivo. |
| OP01 `objective` | Objetivo del estudio | A · selector | Busca duración mínima de Slew, velocidad máxima de Scan o número máximo de ciclos, sujeto a los criterios que implementa el optimizador. |
| OP02 N/UI `maneuver_id` | Segmento a optimizar | A · selector | Identifica la maniobra que se modificará. Mostrar nombre, ID y tipo; no seleccionar silenciosamente la primera maniobra elegible. |
| OP03 R | Valor antes / propuesto [unidad] | R · comparación | Compara el parámetro original y el candidato de la revisión analizada. Incluir segundos, °/s o ciclos según objetivo. |
| OP04 R | Restricción limitante | R · lectura + enlace | Requisito con menor margen según el análisis del candidato. Permite abrir su gráfica e instante relevante. |
| OP05 R | Revisiones de origen y actual | R · lectura | Permite comprobar que la propuesta corresponde al proyecto que estás editando. Un resultado de otra revisión no se aplica automáticamente. |
| OP06 acción | Aplicar cambios propuestos | A · botón | Aplica la diferencia revisada del estudio a su proyecto de origen. No debe sustituir otros cambios ni un proyecto distinto. |
| ST01 acción | Cancelar estudio | A · botón | Descarta la ejecución pendiente para la interfaz. Explicar si el trabajo de cálculo ya iniciado continúa en segundo plano hasta terminar. |

Normal no está acotada por definición del código; no prometer que ±dispersión es un máximo. Mantener el comportamiento estadístico existente en esta mejora UX, exponiendo rechazos/limitaciones. MC14 no debe presentarse como probabilidad integral de cumplimiento de pointing si las métricas y clasificación no utilizan ese RSS. Guardar semilla, unidades, configuración y revisión en el resumen del estudio.

## 13. Exportación, STK y archivos

Prefijo `config.*` o acción de exportación. Exportar es accesible en ambos modos; modificar detalles solo en A.

| ID / campo | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| EX01 `custom_stk_axes` | Ejes STK efectivos / personalizados | A · texto condicional | Declaración de ejes para VVLH o Custom, por ejemplo AWB VVLH. No se aplica como override a J2000/ICRF/Fixed en el adaptador actual. |
| EX02 `interpolation_method` | Interpolación del archivo | R · lectura | Método declarado en el archivo STK. La versión actual admite Lagrange; no es el Slerp usado para animar el visor. |
| EX03 `interpolation_order` | Orden de interpolación | A · entero | Orden Lagrange declarado para STK, entre 1 y 20. Cambiarlo no vuelve a calcular el perfil ni garantiza mejor reconstrucción de cada maniobra. |
| EX04 `export_format` | Formato STK | R · lectura | Salida actual: AttitudeTimeQuaternions. Cada muestra contiene tiempo y quaternion de referencia a cuerpo, con componente escalar al final. |
| EX05 UI | Archivo de salida | B/A · archivo | Ruta donde se guardará la revisión calculada indicada. Confirmar reemplazo si el archivo ya existe; cancelar conserva el proyecto. |
| EX06 UI | Tipo de salida | B/A · selector | STK .a contiene actitud; CSV facilita revisar series; JSON/Markdown resumen el análisis disponible. Mostrar qué ámbitos se incluyen y su revisión. |
| EX07 UI | Ruta del satélite en STK | A · texto validado | Objeto de la sesión STK que recibirá el archivo, por ejemplo */Satellite/Satellite1. Solo afecta a la acción de enviar a STK. |
| EX08 R | Número de muestras | R · lectura | Cantidad real de filas exportadas. Puede superar duración/paso + 1 porque se incluyen fronteras exactas de maniobra. |
| EX09 R | Error de norma de quaternion | R · lectura | Máxima diferencia entre la norma del quaternion y 1 en la solución. Es una verificación numérica local, no una validación completa de misión. |
| EX10 R | Intervalo exportado [s] | R · lectura | Tiempo inicial y final de las muestras que se escribirán. Debe coincidir con la revisión de resultados indicada. |
| EX11 R | Estado de conexión STK | R · badge | Informa si la API y sesión necesarias para enviar el archivo están disponibles. La exportación local puede estar disponible aunque no haya conexión. |
| EX12 R | Revisión del resultado | R · lectura | Versión concreta del proyecto con la que se calcularon las series. Si hay cambios pendientes, esa revisión no debe mostrarse como el resultado actual. |

PR02/PR05/PR06/PR07 se reutilizan en preview de exportación. Un check de «convención esperada» es informativo; no debe rotularse como validación empírica de STK instalado ni 100% de conformidad.

## 14. Gráficas, tiempo de inspección y visor 3D

Las siguientes filas son controles visibles y también necesitan ayuda, aunque no todos sean parámetros persistidos.

| ID / control | Label propuesto | Modo · widget | Tooltip recomendado |
|---|---|---|---|
| VI01 cursor/slider | Tiempo de inspección [s] | B/V · tiempo + slider | Instante que muestran el cursor y la vista 3D. Moverlo no modifica los tiempos ni parámetros de las maniobras. |
| VI02 `playback.speed` | Velocidad de reproducción [×] | B/V · selector | Multiplica el avance de la animación. 2× reproduce el programa más deprisa sin duplicar la velocidad física de la nave. |
| VI03 `playback.loop` | Repetir animación | B/V · switch | Vuelve al inicio al terminar la reproducción. No añade ciclos al programa ni altera el archivo exportado. |
| VI04 visual | Reproducir / Pausar | B/V · botón de estado | Inicia o pausa la animación del resultado calculado. Una pausa de reproducción no crea un segmento Hold. |
| VI05 visual | Ir al inicio | B/V · botón | Sitúa el cursor en el inicio del intervalo analizado. No reinicia ni modifica los parámetros del proyecto. |
| VI06 visual | Paso anterior / siguiente [s] | B/V · dos botones | Desplaza el cursor el incremento indicado. El incremento de inspección no es necesariamente el paso de muestreo. |
| VI07 visual | Detener y volver al inicio | B/V · botón | Detiene la animación y coloca el cursor al principio. Mantiene la solución disponible para inspección. |
| VI08 `chk_roll` | Mostrar Roll o X físico | B/V · switch contextual | Muestra la serie correspondiente en la gráfica activa. La etiqueta debe ser Roll para ángulo y p/X para velocidad física; no implica equivalencia entre ambas. |
| VI09 `chk_pitch` | Mostrar Pitch o Y físico | B/V · switch contextual | Muestra Pitch en ángulos o q/Y en series físicas. Ocultar la curva no desactiva el eje en el programa. |
| VI10 `chk_yaw` | Mostrar Yaw o Z físico | B/V · switch contextual | Muestra Yaw o r/Z según la magnitud. Cambia solo la representación, no las maniobras ni la validación. |
| VI11 `velocity_mode` | Magnitud de velocidad | B/V · selector contextual | Derivadas Euler muestra φ̇/θ̇/ψ̇; velocidad física muestra p/q/r. Son distintas cuando se combinan rotaciones. |
| VI12 `accel_mode` | Magnitud de aceleración | A/V · selector contextual | Elige derivadas de los ángulos o aceleración física del cuerpo. La validación global usa la magnitud física configurada. |
| VI13 `body_mode` | Serie física | A/V · selector | Selecciona velocidad, aceleración o jerk del cuerpo con sus unidades. El cursor temporal permanece sincronizado. |
| VI14 visual | Ajustar al programa / selección | B/V · dos acciones | Ajusta el intervalo visible de las gráficas al programa completo o al segmento seleccionado. No cambia duración ni muestreo. |
| VI15 visual | Zoom y desplazamiento temporal | B/V · controles | Amplía o recorre la vista de tiempo para inspeccionar detalles. Siempre existe una alternativa numérica y una acción para restablecer la vista. |
| VI16 `model_path` | Modelo 3D de la nave | A/V · archivo | Malla usada para visualizar la orientación. Cargarla no obtiene automáticamente masa, inercia ni propiedades físicas del modelo. |
| VI17 `model_alignment_ypr_deg[0]` | Alineación visual · Yaw [°] | A/V · decimal | Offset de Yaw para alinear la malla con la nave representada. Es exclusivamente visual y no modifica la actitud exportada. |
| VI18 `model_alignment_ypr_deg[1]` | Alineación visual · Pitch [°] | A/V · decimal | Offset visual de Pitch de la malla. Debe distinguirse del ángulo físico de la solución y del error de alineación del presupuesto pointing. |
| VI19 `model_alignment_ypr_deg[2]` | Alineación visual · Roll [°] | A/V · decimal | Offset visual de Roll de la malla. No gira el programa ni cambia sus límites científicos. |
| VI20 `vector_scale` | Escala de vectores [×] | V · decimal | Cambia el tamaño dibujado de flechas y ejes para hacerlos visibles. No representa torque, velocidad ni dimensiones físicas de la nave. |
| VI21 `body_axes` | Ejes físicos del cuerpo | V · switch | Muestra X, Y y Z del cuerpo usados para describir las magnitudes físicas. La implementación debe separarlos de la alineación visual de una malla. |
| VI22 `vvlh` / referencia | Ejes de referencia | V · switch | Muestra el marco respecto al que se expresa la actitud. El nombre VVLH solo corresponde cuando ese es el marco seleccionado; no se propaga una órbita en el visor. |
| VI23 `boresight` | Eje de apuntamiento | V · switch | Muestra la dirección óptica del payload configurada en el cuerpo y rotada con la actitud. No representa por sí sola una huella sobre el terreno. |
| VI24 `nadir` | Dirección nominal de referencia | V · switch | Muestra la dirección de referencia asumida por el visor. Rotular como nadir únicamente cuando corresponda a la convención y referencia efectivas. |
| VI25 `wheel_axes` | Ejes de las ruedas | V · switch | Muestra la orientación de las ruedas habilitadas en ejes del cuerpo. La longitud de las flechas no indica su capacidad de torque. |
| VI26 grid | Rejilla 3D | V · switch | Activa la rejilla auxiliar de la escena. No añade un modelo de terreno ni cambia la referencia de cálculo. |
| VI27 cámara ISO | Vista isométrica | B/V · botón | Coloca la cámara en una vista oblicua de la nave. Cambia el punto de observación, no su orientación física. |
| VI28 cámara +Z | Mirar a lo largo de +Z de referencia | V · botón | Coloca la cámara según el eje de referencia indicado. No llamarla vista nadir si el marco no corresponde al nadir. |
| VI29 cámara +X | Mirar a lo largo de +X de referencia | V · botón | Orienta la cámara según +X. La interpretación como dirección de velocidad depende del marco, no del nombre del botón. |
| VI30 cámara +Y | Mirar a lo largo de +Y de referencia | V · botón | Orienta la cámara según +Y de referencia. No modifica Pitch ni los comandos de Y. |
| VI31 cámara payload | Vista según apuntamiento | V · botón condicionado | Mira según el eje óptico actual cuando esa función esté implementada. Si la cámara sigue siendo fija, usar el nombre literal de su dirección. |
| VI32 reset | Restablecer cámara | B/V · botón | Vuelve a encuadrar la escena y la cámara inicial. No restablece la geometría ni la actitud del programa. |
| VI33 3D plegable | Mostrar vista 3D | B/V · botón | Abre una representación auxiliar de la orientación. Las gráficas, la cronología y las métricas siguen siendo la referencia del análisis. |

Los campos persistidos `adcs.vector_scale` y `vector_visibility` requieren binding explícito si se pretende restaurar preferencias; actualmente varios controles del visor cambian solo el objeto visible. No presentar persistencia como existente sin probar abrir/guardar.

## 15. Ayudas de resultados y tarjetas

| ID / resultado | Label y unidad | Modo | Tooltip recomendado |
|---|---|---|---|
| ME01 tiempo resuelto | Duración analizada [s] | R/B | Intervalo cubierto por la solución actual. Puede diferir de la duración programada si hay un horizonte de análisis menor. |
| ME02 `peak_body_rate_deg_s` | Pico ‖ω‖ [°/s] | R/B | Máxima norma de velocidad angular física de la nave en el ámbito indicado. Pulsa para ir al instante del pico. |
| ME03 `peak_body_accel_deg_s2` | Pico ‖α‖ [°/s²] | R/B | Máxima norma de aceleración física calculada en el ámbito indicado. No es necesariamente la aceleración local configurada en un perfil. |
| ME04 ángulos pico | Máximos de valor absoluto R/P/Y [°] | R/B | Picos de cada ángulo Euler en la referencia del proyecto. No representan una única magnitud de separación angular. |
| ME05 `minimum_actuator_margin_fraction` | Margen mínimo de actuadores [%] | R/B si ADCS | Menor margen restante entre torque, velocidad y momento de las ruedas consideradas. Negativo indica exceso; identifica el recurso limitante. |
| ME06 `peak_body_torque_Nm` | Pico de torque requerido [N·m] | R/A | Máxima norma del torque total solicitado, incluida la perturbación configurada. Es una demanda preliminar, no torque medido ni simulado por un controlador. |
| ME07 `peak_wheel_torque_Nm` | Pico de torque de rueda [N·m] | R/A | Mayor magnitud de torque asignado entre ruedas habilitadas. El signo de reacción sobre la nave es opuesto al de torque de la rueda. |
| ME08 `peak_wheel_speed_rpm` | Pico de velocidad de rueda [rpm] | R/A | Mayor magnitud de velocidad entre ruedas habilitadas, obtenida del momento y la inercia del rotor. |
| ME09 `peak_wheel_momentum_Nms` | Pico de momento de rueda [N·m·s] | R/A | Mayor magnitud de momento almacenado entre ruedas habilitadas durante el análisis. |
| ME10 `allocation_rank` | Rango de asignación / 3 | R/A | Número de direcciones independientes de torque disponibles. Rango 3 es condición de control en tres ejes, pero no garantiza capacidad suficiente para cualquier demanda. |
| ME11 `allocation_condition_number` | Condicionamiento | R/A | Medida numérica de sensibilidad de la configuración de ejes. Un valor grande advierte geometría desfavorable; es adimensional. |
| ME12 `allocation_redundancy` | Redundancia geométrica | R/A | Diferencia entre ruedas habilitadas y rango de asignación. No equivale por sí sola a tolerancia garantizada a cualquier fallo. |
| ME13 `axis_torque_envelope_Nm` | Capacidad de torque por dirección [N·m] | R/A | Soporte aproximado del conjunto de ruedas en cada eje positivo/negativo. Las capacidades por eje no pueden asumirse simultáneamente disponibles. |
| ME14 `estimated_saturation_time_s` | Saturación estimada por tendencia [s] | R/A | Extrapolación basada en la tendencia media de momento. No es una predicción orbital completa; si no hay tendencia válida mostrar «Sin estimación». |
| ME15 `payload_usable_fraction` | Tiempo utilizable de payload [%] | R/B si evaluado | Fracción del intervalo que cumple las condiciones de usabilidad configuradas. No es la fracción de imágenes adquiridas realmente. |
| ME16 `payload_usable_duration_s` | Tiempo utilizable [s] | R/B si evaluado | Duración acumulada de los intervalos utilizables del modelo, aplicando sus condiciones mínimas de ventana. |
| ME17 `longest_payload_window_s` | Ventana utilizable más larga [s] | R/B si evaluado | Mayor intervalo continuo utilizable según el análisis de payload. Permite comprobar si cabe la observación prevista. |
| ME18 `exposure_start_valid` | Inicio de exposición permitido | R/A | Instantes desde los que cabe una exposición completa bajo las restricciones configuradas. No significa que todo ese intervalo sea una exposición ejecutada. |
| ME19 `off_nadir_deg` | Desviación nominal de apuntamiento [°] | R/B contextual | Ángulo entre el eje de payload rotado y su dirección nominal de referencia. Su interpretación como off-nadir requiere una referencia nadir válida. |
| ME20 `jitter_arcsec` | Jitter del modelo preliminar [arcsec] | R/A | Proxy temporal de jitter base y, si está activo, contribuciones de ruedas. No procede de un modelo flexible o de un sensor real. |
| ME21 PKE/PCE/stability/APE | Presupuesto de apuntado [arcsec] | R/A | Conocimiento, control, estabilidad y error absoluto agregado por el modelo RSS. Mostrar las contribuciones y la convención estadística declarada. |
| ME22 `average_power_W` / `peak_power_W` | Potencia media / pico [W] | R/B contextual | Consumo estimado según el modelo de potencia habilitado. Diferenciar media temporal y máximo; no mostrar cero como resultado cuando se omitió el análisis. |
| ME23 `energy_Wh` | Energía consumida estimada [Wh] | R/B contextual | Integral temporal de la potencia del modelo. No es energía disponible, batería restante ni balance con generación solar. |
| ME24 `settling_fraction` | Tiempo marcado no estable [%] | R/A | Fracción del intervalo que no cumple el criterio de estabilidad seleccionado. No es porcentaje de error angular. |
| ME25 `desaturation_fraction` | Tiempo con descarga activa [%] | R/A | Fracción del intervalo durante la que el modelo de descarga externa está activo en alguna rueda. |
| ME26 `rw_sizing` | Capacidad sugerida con margen | R/A | Pico requerido multiplicado por el margen elegido. Es una guía preliminar de dimensionamiento, no selección cualificada de hardware. |
| ME27 resumen de estado | Estado de validación | R/B | Resultado de las comprobaciones del ámbito y revisión indicados. «Sin incidencias detectadas» no acredita requisitos que no se hayan evaluado. |

Métricas adicionales ofrecidas por el motor, si se exponen, también requieren filas de ayuda: torque RMS [N·m], integral de magnitud de torque [N·m·s], fracción de velocidad/torque RW por encima del 80% [%], número de ventanas [conteo], tiempo de inicio de exposición disponible [s]. No llamar «impulso vectorial neto» a la integral de magnitud ni «tiempo de adquisición real» al conjunto de inicios permitidos.

## 16. Reglas de implementación y comprobación del catálogo

1. Mantener un inventario por `field_id` de todo input visible, incluidos campos contextuales, celdas, sliders y toggles. Cada ID debe resolver label, unidad, ayuda breve y aplicabilidad.
2. En los componentes vectoriales no conformarse con una ayuda global «Eje»: las ayudas RW02–RW04 y DY02–DY07 deben estar disponibles con foco en cada componente.
3. Los controles inactivos explican por qué y preservan valor. Los campos L no se convierten en inputs funcionales hasta comprobar su conexión al cálculo; tampoco se borran al migrar.
4. Las ayudas de resultados se alimentan del ámbito/revisión real; no se interpolan strings que prometan resultados de ADCS cuando está desactivado.
5. Probar teclado, hover, clic para ampliar y Escape; la ayuda no causa recalculación ni cambio de selección/valor. Los errores inline no desaparecen al cerrar el tooltip.
6. Revisar tablas con locale es_ES y en_US, unidades pequeñas, signo y precisión. El texto visible puede localizarse; archivos y claves científicas conservan su contrato.
7. Hacer revisión conjunta UX + científica de SC10–SC12, SL06–SL10, LI04–LI06, IN16–IN18, PL02/06, JI01–JI04, MC06/09/13/14 y ME18/23 antes de marcar listo: son los lugares más propensos a microcopy físicamente incorrecto.
8. Ayudas de botones no sustituyen labels descriptivos. «Duplicar después» e «Insertar plantilla» deben comunicar su acción antes de hacer hover.
