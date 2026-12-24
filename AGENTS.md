# Instrucciones permanentes del proyecto Imaquina Slicer

La gestión de colores y slots de Integrado 8 está aprobada por el usuario. Conservarla en cada actualización: etiquetas, controles, colores elegidos, correspondencia de piezas y T1–Tn, persistencia y asignación al laminado. No rediseñar esa sección al editar el visor o los perfiles. Las huellas de sus fragmentos están en `tests/fixtures/approved_colors.json`; ejecutar la regresión de colores antes de cada entrega. Los cambios en perfiles deben aplicarse sin modificar colores ni asignaciones existentes.

Conservar el diseño general aprobado. Entregar un instalador completo para Windows x64, con los componentes incluidos, conservando datos e impresoras existentes. Distinguir pruebas de navegador, motor y empaquetado de la ejecución en Windows y de las pruebas físicas de impresoras.

El usuario autorizó en Integrado 10 sincronizar colores, materiales y bobinas con datos físicos recientes de la impresora. Mantener los mismos controles y slots; no tratar colores del G-code ni valores predeterminados como mediciones de bobinas. Conservar el modo manual si el usuario cambia un color. Las pausas deben actualizar el G-code y el 3MF de forma coherente, sin editar un trabajo ya transferido. Mantener carga por streaming y mallas completas sin reintroducir los topes de tamaño/triángulos anteriores.

Integrado 11: el usuario solicita conservar el desglose editable por pieza y añadir el desglose por color de las mallas pintadas. Mantener los controles aprobados y la sincronización física. Las zonas pintadas no son piezas geométricas independientes: conservar la malla y sus subdivisiones de pintura al reasignar las hojas a slots de destino. Verificar el mismo resultado en el visor y en el proyecto preparado para Orca, incluidos proyectos con más colores de origen que slots de destino. Cambiar el color de un slot afecta todas sus piezas y zonas; desactivar la sincronización automática al editarlo manualmente.

Integrado 12: en proyectos Orca/Prusa, extruder=0 es herencia, tanto en piezas como modificadores y partes negativas. Resolverlo desde el objeto/contenedor, con T1 como valor de raíz si no hay asignación. No convertirlo en un slot físico 0 ni eliminar las piezas negativas. Mantener el rechazo de índices negativos, valores no numéricos y slots mayores de 32. Añadir regresión de apertura y laminado del Disco NFC Calca, incluido el hueco interior en las capas resultantes.

El usuario amplía expresamente Integrado 12: corregir el sombreado de superficies, no inventar colores en slots vacíos, elegir únicamente slots físicos configurados al seleccionar una pieza o zona, y resaltarla en el visor. Retirar los selectores de color del sistema en filas de piezas/zonas; mantener sus slots y las asignaciones al laminado. Mostrar todos los slots físicos, incluidos los vacíos, con estado claro. No regenerar mallas grandes por cada lectura de paleta sin cambios. La firma de la sección Materiales se actualiza únicamente por displaySlotCount para mostrar todos los slots; la de las filas de piezas se conserva.

Integrado 13: los negativos y modificadores no son piezas imprimibles ni consumen un filamento propio; conservar su rol y excluirlos de selectores, slots activos y cotas de la pieza. Identificar cada vista de capas por hash del proyecto e impresora; no mezclar historial ni aplicar respuestas atrasadas a otro archivo. Mostrar nombre/capas/herramientas reales del G-code. Preservar pausas del origen por altura y editar G-code/3MF coherentemente. Mantener controles de órbita, pan, zoom, vistas ortográficas y capa individual con ancho de extrusión; separar colores de tipo de línea de colores de filamento. En pruebas de navegador usar esperas de trabajos del motor con polling de Node y evaluación aguardada: no usar una promesa como condición de éxito de la espera del navegador.

Integrado 14: el usuario confirmó impresión física correcta de la revisión 13 y pide corregir la comprensión/posición de pausas y señalarlas en la barra. Mantener conexiones, colores y geometría de impresión aprobadas. No sumar ni restar un número fijo de capas por modelo. Extraer numeración, altura y punto de inserción del G-code real; una pausa N es antes de imprimir N, después de terminar N−1. Insertar tras la señal de cambio/estadística de capa cuando existe, y antes de la extrusión objetivo. Representar pausas originales y añadidas en la barra; mover y añadir otra son acciones distintas y explícitas. Ofrecer capa individual para no confundir el fondo de capas previas con el cierre actual. Repetir prueba con G-code nativo proporcionado, alturas variables y comandos de pausa de las cuatro familias. Mantener revisables los trabajos correctos de revisión 13.

Integrado 15 y siguientes: conservar placas, instancias, negativos, pausas y ajustes por placa. El usuario rechazó guardar y reimportar desde otro editor. El objetivo es integrar el editor completo de Orca al nivel de código fuente; incrustar una ventana externa no satisface ese objetivo. La revisión 016 usa el motor CLI oficial dentro del flujo Imaquina y retira el intercambio manual; la interfaz nativa completa sigue pendiente y no debe declararse implementada sin compilación y validación reales. Conservar el panel derecho y colores/cabezales aprobados.

## Regla estricta permanente — todas las impresoras actuales y futuras

Instrucción expresa del usuario: CUALQUIER corrección, mejora o instrucción se debe aplicar a TODAS las máquinas instaladas y a TODAS las que se instalen en el futuro. No limitar la implementación a la máquina utilizada para probarla. Esta regla rige Imaquina Slicer, Print y Monitor y debe conservarse en cada entrega.

- Aplicar cada comportamiento común en la capa compartida y completar los adaptadores de todos los modelos/protocolos. Una impresora añadida posteriormente debe heredar esas correcciones automáticamente; no exigir que el usuario repita sus instrucciones para cada unidad.
- Mantener paridad funcional de interfaz, confirmaciones, envío e inicio de impresión, estados, perfiles, colores/cabezales, cámaras y previsualización. Usar los comandos correspondientes a cada fabricante; no copiar comandos de otro protocolo.
- La prueba física de una máquina puede quedar pendiente. Eso NO autoriza omitir su implementación ni limitar la corrección al equipo probado. Informar por separado implementación y validación física.
- Verificar cada cambio con una matriz de marcas, modelos y conectores actuales y con el flujo de alta de futuras impresoras. No declarar finalizada una mejora general si falta implementarla en algún conector. Conservar las funciones aprobadas en todos los equipos.
- Si existe una limitación real y comprobada del hardware, firmware o protocolo, explicarla expresamente y mantenerla identificada como pendiente/limitación. No inventar soporte ni presentar una transferencia de archivo como inicio de impresión confirmado.

Pendiente identificado al fijar esta regla: AD5X debe disponer del diálogo de confirmación de envío y de la solicitud de inicio de impresión, como la U1, mediante su propio conector. Integrado 15 todavía solo transfiere en ese conector; la nueva regla no significa que la corrección ya esté implementada en el instalador entregado.

## Revisión 016 — Creator 5 Pro incluida
Incluir expresamente Creator 5 Pro con firmware original Flashforge y OpenCreator/Moonraker. Los adaptadores compartidos deben implementar envío e inicio para cada protocolo admitido; las futuras unidades lo heredan. Un protocolo desconocido requiere un adaptador explícito, nunca una promesa de compatibilidad inventada. Distinguir solicitud de inicio de su confirmación por telemetría del mismo archivo. No reintentar automáticamente un inicio incierto. Las anotaciones de soportes/costuras no son colores de filamento; conservarlas. Guardar ajustes por proyecto e impresora sin modificar el archivo original. Separar validación de motor, navegador, empaquetado, Windows y pruebas físicas.

## Revisión 017 — edición y envío compartidos
Mostrar la cama del perfil seleccionado en escala física. Conservar posiciones de objetos al preparar; no recentrar las ediciones. Mover/escalar/eliminar objetos independientes preservando sus volúmenes de color, negativos, modificadores y anotaciones. Permitir deshacer y guardar por proyecto/impresora. Abrir automáticamente el G-code del trabajo solicitado cuando termine, sin mezclar archivos, placas o impresoras ni sobrescribir una edición posterior. La vista inicial de capas es acumulada y con altura de extrusión; el corte de una capa es una opción explícita. Mostrar estados y progreso de envío en la aplicación para todos los conectores. En Flashforge enviar el 3MF laminado, verificar su recepción y solicitar el inicio una sola vez. No declarar resuelto físicamente un E0029 sin la comprobación en la máquina. Mantener inalterados colores, slots y panel derecho aprobados.

## Revisión 018 — visor, progreso y diagnóstico compartidos
Seleccionar por clic con profundidad correcta y sin seleccionar negativos. Resaltar en el visor las piezas o zonas elegidas desde colores, sin paleta del sistema. Usar texturas oficiales y límites de la cama del perfil. Mostrar progreso de laminado sobre el visor; importación, envío y procesos solicitados en indicador central verde, con barra determinada solo si hay una medida real, oculto al terminar. Historial cerrado por defecto; último trabajo accesible. Reservar espacio para la torre sin mover piezas ni desactivar comprobaciones de Orca. Mostrar código nativo y diagnóstico descargable. Flashforge: inspección de primera capa explícita y recepción verificada antes de un único inicio. HTTP 400/E0029 requieren comprobación física; no declarar resueltos físicamente por pruebas locales. Todas las unidades actuales y futuras heredan las mejoras compartidas.

## Revisión 019 — instrucciones posteriores del usuario
No desplazar la lista al seleccionar una pieza/color: abrir inspección semitransparente con modelo completo, destacar solo selección, elegir slot físico y conservar cambios/scroll al cerrar. Mostrar acciones de laminar/ver capas justo debajo del visor. La cama no debe ocultar el objeto desde abajo. Mostrar torre de purga real por defecto. Inicio solicitado es un estado de confirmación, no una operación de progreso infinita; expirar también sin telemetría. Preparar vistas de G-code en disco, con lectura compacta y estado/cancelación, sin JSON masivo ni duplicación de peticiones; conservar volumen con instancias GPU y pausas/anchos/alturas reales. Reutilizar escenas y perfiles sin recargar geometría al cambiar perfil; miniaturas diferidas/caché sin reducir mallas. Flashforge: transporte streaming HTTP/1.1 que espere 100-continue, campos por variante y sin reintento automático de impresión. Distinguir prueba local del protocolo y solución física. En la entrega responder punto por punto los ocho requisitos y declarar pendientes reales.

## Revisión 020 — selección de edición separada de color
El clic en una pieza de la cama abre herramientas de mover/escalar/rotar en el visor; NO abre la inspección modal de filamento. Esta inspección se reserva a Colores por pieza. La rotación XYZ debe llegar al proyecto del motor y preservar negativos/volúmenes asociados. Cámara ortográfica con escala y marco de cama estables, sin reajustar zoom al orbitar. Barra de capas vertical dentro del visor a su derecha, con Modelo 3D/Laminado encima y marcadores de pausa. Los avisos solicitados deben ser flotantes, cerrables y con acciones correctivas, incluida revisión antes de laminar; historial plegado. Reapertura de escenas completas por caché de contenido, sin recortes. Flashforge: comprobar CRC/MD5 y normalizar una copia de entrega ZIP clásica sin cambiar miembros ni el original. E0029 persiste físicamente en 019 y el archivo no llega a memoria; la normalización 020 es una corrección de compatibilidad local, NO prueba de que el problema físico esté resuelto. Solicitar diagnóstico y archivo reales si persiste. Todas las mejoras comunes alcanzan actuales y futuras unidades; no modificar Monitor aprobado.

Validación 020: comprobar slots solo de las piezas imprimibles activas de la placa seleccionada; otras placas y objetos eliminados no deben bloquear su laminado. Al dibujar la cama después de reconstruir búferes, desactivar el atributo de normales previo para no conservar referencias a búferes eliminados. Mantener la regresión de ida/vuelta modelo/capas, ajuste de vista y getError real, sin instrumentación que oculte errores GPU.

## Revisión 023 — instrucciones del usuario tras probar 022
Avisos: no deben molestar. Los informativos se cierran solos; los que señalan un problema se cierran solos en cuanto el problema se corrige (o no aparecen si no hay nada que corregir). No usar avisos modales para información. La revisión antes de laminar es un solo paso: «Confirmar y laminar» marca la revisión y lamina sin pedir otra pulsación. Editar la disposición (mover, girar, escalar) no anula la revisión de boquilla/material/slots; cambiar slots, materiales o impresora sí.
Progreso: toda barra muestra el porcentaje real cuando existe una medida (importación, preparación, laminado del motor por etapas y capas de G-code, vista de capas, envío). Al laminar, mostrar el tiempo de impresión y el filamento (total y por slot) que estima Orca en el G-code.
Colores por pieza: la ventana flotante debe permitir elegir cualquier pieza o zona (lista y clic en el modelo) y cambiar su slot. Con lectura física reciente se ofrecen los slots físicos utilizables; sin ella, los slots configurados en el panel derecho (con color válido). Esta ventana es exclusiva del módulo Colores por pieza.
Cama (Modelo 3D): manipular cada pieza (posición, tamaño, giro, orientación, cara apoyada). Avisar de colisiones entre piezas, riesgo de choque de soportes, falta de espacio para la torre de purga, piezas fuera de la cama y piezas mayores que el volumen, con acciones correctivas (Organizar placa, Reducir para que quepa, Centrar). Fuera de cama, tamaño excesivo y falta de espacio para la torre bloquean el laminado; colisiones y soportes son avisos (Orca hace su propia comprobación de trayectorias).
Organizar placa: reservar margen para soportes (árbol 30 mm, normales 10 mm) además de separación de perfil y 2×borde, reduciendo hasta la mínima si no cabe. El fallo -101 de Orca ofrece «Separar más y laminar» (una acción explícita del usuario; nunca reintento automático). El panel de objeto es plegable y no debe superar el 55 % del visor.

## Revisión 024 — instrucciones del usuario tras probar 023
Colores por pieza: además de elegir el slot, la ventana permite elegir el color y el spool (perfil de filamento) del slot. Si difiere de la lectura física (p. ej. un slot vacío), el slot queda «elegido por ti» (`form.plannedSlots`): es asignable, la sincronización con la impresora no lo sobrescribe, el servidor lo acepta y el envío avisa de cargar ese filamento. «Volver a la lectura de Tn» lo deshace. Elegir un slot para una pieza pintada completa lo aplica a todas sus zonas (antes no cambiaba nada visible). No tocar el resto de la lógica de colores/slots.
Área de modelado: botón «Pantalla completa»; es el mismo visor y el mismo estado (no se copia nada), así que al volver se conservan los cambios. Esc o el botón para salir.
Cámara: perspectiva real (sustituye a la ortográfica de 020 por petición del usuario): la cama conserva sus proporciones al girar y el zoom amplía sin deformar. GPU y CPU (project/axis/ray) usan la misma proyección; el rayo parte del ojo de la cámara.
Menú: Inicio, Preparar y las secciones del Monitor (Centro de operación, Mis impresoras, Cámaras, G-code, Trabajos, Diagnóstico, Historial). Impresoras, Cámaras y Laminadores dejan de ser módulos; Laminadores pasa a una sección de Inicio; los enlaces antiguos (#impresoras, #camaras, #laminadores) redirigen. El Monitor no se modifica: se incrusta y solo se oculta su menú interno con un estilo inyectado en el iframe.
Piezas negativas y modificadores: se dibujan siempre (salvo que el usuario los oculte) como volúmenes translúcidos tras los opacos, sin escribir profundidad y sin entrar en el picking. Lista de objetos/partes en el panel de la vista (`objectTreeHTML`), con resaltado de parte (`state.highlightPart`).
Vista: el giro mantiene fijo en pantalla el pivote (centro de la selección o punto de la cama en el centro de la vista). Arrastrar sobre una pieza no seleccionada gira la vista; clic sin mover la selecciona; arrastrar una pieza seleccionada la mueve.

## Revisión 025 — inicio bloqueado en U1
Antes de pedir el inicio (y otra vez justo antes de la orden de inicio) se usa `start_readiness`: en Moonraker, consulta directa de solo lectura `webhooks` + `print_stats` (Klipper «ready» y trabajo no «printing»/«paused»; standby/complete/cancelled/error permiten iniciar); en otros protocolos, la lectura del Monitor (<15 s, estados libres). Mensajes con el motivo concreto. Nunca reintentar automáticamente.

### 025 — miniaturas y placa de impresión
- `gcode_thumbnails.py`: inserta `Metadata/plate_N.png` (render de Orca CLI dentro del 3MF) en el G-code con los
  tamaños/formatos de `; thumbnails =` del propio G-code. Solo para protocolos que reciben G-code (no `bambu` ni
  `flashforge`, cuyo 3MF no se toca). Fallo = sin miniatura, nunca falla el laminado. Prueba: `tests/test_gcode_thumbnails.py`.
- `profile_catalog.settings`: escribe siempre `curr_bed_type` (usuario > `default_bed_type` de la máquina > proyecto
  > Textured PEI Plate). Sin él, Orca CLI usa Cool Plate. `settings_editor.PLATE_TEMPS` mapea placa → clave de
  temperatura. Prueba: `tests/test_bed_type.py`.
- Ventilador: `settings()` pone `full_fan_speed_layer = close_fan_the_first_x_layers + 3` cuando el perfil no tiene
  rampa y el usuario no fijó ese valor (`report.fanRamp`). Avisos en `report.warnings` [{slot,kind,text}]
  (retracción > 3 mm, placa con temperatura 0). Prueba: `tests/test_bed_type.py`.

## Revisión 026 — instrucciones del usuario tras probar 025
- Flashforge: `print_transport.retain_for_monitor` deja en `DATA/creator_slicer_cache` una copia `<sha256>.3mf` +
  `.origin.json` {name: nombre remoto} antes de transferir; `monitor_copy_bytes` completa solo en esa copia
  `printer_model_id` vacío (Orca CLI) con `printer_model` → «Flashforge-AD5X». El 3MF enviado no cambia. Sin esa copia el
  Monitor no encuentra el G-code («copia compatible»). Prueba: `tests/test_monitor_copy.py`, `tests/e2e/monitor_copia.py`.
- Colores por pieza (lista del panel): `setPieceSlot` aplica el slot a la pieza y a sus zonas pintadas que imprimían con
  el slot anterior de la pieza (o a la única zona); las zonas de otro color se conservan. Resaltado de selección suave
  (30 %) para no ocultar el color. No tocar el resto de la lógica de colores/slots.
- Menú: «Inicio» = vista `dashboard` del Monitor + barra `.home-bar` del laminador (abrir proyecto, recientes sin
  repetidos, laminadores, catálogo). Ya no hay «Centro de operación» aparte; `#inicio` y `#laminadores` redirigen.
- Vistas ampliadas: `syncExpanded` detecta pantalla completa del modelado y en el Monitor `.camera-focus`,
  `model-expanded-open` y `wall`; llama a `pywebview.api.set_expanded` (ventana a pantalla completa, sin X). El cierre
  con una vista ampliada la restaura (`__imaquinaRestoreView`) y no cierra. Botón «↩ Volver a la vista original»
  resaltado (estilo inyectado en el iframe del Monitor; el Monitor no se modifica).
- Barra de modelado única `.tool-strip` (mover, rotar, escalar, apoyar cara, centrar, sobre cama, acomodar, duplicar,
  eliminar, deshacer, rehacer, valores, deseleccionar); `ImaquinaEditor.refreshToolbar` la redibuja al cambiar de vista.
  «Tipo de cama» (`form.bedType` → `payload.bedType` → `settings(bed_type=…)`) manda sobre la placa de los ajustes.
  Prueba: `tests/e2e/e2e_026.py`.

## Revisión 027 — instrucciones del usuario tras probar 026
- Barra `.tool-strip` con iconos 22 px / textos 11 px; `placePanel()` mide su alto (`--strip-h`) y el panel de valores
  (`.stage .object-editor`) se coloca debajo. `Restablecer vista` va en `.camera-bar` (la `.view-reset` flotante se oculta).
- Torre de purga: `form.towerPos` = origen de la torre (wipe_tower_x/y). El editor la arrastra (`drag.type==='tower'`,
  historial incluido, firma de disposición incluida), avisa si se encima a una pieza y `arrange()` la respeta.
  `tower_layout.position(..., chosen)` la aplica (dentro de la cama). Prueba: `tests/test_tower_once.py`.
- Perfiles: el editor pregunta «Solo para esta impresión» (`form.onceSettings={process:{},filaments:{slot:{}}}` →
  `payload.onceSettings` → `Catalog.settings(once=…)`, validado con `settings_editor.validate`, nunca se guarda) o
  «Guardar en el perfil (permanente)» (`save_personal`, como antes). Informe: `onceOnly` solo si hay ajustes.
- Menú: sin «Mis impresoras»; la vista `floor` del Monitor (monitoreo de una impresora) cuenta como Inicio
  (`navView`). CSS inyectado oculta `.home-shortcuts` (repetían el menú). Prueba: `tests/e2e/e2e_027.py`.
- AD5X (Flashforge salvo Creator 5): con inicio, `transfer` sube con cabecera `printNow: true` (como OrcaSlicer
  `Flashforge.cpp`), tras `before_start` (impresora libre); sin `/printGcode`. `/gcodeList` es solo informativo
  (`flashforge_confirm(strict=False)` → `listed` en el registro); la AD5X real no listó el archivo subido y eso dejaba el
  envío «incierto» sin iniciar. Creator 5 mantiene subida + comprobación estricta + `/printGcode`. `reconcile` acepta
  `heating` y compara nombres sin extensión/mayúsculas. Prueba: `tests/test_flashforge_start.py` (impresora simulada).
- Partes movibles: `form.partOffsets={idParte:[dx,dy,dz]}` en ejes del objeto (tras la escala de placa, antes de giro/escala
  del objeto). Editor: `partMatrixOf` (= objectMatrix con t += L·o), `scene().partMatrices`, el visor dibuja/elige con
  `pm(inst,part)`; negativos/modificadores se eligen sin prueba de profundidad (`pickGPU({auxiliary:true})`). Parte
  activa = `state.highlightPart` con un único objeto seleccionado (clic sobre una parte del objeto ya seleccionado o
  árbol). Esc/Deseleccionar la sueltan. Python: `object_layout.place(..., offsets)` encadena traslación + matriz del
  objeto; `part_offsets` valida. Pruebas: `tests/test_part_offsets.py`, `tests/e2e/e2e_027_partes.py`.

## Revisión 028 — instrucciones del usuario tras probar 027
- Menú: Laminador (página inicial, `routeFromHash` → preparar), Impresoras (vista `dashboard`), Cámaras, G-code,
  Trabajos e historial (`jobs`/`history` con pestañas `.jobs-tabs`; `navView` history→jobs), Diagnóstico.
- Sin sección Laminadores: fuera `enginesSection`, botón `engines` y rutas `configure/detect/open/slice/open-prepared`.
  El motor incluido se detecta al arrancar (`Workflow.detect`).
- Visor: colores oscuros elevados solo en pantalla (factor k por luminancia < 0,34 en el fragment shader).
- `form.shellSplits={idParte:'objects'|'parts'}`: `project_model.split_shells` (motor) = `splitGeometry` (visor);
  cuerpos por vértices soldados por posición float32, orden por primer triángulo, ids `<id>#s<k>`, el cuerpo 0 conserva
  la clave del objeto. Historial, firma de disposición y espacio de trabajo lo incluyen. Prueba: `tests/test_split_shells.py`.
- `object_layout.key` usa `group` por defecto 'root' como la escena (STL/OBJ sueltos).
- Menú contextual `openContextMenu` (clic derecho sin arrastrar; árbol de objetos también).
- Torre: `towerSize` = PartPlate::estimate_wipe_tower_size + Print::wipe_tower_data de Orca 2.3 (`tower_layout.layout`
  da primeVolume y flushRowMax); `drawTowerBox` 3D con franjas por slot; leyenda solo con hover/arrastre.
- Colores por pieza: `options.only` (aislar) y `options.overrideColor` (vista previa) en model_viewer; `state.inspectAll`.
- Envío aceptado (`uploaded|start-requested|started`) → `openPrinterMonitor` (selectMachine del Monitor, sin modificarlo).
  Prueba: `tests/e2e/e2e_028.py`.


## Revisión 029 — instrucciones del usuario tras probar 028

- Primer arranque (`firstRunCheck`, clave `imaquina-primer-arranque`): buscar impresoras o saltar al laminador.
- Asignación automática por color (`autoAssignByColor`, ΔE76 ≤ 15); sin spool del color → mapping 0 = pendiente, se
  dibuja con `sourceColor(slot)`.
- Placas añadidas: `form.extraPlates` / `form.objectPlates`; derivación `assignPlates` (JS) = `assign_plates` (Python),
  ambas actualizan `part.plate`. Orden: split → clone → assign_plates.
- Reutilización de laminados idénticos: `workflow._content_key` (contenido de las entradas del 3MF preparado + motor +
  modelo de impresora) y `_reuse_slice` (verifica SHA-256 de los artefactos antes de copiar).
- Errores del motor: `engines.locate_problem` → `job.problem` {kind,text,objects,z}; el visor dibuja `problemBox`.
- Prueba: `tests/e2e/e2e_029.py`, `tests/test_plates_problem_029.py`, `tests/test_clone_objects.py`.


## Revisión 030 — instrucciones del usuario tras probar 029

- Colores: `form.colorChoice` = {'id' | 'id/zona': 1} marca lo que eligió el usuario (`markChoice` en `setPieceSlot`,
  `assignSelection` y el selector de zonas; se copia al duplicar/separar; se guarda en el espacio de trabajo).
  `autoAssignByColor(p)` reasigna en cada lectura física todo lo no elegido: spool del mismo color o 0 (pendiente, color
  original). Ya no existe la asignación «solo la primera vez» (`autoColorPending` queda sin uso).
- «＋ Placa» en `.tool-strip` (`data-editor-action="add-plate"`): placa vacía, o la selección a una placa nueva.
- Avisos: `floatingNotice` siempre con `data-center="true"`; `#toast` centrado por CSS.
- Vista de capas: `preview_store` usa `gcode_preview_fast.parse` (misma salida que `gcode_preview.parse`, que se
  conserva como referencia). En paralelo por trozos que empiezan en `;LAYER_CHANGE`, con procesos `python -I -c` que
  solo importan ese módulo (no el programa principal); costuras verificadas contra el estado final real del trozo
  anterior y relectura en orden si no coinciden. Prueba: `tests/test_gcode_preview_fast.py`.
- Cama: `machine.bedModel` = `/slicer-assets/bedmodel_<sha16>.stl` (STL `bed_model` del perfil en
  `motor/resources/profiles/<marca>/`); el visor lo centra en la cama como Orca y lo baja bajo la textura.
- Iluminación del modelo 3D: uniforme `orcaLight` (luces de `gouraud_light` de Orca). La vista de capas no la usa.
- Envío aceptado: `openPrinterMonitor` reintenta `selectMachine` hasta que el Monitor guarda la selección
  (`state.openedPrinter`). Prueba: `tests/e2e/e2e_030.py`.

## Revisión 031 — correcciones del usuario tras probar 030

- Colores: nunca dejar en un spool de otro color una pieza/zona que el usuario no eligió, **tampoco con la impresora
  apagada**. Al abrir: lectura viva → última lectura conocida (`localStorage`, `rememberPalette`/`lastPalette`) → colores
  guardados con el proyecto. Un color de origen por encima del número de slots queda pendiente (0), no se recorta al último.
  Al cambiar de impresora no se arrastran asignaciones. Probar siempre el caso «impresora sin responder».
- Visor = OrcaSlicer: fondo #e7e7e7, cama gris, luces exactas de `gouraud_light`, negro sin aclarar, contorno blanco solo en
  lo seleccionado, nombre de la placa en naranja, torre translúcida con los colores (lo pendiente, con el original:
  `pendingColors`). Dibujo a 2x. Comparar lado a lado con una captura de Orca antes de dar un render por bueno.
- Prueba: `tests/e2e/e2e_031.py`.

## Revisión 032 — instalación limpia, tres idiomas y camas

- **Idiomas**: el texto fuente es el español. `web/idiomas.json` (Laminador, servidor y ventana; `idiomas.py` traduce lo
  que sale de Python) y `web/idiomas_monitor.json` (lo que le falta al catálogo del Monitor; se mezcla sin tocar
  `monitor_core`). `web/i18n.js` traduce el DOM. Todo texto nuevo necesita su entrada; `tools/dev/extraer_textos.py` y
  `tests/e2e/idiomas_cobertura.py` ayudan a encontrar los que falten.
- **Primer arranque**: `setup_wizard.py` + `web/setup.js` (idioma, aviso, impresoras, IA). Avance en `asistente.json`.
  El aviso legal está solo en `web/aviso_legal.json`; si cambia, súbase `version` y `TERMS_VERSION`.
- **Instalador**: sus guiones viven en `tools/dev/instalador/` (antes se parcheaban los del EXE anterior). La pantalla
  deja idioma y aceptación en `%LOCALAPPDATA%\ImaquinaSlicer\instalacion.json`.
- Pruebas: `tests/e2e/e2e_032.py`, `tests/e2e/e2e_032_arranque.py`.

## Revisión 033 — perfiles oficiales de cada marca

- **Perfiles**: `catalog/` sale SOLO de los programas oficiales (Snapmaker Orca, Flash Studio, Bambu Studio, Creality
  Print) con `tools/dev/perfiles_oficiales.py`; nunca de OrcaSlicer. No añadir ajustes propios. `catalog/origen.json`
  dice la versión de cada programa y `catalog/migracion.json` lleva los identificadores antiguos a los nuevos.
  Lo que el motor incluido no conoce se resuelve en `profile_catalog.py` (`OFFICIAL_DEFAULTS`, `engine_placeholders`).
  Prueba: `tests/test_perfiles_oficiales.py`.
- **Camas con el cero en el centro** (Adventurer 3/5M/A5, Guider): `project_model.bed_origin`.
- **Cámara de la U1**: `u1_camera.py` usa el método de Fluidd (lista de cámaras de Moonraker y vídeo continuo).
- **Calibración de la IA**: pantalla previa en `web/setup.js` (`VIEWS.calib`): cama visible, objeto con marcas a 2 y
  4 cm y G-code; después carga el G-code sola en la guía del Monitor.
- **Desinstalador**: barra con porcentaje y «Borrar todo» real. En los .ps1 no usar el apóstrofo ’ dentro de comillas
  simples: PowerShell lo toma por el cierre del texto y el archivo entero deja de funcionar.

## Revisión 034 — datos antiguos, direcciones, calibración y barra superior

- **Regla del usuario**: toda mejora común vale para TODAS las marcas e impresoras, las registradas y las futuras.
- **Nada vuelve solo**: una instalación nueva empieza vacía (`startup_recovery.ensure_import`). Si hay datos del Monitor
  anterior, el asistente pregunta (`legacy_printers`, `bring_legacy`). El desinstalador comprueba al final qué queda.
- **Reconocer impresoras** (`printer_recognition.py`): envuelve la búsqueda del Monitor. Prueba segura = serie, identidad
  publicada o MAC aprendida; con ella la dirección se actualiza sola. Mismo modelo sin prueba: se pregunta, nunca se decide.
- **Calibración** (`bed_calibration.py` en el servidor, `web/calibracion.js` inyectado en el Monitor por `embedMonitor`):
  puntos hasta el borde, esquinas fuera de la foto calculadas con sus bordes, puntos extra, error en rojo y cama dibujada.
- **Barra superior** (`web/barra.js`): única para todos los módulos; el encabezado del Monitor se oculta por CSS.
  El tema claro se genera a partir de `style.css` (no hay que mantener dos hojas).
- Pruebas: `tests/e2e/e2e_034.py`, `tests/test_reconocer_impresoras.py`, `tests/test_calibracion_034.py`.

## Revisión 035 — perfil oficial por defecto, ajustes de la impresora y calibración con el modelo real

- **Manda el perfil oficial** (`keepDesign` es falso salvo que el usuario marque la casilla; `keepDesignChosen` lo recuerda).
  Sin la casilla tampoco cuentan los ajustes por pieza del archivo. `catalog.file_differences` enseña qué trae el archivo.
- **Boquillas** (`nozzle_variants.py`): los perfiles traen una columna por tipo de boquilla y extrusor; se entrega al motor
  ya elegida (el motor incluido se equivoca en la U1 y mezclaba valores propios en Bambu). Estándar: no se toca nada.
- **Ajustes de la impresora** (`machine_settings.py`, `web/ajustes.js`): páginas generadas desde el perfil oficial de
  cualquier máquina; un modelo nuevo no necesita nada. Se guardan en `ajustes_impresora.json` por impresora y perfil de
  máquina; `onceSettings.machine` = solo esta impresión. Nunca `print_host`, `api_key` ni `post_process`.
- **Nombres originales** (`official_names.py`, `nombres_oficiales.json`, regenerable con `tools/dev/nombres_oficiales.py`):
  los del programa de cada marca, en es/en/fr. Van con `data-no-translate`.
- **Avisos**: los números son `input type=text inputmode=decimal` (coma o punto); `FieldProblem` abre la pestaña y marca el campo.
- **Calibración** (`calibration_preview.py`): sustituye `projection_check.preview`; misma proyección, token y firma.
- Pruebas: `tests/test_ajustes_035.py`, `tests/e2e/e2e_035.py`.

## Revisión 036 — vigilancia, bobinas y avisos

- **Vigilancia** (`bed_tracker.py`, `failure_guard.py`): el Monitor bloqueaba todas las alertas si no veía tres esquinas.
  La cama se ubica comparando tiras de sus cuatro bordes; la pieza, por imágenes estables frente al G-code. Todo en un hilo
  propio que usa la cámara ya abierta. `_registered` del Monitor solo se completa con esta ubicación si la pieza ya se
  reconoció en ese trabajo y la calibración no está girada. **Pausa** solo con pieza perdida o red muy insistente; lo demás
  es aviso sin pausa (`avisos.emit`). monitor_core no cambia.
- **Bobinas** (`bobinas.py`, `bobinas.json`): apunte por (impresión, ranura), recalculado mientras dura; nunca descuenta dos
  veces. Solo cuenta desde que se asigna la bobina a la ranura.
- **Avisos** (`avisos.py`): secretos en `avisos.dpapi` (DPAPI). Solo salen peticiones a Telegram y a los servicios de avisos
  de la lista `PUSH_HOSTS`. El programa sigue escuchando solo en 127.0.0.1.
- Interfaz en `web/taller.js`. La página pública está en `Desktop/Claude/imaquina_web` (no va en el instalador).
- Pruebas: `tests/test_vigilancia_036.py`, `tests/test_bobinas_avisos_036.py`, `tests/e2e/e2e_036.py`.

## Revisión 037 — doble revisión, bobinas leídas de la impresora y calibración a la vista

- **Vigilancia**: cualquier señal da primero un aviso; con imágenes posteriores se vuelve a mirar (mínimo 5 s). Si sigue,
  `alarm()` crea un `vision.Incident` (15 s): 5 pitidos, uno cada 3 s (`alerts()` alimenta a `DesktopAudio`), y el Monitor pide
  la pausa si nadie responde. Nunca cancela. Las órdenes de la ventana van por `native(acción, datos)`, como en el Monitor.
- **Imprimir al aire** (`Piece._flat`): mide en la imagen si lo impreso sube cuando el G-code sube. No exige buena calibración;
  calla cuando la pieza sobresale de la cama en la imagen o cuando solo crece una parte pequeña. `_align` corrige giro y
  desplazamiento de la calibración.
- **Bobinas**: `Store.observe` compara lo que dice cada impresora; un cambio estable devuelve la anterior al inventario, toma
  la que mejor coincide y deja una pregunta (`asks`). `answer` mueve lo ya descontado. A mitad de impresión se abre otro apunte.
- **Calibrar cámara**: `ImaquinaSetup.calibrate(id)`, con un botón por impresora en Impresoras y Cámaras.
- Pruebas: `tests/test_bobinas_vigilancia_037.py`, `tests/e2e/e2e_037.py`.

## Revisión 038 — colores por color del modelo y bobinas con marca y tipo

- **Colores**: `pendingItems()` es la única regla de «falta color». El color base de una pieza pintada (`mapping`) lo completa
  `syncBase()` y solo se pide si hay caras sin pintar. `colorMapHTML()` asigna por color del modelo; elegir una pieza pintada
  nunca sobrescribe sus zonas (eso queda en «Pintar toda la pieza de un solo color»). Parecido: `COLOR_MATCH` y, si ningún otro
  color cargado compite, `COLOR_CLOSE`.
- **Bobinas**: `unify(material, tipo)` da el nombre único; `_learn` completa lo que informa la impresora y nunca pisa lo que
  escribió la persona (`told`, `edited`). U1: `filament_sub_type`; Bambu: `tray_sub_brands` (`install_bambu`). `save` devuelve
  `duplicate` si ya hay una igual, salvo `separate`.
- Pruebas: `tests/e2e/e2e_038.py` y `tests/test_bobinas_vigilancia_037.py`.

## Revisión 039 — vigilancia con la cama tapada, opciones al imprimir y consumo en vivo

- **Cama**: `bed_tracker.Lens` deduce la curvatura de la lente de la calibración y solo la usa si los bordes de la foto quedan más
  nítidos. `_anchored` vota la altura por las cuatro líneas de la cama y `z`; `remember` la guarda en `camera_profiles/<id>.cama.json`.
- **Pieza**: además del color, el relieve (`_grain`) dentro de la silueta. Con lente curva no se entrega la pose a `layer_inspection`.
- **Redes**: `neural()` exige que se confirmen (≥.2 y ≥.25 en 3 imágenes) o lo de antes; lo que una red da siempre no cuenta.
  `guarded()` solo dice «vigilan» si acaban de mirar.
- **Opciones** (`impresion_opciones.py`): `support` por equipo. U1: `SET_PRINT_PREFERENCES` antes de iniciar; si falla, no se inicia.
- **Consumo** (`consumo_vivo.py`): suma E por herramienta del G-code del trabajo; `bobinas.sync` usa lo medido.
- **Placas**: `state.soloPlate`. **Telegram**: sin campos se pide sin cuerpo.
- Pruebas: `tests/test_039.py`, `tests/e2e/e2e_039.py`.

## Revisión 040 — secuencia de las alertas de la IA

- **`alerta_ia.py`**: `Incident` sustituye a la del Monitor (`vision.Incident`) para toda alerta y toda impresora: aviso → 180 s de
  revisión (`vote`/`confirmed`) → 5 avisos cada 20 s → pausa. Sin confirmación se cierra (`outcome='dropped'`). La prueba simulada
  del Monitor conserva sus 15 s. `Store` guarda avisos y lo aprendido en `vigilancia.json` y `vigilancia/<id>.jpg`; `follow` lo lleva
  al día; `pending` alimenta la ventana; `answer` recibe 'ok', 'fault' o 'seen'.
- **«No es un fallo» nunca excluye una zona**: `learn` sube la exigencia para esa forma o ese sitio del mismo trabajo; `Piece.accept`
  da por bueno solo lo que ya se ve; `relax` permite volver a avisar.
- **Redes**: `failure_guard.neural` solo sospecha; `examine` confirma con la imagen sin curvatura (`strong`), en ≥4 miradas y ≥60 %.
- **Ventana**: `alarm()` en `web/taller.js`; la alerta propia del Monitor se apaga (`floatingAlerts`).
- Pruebas: `tests/test_040.py`, `tests/e2e/e2e_040.py`.

## Revisión 041 — arranque sin ahogar el servicio y pausa siempre explicada

- **`geometria_rapida.py`**: sustituye `geometry_cache.plan` (Monitor y vigilancia): copia en `datos/cache_geometria/<sha1>.plan`; si
  falta, la prepara otro proceso (`BELOW_NORMAL`); si falla, la lectura de antes. `fewer_cores()`: ONNX con 1 hilo por sesión.
  `failure_guard.plan` usa esa misma lectura.
- **`Piece`**: `since` (inicio de la comparación sana), `WARM` = 600 s; `tall` (mediana de `cut` en estado normal) < .5; lo que
  «falta» debe estar ≥70 % dentro de la cama. Votos de la revisión: solo el mismo motivo.
- **`alerta_ia.follow`**: «pausing» ya deja `pausedAt` y el aviso; se resuelve solo tras ver la impresora en pausa (`sawPaused`); si a
  los 120 s no se pausó, `pause-error`.
- **`web/taller.js`**: `panelWatch` (cubre el panel con «Conectando…» hasta la primera lectura buena y reintenta); `quietMonitor`
  solo calla la alerta del Monitor si `/slicer-api/notices` respondió en los últimos 10 s.
- Pruebas: `tests/test_041.py`, `tests/e2e/e2e_041.py`.

## Revisión 043 — genéricos oficiales, costos, monitor conservado y pieza suelta viendo la cama

- **Catálogo**: `catalog/<marca>/OrcaFilamentLibrary/filament` = genéricos «Generic *» de la biblioteca del MISMO programa oficial con su
  cadena de bases (`tools/dev/perfiles_oficiales.py --solo-biblioteca` la renueva sin tocar lo demás). `profile_catalog.profile_vendor`
  marca esas filas `library=True`; la herencia se resuelve dentro de la biblioteca (sus `fdm_filament_*` difieren de los de la marca).
  `condition_ok` evalúa `compatible_printers_condition` (Creator 5 0.25 queda fuera, como en Flash Studio). En la paleta automática
  (`app.js`) manda: genérico de la marca → preferido de la máquina → genérico de biblioteca.
- **Bobinas** (`taller.js gauge`): centro «Impresión %, g, de total g»; «Queda» sobre lo de la bobina.
- **Monitor**: `parkMonitor` deja `.monitor-frame[hidden]` fijo, invisible y del mismo tamaño (antes `display:none`); `monitorShowing`
  evita forzar `switchView` si ya está en esa vista. `monitor_core` sin cambios.
- **Último laminado**: `lastSliceJob` + acción `last-slice` → abre el proyecto; `state.openLastSlice` se consume en `maybeAutoPreview`
  cuando ya hay geometría (antes `clearLayerPreview` borraba `autoLayerJob`).
- **Costos**: `costos.py` (`datos/costos.json`, `/slicer-api/costs` GET/POST) y `web/costos.js` (página `costos`). Por hora:
  valor/vida, W/1000×kWh, valor×%/vida (mantenimiento y refacciones). Filamento: `consumo_vivo.current` × precio/peso de la bobina.
- **Vigilancia**: `Tracker.sighted` (coincidencia con la foto de calibración ≥ `SEEN` .55 donde se supone la cama, o `_match`);
  `Piece.sights` y `ready` exige todas las imágenes de la ventana con la cama vista. Fotos de las 13 alarmas falsas de la U1: ≤ .45.

## Revisión 042 — escena, base de la pieza y salud de la conexión

- **`escena.py`** (`Scene`): mediana de 60 s a 256×144 contra la de hace 4 min; cuenta solo lo que cambió de golpe (contra hace 90 s),
  quieto y ≥1,2 % de la imagen durante 60 s (600 s donde pasa el cabezal: zonas que cambian y vuelven). La referencia de una zona
  cambiada queda fija hasta decidir. `accept()` = «No es un fallo». `failure_guard.scene()` la llama en cada `look` antes de buscar la
  cama → `alarm(..., 'changed', ...)`; `alerta_ia.WHY['changed']`, `relax` → `scene.accept()`.
- **`Piece`**: `hits` (veces vista como pieza) ≥ `STEADY`=8 y `base()` (3 primeras capas) para «lost»; `accept('lost')` rebaja `hits`.
- **`salud_conexion.py`**: ping cada 20 s, juicio con 5 min (`judge`), `proc_stats` en Moonraker, aviso `conexion` cada 30 min;
  envuelve `b.http_json` para añadir `print_task_config&filament_detect` a la consulta de la U1 y `printer_palette.read` la usa.
  `/slicer-api/notices` trae `health`; `#link-health` en `web/taller.js`.
- Bobinas: «Gastado» en `gauge()`.
- Pruebas: `tests/test_042.py`, `tests/e2e/e2e_042.py`; repetición con series reales: `../pruebas/salida/escena_prueba.py`, `repetir.py`.

## Revisión 045 — torre de purga en su sitio y aviso de «Purgar en este objeto»

- `tower_layout.position` (manual): solo se exige que la torre (ancho + borde) quepa en la cama; ya no la zona reservada (`extent`, con la
  base del cono a toda la altura), que en piezas altas casi llenaba la cama y llevaba la torre al centro. Espejo JS: `clampTowerSpot` en
  `web/editor3d.js` (colocación, obstáculo y arrastre). La colocación automática sigue usando `extent`.
- `profile_catalog`: con `flush_into_objects` y más de un slot activo, aviso `kind='flush-objects'` (sin slot); `web/app.js` lo muestra en
  la tarjeta del laminado y al enviar; nota en el campo (`field-note`).
- Pruebas: `tests/test_tower_once.py` (cono alto), `tests/e2e/e2e_044_multimaterial.py` (aviso).

## Revisión 044 — guardar como, importar, costos del mes y vista libre del G-code

- **Guardar como** (`guardar_como.py`, `/slicer-api/save-as`, `web/archivo.js`): 3MF nuevo en `proyectos/<uuid>/`; el origen se copia entrada
  por entrada y se añade `Metadata/imaquina_espacio.json` (estado del espacio de trabajo, limpiado con `project_workspace.clean`); los colores
  van también a `project_settings.config`. STL/OBJ → 3MF mínimo con los mismos ids de pieza y claves de objeto traducidas (`root` → `1:0`,
  también `root#…` y `root~…`). `project_workspace.read` usa el estado del archivo si no hay uno guardado; para otro modelo de impresora solo
  la disposición (`GEOMETRY`). Copia a disco: `DesktopAPI.guardar_copia` (diálogo de Windows) o `/slicer-api/project-download` en navegador.
- **Importar** (`importar.py`, `/slicer-api/import-into`): sin reescribir el 3MF del proyecto. Al final del modelo principal se añaden malla +
  objeto contenedor por objeto importado (como Bambu/Orca) y sus `<item>`; así las piezas y claves de antes no cambian. Instancias nuevas en
  la placa del archivo (`model_settings.config`); a otra placa con `extraPlates`/`objectPlates` (como el editor). Se conservan roles y pintura.
- **Costos** (`costos.py`): `record` guarda el costo de cada impresión al terminar (`history`, tarifas de ese momento; solo las terminadas desde
  `since`); `month` acumula por máquina y taller (lo no guardado se recalcula con las tarifas actuales y se marca), suma lo que llevan las
  impresiones en curso y compara con el mes anterior. Hilo `costos.install` cada 30 s. `/slicer-api/costs-month?month=AAAA-MM`.
  Interfaz `web/costos.js` con el diseño aprobado (colores fijos en `COLORS`).
- **Vista libre del G-code** (`web/gcode_libre.js`, inyectado tras `model_viewer.js` en el Monitor): una por `[data-model-panel]`, bajo la
  máquina; envuelve `paintPrintModel` y dibuja con `ImaquinaModelViewer.drawPaths` (`o.limits` = segmentos ya impresos por herramienta).
  Contenido en **shadow DOM**: el Monitor redimensiona todos los `<canvas>` de `.model-surface` y borraba el WebGL. Pantalla completa: la caja
  pasa a `<body>` (un antepasado tiene `transform`) y se devuelve; `__imaquinaRestoreView` la cierra (`closeAll`). Sin G-code no se enseña.
- **Ritmo de la animación**: `catchUp` envuelve `modelScene`; con lectura fresca y el mismo número de capas, si la animación va por detrás de
  la capa que informa la impresora, la adelanta en ~1 s hasta el inicio de esa capa. Nunca atrás ni por delante. `monitor_core` sin cambios.
- **Multimaterial** (`settings_editor.MULTIMATERIAL`): pestaña de Ajustes de impresión; `missing` = marcas cuyo programa oficial no tiene el
  ajuste (buscado en su DLL instalada) y `editor_values` las oculta. Nombres en `nombres_oficiales.json` (regenerado con
  `tools/dev/nombres_oficiales.py`, solo altas). Sin `wipe_tower_rotation_angle` (`tower_layout` fija 0). `/slicer-api/layout-settings` acepta
  `once` (JSON de los ajustes de proceso «solo esta impresión») para que la torre del editor coincida con lo que se lamina.
- Pruebas: `tests/test_044.py`, `tests/e2e/e2e_044.py`, `tests/e2e/e2e_044_multimaterial.py`.

## Revisión 054 — XML de 3MF con prefijos sin declarar

- Orca, Snapmaker Orca, Bambu y Creality leen el XML sin espacios de nombres y aceptan prefijos sin declarar, p. ej.
  `<slic3rpe:shape>`/`<slic3rpe:text>` de un texto en relieve en `Metadata/model_settings.config`. Python fallaba con
  «unbound prefix». `mesh_io.parse_xml` y `parse_model` reintentan solo en ese error, declarando los prefijos que
  faltan en el elemento raíz (`declare_prefixes`, con las URI conocidas y `ET.register_namespace` para conservar el
  prefijo al reescribir). Se sigue rechazando DOCTYPE/ENTITY. `project_model.xml` usa `parse_xml`.
- Pruebas: `tests/test_054_prefijos.py` y `tests/e2e/e2e_054_prefijos.py` (archivo real del usuario en
  `../fixtures_usuario/Llavero_volley_coach.3mf`; si falta, crea uno equivalente desde `referencia_u1.3mf`).

## Revisión 053 — Solo oscuro, miniaturas en el visor, medidas, colores por pieza y vista sin deformar

- **Vista deformada:** `model_viewer.js` mide el búfer con `canvas.clientWidth/Height`, no con el contenedor. Desde la 052
  el lienzo del Laminador es más angosto que `.stage`: la imagen se estiraba y el pick/gizmo no coincidían.
- **Solo oscuro:** `barra.js theme()` ignora el claro, y se quitó `#top-theme` (también de `index.html`). `tema.js` ya no
  estrena el claro. Las reglas `body.light` quedan inertes. Los colores oscuros con contraste están al final de
  `estudio.css` (tokens `--e-*`) y de `tema_monitor.css`.
- **Miniaturas:** `plateOverviewHTML()` se dibuja dentro de `#model-workspace`, en lugar del visor, con `object-fit:
  contain`. Un clic en una miniatura abre la placa (`state.overview=false`).
- **Medidas:** en `.lam`, `#object-editor` tiene `top` y `max-height` fijos. La regla de `style.css` con `--strip-h`
  daba una altura negativa.
- **Colores por pieza:** `inspectionBanner()` y un contorno rosa con `outlined:true` + `outlineInk` en
  `model_viewer.draw`. `outlined` no tiñe, a diferencia de `selected`.
- **Capa de selección:** `editor3d.js` coloca `#editor-overlay` con el `offsetLeft/Top` y el tamaño del lienzo. Con
  `inset:0` cubría todo `.stage`: las esquinas naranjas quedaban estiradas y 150 px corridas.
- **«Abrir proyecto» = archivo original:** `#file` marca `state.freshOpen`. La primera lectura del espacio de trabajo
  por impresora pide `fresh=1`, y `project_workspace.read` devuelve solo lo incrustado por «Guardar como». También
  `sameProject` es falso en esa apertura, para no arrastrar lo que había en memoria. Prueba: `e2e_053_abrir.py`.
- **Sin historial de envíos:** `.lam-actions .delivery-history` está oculto. `#delivery-status` sigue en el DOM.
- **Pruebas:** `tests/e2e/e2e_053.py`, a 1908×1020; incluye contraste WCAG ≥ 4.5 y el aspecto del lienzo.

## Revisión 052 — Diseño «Estudio + Capas» aplicado a la estructura

- **Laminador** (`prepare()` en `web/app.js`): `.lam` > `.lam-head` (proyecto y acciones; `details.delivery-history` como
  botón), `#latest-delivery`, `.lam-plates` (misma `plateWorkspace()`, ordenada por CSS), `.lam-body` = `#model-workspace`
  (la `.gizmo-bar` sigue dentro de `.stage` y se dibuja como columna con `--tw`; los lienzos se desplazan) | `#lam-layers`
  (`layerColumnHTML()`) | `aside.lam-panel` con pestañas `[data-panel-tab]` (`state.panelTab`; paneles `[data-pane]`, todos en
  el DOM: solo se ocultan) y `#job-actions.panel-foot` (solo Laminar / Ver último). `viewportRail()` deja vista, pantalla
  completa, objetos y opciones de capas; `resultLiveHTML()` (#result-live: estadísticas y `.rail-send`) y `latestJobCard()`
  (#job-latest) van en Resultado; `refreshViewportRail()` refresca las tres partes. Al cargar capas `panelTab='resultado'`.
- **Estilos:** `web/estudio.css` (todas las reglas con `html body` para ganar al tema claro generado), `web/tema_monitor.css`
  (Monitor). `tema.js` fija `--lam-top` para que el Laminador ocupe la ventana.
- **Taller:** Bobinas en `.spool-cols` (`.spool-placed` | `.spool-inv`) y `.spool-ledger`; Avisos en `.phone-cols`
  (`.phone-what` | `.phone-ways`). **Costos:** `shopCard` dentro de `.cost-mach-grid.cost-with-shop`.
- **Pruebas:** `tests/e2e/e2e_052.py`; `comun.pestana(page, nombre)` abre la pestaña del panel antes de tocar sus controles.

## Revisión 051 — Tema «Estudio», Guardar como con ventana de Windows, pausas al instante

- **Tema** (solo aspecto): `web/tema.css` (barra superior, franja `.fleet-strip`, bandas `.spool-machine` y `.cost-mach>header`,
  `#layer-thumb`, `#layer-menu`), `web/tema.js` (mueve `.header-actions` a `.sidebar`, pinta la franja, inyecta
  `web/tema_monitor.css` en el Monitor) y el generador del tema claro en `barra.js` (`build(doc, hojas)`, tonos suaves;
  `monitorTheme()` lo aplica también al Monitor). La primera vez con la 051 se activa el claro (`imaquina-tema-051`).
  monitor_core no se toca. Taller: cada impresora de Bobinas va en `<section class="spool-machine">`.
- **Guardar como:** `DesktopAPI.elegir_guardar(nombre)` (diálogo de Windows) y `guardar_copia(path, destino)`; en el
  navegador sigue el cuadro de nombre (`saveAsDialog`).
- **Pausas:** `job_pauses.apply` toma las capas de la vista ya preparada (`vista-v19-<sha>.json`), guarda
  `sin_pausas.capas.json` y `_derive_preview` escribe la vista del G-code nuevo con los mismos recorridos (enlace al .bin).
  Si falta algo, lee el archivo como antes. Comparado con la 050 en 3 laminados (M600, M25, PAUSE): mismo G-code, mismo 3MF,
  misma respuesta y vista igual a releerlo (`../pruebas/salida/e051/comparar_pausa*.json`).
  En la interfaz: `savePauseLayers` actualiza al instante y guarda en cola (`pauseChain`); `sendDialog` espera si hay una
  pausa guardándose. Clic derecho en `.layer-range`: menú `#layer-menu`.

## Revisión 050 — Resto sin pintar, torre medida en el G-code, enviar desde Laminado, seguimiento y cámara

- **Colores:** `bareRow(p)` (web/app.js) = pieza con `paintZones`, `hasBareFaces(p)` y ninguna zona con `p.slot`. Esa pieza muestra
  «Resto sin pintar» en `inspectionPartsList` y en `pieceSlotPicker`; `data-base-slot` asigna solo `form.mapping[pid]` (no las
  zonas). Causa del fallo del usuario («Engines & Hot Stage»): el cuerpo sin pintar de 33_Raptors heredaba `mapping=1` sin verse.
  La lógica aprobada de `paintMapping` no cambia.
- **Torre:** `towerSize` / `towerReserve` (JS) y `tower_layout.depth` / `reserve` (Python) siguen las medidas del G-code real
  (`tests/fixtures/torre_gcode_050.txt`, medidas con `../pruebas/salida/torre050/medir.py`):
  - Con un cabezal por color: fondo = prime_volume·(n−1)/(capa·ancho) + 3,5, sin mínimo por altura. Un solo extrusor (flushRowMax): sin cambios.
  - Cono: fondo de la base = max(fondo, 2·tan(ángulo/2)·altura), centrado en el origen de Orca.
  - Nervios: cuadrado de max(ancho, fondo) + 0,3·nervio.
  - `pad` y `padY` = del rincón de la reserva al origen (wipe_tower_x/y); `clampTowerSpot(…, axis)` y la posición manual en Python
    mantienen la base en la cama.
  - `ImaquinaEditor.towerReserveFor` existe para la prueba de paridad (e2e_050).
- **Enviar desde Laminado:** `railSendButton()` en `viewportRail` (mismo `data-send` → `sendDialog`).
- **Seguimiento y cámara** (sin tocar monitor_core; `embedMonitor` carga `/slicer/seguimiento.js` y `/slicer/camara_fluida.js`):
  - estilos para `.station-visual` (animación a todo el ancho, `.machine-activity-panel` debajo en rejilla);
  - `MachineScreen.draw` envuelto para dibujar un recuadro legible junto a la pantalla;
  - `openCameraWorker` sustituido: `camara_fluida_worker.js` lee `/api/camera-live` y dibuja en un OffscreenCanvas. Si el navegador
    no lo admite, se usa el lector original.
  - Medido en `../pruebas/salida/e050/camara/resultado.txt`: con bloqueos de 450 ms, 5 → 14 imágenes/s.
- **Costos:** `_titles(engines)` / `_shown(name, titles)` traducen «Imaquina_<id12>…» al nombre del trabajo (+ placa) al mostrar
  (`month`, `history`, impresión en curso). El campo `file` conserva el nombre original.

## Revisión 049 — Torre de purga con su huella real

- `tower_layout.reserve` y `towerReserve` (web/editor3d.js) reservan ancho × fondo reales de la torre (fondo = `towerSize` /
  `tower_layout.depth`, igual en JS y Python) + borde + nervios/cono + 2 mm. Antes: cuadrado `max(60, ancho+2·(borde+nervio+5))`, que
  ocultaba la torre (`checkMemo.tower=null`) cuando no había ese hueco. Ahora sin hueco la torre se dibuja en rojo (`none`+`overlap`)
  en la esquina trasera derecha y se puede arrastrar. `position()` recibe el número de colores (`len(active_slots)`).
- Probado con el archivo real del usuario (Starship_Encajes_Con_Aros, placa «Fins», U1): editor y laminado en (222, 227) sin aviso
  `tower-moved`. e2e_027 y e2e_028 fallan en el menú (siguen buscando «Trabajos e historial», quitado en 048): no es regresión.

## Revisión 048 — Historial de impresiones en Costos, sin «Trabajos e historial», aviso de revisión en la vista ampliada y alarma de cima

- **Historial de impresiones en Costos** (diseño aprobado por el usuario el 2026-12-14; renders en `../propuestas/costos_historial_v2_*.png`
  y `costos_historial_v3_detalle.png`): sección debajo de «Impresión en curso» y «El mes» (que no cambian). Tarjeta por máquina →
  al abrir, la semana actual (barras por día, lunes a domingo); desplegables Mes (barras por semana) y Año («Todo el año»: 12 meses);
  resumen con «vs periodo anterior», lista de 5 + «Ver las restantes», y al tocar un archivo su detalle (uno a la vez): gramos, bobina,
  precio/kg y costo de cada color, y el reparto de esa impresión. `costos.history` + `/slicer-api/costs-history`; sale del registro
  de impresiones y de los costos guardados al terminar (lo demás se recalcula y se marca). `run_cost` guarda ahora `estimated` por color.
- **«Trabajos e historial» quitado** del menú y de `monitorViews` (las direcciones `#monitor/jobs|history`, también desde dentro del
  Monitor, llevan a Impresoras). El registro de impresiones (`records` kind `run`/`monitor`) **se conserva**: lo usan Costos, Bobinas,
  la calibración de tiempos y el Monitor (decisión del usuario). `monitor_core` no se toca.
- **Aviso «Revisión antes de laminar» en la vista ampliada**: los avisos flotantes (`.floating-notice`, revisión, colores, piezas fuera)
  quedaban bajo la vista ampliada (z-index 120 < 950). Con `body.stage-full` suben a 1200.
- **Alarma falsa de cima (U1, 2026-12-14)**: `cima.Top` decidía «cama fuera de la imagen» imagen por imagen; la cama de la U1 sube y
  baja deprisa y alguna imagen suelta no la reconoce. Ahora la pieza solo se vigila allí si la cama faltó en ≥80 % de las imágenes del
  último minuto (`HIDDEN`), y la foto marca solo lo que cambió (`Zone.hit`), no toda la zona.
- **«Cortar»** (pedido el 2026-12-14; todas las marcas e impresoras): `form.objectCuts=[{id:'xN',key,origin,normal,keep}]` en
  coordenadas de la malla original (el editor invierte `matrixOf`, que ya lleva la escala de placa). Misma cuenta en `corte.py`
  (laminado: `workflow.py` tras `clone_objects`, antes de `assign_plates`) y `web/corte.js` (`deriveGeometry`): corte por triángulo,
  tapa por lazos con agujeros (`_bridge` + `_earclip`; los puntos colineales se conservan para no dejar uniones en T). Abajo
  conserva la clave del objeto, negativos y modificadores; arriba es `<clave>#xN` (piezas `<pieza>#xNb`); la pintura pasa por `src`.
  Herramienta `data-gizmo="cut"` + panel (altura, conservar, apoyar la de arriba girada 180° en X y al lado), acción `cut`,
  `snap`/`restore` (`x`), `layoutSignature`, miniaturas, `guardar_como` (GEOMETRY + `remap_keys`) y `project_workspace.KEYS`.
  No corta copias, objetos con copias/duplicados ni objetos con partes movidas aparte (aviso).
- **Confirmación al aplicar un color** (`colorApplied`): «✓ Aplicado» en el botón 2,6 s, línea `.slot-applied` con slot, color y
  filamento, slot resaltado y aviso breve; también con los botones de slot directos. La asignación no cambia.
- Pruebas: `tests/test_costos_048.py`, `tests/test_cima_048.py`, `tests/test_corte_048.py`, `tests/js/corte.test.cjs`,
  `tests/e2e/e2e_048.py`, `tests/e2e/e2e_048_corte.py` (incluye laminar con el corte y comprobar la altura del G-code).

## Revisión 047 — G-code sin vista libre, Laminar en la vista ampliada y cámara sin cola de vídeo

- **Módulo G-code** (`web/gcode_ritmo.js`, inyectado por `embedMonitor` en lugar de `model_viewer.js` + `gcode_libre.js`, que se borró):
  sin la «vista libre» de 044 (a petición del usuario: iba capas por detrás y redibujaba todo el G-code en cada repintado). La vista
  de la máquina ocupa la tarjeta (cuadrada, lienzo al tamaño real del hueco: envoltura de `resizeModelCanvas`, solo `#gcodes-view`
  sin ampliar). Vuelven el botón propio del Monitor `[data-reference-style]` («Vista libre / Vista de máquina») y `.model-enlarge`.
  En la barra se ocultan `[data-viewer]` y `[data-reset-model-view]` («Abrir vista», «Restablecer vista»); «Cargar G-code» del panel
  vacío se conserva. Se conserva el ritmo de 044 (`catchUp` sobre `modelScene`): la animación atrasada se adelanta al inicio de la
  capa que dice la impresora, nunca hacia atrás.
- **Laminar en la vista ampliada del editor** (`railSliceButton`, `data-action="stage-slice"` → `integratedAction`, mismo camino y
  avisos que el botón principal; `setStageFull` lo pone y lo quita; `prepareFeedback` muestra el %).
- **Cámara** (`u1_camera.py`): medido en la U1 del usuario (solo lectura) que la transmisión continua (30 imágenes/s, ~114 KB,
  ~3,4 MB/s) no cabe en su red: iba 3-6 s tarde a 9 imágenes/s. `pull_latest` pide la foto más reciente al terminar la anterior
  (una conexión mantenida, como mucho 15/s): ~10-13 imágenes/s con ~0,1 s de retraso. Si la foto falla 3 veces, el lector original
  de transmisión continua (reintento de la foto cada 30 s). Igual para cualquier Moonraker (`install_moonraker`, envoltura de
  `MoonrakerCameraHub.run`; `latest_snapshots` deriva la foto del mismo servicio). Flashforge (AD5X, Creator 5 Pro original) y
  Creality no se cambiaron: sin probar en esas cámaras (y en la AD5X no se abre otra conexión de vídeo).
- Pruebas: `tests/test_camara_047.py`, `tests/e2e/e2e_047.py`.

## Revisión 046 — vigilancia de lo más alto y de la torre con la cama fuera de la imagen

- **`cima.py`** (`Top`, `Zone`, `footprint`): en impresiones altas la cama sale de la imagen y `Piece` deja de comparar. Lo que se imprime
  sigue a la altura de la boquilla: con `track.anchor` (k, c) los últimos `DEPTH`=6 mm del G-code (`towerSegments` para la torre,
  `otherSegments` sin la torre para las piezas) se proyectan a la altura `c − k·z + z_segmento`. Por zona: mediana de 60 s (el cabezal no
  cuenta) contra la memoria de cómo se vio en 12 min (los colores de la torre que se repiten no cuentan; solo se guarda lo claramente
  normal). Aviso si ≥40 % de la torre (y su contorno pierde la mitad de nitidez) o ≥50 % de lo alto de las piezas (solo con la cama sin
  ver) sigue así 90/120 s; a los 30 s las redes (`alerta_ia.examine`) miran la zona ampliada y, si lo ven claro, se avisa ya.
- `failure_guard.top()` tras `track.locate` en cada `look` → `alarm(..., 'tower'|'top', ...)`; votos con `Top.now`; `alerta_ia.WHY` y
  `relax` → `Top.accept()` («No es un fallo»).
- **`bed_tracker._anchored`**: comprobado cómo se mueve la cama con ≥12 votos en ≥6 mm de altura (`held`), solo valen las líneas a ±4 mm de
  lo previsto. Antes, con la cama fuera de la imagen, los rieles votaban «la cama no baja» (la U1 real guardó `mode 0`).
- Pruebas: `tests/test_cima_046.py`; repetición con series reales y caída simulada: `../pruebas/salida/repetir_cima.py` (`PLAN`, `ANCLA`, `FALL`).

## Revisión 055 — idiomas, pausa en su capa, objetos plegables, Costos en vivo, Bobinas por categorías

- Idiomas: `web/idiomas.json` completa ~60 frases (historial de Costos, editor, pausas). Comprobar con
  `tests/e2e/idiomas_cobertura.py [en|fr]`. Ojo con plantillas genéricas (`{a} semanas` atrapaba frases enteras): un
  número dentro de `data-no-translate` y la palabra aparte. Los meses de Costos usan `toLocaleDateString`.
- Pausa en la barra: `style.css` fija `#pause-markers{height:17px}`; en `.lam-layers` (`estudio.css`) hace falta
  `height:auto` o todas las marcas quedan arriba. Prueba: `tests/e2e/e2e_055_pausa.py`.
- Lista de objetos: plegada por defecto (`state.treeOpen`, `localStorage imaquina.objectTree`, `setObjectTree`). Las
  pruebas que usan `#object-tree [data-tree-…]` la abren antes (024, 027, 028).
- Costos: `costos.py` añade `progress`, `layer`, `layers`, `readAt`, `thermals` de la lectura que ya existe (sin
  pedir nada nuevo a la impresora). Máquina ampliada con `/slicer-api/costs-history?kind=month`.
- Bobinas: categoría = material + tipo (`kindName`), contador por categoría, «nueva» hasta abrirla
  (`localStorage imaquina.spoolCats`). Clic en un carrete abre la tarjeta de siempre en una ventana. Consumo por
  máquina y por día. Prueba: `tests/e2e/e2e_055.py` (datos inyectados solo en el navegador).

## Revisión 060 — mesas de trabajo por impresora, slots por color en la franja, ventana de colores desde la franja

- `web/mesas.js` (nuevo, registrado en `app.py` y `index.html`): pestañas `#mesas` encima de las placas, una por impresora
  registrada (vale para todas las marcas). `localStorage['imaquina-mesas'][printerId] = {project, plate, plates,
  overview, soloPlate, sha}`. Cambiar de pestaña guarda el espacio al momento (`flush`, sin esperar los 450 ms), cambia
  `state.selected` y abre el archivo de esa mesa; el estado editable ya se guardaba por archivo+impresora
  (`project_workspace.py`) y los laminados vuelven solos por `jobMatches`/`jobCurrent`. `restoreView` repone placa y vista
  con `choosePlate` cuando termina la carga; mientras tanto `record` no escribe. «＋ Otra impresora» usa `#destination`
  (lleva el archivo abierto, igual que antes). El selector `#destination` no cambia: lo usan la regresión y las e2e.
- Franja «Piezas y colores»: los select pasan por `enhanceSlotSelects` (botón `.slot-pick` con el color de la bobina,
  «Elegir color» en ámbar si falta). Sin códigos `#RRGGBB` en ninguna lista de slots: `captionNamed()` pone el nombre del
  color (`ImaquinaColores.colorName`). `refreshPieceStrip` no redibuja con el menú `.slot-menu` abierto o un select con el
  foco, ni si el HTML no cambió (el menú se cerraba solo a los 1–2 s). `liveSelect` aplica la elección al select vigente.
- «Abrir colores ⤢» (`[data-ps-open]`) y el encabezado de la pieza abren la ventana de colores (`selectPiece`).
- Prueba: `tests/e2e/e2e_060.py`.
- Ventana de inicio (`windows_desktop.py`): espera a que `window.pywebview.api.startup_status` sea función (pywebview crea
  `api` antes de añadir sus métodos) y reintenta hasta 20 fallos pasajeros. Prueba: `tests/e2e/e2e_060_inicio.py`.

## Revisión 059 — guardar con cambios, sin avisos, laminado conservado, piezas y colores, máquina en vivo, resaltado, costos, texto/SVG

- `guardar_como.bake()`: mismo camino que preparar (`write_project(save=True)`, sin comprobar la cama, desplazamientos
  de la rejilla de placas de Orca) a `.escena_sin_estado.3mf`; estado incrustado `schema=2, baked=True`.
- Avisos de confirmación quitados (archivo.js, editor3d.js, app.js, anadir.js). Las pruebas no deben esperarlos.
- `syncPrinterPalette`: un cambio de paleta solo invalida el laminado si se repite (`paletteSig`/`palettePendingSig`).
- `printerBusy` pegajoso sobre `printerBusyNow` (`state.busySeen`): se libera con estado de reposo más reciente o 10 min.
- Tira `section#piece-strip` (app.js `pieceStrip`/`refreshPieceStrip`): último hijo de `#model-workspace`; filas
  `[data-ps-part][data-ps-zone]` con `select[data-paint-part]` o `select[data-part]`; plegado en localStorage
  `imaquina-piece-strip`.
- Monitor (solo inyección): `salud_conexion.live()` + GET `/slicer-api/machine-live`; `seguimiento.js` `barState`
  (fases U1MAIN/U1ACT), `.imq-live` sobre `.model-surface`, `.imq-views` reemplaza al botón oculto
  `[data-reference-style]` (pulsa el original), `honest()` cambia «Estado no reportado» en la pantalla de máquina.
- `web/resaltado.css` (nuevo, registrado en app.py y index.html): variables `--e-focus*`, resaltado P, estilos Q/N2/R.
- Costos: `costos.fill_prices` (precio estimado por la bobina más parecida), `month()` con `shop.perHour/hourly`,
  `consumo_vivo.start_layer`; `costos.js` `nav.cost-jump`, `settingsSection()` (POST `/slicer-api/costs`).
- `texto_svg.py` (nuevo): máscara (Pillow / SVG propio: path, rect, circle, ellipse, polygon, transform, par-impar) →
  contornos de píxel → Douglas-Peucker → earcut con agujeros → `_rejoin` (reinsertar puntos alineados: malla cerrada)
  → extrusión → STL en `proyectos/piezas/<uuid>/`. Rutas GET `/slicer-api/fonts`, POST `/slicer-api/text-part`,
  `/slicer-api/svg-part` (cuerpo SVG, opciones en `X-Imaquina-Options`), `/slicer-api/svg-part-again`. En el cliente son
  partes `shape:'file'` con `gen` (datos para regenerar). Unitarias `tests/test_texto_svg_059.py`.
- Inspección: `tests/e2e/ver_059_*.py` (monitor, costos, piezas, texto, idioma).

## Revisión 058 — otra bobina, cama vacía, nombres de color, «Añadir…», inventario, nombres originales

- `bobinas.py`: `answer(spool='other', data)` crea la bobina; `told(printer)` = lo confirmado por ranura mientras no
  cambie la lectura (`sure==since`); `with_told()` lo aplica a `/slicer-api/palette`. `delete` conserva el consumo con
  `row['gone']`; `merge(keep, others, remaining)`, `apart`, `twins()` (por pares: material, acabado y marca iguales,
  ΔE<6). Unitarias `tests/test_058_bobinas.py`.
- `web/colores.js`: paleta de fabricantes es/en/fr, CIEDE2000 (`ImaquinaColores.colorName`).
- `anadidos.py` + `web/anadir.js`: mismas formas unitarias en servidor y cliente (cubo/losa 8 vértices, cilindro y
  cono 48 segmentos, esfera 16×48). Las partes viven en `form.addedParts` (`{id:a\d+, target, role, shape, size, at,
  settings, file}`) y los rangos en `form.heightRanges[clave]`; `workflow.prepare` las añade tras el corte y
  `write_project` escribe `Metadata/layer_config_ranges.xml`. El id de parte es `<pieza>+aN`. «Cargar archivo…» sube
  con `X-Imaquina-Part: 1` a `proyectos/piezas/` (no va a Recientes). Tras cambiar la geometría usar
  `ImaquinaEditor.geometryChanged()` (vuelve a construir la vista; `drawPreview` solo deja el lienzo liberado).
  Unitarias `tests/test_058_anadidos.py`.
- Bobinas (`taller.js`): pestañas `data-sp-tab` inv/imp/precios/consumo, grupos `data-sp-group="tipo:<cat>"`, tarjetas
  `.sp-card[data-spool]`, menú `[data-spool-menu]`. Las ranuras (`data-place`) están en «En las impresoras». Ayudas
  para pruebas en `tests/e2e/comun.py` (`bobinas_pestana`, `bobinas_grupo`, `bobinas_grupos`).
- Consumo: `/slicer-api/spools` añade `title` (nombre original y placa) a cada fila.
- Prueba `tests/e2e/e2e_058.py` (partes `cama`, `inventario`, `pregunta`, `anadir`, con laminado real).

## Revisión 057 — mezcla de colores, cambio de filamento en grupo, menú de slot con color

- `mezclas.py`: formato `mixed_filament_definitions` de Snapmaker Orca (filas `;`, campos `,`; `g` ids, `w` pesos,
  `u` id estable, `d1` borrada). Las mezclas visibles se numeran tras los físicos (slot n+1…). `validate()` en el
  servicio; `settings_for()` copia las claves `mixed_*` y **`dithering_*`** (sin ellas Snapmaker Orca 2.4.2 se cae).
- `workflow.prepare`: mapping admite 1..n+mezclas; componentes físicos con `mezclas.components`; impresora con
  `single_extruder_multi_material` exige `allowPurgeMixes`. `engine_for()` → 'snapmaker' si hay mezclas usadas.
- `mezcla_motor.py` + `_mixed_input/_run_mixed`: la copia para Snapmaker se declara `Snapmaker_Orca-2.4.2` (si no,
  reacomoda las piezas) y lleva imágenes de la placa dibujadas aquí (si no, se cae al dibujarlas en línea de
  comandos). La torre se mide en el G-code y se recoloca con su tamaño real (hasta 2 laminados más; sin `--no-check`).
- Escena: `mesh_io.write_scene` incluye `mixes`/`mixGradientMode`; caché `vista-v21.mesh`.
- Web: `web/mezclas.js` (sección Mezcla, editor `.mixdlg`, `button.slot-pick` sobre el `select` nativo oculto
  `.slot-native`, que sigue siendo la fuente del valor). `changeFilamentMany()` en app.js; editor3d habilita
  «Cambiar filamento / color…» con varias piezas. Prueba `tests/e2e/e2e_057.py`, unitarias `tests/test_057_mezclas.py`.

## Revisión 056 — copiar/pegar, clonar, Laminar en el visor, envío bloqueado, precios, contraste

- Editor: Ctrl+C/Ctrl+V (`copySel`/`pasteSel`, pegar = «duplicate»), acción `clone` (n copias independientes + `arrange()`,
  un solo paso de deshacer), cuadro `cloneAsk()` (Ctrl+K y menú «Clonar…»). `ImaquinaEditor.bed()` exportado.
- Aviso de envío: `updateDeliverySummary` anota el primer envío visto sin mostrarlo (`state.deliveryNotice`).
- Laminador: `viewerSliceButton()` en `.object-toolbar` (data-action="integrated-slice"); `latestJobActions` solo deja
  «Cancelar vista previa» / «Ver último laminado» sin proyecto. `resultLiveHTML` = tarjeta única; `latestJobCard` vacío si
  hay laminado a la vista. Las pruebas que miraban `#job-latest [data-send]` o `prepared-gui` se adaptan.
- Envío bloqueado: `printerBusy()`/`refreshSendLocks()` en app.js y `print_transport.printer_busy()` en el servicio
  (última lectura del Monitor, sin pedir nada nuevo). Estados: printing, paused, heating, preparing… Prueba unitaria
  `tests/test_056_envio.py`.
- Bobinas: `pricesHTML()` guarda con `{action:'save',id,price}` al salir de la casilla; `[data-goto-prices]` lleva ahí.
- Monitor (solo inyección, monitor_core intacto): `seguimiento.js` oculta `.machine-activity-panel` y `.model-status`
  bajo la animación y rellena «Slot reportado» con `reportedSlot()` (u1Native.activePhysical, headStates, activeTool).
- Contraste: `tests/e2e/contraste_056.py` mide todas las pantallas (WCAG AA). `tema_monitor.css` pintaba todo `small` en
  gris claro, también dentro de las temperaturas. Rosa de botón con texto blanco: #d6157a (4,9:1).
- Pruebas: `tests/e2e/e2e_056.py`.

## Revisión 073 — la mezcla se puede usar en cualquier pieza O zona pintada (la 071 se equivocaba)

El usuario pidió poder usar una mezcla no solo en «Resto sin pintar» (el cuerpo) sino como un color más para cualquier
pieza o zona. La 071 había quitado la ficha M5 de las zonas afirmando que «el motor de Snapmaker no admite una mezcla
confinada a una zona pintada»; esa afirmación **era una suposición, no un hecho probado, y resultó falsa**.

- **Verificado con laminado real** (Snapmaker Orca, jaguar, zona T2 → mezcla M5 = T1 60 % + T2 40 %): el trabajo terminó
  `status=completed`, 100 %, `problem=null`, y el motor pasó por su ruta de mezclas («la torre de las mezclas mide 62 × 62
  mm: se coloca en un sitio libre y se lamina otra vez»). El control (mezcla en el cuerpo, ruta aprobada 057) también OK.
- **Cliente** (`web/app.js` `pieceSlotPicker`): `allowMix:true` tanto en las filas de zona pintada (`zones.map`) como en
  «Resto sin pintar» (antes `allowMix:sel.zone===undefined`). El manejador de clic y `assignSelection` ya escribían bien
  el slot de mezcla en `paintMapping[pid][zona]`; solo faltaba ofrecer la ficha.
- **Visor** (`web/model_viewer.js` `partColor`): una zona cuyo slot es una mezcla (> nº de slots físicos) se dibuja con el
  color medio de la mezcla vía `window.ImaquinaMezclas.slotColor`, en vez de caer al color base de la pieza.
- **Servidor, ruta de preparación** (regresión obligatoria):
  - `workflow.py`: la validación de zona admite `1..count+len(mixes)` (como el cuerpo); `used`, `taken`, `active_slots` y
    `mixed_used` expanden el valor de la zona con `mezclas.components` para contar los slots físicos de la mezcla.
  - `project_model.py` `write_project`: la segunda validación de zona (al escribir el árbol de pintura del 3MF) pasó de
    `1..count` a `1..count+n_mix`, con `n_mix` = nº de filas de `mixed_filament_definitions` de los ajustes. Era el
    bloqueo real que rechazaba la zona-mezcla al escribir el 3MF.
- **Regresión de colores: 0 diferencias.** Como `base-020` (tag) es la revisión 020 y el árbol actual es la 072+, esa
  comparación arrastra 52 revisiones de cambios legítimos; para aislar ESTE cambio se comparó el árbol de trabajo (con los
  4 archivos editados) contra el commit .72 (worktree de HEAD), reutilizando las cargas capturadas: **0 diferencias** en
  `sin_editar` y `editado` (36 casos). El cambio es aditivo: sin mezclas, `count+len(mixes)=count`, `count+n_mix=count` y
  `mezclas.components(v)=[v]`, idéntico a antes.
- Build `0.1.0-integrado.73`, sigue «Alebrije 1.0». Pendiente: instalar, prueba real y decidir publicar.

## Revisión 072 — giro al frente + transparencia restaurados (CORRIGE el diagnóstico de 064-071) y cambios de cabezal

Tras tres videos del usuario y comparar el código 058-061 (que él señaló como «funcionaba bien») contra el actual, el
diagnóstico de 064-071 era EQUIVOCADO. El usuario pidió: conservar la transparencia de la pieza + resalte de la zona a
colorear, Y que la pieza GIRE al frente para mostrar la zona resaltada (como 058-061); encontrar el motivo real del
«brinco»; y mantener la M5 fuera de las zonas. Además: añadir en Resultado cuántos cambios de cabezal hará la impresión.

- **El brinco NO era el giro ni el aislado.** Medido en la app en marcha: al seleccionar una zona NO se re-renderiza la
  página de fondo (`drawPreview`=0, `refreshPieceStrip`=0, `refreshObjectTree`=0), la geometría no se reconstruye
  (`meshBuilds`=1), y el diálogo y sus paneles quedan pixel-estables (sin re-centrado ni reflujo). El único cambio al
  seleccionar es el CONTENIDO del lienzo 3D. En 058-061 ese cambio iba acompañado de la animación de 450 ms de
  `faceSelection` (giro al frente), que el ojo sigue como movimiento suave. La «vista quieta» de 064 (quitó la LLAMADA a
  `faceSelection`, no la función) convirtió cada selección en un cambio INSTANTÁNEO sin animación = lo que el usuario
  percibe como «re-render / brinco de la pantalla». Por eso .70 y .71 (ambos sin giro) seguían brincando.
- **Restaurado el comportamiento de 058-061** en `web/app.js drawInspection` (3 líneas, `faceSelection` ya existía
  intacta, byte a byte igual a 061): (1) se vuelve a llamar `faceSelection` cuando cambia la pieza/zona elegida, con la
  clave `part|zona|inspectAll` y el guard `inspectFromCanvas` (no re-gira al cambiar solo el color ni tras arrastrar en el
  lienzo); (2) `iso = sel?.part && !state.inspectAll` (aislado/transparencia como 058-061: pieza/zona sólida, el resto
  semitransparente + contorno rosa); (3) el título vuelve a decir «vista aislada, lo demás semitransparente». Verificado:
  elegir zona → `inspectAnim` sube (gira), `iso=true` (transparencia), cambiar solo el color NO gira.
- **M5 fuera de las zonas** (071 #1) se conserva: `allowMix` solo en «Resto sin pintar».
- **Cambios de cabezal en Resultado** (`gcode_stats.tower` cuenta en la MISMA pasada las transiciones `Tn` de todo el
  G-code → `toolChanges`, aunque no haya torre; `jobStatsHTML` lo muestra «Cambios de cabezal: N»; la primera carga no
  cuenta como cambio). No es archivo de la ruta de preparación.
- **Tiempo de la mezcla**: re-laminar la MISMA mezcla ya es instantáneo (reuso; la clave de contenido es determinista
  —render de miniaturas verificado byte a byte—). El primer laminado lo marca el CLI de Snapmaker Orca (la mezcla alterna
  filamentos por capa → torre y G-code grandes) y re-lamina hasta 3 veces solo si la torre de purga, más grande con
  mezclas, choca y hay que recolocarla (típico: 1 laminado). No se tocó la receta ni el G-code de la mezcla.
- **Regresión de colores 0 por transitividad**: solo cambian `web/app.js` (cliente) y `gcode_stats.py` (lectura
  post-laminado); ningún archivo de la ruta de preparación. Build `0.1.0-integrado.72`, sigue «Alebrije 1.0».

## Revisión 071 — zona sin aislar (fin de los «brincos») y mezcla solo en el cuerpo

Tras ver el video del usuario (.70, archivo Jaguar) cuadro por cuadro: la mezcla en «Resto sin pintar» SÍ laminaba
(llegaba a «Confirmar y laminar» con T1–T4 y el check verde); el «brinco» que seguía viendo NO era giro de cámara
(la vista quieta de 064/070 está intacta), sino que al elegir una zona el modelo se convertía en un contorno
semitransparente (aislar, `options.only`), lo que se percibía como un salto. Solo dos cambios, ambos en `web/app.js`
(ningún archivo del servidor ni de la ruta de preparación → regresión de colores 0 diferencias por transitividad):

- **Elegir una zona ya no aísla el modelo** (`drawInspection`): `iso` solo es cierto para el modo región o una pieza
  sin zonas. Una zona pintada se muestra con el modelo ENTERO y sólido y se resalta la zona (comportamiento aprobado
  en 019: «modelo completo, destacar solo selección»). El título deja de decir «vista aislada» en ese caso. No cambia
  colores, slots ni asignaciones; el modo región y las piezas sin zonas siguen aislando como antes.
- **La mezcla se ofrece solo cuando «Resto sin pintar» (el cuerpo) está activo** (`pieceSlotPicker`, `allowMix`): el
  motor de Snapmaker no admite una mezcla confinada a una zona pintada, así que la ficha M5 ya no aparece mientras hay
  una zona seleccionada (quita la trampa de pulsarla en una zona y que no pase nada visible). En el cuerpo sigue igual.
- Verificado con el Jaguar real: zona T2 → `modelo completo`, `ghosts=0`, sin ficha de mezcla; cuerpo → ficha M5
  presente; mezcla en el cuerpo → `pendingItems=0`, sin «T5 sin color», `activeSlotList=[1,2,3,4]`. `git diff` = solo
  3 líneas de `web/app.js`.

## Revisión 064 — cambio de color simplificado, vista quieta, partes añadidas, torre de purga, accesorios por separado

- **Cambio de color** (render AA aprobado; `app.js` `pieceSlotPicker`/`colorRow`/`slotChips`/`originSwatch`/`rowFilament`,
  `resaltado.css`): arriba el nombre de la pieza y su color original; una fila por color «color original → fichas T1…Tn» que
  aplican al clic; el cuadro de la izquierda (`.origin-swatch`, `data-origin-zone`/`data-origin-base`/`data-origin-color`)
  vuelve al color original (`f.keepOriginal`, que `autoAssignByColor` respeta y `markChoice` borra); debajo, el filamento del
  slot de la fila (`#row-filament`). Fuera: «Sin lectura física…», la lista T1–T4, selector de slot y recuadro de color,
  «Aplicar»/«✓ Aplicado» (`slotEditor` queda en el código pero no se dibuja). Más de 8 slots (MultiACE+): las filas no activas
  se pliegan (`data-unfold`) y las fichas van por grupos Cabezales / ACE n.
- **Vista quieta**: `drawInspection` ya no llama `faceSelection` al elegir zona (era el salto a cada clic).
- **Partes añadidas** (`anadir.js`, `editor3d.js`): toda parte nueva sale en la cama al lado del objeto (salvo la losa); un clic
  sobre un negativo/modificador/parte añadida la elige (`pickGPU` con `auxiliary:true` siempre) y se arrastra; el arrastre
  libre resuelve X/Y con la escala de pantalla en su centro (antes `onPlane` se disparaba cerca del horizonte); Suprimir con
  una parte elegida borra solo esa parte añadida (`ImaquinaAnadir.remove`, también su `partOffsets`) y nunca el objeto; una
  parte del archivo no se borra así. Error que había: borrar una parte movida dejaba su desplazamiento y el laminado decía
  «La parte desplazada no pertenece al proyecto».
- **Modificador con su tipo**: `project_model.TWEAK_KEYS`; `summary` y la cabecera de `mesh_io.write_scene` llevan `tweaks`
  (vista `vista-v64.mesh`, caché `-v64`; se borran las vistas viejas). `partTweaks(p)` en la lista de objetos: «relleno 15 % · 3 paredes».
- **Laminador**: fuera «Preparar», «Escalar», «Ajustar vista» y «Motor Orca interno». Escalar sigue en el editor (S).
- **Torre de purga** (`gcode_stats.tower`): suma lo extruido en `;TYPE:Prime tower`/`Wipe tower` por herramienta (M82/M83,
  G92), gramos con la relación g/mm del propio G-code; `stats.towerG/towerM/towerMm` (también en reutilizados). Resultado:
  «Torre de purga · g · m (incluida en el total)»; Costos la enseña aparte.
- **Accesorios** (renders BB y CC aprobados): cada tarjeta con su «Guardar ▾» → «Solo para esta impresión»
  (`state.form.accessoriesOnce[pid][clave]`, va en `/slicer-api/prepare` como `accessoriesOnce`; `accesorios.effective`; el
  preparado guarda `accessories` y `slice_prepared` usa esos) o «Guardar en esta impresora». La ventana sigue abierta.
  MultiACE+: `multiace.lanes` (color y filamento de cada ranura, de los perfiles guardados; sin editar perfiles aquí) que
  `applyLanes` pone en los slots 5+. Modo Cabezal corregido: el cabezal con ACE se descarga (`accesorios.fed`, `slotFed`,
  `slotState` 'fed', `slotAssignable` false; `workflow` rechaza piezas en ese T) y trabaja solo con las 4 ranuras.
  Aviso «no afiliado ni avalado» en la pestaña. «Leer de la impresora» no se añadió: no hay lectura confirmada de las ranuras.
- **Bobinas y Costos con MultiACE+** (solo si está encendido): «En las impresoras» por grupos Cabezales / ACE n, bobina por
  ranura (`impresora|5`…, hasta 32); `bobinas.usage` reparte lo medido por cabezal entre sus ranuras según el plan del G-code
  (estimado); Costos agrupa las filas y marca «repartido».
- Pruebas: `tests/test_064.py`, `tests/e2e/e2e_064.py`; adaptadas al panel nuevo e2e_023, 024, 035, 038, 048_corte, 063 y 063_accesorios.

## Revisión 063 — apertura rápida de 3MF grandes, zonas excluidas en toda la vigilancia, impresión nueva sin alertas viejas, slot con color

- **Apertura** (`mesh_io.py`): `_fast_parse_model` lee vértices y triángulos por bloques (`bytes.find` + `split` + numpy) y deja
  a ElementTree solo el esqueleto; ante cualquier forma rara (comentarios, CDATA, atributos no previstos, DOCTYPE) lanza
  `_Slow` y se usa el camino antiguo. Atributos de triángulo: mismo filtro que antes (paint/segmentation/p1-p3/pid; se
  descarta `face_property`). `coords()` vectoriza los vértices para `project_model` (límites) y `write_scene`. Equivalencia:
  `.model` de 11 3MF y carga completa de 13 archivos contra 062 sin diferencias. ARA (330 MB de XML): 87 s → 16,5 s.
- **Zonas excluidas** (`escena.py`, `failure_guard.py`): la vigilancia de escena ignoraba las zonas de «Excluir zonas IA».
  `Watch.add(..., exclude=zonas)` enmascara los cambios dentro; `alarm()` no salta si ≥60 % de la región cae en zonas
  excluidas (`covered`). Vale para todas las impresoras con cámara. Prueba: `tests/test_063_zonas.py`.
- **Impresión nueva** (`alerta_ia.fresh_start`, cada 5 s en `follow`): si `vision.current_job` ya es otro trabajo, se quita el
  incidente del anterior de `vision.INCIDENTS` (desaparece la «Captura del incidente anterior» del Monitor sin tocar
  monitor_core) y sus avisos se cierran (`gone`/`resolved`); el registro se conserva. `taller.js`: aviso `inicio` →
  `clearPrinterAlerts(pid)`. Prueba: `tests/test_063_nueva_impresion.py`.
- **Slot con color** (render X aprobado; `app.js` `slotPicker`/`slotLook`/`placeSlotPick`, `resaltado.css`): `#edit-slot` es
  ahora un `input hidden`; el botón `[data-slot-pick]` abre `.slot-pick-list` al lado (izquierda si cabe, dentro de la
  ventana) con número, color, nombre y material de la lectura física (o del proyecto). Clase `slot-empty`, no `empty`
  (`.empty` de style.css tiene padding 38 px). e2e_024 y e2e_048_corte eligen el slot con el selector nuevo.
- **Caja de impresión** (opción 1 aprobada): `failure_guard.print_box` saca de la calibración (`track.H`, `track.up`, cama) el casco de
  la cama con la pieza o la cama a ±1,2·cama de altura y corrida ±0,6 en Y; `escena.inside(box)` (con 6 % de margen) recorta
  `changed`. Sin calibrar, con `piece.off`, puntos detrás de la cámara o casco < 5 % de la imagen: None (se mira todo, como
  antes). Una pieza que se cae deja hueco dentro de la caja: se sigue viendo. Prueba: `test_063_zonas.Caja`.
- **«Es parte de la máquina»** (render Y aprobado): `alerta_ia.follow` guarda `row['region']` (`captureRegion`); `machine_zone` =
  región + 2 % si no pasa de 1/3 de la imagen, ni del 50 % de la cama calibrada (`failure_guard.bed_area`/`share`), ni de 8 zonas /
  70 %; `pending()` la manda como `zone`. `answer(..., 'machine')` → `keep_machine` (zona permanente de la impresora con
  `vision_regions.save`, y también en las zonas propias del trabajo en curso si las tiene, porque `effective` usa esas en lugar
  de las permanentes) y luego `answer('ok')`. `taller.js` `machineAsk`: zona amarilla sobre la foto + confirmación. El Monitor
  conserva su propio «Excluir zona / elemento de esta captura». Prueba: `tests/test_063_maquina.py`, e2e_063 parte 4.
- **Accesorios** (render Z aprobado; `accesorios.py`, `datos/accesorios.json` por impresora, `/slicer-api/accessories`; pestaña
  «Accesorios» de `machineEditor` en `web/ajustes.js`). Cada impresora ve solo lo suyo (`available`): tapa y MultiACE+ solo U1;
  calefactor de cámara en toda impresora que no sea Bambu/Flashforge (Klipper). Entra en la clave de contenido (19).
  - Tapa original de Snapmaker: `cover` 'auto' (= `chamber_cooling` por material, como Snapmaker Orca) o 0/1/2 → `engine_placeholders(..., cover)`.
  - MultiACE+ (mUlt1ACE+ de decay71 sobre firmware paxx): `slots()` = 4 + 4·unidades; el motor lamina la U1 con más filamentos
    que cabezales y saca T4…T15 con «; Change Tool X -> Tool Y», como su perfil de herramientas virtuales (la impresora carga cada
    ranura al usarla). Herramienta n = ACE n//4, ranura n%4. Modo `head`: cada ACE a un cabezal (cabezal 1 + ACE = 5 colores);
    solo cambia el rótulo (`slot_heads`, `slotOrigin`), la correspondencia la tiene la impresora. `slotState` da por usables las
    ranuras del ACE con el color del proyecto y `applyPhysicalPalette` no las toca. `accessorySlots(p)` suma a `slotCount()`.
  - Panda Breath / DragonBreath: tras laminar (`accesorios.chamber`, solo G-code Klipper, marca `IMAQUINA_CHAMBER`, idempotente):
    `M141` tras el primer `M140`; en la U1 `WAIT_CHAMBER_TEMP` se comenta y se cambia por `M141`+`M191` (tras `M190`); si no, tras
    `M190` o antes de la primera capa; `M141 S0` antes de `PRINT_END`. Temperatura fija o la mayor `chamber_temperature` de los
    filamentos usados; tope 70 °C; nunca `activate_chamber_temp_control` (Orca mete un M191 antes de todo y deja la cama fría).
  - Pruebas: `tests/test_063_accesorios.py`, `tests/e2e/e2e_063_accesorios.py` (laminado real). Sin hardware: no probado en máquina.
- Prueba de pantalla: `tests/e2e/e2e_063.py` (fixture `fixtures/ARA_063.3mf`).

## Revisión 062 — pausa en Klipper con objetos excluidos, laminado vigente, alertas en cualquier módulo

- **Pausa** (`pausa_klipper.py`): Klipper rechaza PAUSE/M600 «in an excluded region» si el último objeto de la capa está
  excluido (EXCLUDE_OBJECT_END deja `in_excluded_region` hasta el siguiente movimiento). `guard(path)` mete antes de cada pausa
  programada `G91 / G1 Z1 / G1 Z-1 / G90` marcadas `IMAQUINA_PAUSE_GUARD` (idempotente) solo si `; gcode_flavor = klipper`;
  `job['pauseGuard']`; `job_pauses.pause_block` la repite al mover pausas. Clave de contenido 17→18. Bambu/Flashforge: sin
  cambios. Prueba: `tests/test_062_pausa.py` (simulador de exclude_object).
- **Bloqueos** (`workflow.py`): `_run_integrated` y `slice_prepared`/`_reuse_slice` hacen hash, copia, miniaturas y estadísticas
  fuera de `engines.lock`. `/slicer-api/status` guarda 3 s la lista de proyectos recientes. `api()` (app.js): GET 60 s y un
  reintento solo si agotó el tiempo; las órdenes no se repiten. Queda: `job_pauses.apply` aún reescribe dentro del candado.
- **Laminado vigente** (app.js): `settingsSignature(form)` (sin `reviewed` ni `*Pending`) se guarda en el informe del trabajo
  (`report.settingsSignature`) y en `localStorage['imaquina-laminado-ajustes']`. `currentSliceJob()` = el último terminado de la
  placa si coincide disposición y ajustes; entonces el botón es «✓ Laminado» (`.is-done`, inhabilitado) y `maybeAutoPreview` /
  `restoreView` vuelven a enseñar sus capas. Prueba: `tests/e2e/e2e_062.py`.
- **Alertas** (render W): `printerAlert(n)` en `taller.js`, pila `#printer-alerts` arriba a la derecha en cualquier módulo para
  `ia`, `pausa` y `error` (una por impresora y tipo, se quedan hasta «Entendido» o «Ver en Monitor»). Minimizado:
  `alerta_escritorio.Desktop` (en `windows_desktop.py`) abre una ventana sin marco `on_top` abajo a la derecha y hace
  parpadear el icono (FlashWindowEx); «Abrir» restaura y llama `__imaquinaShowAlert(pid)`. Prueba: `tests/test_062_escritorio.py`.
- **Vigilancia**: `failure_guard` (pieza frente a G-code) EVERY 2 s, FRAMES 6, HOLD 2, FLAT_HOLD 4 → aviso ≤ 20 s; `cima` SPAN 12,
  KEEP 8, LOOK 4 → ~14 s. `escena.py` se deja como en 061: las variantes rápidas daban falsas alarmas con el cabezal
  aparcado o trabajando en un punto. Prueba: `tests/test_062_vigilancia.py`.

## Revisión 061 — camas por impresora, avisos una vez, lectura estable, G-code a la par

- **Camas** (`web/mesas.js`, render U aprobado): `localStorage['imaquina-camas'][printerId] = {active, beds: {'1'|'2'|'3': {project,
  plate, plates, overview, soloPlate, sha, label, sent}}}` (migra `imaquina-mesas` a la cama 1). `state.bed`; el espacio de trabajo va
  por cama (`project_workspace.path_for(..., bed)`, `bed_of`; la cama 1 conserva la clave de antes) y `ensureWorkspace` añade la cama
  a la clave. `openBed(pid, id, force)` espera a que termine la carga; `closeBed` espera a `busy` (si no, la apertura en curso volvía a
  crear la cama cerrada). La cama que se imprime = la del último envío aceptado (`sent`) mientras la lectura diga trabajando
  (`printing`). `busyText`/`sendText` dan el texto de `sendButton`; `waitNote` pone el aviso fijo bajo «Enviar» (se repone con un
  MutationObserver porque el panel se redibuja con cada lectura). Prueba: `tests/e2e/e2e_061.py`, `tests/test_061_camas.py`.
- **Avisos de envío**: `state.deliverySeen.map[jobId]=estado`; solo avisa el paso de «sending/verifying» a un resultado en esta sesión.
- **Lectura estable** (`steadyFleet`, `KEEP_READING`=60 s): una lectura con `ok=false` o ausente conserva la última buena marcada
  `stale`. `fresh()` usa el mismo minuto. `sendButton(j)` dibuja ya bloqueado; `refreshSendLocks` solo toca el botón si cambia.
- **G-code** (`web/gcode_ritmo.js`, monitor_core intacto): `catchUp` pone tope al final de la capa que informa la impresora (lectura
  de < 60 s) además del suelo de 047; con el cabezal oculto (`hideHead`) adelanta `count`/`time` a las capas terminadas.
  `hookPaint` envuelve `paintPrintModel`: si cambiar ángulo/zoom obligó a redibujar caro (> 120 ms), durante el movimiento
  se enseña la última imagen y se dibuja una vez 250 ms después. Etiqueta `.imq-sync`. Prueba: `tests/e2e/e2e_061_gcode.py`
  (e2e_047 ahora espera el tope).
- **Tiempos**: `/slicer-api/frontend-report` con `phase:'tiempos'` → `registros/tiempos-interfaz.json` (200 últimas).
  `ImaquinaTiempos` mide cambio de máquina y de pantalla.
