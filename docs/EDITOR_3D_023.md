# Editor 3D de Imaquina Slicer — Integrado 023

Guía de uso del editor de la vista **Modelo 3D**. El panel derecho (destino, perfiles, materiales y colores) no cambia.

## Seleccionar

| Acción | Cómo |
|---|---|
| Seleccionar una pieza | Clic sobre la pieza (se elige la que está delante; las partes negativas no se seleccionan) |
| Añadir o quitar de la selección | Ctrl + clic |
| Selección por marco | Mayús + arrastrar sobre el fondo |
| Seleccionar todo | Ctrl + A |
| Deseleccionar | Clic en el fondo o Esc |
| Quedarse con una pieza de una selección múltiple | Clic sin Ctrl sobre esa pieza |

La selección muestra una caja con esquinas naranjas. Con varias piezas, todas giran y escalan alrededor del centro
común de la selección (pivote único).

## Herramientas (barra vertical izquierda del visor)

| Herramienta | Tecla | Uso |
|---|---|---|
| Seleccionar | Esc | Clic para elegir; arrastrar una pieza la mueve sobre la cama |
| Mover | M | Flechas X (rojo), Y (verde), Z (azul) y cuadrado amarillo para mover en el plano de la cama |
| Rotar | R | Anillos por eje; el ángulo aparece junto al centro. Mayús: pasos de 15° |
| Escalar | S | Cuadro amarillo: escala uniforme. Cuadros de color: escala por eje local de la pieza |
| Apoyar cara | F | Clic en una cara: la pieza gira para quedar apoyada sobre esa cara |

Mayús mientras arrastras: mover en pasos de 1 mm, rotar 15°, escalar 5 %.
Al soltar, cada pieza queda **apoyada en la cama** (como en Orca): no hay piezas flotando ni hundidas.

## Valores exactos

El panel de la selección (arriba a la izquierda del visor) admite valores numéricos en coordenadas de la cama:

- **Posición (mm)**: centro X/Y de la caja de la pieza. Z queda fija en la cama.
- **Rotación (°)**: absoluta por eje (una sola pieza).
- **Escala (%)** y **Tamaño (mm)**: el tamaño es la caja real ya girada; con "Escala uniforme" desmarcado se escala
  solo el eje elegido.
- **Girar 90°** en X, Y o Z con un clic, y **Apoyar cara…** para elegir qué lado de la pieza queda sobre la cama.
- Botones: Colocar en la cama, Centrar, Restablecer y **Organizar placa**.
- El botón **▾** pliega el panel a su título para despejar el visor (útil con piezas grandes en ventanas pequeñas);
  **▸** lo vuelve a desplegar.

## Otras acciones

| Acción | Tecla |
|---|---|
| Deshacer / Rehacer (un paso por gesto completo) | Ctrl + Z / Ctrl + Y |
| Duplicar como instancia | Ctrl + K o + |
| Quitar la última instancia | − |
| Eliminar | Supr |
| Mover 10 mm (Mayús: 1 mm) | Flechas |
| Girar ±45° en Z | RePág / AvPág |

Las **copias** son instancias: comparten malla, pintura por zonas, negativos, modificadores y la asignación de slots
de la pieza original. Si cambias el slot de una copia en Colores por pieza, esa asignación explícita se respeta.

## Cámara

- Arrastrar el fondo: girar. Botón derecho o central: desplazar. Rueda: acercar hacia el cursor.
- Vistas: Ctrl+0 iso, Ctrl+1 superior, Ctrl+2 inferior, Ctrl+3 frontal, Ctrl+4 trasera, Ctrl+5 izquierda,
  Ctrl+6 derecha, y "Ajustar selección" (doble clic sobre una pieza hace lo mismo).
- La cama se dibuja a escala física con las medidas del perfil de máquina elegido.

## Comprobaciones de la placa

El visor revisa la placa mientras editas y muestra los problemas en un recuadro sobre la cama, con su corrección.
El recuadro **desaparece solo** en cuanto el problema queda resuelto.

| Problema | Cómo se ve | Corrección | ¿Bloquea el laminado? |
|---|---|---|---|
| Pieza mayor que el volumen de impresión | Huella roja discontinua | **Reducir para que quepa** | Sí |
| Pieza fuera de la cama | Huella roja discontinua | **Centrar en la cama**, **Colocar en la cama**, **Organizar placa** | Sí |
| Piezas que se superponen (colisión) | Huellas rojas | **Organizar placa** | No (aviso; Orca comprueba además las trayectorias) |
| Soportes activados y piezas a menos de 3 mm | Huellas ámbar | **Organizar placa** | No (aviso) |
| Sin espacio para la torre de purga (varios filamentos) | — | **Organizar placa** | Sí |

Con varios filamentos, la **torre de purga** se dibuja en morado donde la colocará la preparación (posición estimada
con el mismo cálculo que usa el programa al preparar; Orca valida las trayectorias exactas al laminar).
**Organizar placa** coloca todas las piezas en filas y deja libre la esquina de la torre. La separación parte de la
del perfil más dos veces el borde (brim) y, con soportes activados, añade margen para ellos: 30 mm con soportes de árbol
(Orca apoya ramas hasta ~38 mm fuera de la huella de la pieza, medido en el G-code real de Starship) y 10 mm con
soportes normales. Si no cabe, usa la mayor separación posible hasta la mínima.

Si aun así Orca rechaza el laminado por **trayectorias en conflicto (-101)**, el aviso ofrece **Separar más y laminar**:
añade 15 mm de separación, reorganiza y vuelve a laminar con un clic.

## Laminar

Al pulsar **Laminar para esta impresora** aparece una sola vez la revisión de slots (boquilla, filamento y color de
cada slot usado). **Confirmar y laminar** la acepta y lamina directamente. Mover, girar o escalar piezas no vuelve a
pedirla; cambiar slots, materiales o impresora sí.

La barra de progreso muestra el **porcentaje real**: preparación del proyecto y, durante el laminado, la etapa del
motor (paredes, relleno, soportes…) y la capa de G-code que se está generando. Al terminar se muestran el **tiempo de
impresión estimado** y el **filamento** (total, metros, coste según el perfil y gramos por slot) en la tarjeta del
laminado y junto a la barra de capas.

## Modelo 3D y Laminado

Al laminar, la vista pasa a **Laminado** (capas del G-code real). La edición vive en **Modelo 3D**.
Cualquier cambio de posición, giro, escala, copia o borrado **invalida el laminado**: el botón Enviar queda bloqueado
con el aviso "Vuelve a laminar antes de enviar". Si deshaces hasta la disposición laminada, vuelve a estar vigente.

Las ediciones se guardan por archivo e impresora y se recuperan al reabrir el proyecto. El 3MF original no se modifica.

## Límites conocidos

- La cámara es ortográfica (la aprobada en 020); Orca usa perspectiva por defecto.
- No hay piezas parcialmente hundidas bajo la cama (Orca las permite como función avanzada).
- La selección de una sola parte dentro de un objeto (Alt + clic en Orca) no está disponible: se edita el objeto completo.
- La detección de colisiones usa la huella convexa de cada objeto: dos piezas encajadas entre sí (una dentro del hueco
  de otra) pueden aparecer como colisión. Por eso las colisiones avisan pero no bloquean el laminado.
- El riesgo de choque de soportes es una estimación (distancia menor de 3 mm con soportes activados); las trayectorias
  reales solo se conocen al laminar.
- La separación de **Organizar placa** para soportes de árbol es empírica; con piezas muy altas y voladizos grandes
  puede no bastar. En ese caso el aviso de conflicto ofrece separar más.

## Colores por pieza

Al elegir una pieza o zona en **Colores por pieza** se abre la ventana de inspección: a la izquierda la lista de piezas
y zonas de la placa, en el centro el modelo (clic en una pieza para elegirla) y a la derecha los slots. Con lectura
reciente de la impresora se ofrecen sus slots cargados; sin lectura, los slots configurados en Materiales y colores.
