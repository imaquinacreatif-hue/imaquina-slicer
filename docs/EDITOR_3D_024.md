# Editor 3D — Integrado 024

Pedidos del usuario tras instalar la 023 y cómo se atendieron.

| Pedido | Cambio | Dónde |
|---|---|---|
| «cuando selecciono una pieza para cambiarle el color no se puede» | Elegir un slot para una pieza pintada completa se aplica a todas sus zonas (`assignSelection`). Nuevo bloque «Cambiar color o spool» (slot, color, perfil de filamento) en la ventana de Colores por pieza. | `web/app.js` (`slotEditor`, `slotPlanned`, `assignSelection`), `workflow.py` (`plannedSlots`) |
| Pantalla completa del área de modelado sin perder cambios | Botón ⛶ que fija el mismo `#model-workspace` (barra + visor) a toda la ventana y pide pantalla completa del navegador; Esc o el botón vuelven. No se duplica estado. | `web/app.js` (`setStageFull`), `web/style.css` |
| «al girar y hacer zoom la cama se deforma» | Proyección en perspectiva (distancia 3× el tamaño, z de profundidad estándar). GPU (`VIEW` en los 4 shaders) y CPU (`project`, `axis(d,at)`, `ray` desde el ojo) idénticas. | `web/model_viewer.js`, `web/editor3d.js` |
| Quitar Impresoras, Cámaras y Laminadores; poner las opciones del Monitor | Menú: Inicio, Preparar + 7 secciones del Monitor. El iframe del Monitor se incrusta sin su menú interno (estilo inyectado; archivos del Monitor sin cambios). Laminadores → sección de Inicio. Enlaces antiguos redirigen. | `web/index.html`, `web/app.js` (`go`, `routeFromHash`, `setMonitorView`) |
| «no lee las piezas negativas, solo las ignora» | Se leían y Orca las aplicaba (prueba: llavero 12,49 g con negativo frente a 11,73 g convirtiéndolo en modificador), pero el visor las ocultaba. Ahora se dibujan translúcidas por defecto. | `web/model_viewer.js` (pasada translúcida), `web/app.js` (`showAuxiliary`) |
| Ver qué piezas componen el elemento, como Orca | Lista de objetos y partes con su tipo en el panel de la vista; resaltar una parte. | `web/app.js` (`objectTreeHTML`) |
| «es muy difícil manipularlo» | Giro alrededor de la selección o del punto mirado (pivote fijo en pantalla); arrastrar una pieza no seleccionada gira la vista. | `web/editor3d.js` (`orbitPivot`) |

## Slots «elegidos por ti»

`form.plannedSlots` guarda los slots cuyo color/spool eligió el usuario y difieren de la lectura física. Efectos:
asignables en la ventana y en el panel derecho; `applyPhysicalPalette` no los sobrescribe ni desasigna; el servidor
no los rechaza por estar vacíos en la lectura y los informa en `report.plannedSlots`; el diálogo de envío avisa de
cargar ese filamento. Si el color y el material coinciden con la lectura, no se marca.

## Límites

- La perspectiva usa un zoom de imagen (no acerca la cámara): la sensación de profundidad es constante a cualquier zoom.
- La vista de capas sin WebGL (respaldo 2D) sigue siendo ortográfica.
- El Monitor pide `/motion_live.js` y su servidor no lo sirve (404 previo, presente desde la 020); no se modificó el Monitor.
- Pantalla completa probada en Chromium; en la ventana WebView2 instalada no se automatizó.
