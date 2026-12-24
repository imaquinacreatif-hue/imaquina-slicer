# Imaquina Slicer — Integrado 059

Continuación de la entrega final **020** (Studio Imaquina Créatif). Conserva datos, impresoras, perfiles, panel
derecho, gestión aprobada de colores y slots, placas, negativos, modificadores, pausas y Monitor. Las mejoras son
compartidas por todas las impresoras actuales y futuras: U1, AD5X, Creator 5 Pro original y OpenCreator/Moonraker,
Ender-3 V3 KE y las unidades que se registren después.

> Nota de versión: la 021 que había en este equipo no procede de esta línea de trabajo; por eso la numeración salta de
> 020 a 022, 023, 024, 025, 026, 027, 028, 029, 030, 031, 032, 033 (perfiles oficiales), 034, 035, 036, 037, 038, 039, 040, 041, 042, 043, 044, 045, 046, 047, 048, 049, 050, 051, 052, 053, 054, 055, 056, 057, 058 y ahora a **059** (ver abajo). La 032 trajo instalación y primer arranque guiados, tres idiomas y camas visibles. La 031 trajo (colores correctos también con la impresora apagada y visor como OrcaSlicer; ver abajo). La 030 trajo (colores pendientes de verdad, «＋ Placa» en la barra,
> avisos centrados, vista de capas ~3 veces más rápida, cama con su forma real, iluminación como Orca y apertura de la
> impresora tras enviar; ver abajo). La 029 trajo primer arranque con búsqueda de impresoras, colores por color,
> placas añadidas y errores marcados en el modelo. La 028 trajo (menú del laminador primero, clic derecho como Orca con «Separar»,
> torre de purga con su volumen y colores, piezas oscuras visibles, Colores por pieza aislando la pieza y vuelta
> automática a la impresora tras un envío aceptado). La 027 trajo barra legible, torre movible, ajustes solo para una
> impresión, inicio en la AD5X y partes movibles por separado. La 026 corrigió el G-code que el Monitor no encontraba en la AD5X, el
> color de la pieza en el visor, unió Inicio y Centro de operación, evitó cerrar el programa con una vista ampliada y
> amplió la barra de modelado.

## Instalación desde cero

Con el EXE basta: incluye Python, sus bibliotecas, .NET, Visual C++, WebView2, OrcaSlicer, los perfiles y los modelos
de IA. No descarga nada.

1. Abre el instalador y elige **Español, English o Français**.
2. Lee y acepta el **aviso de uso, responsabilidad y privacidad**. Sin aceptarlo no se instala.
3. Al terminar, el programa se abre solo en ese idioma y guía para **agregar impresoras** (buscando en la red o a mano)
   y **configurar la IA** (ahora o después). Luego abre el Laminador.

Para empezar de cero: instala la 051 y después ve a Configuración de Windows → Aplicaciones → Imaquina Slicer →
Desinstalar, marcando «Borrar todo». Antes de borrar te enseña las carpetas (incluida la del Monitor antiguo, de donde
volvía a aparecer la AD5X) y pide confirmación.

## Cambios de 064 (sobre 063)

1. **Cambio de color más simple**: arriba el nombre de la pieza y su color original; cada color es una fila con los slots al
   lado, y un clic aplica. Pulsar el cuadro de color de la izquierda vuelve ese color al original. Debajo se elige el
   filamento del slot. Con MultiACE+ los slots van por grupos y las filas se pliegan.
2. **La vista ya no salta** al hacer clic en la ventana de color.
3. **Piezas negativas y partes añadidas**: salen en la cama, al lado del objeto; se eligen con un clic; se arrastran sin
   dispararse; Suprimir borra solo esa parte (antes borraba el objeto y la vista se rompía).
4. **Modificadores**: se eligen con un clic y la lista de objetos dice qué cambian (por ejemplo «relleno 15 % · 3 paredes»).
5. **Resultado** enseña cuánto filamento gasta la torre de purga (g y m), medido en el G-code.
6. **Laminador** sin «Preparar», «Escalar», «Ajustar vista» ni «Motor Orca interno» (escalar sigue en el editor).
7. **Accesorios**: cada uno con su botón «Guardar»: solo para esta impresión o en esta impresora. MultiACE+ con el color y
   el filamento de cada ranura del ACE. En modo Cabezal, el cabezal con ACE se descarga y usa solo las 4 ranuras del ACE.
   Bobinas y Costos se ven por Cabezales y ACE solo con MultiACE+ encendido. MultiACE+, Panda Breath, DragonBreath, ACE Pro
   y Snapmaker son de sus autores y marcas; Imaquina Slicer solo genera G-code compatible y no está afiliado ni avalado.

## Cambios de 063 (sobre 062)

1. **Los 3MF grandes abren mucho más rápido**: un proyecto de 5 placas con mallas muy pesadas pasó de casi minuto y medio a
   unos 16 segundos la primera vez en este equipo. El modelo que se abre es idéntico al de antes.
2. **Las zonas excluidas de la IA se respetan en toda la vigilancia**: lo que excluyes (parte de la máquina, bisagras,
   objetos de fuera) ya no vuelve a dar alarma, tampoco en la vigilancia de pieza caída u objeto extraño. En todas las
   impresoras con cámara.
3. **Impresión nueva, vigilancia nueva**: al empezar otro trabajo se quitan las alertas y la captura del incidente de la
   impresión anterior en esa impresora. El historial se conserva.
4. **La IA distingue la máquina de la impresión**: con la cámara calibrada, lo que queda fuera del espacio donde puede estar
   la pieza (bisagras, marco, objetos de fuera de la máquina) ya no da alarma. Sin calibrar, se vigila toda la imagen como
   antes. Además, la alarma de la IA trae «Es parte de la máquina»: pinta la zona, pide confirmar y la guarda para siempre
   en esa impresora (se puede quitar en Monitor → «Excluir zonas IA»). No se ofrece si dejaría a la IA casi a ciegas.
5. **Accesorios de la impresora** (nueva pestaña en «Ajustes de la impresora»; cada impresora ve solo lo que admite):
   - **Tapa original de Snapmaker** (U1): modo de la cámara automático según el material (como Snapmaker Orca) o fijo:
     conservar calor, enfriar suave o enfriar fuerte.
   - **MultiACE+** (U1 con mUlt1ACE+): de 1 a 3 unidades ACE, hasta 16 colores. Modo Multi (ranura N → cabezal N) o Cabezal
     (cada ACE a un cabezal; desde la 064 ese cabezal se descarga y usa solo las 4 ranuras del ACE). El laminado sale con T5…T16.
   - **Calefactor de cámara Panda Breath / DragonBreath** (impresoras con Klipper): calienta cama y cámara a la vez, espera
     a las dos y apaga la cámara al final. Temperatura del material o fija, hasta 70 °C. Apagado, el G-code no cambia.
   Probado con el G-code del laminador; no se ha probado con el hardware real.
6. **Elegir el slot viendo su color**: en «Cambiar color o spool», el botón «Slot» enseña el número y el color montado; la
   lista se abre al lado con el color, nombre y material de cada cabezal. Al elegir, el color y el filamento cambian a los
   de ese slot.

## Cambios de 062 (sobre 061)

1. **La pausa programada se respeta aunque haya objetos excluidos** (impresoras con Klipper, como la U1): si el último
   objeto de la capa estaba cancelado, la impresora ignoraba la pausa. Ahora, justo antes de la pausa, la boquilla sube
   y baja 1 mm, y la pausa se acepta. En las demás marcas el archivo no cambia.
2. **Menos congelamientos**: abrir un 3MF grande, cambiar de cama o de máquina ya no bloquea el servicio mientras se
   prepara un laminado. Si el servicio está ocupado, la pantalla espera y lo reintenta sola en vez de mostrar «El
   servicio tardó demasiado».
3. **El laminado se conserva**: al volver de otra vista, cama o máquina se ven sus capas. Mientras no cambie el objeto,
   el perfil, los colores ni los parámetros de la máquina, el botón dice «✓ Laminado» y está desactivado.
4. **Alertas en cualquier pantalla**: pausas, detecciones de la IA y errores de cualquier impresora salen arriba a la
   derecha, con «Ver en Monitor» y «Entendido», hasta que las atiendes. Con el programa minimizado aparece una ventanita
   de Imaquina encima de todo, abajo a la derecha, y el icono parpadea en la barra de tareas.
5. **IA más rápida**: si falta una pieza en la cama (comparación con el G-code, cámara calibrada) el aviso llega en unos
   20 s; la vigilancia de la torre y la parte de arriba de la pieza, en unos 14 s.

## Cambios de 061 (sobre 060)

1. **Hasta 3 camas por impresora**: debajo de las pestañas de impresoras está «Camas de …». Cada cama tiene su propio
   archivo, posiciones, copias, colores y laminado. «＋ Nueva cama» abre una vacía (como mucho 3). En ⋮: Cambiar nombre,
   Duplicar esta cama, Llevar a otra impresora… y Cerrar cama. Mientras la impresora imprime una cama, en las otras el
   botón dice «Impresora ocupada · Cama 1 · 39 %» y un aviso fijo explica que podrás enviarla al terminar.
2. **Avisos de envío una sola vez**: el aviso sale al terminar cada envío; cambiar de placa, de cama o de máquina ya no lo
   repite.
3. **Lectura estable**: una lectura fallida de la impresora ya no la da por desconectada ni desbloquea «Enviar»; se
   conserva la última lectura buena hasta 1 minuto («Última lectura hace 18 s»). El botón se dibuja ya en su estado, sin
   parpadeo.
4. **G-code a la par de la impresora**: la animación no va por detrás ni por delante de la capa que informa la impresora;
   mientras el Monitor sitúa la boquilla ya se ven las capas terminadas. Etiqueta «En vivo · sincronizado con la
   impresora · capa 64/175». Girar o acercar la vista ya no vuelve a dibujar todo el G-code en cada movimiento (antes
   ~1,4 s cada vez en una pieza de 126 000 trazos): se dibuja una vez al soltar.
5. **Tiempos**: el programa anota en `registros\tiempos-interfaz.json` cuánto tarda cada cambio de máquina y de pantalla.

## Cambios de 060 (sobre 059)

1. **Una mesa de trabajo por impresora**: encima de las placas hay una pestaña por cada impresora, con su archivo y si
   está laminada. Al cambiar de pestaña se guarda lo que tenías y se abre la otra tal como la dejaste, con sus
   laminados; no hace falta laminar otra vez. «＋ Otra impresora» lleva el archivo abierto a otra impresora.
2. **Colores por su color**: en «Piezas y colores» cada zona se elige con la bobina de color (T1 · PLA, con el nombre
   del color); ya no aparecen códigos como #EAECEB. Lo que falta por elegir se ve en ámbar.
3. **El menú de colores ya no se cierra solo**: queda abierto hasta que eliges o pulsas fuera.
4. **Abrir colores**: el botón «Abrir colores ⤢» o el nombre de la pieza abren la ventana grande de colores con esa
   pieza elegida.
5. **Inicio sin cortes**: la ventana de inicio ya no se queda en «El inicio dejó de responder» cuando el programa tarda
   un momento en conectarse; espera y reintenta.

## Cambios de 059 (sobre 058)

1. **Guardar con los cambios**: «Guardar» y «Guardar como» escriben el 3MF con las piezas en su sitio, giradas,
   escaladas, cortadas, pintadas y con las partes añadidas, como lo ven los demás programas (Orca, Bambu, Snapmaker).
2. **Sin avisos innecesarios**: ya no salen «Archivo guardado», «Copiado», «Pegado», «Movido», «Filamento cambiado» y
   parecidos; se comporta como Windows. Los errores y advertencias sí se muestran.
3. **El laminado se conserva** al cambiar de vista o de programa: un cambio pasajero en la lectura de la impresora ya
   no obliga a laminar otra vez (solo si el cambio se repite en la siguiente lectura).
4. **Piezas y colores bajo el área de laminado** (render N2): las piezas del proyecto con sus zonas pintadas, cada una
   con su slot; clic para resaltarla en el visor; filtro «Pendientes»; se puede plegar. Muestra los gramos por slot
   del último laminado.
5. **Máquina en vivo** (render O): encima de la animación del G-code se ve lo que hace la impresora (esperando datos,
   haciendo home, nivelando, calentando cama y boquilla con sus temperaturas, imprimiendo capa N/M) con sus pasos.
   Sin los mensajes «no reporta estado / slot»; el número de slot ya no parpadea (cambia tras dos lecturas iguales).
   Botón **Vista libre / Vista de máquina** abajo a la derecha. Los pasos detallados (home, nivelado) solo los reporta
   la Snapmaker U1; las demás muestran calentamiento, capa, pausa y lista.
6. **Resaltado de lo que se está leyendo** en todos los módulos (render P): fila, tarjeta o grupo abierto en rosa y
   el resto atenuado.
7. **Costos** (render Q): pestañas para saltar (En curso, El mes, Historial, Ajustes de costos); **Ajustes de costos**
   con una tarjeta por máquina (precio, vida útil, consumo, luz, mantenimiento, refacciones) que se guarda sola y
   muestra el costo por hora al momento; «Todo el taller» con moneda y costo por hora del taller. Los colores sin precio
   (como el morado) usan el precio de la bobina más parecida («precio estimado»). Un color que aún no empieza dice
   «entra en la capa N» con los gramos que se calculan.
8. **Texto y SVG en el Laminador** (render R): clic derecho › Añadir pieza / negativa / modificador › **Texto** o
   **SVG…**. El texto usa las fuentes instaladas en Windows (tamaño = alto de letra, profundidad, giro, espaciado,
   estilo); el SVG usa sus formas con relleno. Tipo **Relieve** (encima del objeto, con su slot), **Grabado** (hundido)
   o **Modificador**. Se colocan planos sobre la cara de arriba del objeto y se pueden arrastrar; no siguen superficies
   curvas.
9. **«Enviar a la impresora» bloqueado toda la impresión**: ya no se habilita y deshabilita a cada lectura; se libera
   cuando la impresora reporta que terminó o está lista (o tras 10 minutos sin señales de trabajo).

Sin probar en hardware. Validado en el navegador de pruebas y con el motor real.

## Cambios de 058 (sobre 057)

1. **«Es otra bobina»**: cuando una impresora avisa de una bobina nueva y no está en la lista, la pregunta tiene
   «Es otra bobina…»: se escriben material, tipo, marca, color y cuánto queda; se guarda en el inventario y el
   Laminador usa ese color y material en esa ranura hasta el próximo cambio de bobina.
2. **Sin el desplegable de piezas**: se quita «Selecciona un objeto»; las piezas se eligen con un clic en el visor o en
   la lista Objetos.
3. **Cama vacía al abrir**: sin proyecto, el Laminador muestra la cama de la impresora elegida, a su tamaño y forma.
4. **Nombre del color automático** con las gamas de los fabricantes (unos 130 colores en español, inglés y francés:
   «Azul marino», «Verde oliva», «Lavanda», «Oro viejo»…). Siempre se puede cambiar.
5. **Clic derecho «Añadir…» como en Orca**: Añadir pieza, pieza negativa, modificador, bloqueo de soportes y forzado de
   soportes, cada uno con Cargar archivo…, Cubo, Cilindro, Esfera, Cono o Losa; y «Modificador de rango de altura».
   Cada parte tiene su panel (tamaño, relleno, patrón, paredes, capas, filamento, Restablecer, Eliminar) y aparece en
   Objetos. El rango de altura cambia altura de capa, relleno, paredes o filamento solo entre dos alturas.
   Texto y SVG quedan para una entrega posterior.
6. **Bobinas rediseñado**: pestañas Inventario / En las impresoras / Precios / Consumo, grupos plegables por tipo (o por
   color o ubicación), carretes con lo que queda, búsqueda, **Eliminar** (lo ya gastado se conserva en Costos y
   Consumo), **Unificar** bobinas repetidas (aviso automático de las que parecen la misma) y precio por grupo.
7. **Nombres originales de los archivos**: Consumo y Costos muestran el nombre del proyecto y la placa en vez de
   «Imaquina_<código>.gcode».

Sin probar en hardware. Validado en el navegador de pruebas y con el motor real (el rango de altura sale en el G-code
con sus capas de 0,12 mm; las partes añadidas se laminan con su papel).

## Cambios de 057 (sobre 056)

1. **Mezcla de colores** (como «Color Mixing» de Snapmaker Orca). En la pestaña **Colores**, la sección «Mezcla de
   colores» muestra las mezclas del proyecto (colores nuevos alternando los filamentos por capas), cuántas piezas usa
   cada una, y permite crearlas, editarlas (2 a 4 filamentos, porcentajes que suman 100 %) y eliminarlas si no se usan.
   Los proyectos de Snapmaker Orca con mezclas se abren con sus mezclas y cada pieza conserva la suya.
   - Se laminan con el **motor oficial de Snapmaker** (Snapmaker Orca debe estar instalado; no hace falta abrirlo). Si
     falta, se avisa y las mezclas se conservan. El motor integrado de Orca sigue laminando todo lo demás igual que antes.
   - Modos: «Por capas» y «Degradado en altura», uno para todo el proyecto (así lo guarda Snapmaker Orca). El modo
     «Puntos» de los renders no está: el propio motor de Snapmaker lo retiró.
   - Impresoras que purgan en cada cambio (como la AD5X): las mezclas quedan apagadas hasta marcar «Usar mezclas aunque
     gaste más».
   - Con mezclas la torre de purga es mucho más grande (medido: unos 82 × 85 mm con el perfil oficial de la U1). Se mide
     en el G-code y, si choca o se sale de la cama, se coloca en un sitio libre y se lamina otra vez. Si no cabe, el
     aviso dice cuánto mide y qué hacer. El control de colisiones del motor sigue activo.
2. **Cambiar el filamento de varias piezas a la vez**: con varias piezas seleccionadas, clic derecho → «Cambiar
   filamento / color…» abre un cuadro con los slots (y mezclas) y lo aplica a todas.
3. **Menú de slot con el color a la vista**: en Colores, cada pieza muestra la muestra del color de su slot en vez del
   código «#RRGGBB»; el menú agrupa «Filamentos (slots)» y «Mezclas», cada opción con su muestra.

Sin probar en hardware: la impresión real de mezclas en la U1. Validado en el navegador de pruebas y con el motor real de
Snapmaker Orca 2.4.2 en este equipo (G-code con cambios T0–T3 en 21 de 27 capas).

## Cambios de 056 (sobre 055)

- **Copiar y pegar:** Ctrl+C copia la pieza seleccionada y Ctrl+V pega una copia a su lado.
- **Clonar:** en el clic derecho, «Duplicar» pasa a «Clonar…»: eliges cuántas copias y se acomodan solas en la cama.
  Ctrl+K hace lo mismo. El menú también tiene «Copiar» y «Pegar».
- **Sin avisos viejos al abrir:** ya no se repite el aviso del último envío al abrir el programa o tras instalar.
- **Laminar en el visor:** el botón «Laminar» está dentro del visor (con la medida de la cama). Resultado tiene una sola
  tarjeta y un solo «Enviar a impresora»; se quitaron «Ver último laminado de esta placa» y el «Laminar» de abajo.
- **Envío seguro:** «Enviar a impresora» se bloquea mientras la impresora imprime, calienta o está en pausa, y se vuelve
  a habilitar cuando está disponible. Vale para todas las impresoras.
- **Precios de las bobinas:** sección nueva en Bobinas para poner y corregir el precio de cada bobina; «sin precio» en
  Costos e Inventario lleva ahí.
- **Monitor:** la animación del G-code ocupa todo el espacio (sin «Actividad en tiempo real» debajo) y «Slot reportado»
  muestra el slot del cabezal activo cuando la impresora lo informa.
- **Costos:** el trabajo abierto del historial se resalta y el resto se atenúa; «▴ Cerrar» lo pliega.
- **Contraste:** textos que costaba leer (estado de las temperaturas, botones rosas, «Restablecer vista») ahora se leen
  bien en todas las pantallas.

## Cambios de 055 (sobre 054)

- **Pausas en su capa:** la marca de una pausa (la que trae el archivo o la que pones) salía arriba del todo en la barra
  de capas; ahora va a la altura de su capa, en la vista normal y en la ampliada.
- **Lista de objetos plegable:** ya no tapa las camas. Un botón «Objetos · N» debajo de «Modelo 3D | Laminado» la
  despliega y una flechita abajo la repliega. Se abre sola al separar una pieza en partes.
- **Costos:** la impresión en curso se ve «en vivo» (anillo con % y capa, cuándo llegó la lectura, costo que sube,
  barra con la hora de fin, temperaturas y reparto). Clic en una máquina de «El mes» la abre en grande con sus semanas
  y el desglose; «Cerrar» o Esc vuelve.
- **Bobinas:** el inventario va por categorías (PLA, PLA Mate, PLA Silk, ABS…) con el número de bobinas, sus colores,
  lo que queda y cuántas quedan con poco; una categoría nueva aparece sola. Al abrirla, sus bobinas como carretes. El
  consumo va plegable por máquina y por día; las filas y «Corregir» siguen igual.
- **Idiomas:** unas 60 frases que seguían en español en inglés y francés (historial de Costos, avisos del editor,
  pausas, colores sin asignar); los meses de Costos salen en el idioma elegido. Todo lo nuevo, en los tres idiomas.

## Cambios de 054 (sobre 053)

- **Proyectos con texto en relieve:** un proyecto guardado en Snapmaker Orca con un texto («COACH») no abría y
  mostraba «unbound prefix». Orca y los programas de cada marca guardan el texto con una etiqueta (`slic3rpe:`) sin
  declararla y la aceptan; ahora Imaquina también, en la configuración del proyecto y en los modelos, para todas las
  impresoras. El texto entra como una pieza más, con su color, y se lamina con el motor.

## Cambios de 053 (sobre 052)

Lo que se vio al usar la 052 en una pantalla real (1908 px), más la vista deformada:

- **Solo modo oscuro**, con más contraste: tarjetas con borde, bandas de título, texto claro y la opción activa rellena.
  Se quitó el botón de contraste.
- **Miniaturas:** las camas de todas las placas se ven completas, en el lugar del visor. Al pulsar una se abre esa placa.
- **Todo el ancho de la ventana:** sin franjas vacías a los lados; el visor ocupa el espacio libre.
- **Panel de medidas** (Valores): se abre completo junto a las herramientas (antes salía como una barra vacía).
- **Ventana de colores por pieza:** legible. La pieza o zona elegida va en rosa en la lista, con un contorno rosa en el
  modelo y un aviso «Cambiando el color de: pieza · zona» sobre la vista.
- **Sin «Historial de envíos»** en el Laminador.
- **Vista sin deformar:** el visor dibuja con el tamaño real de su lienzo. Antes un círculo visto desde arriba se veía
  ovalado y la selección quedaba fuera de la pieza. Esto aplica a todas las impresoras.
- **Selección sobre la pieza:** las esquinas naranjas de la pieza seleccionada se dibujan justo sobre el visor. Antes
  quedaban corridas a la izquierda y estiradas.
- **«Abrir proyecto» carga el original:** al abrir un archivo se ve tal como está guardado, aunque antes le hayas
  cambiado medidas, posición o colores sin guardar (caso del aro: vuelve a 92,30 × 95,90 × 5,00 mm, como en Snapmaker
  Orca). Lo que guardes con «Guardar como» sí se conserva. Mientras trabajas, tus cambios siguen a salvo al cambiar de
  pantalla o de impresora.

## Cambios de 052 (sobre 051)

El diseño aprobado en los renders, aplicado a la forma de cada pantalla (la 051 solo había cambiado los colores):

- **Laminador:** arriba el nombre del proyecto con sus datos y los botones Abrir, Importar, Guardar como, Recientes e
  Historial de envíos; debajo las placas como pestañas. El cuerpo va en columnas: herramientas a la izquierda (con icono y
  nombre), el visor (Modelo 3D / Laminado y la lista de objetos arriba a la derecha, vistas abajo), la barra de capas en su
  propia columna y el panel derecho con pestañas **Impresora · Colores · Resultado**. «Laminar placa N» está siempre visible
  abajo del panel. Al abrir un laminado se muestra Resultado (tiempo, filamento, costo, colores y «Enviar a impresora»).
  Todo cabe en la ventana sin desplazar la página. En pantalla completa se ven visor, capas y panel.
- **Bobinas:** puestas en las impresoras a la izquierda, inventario a la derecha y consumo abajo; carretes en tonos claros.
- **Costos:** el total del taller en la misma fila que cada máquina; impresión en curso en una fila; historial con
  pestañas por máquina.
- **Avisos:** qué te avisa (interruptores) a la izquierda; Telegram y celular a la derecha.
- **Impresoras, Cámaras, G-code y Diagnóstico:** encabezado en una línea, tarjetas de impresora horizontales (imagen,
  nombre en banda, estado y botones) y la misma letra que el resto del programa.
- El tema oscuro conserva la misma estructura. Ningún botón cambia lo que hace.

## Cambios de 051 (sobre 050)

- **Aspecto nuevo «Estudio»** en todo el programa: los módulos y los controles (idioma, hora, actualizar, privacidad,
  pantalla completa, contraste) van en la barra de arriba; debajo, una franja con cada impresora (estado, avance, capa y
  tiempo restante). Tonos grises suaves en lugar de blanco, y el nombre de cada máquina resaltado en una banda (Bobinas,
  Costos, Impresoras, G-code, Diagnóstico). El tema oscuro sigue en el botón de contraste. No cambia lo que hace ningún botón.
- **Guardar como:** abre la ventana de Windows para elegir nombre y carpeta. El archivo nuevo también queda en Proyectos
  recientes; el original no se modifica.
- **Pausas:** clic derecho en la barra de capas (como en Orca) para añadir una pausa en esa capa, quitarla, moverla o quitar
  todas. La pausa aparece al instante y se guarda en segundo plano en unos 3 s (antes 15-55 s), sin volver a leer todo el
  G-code. El archivo resultante es idéntico al de la 050.
- **Barra de capas:** junto al deslizador se ve el número de capa y su altura.

## Cambios de 050 (sobre 049)

Para todas las impresoras, actuales y futuras:

- **Colores de piezas pintadas en parte.** La parte sin pintar de una pieza pintada (por ejemplo, el cuerpo de «33_Raptors») tiene su
  propio color. Antes no salía en la lista de la pieza y se imprimía con el slot por defecto sin que se viera. Ahora aparece como
  **«Resto sin pintar»**, en la lista y en «Solo <pieza>», y se elige como las zonas. El G-code lo imprime con el slot elegido.
- **Torre de purga con su tamaño real.** Medido en el G-code del motor con pared en cono, nervios y rectangular:
  - el cono solo ensancha el fondo de la base (2·tan(ángulo/2)·altura) y el ancho no cambia;
  - en impresoras con un cabezal por color la torre es delgada.
  En la placa «Fins» del usuario la reserva pasa de 161 × 144 mm a 72 × 75 mm; la torre real mide 68 × 71 mm. El editor y el
  laminado calculan lo mismo, y la caja de la torre muestra la base que ocupa en la cama.
- **«Enviar a impresora» en la vista Laminado**, debajo del tiempo y el filamento. Abre el mismo diálogo de envío de siempre.
- **Pantalla de seguimiento de la impresión:**
  - la animación del G-code ocupa todo el ancho;
  - «Actividad en tiempo real» pasa debajo, en columnas;
  - lo que dice la pantalla dibujada de la impresora (estado, avance, capa) se lee en un recuadro junto a ella.
- **Cámara más fluida.** La imagen se dibuja fuera del hilo de la página. Antes, mientras la animación o la vista 3D trabajaban, cada
  imagen esperaba: medido con la página ocupada, bajaba a 5 imágenes/s con retrasos de hasta 0,45 s. Ahora se mantiene en 14 de 15.
  Es la misma y única conexión a la cámara.
- **Historial de Costos con el nombre real.** En vez de «Imaquina_24d00999e093.gcode» se ve el archivo que se laminó, con la
  placa si hay varias, también en impresiones anteriores cuyo laminado sigue en el equipo. Los registros no se modifican.

## Cambios de 049 (sobre 048)

- **Torre de purga visible en el modelo 3D.** Antes la torre solo se dibujaba si había un hueco libre de al menos 66 × 66 mm (más la
  separación de las piezas): con las piezas repartidas por la cama no aparecía hasta laminar y pedía liberar mucho más espacio del
  que ocupa. Ahora reserva su tamaño real (ancho × fondo estimado, con su borde y nervios; p. ej. 60 × 53 mm para una torre de
  30 × 23 mm) y, si aun así no cabe, se sigue viendo en rojo para arrastrarla a un hueco. El laminado usa la misma medida, así que
  la torre sale donde la muestra el editor. Vale para todas las impresoras.

## Cambios de 048 (sobre 047)

- **Historial de impresiones en Costos.** Eliges la máquina y ves su semana actual (una barra por día); con los desplegables Mes y
  Año ves un mes (por semanas) o el año (por meses). Lista de impresiones con su costo; al tocar un archivo se abre su detalle:
  gramos, bobina y costo de cada color, y el reparto (filamento, desgaste, luz, mantenimiento).
- **Sin «Trabajos e historial».** Se quitó del menú; el registro de impresiones se conserva porque de él salen Costos y Bobinas.
- **Laminar en la vista ampliada.** El aviso «Revisión antes de laminar» (y los demás avisos al laminar) ahora se ven encima.
- **Alarma de pieza caída.** Ya no salta cuando la cama de la impresora sube y baja deprisa y alguna imagen suelta no la reconoce:
  solo vigila así cuando la cama de verdad dejó de verse. La foto del aviso marca solo la zona que cambió.
- **Cortar (Laminador).** Botón «✂ Cortar» en la barra del editor: eliges la altura del corte (deslizador o número, en mm desde la
  cama; un plano rosa la marca), qué conservar (las dos partes, solo la de abajo o solo la de arriba) y si la parte de arriba se apoya
  sobre el corte. Cada parte queda cerrada (sólida) y conserva sus colores. Se puede deshacer. Vale para todas las impresoras.
- **Aplicar un color.** Al pulsar «Aplicar» (o un slot) se ve que se aplicó: el botón pasa a «✓ Aplicado» en verde, aparece la línea
  «✓ Aplicado a esta pieza: T… · filamento», el slot elegido se resalta y sale un aviso breve.

## Cambios de 047 (sobre 046)

- **Cámara sin retraso.** La transmisión continua de la cámara no cabía en la red de la U1 y llegaba 3-6 s tarde. Ahora el
  programa pide siempre la imagen más reciente, una tras otra: ~10-13 imágenes por segundo con ~0,1 s de retraso. Si la cámara no
  responde así, vuelve sola a la transmisión continua. Vale para la U1 y las impresoras Klipper/Moonraker.
- **Laminar en la vista ampliada del editor.** Botón «Laminar» en el panel derecho, con los mismos avisos que el botón principal.
- **Módulo G-code.** Sin la «Vista libre» de abajo: la máquina con la impresión ocupa toda la tarjeta. Al ampliar, ya no salen
  «Abrir vista» ni «Restablecer vista» y vuelve el botón «Vista libre / Vista de máquina» de la pieza.
- **Animación.** La vista libre era la que iba capas por detrás; se conserva el ajuste que adelanta la animación si se queda atrás.

## Cambios de 046 (sobre 045)

- **Vigilancia de la torre y de lo más alto con la cama fuera de la imagen.** Cuando la pieza crece y la cama baja fuera de la
  cámara, la IA sigue mirando la franja a la altura de la boquilla: la torre de purga y la parte de arriba de las piezas. Si la
  torre deja de verse donde estaba (cae o se despega), avisa a los ~2 minutos, o antes si las redes lo confirman en la zona
  ampliada. Un color nuevo en la torre no es un fallo. El aviso sigue el camino de siempre y «No es un fallo» lo acepta.
  Necesita la cámara calibrada. Vale para todas las impresoras.
- **La U1 había guardado «la cama no baja».** Con la cama fuera de la imagen, unos rieles fijos se tomaban por la cama. Ahora,
  una vez comprobado en las primeras capas que la cama baja, ya no se cambia. Se corrige sola en la próxima impresión.
- **Vista libre del G-code sin congelarse** con G-code grandes, y sin duplicar vistas al volver al módulo.
- **La torre se ve en el editor** también con piezas pintadas solo en parte, y se avisa si Orca la vuelve a meter en la cama.

## Cambios de 045 (sobre 044)

- **Torre de purga donde la pones.** Si mueves la torre en el editor, se lamina en ese mismo sitio, aunque la pieza sea alta y la
  torre tenga pared de cono. Antes el programa la llevaba al centro de la cama, pegada a las piezas. Solo se ajusta si la torre y su
  borde no caben en la cama. Vale para todas las impresoras.
- **Aviso de «Purgar en este objeto».** Con esa opción activada y varios colores, Orca usa la pieza entera para purgar, deja de
  imprimir sus otros colores (zonas pintadas) y no hace torre. Ahora lo avisa junto al ajuste, en la tarjeta del laminado y al
  enviar a la impresora.

## Cambios de 044 (sobre 043)

- **Guardar como.** Con un proyecto abierto, «Guardar como…» crea un archivo 3MF **nuevo** con todos tus cambios (colores,
  tamaño, posición, copias, piezas separadas y placas). El original no se toca. El archivo nuevo se abre en su lugar, aparece en
  «Proyectos recientes» y, al volver a abrirlo, trae sus cambios. Si era un STL u OBJ, el nuevo es un 3MF con la misma pieza. En la
  ventana de Windows también se puede guardar una copia en la carpeta que elijas. Otros programas lo abren como el original, con
  los colores elegidos; las posiciones y tamaños editados solo los aplica este programa.
- **Importar.** «Importar…» añade las piezas de otro archivo (3MF, STL u OBJ) al proyecto abierto, sin cerrarlo: en la placa actual
  (a la derecha de lo que ya hay) o en una placa nueva (un 3MF de varias placas trae una placa nueva por cada una). Conserva sus
  partes negativas, modificadores y pintura. Ningún archivo original cambia: el resultado es un proyecto nuevo que conserva los
  cambios que ya tenías. Si algo queda fuera de la cama o encimado, «Acomodar».
- **Costos, nuevo diseño (el que aprobaste).** Dos secciones en el mismo módulo:
  - **Impresión en curso**: una tarjeta por máquina, cada una con su costo. Anillo con lo gastado y lo previsto (el borde es el
    avance), filamento por color con su punto de color, gramos y costo («sin precio» si la bobina no tiene precio), barra de reparto
    (filamento, desgaste, luz, mantenimiento + refacciones) y barra de tiempo con la hora en que termina. Las que no imprimen salen
    pequeñas como «Sin imprimir».
  - **El mes** (con ‹ mes anterior): «Total del taller» (total, impresiones, horas, kg, reparto por rubro y comparación con el mes
    anterior) y una tarjeta por máquina con su total, su % del taller, impresiones, horas, kg, reparto y costo por hora. Si falta el
    valor de una máquina lo dice; el engrane ⚙ de cada tarjeta abre sus costos. El total sube en vivo.
  - Al terminar cada impresión se guarda su costo con los valores de ese momento. Las impresiones anteriores a esta versión se
    recalculan del historial con los valores actuales, y la página dice qué meses están completos y cuáles recalculados. En este
    equipo el historial empieza en diciembre de 2026: no hay meses anteriores que recalcular.
- **G-code: vista libre debajo de la máquina.** En el espacio libre bajo la animación de cada impresora aparece la **vista libre**
  en 3D: la pieza como se imprime de verdad (cada línea del G-code con su recorrido, la altura de su capa y su color, relleno incluido; el ancho de línea es el habitual de 0,45 mm porque el Monitor no guarda el de cada línea), la cama del perfil
  oficial con su textura y sin deformarse al girar (perspectiva real) y la boquilla con el cabezal en uso. Se gira arrastrando, se
  mueve con clic derecho y se acerca con la rueda; doble clic la deja como estaba. «⛶» la pone a pantalla completa (Esc o
  «Volver» para salir). Para todas las impresoras, también las que se agreguen. Sin G-code no aparece y «Cargar G-code» queda igual.
- **Ajustes de impresión → pestaña «Multimaterial».** Como en el laminador oficial de cada marca, con sus mismos nombres y secciones:
  torre de purga (activar, ancho, volumen de purga, borde, puentes, separación y flujo de las líneas de purga, velocidad, tipo de
  pared, cono, refuerzos…), filamento para soportes, interfaz y torre, prevención de rezumado (variación de temperatura,
  precalentamiento), opciones de purgado (en el relleno, en el objeto, en los soportes) y avanzado (entrelazado de vigas y de regiones
  pintadas). Cada impresora enseña solo los ajustes que tiene el programa de su marca (Snapmaker Orca, Orca-Flashforge, Creality Print o
  Bambu Studio). Se pueden usar «solo para esta impresión» o guardar en el perfil, y la torre del editor 3D ya refleja su ancho y borde
  al momento. Queda fuera el giro de la torre: el editor la coloca sin girar y girarla la sacaría del sitio reservado.
- **La animación ya no se queda atrás en los cambios de cabezal y purgas.** En los datos reales de este equipo la AD5X llegó a ir
  3-8 capas detrás y la U1 se detenía en cada cambio de cabezal. Ahora, cuando la impresora dice en qué capa va y la animación va
  más atrás, esta se pone al día en un segundo hasta el inicio de esa capa (nunca hacia atrás ni por delante de la impresora).

## Cambios de 043 (sobre 042)

- **Perfiles genéricos.** Flash Studio y Snapmaker Orca traen su propia biblioteca de materiales genéricos («Generic PETG @System»,
  «Generic PLA @System»…) y la muestran para todas sus impresoras. Ahora el laminador también: para un PETG que no es de la marca ya
  no hay que usar el «HS PETG» de Flashforge. Salen de esos mismos programas, sin cambios, y valen para todas las impresoras de esas
  marcas, también las que se agreguen. Bambu Studio y Creality Print no traen biblioteca aparte: sus genéricos ya estaban.
- **Bobinas más claras.** El centro del carrete es de la **impresión**: «Impresión 88 % · 343,5 g de 389,8 g». Lo que le queda a la
  bobina va abajo con la palabra «Queda». El tamaño del carrete no cambia.
- **El G-code del Monitor ya no vuelve a empezar.** Al cambiar de módulo, el Monitor ya no se quita de la pantalla: queda invisible,
  del mismo tamaño y funcionando, así conserva la animación y el avance dibujado.
- **Último laminado al abrir.** Sin abrir ningún archivo, «Ver último laminado» abre el proyecto del último laminado y enseña sus capas.
- **Costos.** Nuevo módulo: lo que va costando cada impresión mientras se imprime. Filamento usado (gramos y costo de cada color, con el
  precio de la bobina del inventario) y tiempo de impresión (desgaste de la máquina, luz, mantenimiento y refacciones), con el total
  hasta ahora y el previsto al terminar. En «Costos de cada máquina» se pone el valor, la vida útil, el consumo, el precio del kWh y
  los % de mantenimiento y refacciones. No es un cotizador ni usa el ERP; solo la misma idea de costo por hora.
- **Menos falsas «piezas sueltas».** Con una pieza alta la cama baja y sale de la imagen; el vigilante seguía comparando donde *suponía*
  la cama y marcaba la pared del fondo o el cabezal. Ahora «pieza suelta» y «plástico fuera de sitio» solo se deciden si en esas
  imágenes se ve la cama de verdad. Una pieza o torre caída con la cama fuera de la imagen la sigue vigilando la escena (042).

## Cambios de 042 (sobre 041)

- **Pieza caída u objeto extraño, aunque no se vea la cama.** Con la pieza alta la cama baja y la cámara deja de verla; antes la
  vigilancia se quedaba «buscando la cama». Ahora además compara la escena con la de unos minutos antes (sin el cabezal, que se
  mueve) y avisa si una zona grande cambia de golpe y se queda así: una torre de purga o pieza que cae, una cinta o una herramienta.
  Lo que cambia despacio (la pieza creciendo, la cama bajando, la luz) no cuenta; donde pasa el cabezal tiene que durar 10 minutos.
  «No es un fallo» toma lo de ese momento como lo normal, sin excluir zonas. Para todas las impresoras con cámara.
- **Menos falsas «piezas sueltas».** Solo cuenta lo que se vio como pieza muchas veces seguidas, y solo su base (donde toca la cama).
  «No es un fallo» pide volver a verla bien un rato antes de poder avisar otra vez.
- **Salud de la conexión.** Cada impresora se mide cada 20 s (si responde y cuánto tarda). Si la conexión es inestable o se cae,
  aparece junto al estado del servicio y llega un aviso con qué hacer; en Moonraker dice si está enviando mucho (otra app viendo la
  cámara). La U1 pide sus bobinas en la misma consulta que el Monitor, sin una consulta aparte.
- **Bobinas.** El centro del carrete dice «Gastado» sobre el %, los gramos y los metros, sin cambiar de tamaño.

## Cambios de 041 (sobre 040)

- **Arranque rápido**: el G-code de cada trabajo se lee una sola vez, en otro proceso y con prioridad baja, y se guarda. Con una
  impresión grande en marcha, el panel, el historial y las impresoras ya no tardan minutos en aparecer.
- **Mientras el servicio no responde**, el panel dice «Conectando…» y lo vuelve a intentar, en lugar de mostrar 0 impresoras.
- **Redes neuronales con un solo núcleo** cada una: el programa sigue respondiendo mientras vigila.
- **Pausa siempre explicada**: el aviso «Máquina pausada por posible fallo de: …» ya no desaparece si la impresora tarda en
  pausar. Si nunca confirma la pausa, se dice.
- **Si la ventana de avisos no los recibe**, vuelve a verse la alerta propia del Monitor: nunca se queda sin ninguna.
- **«Pieza suelta» sin falsas alarmas**: no se avisa en los primeros 10 minutos de comparación tras abrir el programa, ni cuando las
  piezas ya sobresalen de la cama en la imagen, ni si lo que «falta» queda fuera de la cama. En los 3 minutos de revisión solo
  cuenta el mismo fallo.

## Cambios de 040 (sobre 039)

- **Alertas de la IA en cualquier pantalla**, con el sitio señalado en la imagen y el porqué. Se responde ahí mismo.
- **Secuencia**: avisa; si nadie responde, vuelve a mirar 3 minutos; si lo sigue viendo, avisa 5 veces (una cada 20 segundos) y
  entonces pausa. Si ya no lo ve, lo dice y no pausa. Nunca cancela.
- **Si pausa, lo deja dicho**: «Máquina pausada por posible fallo de: …», hasta que lo atiendas, aunque cierres el programa.
- **«No es un fallo»** cierra siempre el aviso. La IA lo tiene en cuenta sin dejar de vigilar ninguna zona.
- **Falsa alarma de la rejilla**: la IA confundía el relleno a la vista con plástico enredado. Ahora mira la imagen sin la
  curvatura de la lente y exige pruebas más claras y repetidas.

## Cambios de 039 (sobre 038)

- **Al imprimir**: casillas «Grabar timelapse», «Calibrar flujo» y «Calibrar cama». Tú eliges y se recuerda por impresora. Si la
  impresora no graba timelapse, lo graba el programa con la cámara (en Videos, Imaquina Slicer).
- **Placas**: al pulsar el nombre de una placa se ve solo esa; «Todas las placas» las muestra todas. Las miniaturas siguen en su botón.
- **Bobinas**: mientras imprime, el centro del carrete muestra el %, los gramos y los metros gastados en esa impresión.
- **Telegram**: se corrigió el error que hacía rechazar cualquier clave.
- **Vigilancia**: sigue activa aunque el cabezal o la pieza tapen la cama. Encuentra la cama por sus bordes y la altura de
  impresión, tiene en cuenta la curvatura de la lente y reconoce la pieza con otra luz. Las dos redes se confirman entre sí.

## Cambios de 038 (sobre 037)

- **Colores**: una pieza pintada ya no pide un color para todo el conjunto ni lo pinta entero. En «Colores» hay una fila por
  color del modelo: eliges con qué filamento se imprime y vale para todas las piezas. «Usar los colores más parecidos» completa
  lo que falte. El blanco y los grises cercanos se asignan solos, también al cargar una bobina después.
- **Calibrar cámara**: botones grandes arriba de Impresoras, Cámaras y Diagnóstico.
- **Bobinas**: toman marca y tipo (Silk, Mate, fibra de carbono…) de la impresora si los informa. Al agregar una pregunta si es
  igual a una cargada y copia sus datos. Material y tipo se eligen de una lista, y avisa si ya tienes una igual.

## Cambios de 037 (sobre 036)

- **Vigilancia**: ante un posible fallo avisa, vuelve a mirar al menos 5 segundos más y, si sigue, da 5 pitidos (uno cada 3 s).
  Si nadie responde en 15 segundos, pausa la impresión. Nunca la cancela.
- **Imprimir al aire**: reconoce que el cabezal sube y la pieza no crece, aunque la cámara esté mal calibrada.
- **Calibrar cámara**: un botón por impresora arriba de «Impresoras» y «Cámaras».
- **Bobinas**: se leen las puestas en cada máquina; tú escribes lo que le queda a cada una. Al cambiar una, la anterior vuelve
  al inventario, se toma la nueva de ahí y se te pregunta si es la correcta. Inventario por materiales y carretes dibujados.

## Cambios de 036 (sobre 035)

- **Vigilancia con cámara**: ya no se detiene cuando no se ven las esquinas de la cama. Encuentra la cama por sus bordes,
  aunque baje o la tape el cabezal. Avisa si una pieza se suelta o se desplaza, si hay plástico fuera de lugar, si la pieza
  no está donde debería o si deja de crecer. Solo pide pausa en un fallo claro; en la duda, avisa. No detecta todo.
- **Bobinas**: inventario, consumo automático por impresión y aviso antes de imprimir si el filamento no alcanza.
- **Avisos en el celular**: por Telegram, con la foto de la cámara. También directo al celular, cuando esté publicada la
  página de avisos en imaquina.ca.

## Cambios de 035 (sobre 034)

- **Siempre el perfil oficial** de la marca, aunque el archivo traiga otros ajustes. Solo si marcas «Conservar los ajustes
  de diseño del archivo» se usan los suyos. Debajo se ve qué ajustes trae el archivo y qué dice el perfil.
- **Boquillas de alto flujo e impresoras de dos extrusores** (U1 y Bambu): elige el tipo en «Ajustes de la impresora» y se
  usan los valores oficiales de esa boquilla.
- **Avisos claros**: si un ajuste no vale, se abre su pestaña, el campo se pone rojo y dice por qué. Acepta coma y decimales.
- **Ajustes de la impresora** en lugar de «Dimensiones del modelo» (que sigue en «Escalar»): las mismas páginas que el
  laminador de cada marca, para esta impresión o para siempre, con «Restaurar valores oficiales».
- **Calidad**: alisado y generador de perímetros. **Soportes**: patrón de base y patrón de interfaz. Todos los ajustes y
  sus opciones llevan el nombre que usa el laminador original de cada marca.
- **Calibración de la IA**: se ve la pieza real, con relieve y al 75 %, en vez de una mancha verde.

## Cambios de 034 (sobre 033)

- **Nada vuelve solo**: al instalar de nuevo ya no se traen impresoras del programa antiguo; si las hay, pregunta.
- **Borrar todo** comprueba al final que no quedó nada y, si algo no se pudo borrar, dice exactamente qué.
- **Buscar impresoras** reconoce las registradas aunque cambie su dirección y la actualiza. En caso de duda, pregunta.
- **Calibración**: acepta puntos hasta el borde, calcula las esquinas que la cámara no ve a partir de sus bordes,
  admite más puntos por borde, marca en rojo el punto que falla y dibuja la cama para confirmarla.
- **Barra superior en todos los módulos**: idioma, fecha y hora, impresoras, servidor, pantalla completa y contraste.

## Cambios de 033 (sobre 032)

1. **Perfiles oficiales de cada marca**: Snapmaker de Snapmaker Orca 2.3.9, Flashforge de Flash Studio 2.4, Bambu Lab de
   Bambu Studio 2.8 y Creality de Creality Print 7.2. Ya no se usa ninguno de OrcaSlicer. Van dentro del instalador.
   Se quitaron los dos ajustes propios que tenía el programa. Lo guardado con los perfiles anteriores se pasa solo.
2. **Envío a la AD5X**: corregido «Selecciona una ruta absoluta a un archivo existente», también en lo ya laminado.
3. **Cámara de la U1**: vídeo continuo con el mismo método que Fluidd.
4. **Desinstalador** con barra, porcentaje y lo que está borrando; «Borrar todo» borra todo de verdad.
5. **Calibración de la IA** explicada en tres pasos antes de empezar.
6. **Búsqueda de impresoras**: la U1 ya no aparece dos veces y se marca si ya está registrada.
7. **Adventurer 3, 5M, A5 y Guider 2s/3**: ya se pueden laminar (nunca funcionó: su cama mide desde el centro).

## Cambios de 032 (sobre 031)

1. **Camas**: al abrir otra cama, las demás siguen a la vista; una pieza se puede pasar a otra y cada cama se lamina
   por separado.
2. **Color de una pieza**: la parte elegida se ve completa y el resto queda semitransparente.
3. **Vista inferior**: la cama se ve semitransparente en vez de desaparecer.
4. **Impresoras**: sin «Abrir proyecto» (solo está en el Laminador) ni «Conexiones de tu granja».
5. **Español, inglés y francés** en todos los módulos. Se cambia abajo a la izquierda.
6. **Instalador y primer arranque guiados** (arriba). El desinstalador ya permite borrar también los datos.

## Cambios de 031 (sobre 030)

1. **Colores, también con la impresora apagada**: la 030 solo corregía la asignación si la impresora respondía en ese
   momento. Ahora, al abrir un proyecto, se usa la última lectura conocida (o la guardada con el proyecto): lo que no
   tiene un spool de su color queda **pendiente** y se dibuja con el color original del archivo.
2. **Visor como OrcaSlicer**: fondo claro, cama gris, misma iluminación, negros reales, contorno solo en lo
   seleccionado, nombre de la placa en naranja, torre de purga con los colores originales y dibujo a doble resolución.

Nota: las asignaciones hechas a mano antes de la 030 no quedaron marcadas como tuyas; puede que tengas que repetirlas.

## Cambios de 030 (sobre 029)

1. **Colores pendientes de verdad**: cada vez que se lee la impresora (y al reabrir un proyecto guardado), cada pieza o
   zona que el usuario no eligió a mano se asigna al spool de su mismo color; si la impresora no tiene ese color queda
   **pendiente** (sin spool) y se dibuja con su color original. Antes, un proyecto reabierto conservaba la asignación
   antigua y parecía «asignado solo» a otro color. Lo que el usuario elige (lista, ventana de Colores por pieza o zonas)
   queda marcado como suyo (`colorChoice`) y se respeta; se guarda con el proyecto.
2. **«＋ Placa» en la barra de herramientas del laminador** (junto a Acomodar): sin selección añade una placa vacía y la
   abre; con piezas seleccionadas las lleva a la placa nueva (un solo Deshacer). Siguen la pestaña «＋ Añadir placa» y
   el clic derecho «Mover a la placa».
3. **Todos los avisos en el centro de la pantalla**: informativos, de error, de revisión y mensajes breves.
4. **Vista de capas mucho más rápida**: el análisis de recorridos reparte el G-code por capas entre varios núcleos del
   procesador (hasta 8) y lee cada línea con menos trabajo. Starship (315 MB, 9,46 millones de segmentos): de ~78 s a
   ~22–26 s en este equipo. El resultado es idéntico byte a byte (comprobado con su huella SHA-256 y con pruebas de
   arcos, pausas, G92, M82/M83 y finales CRLF). Si algo impide leer en paralelo, se lee en orden como antes.
5. **Cama con la forma real de la placa**: se dibuja el modelo 3D de la cama del perfil de cada impresora (el mismo
   STL que usa Orca: muescas, bordes y grosor), con la textura y el logotipo encima. Vale para todas las impresoras
   del catálogo incluido (290 modelos de cama), también las que se registren después.
6. **Iluminación como Orca** en el modelo 3D: dos luces fijas a la cámara (superior y frontal), luz ambiente y brillo
   especular, con los mismos valores que el sombreador de OrcaSlicer. La vista de capas conserva sus colores.
7. **Tras enviar se abre la impresora de destino** (su monitoreo), no solo el apartado Impresoras: la selección se
   repite hasta que el Monitor la ha cargado.

## Cambios de 029 (sobre 028)

1. **Primer arranque**: si no hay impresoras registradas, lo primero que aparece es «Buscar impresoras en la red»
   (abre la búsqueda del apartado Impresoras) o «Saltar y abrir el laminador». No vuelve a preguntar.
2. **Colores asignados solos**: al abrir un proyecto, cada pieza o zona pintada se asigna al spool de la impresora
   que tiene su mismo color (diferencia de color perceptual pequeña, ΔE ≤ 15). Si la impresora no tiene ese color, la
   pieza conserva su color original en pantalla y en *Colores por pieza* queda **pendiente** de elegir spool.
3. **Revisión antes de laminar** en el centro de la pantalla.
4. **Velocidad del laminado**: el motor (OrcaSlicer) es lo que más tarda (Starship: ~110 s en este equipo; el nivel
   de registro no influye). Se hizo lo que no cambia el resultado: el motor corre con prioridad «por encima de lo
   normal» y, si se lamina otra vez exactamente el mismo proyecto con los mismos ajustes, se reutiliza el resultado
   anterior al instante (idéntico byte a byte, comprobado con su huella SHA-256). Un laminado nuevo sigue tardando
   lo que tarde el motor.
5. **Barra de avance al abrir**: muestra el % real (lectura de mallas, conversión, vista 3D), una barra animada y el
   tiempo transcurrido («N s · sigue trabajando»), para que no parezca trabada.
6. **Torre de purga**: se dibuja en la escena 3D con profundidad (las piezas la tapan cuando están delante) y, si se
   suelta encima de una pieza, se coloca sola en el espacio libre más cercano.
7. **Colores por pieza**: al elegir una pieza o zona que queda detrás de otra, la vista gira sola para ponerla de frente.
8. **Visibilidad**: cada objeto lleva un contorno claro de alto contraste y, si las piezas son muy pequeñas para la
   cama, la vista se acerca sola al abrir. Se ve cualquier color, también los parecidos al fondo.
9. **Añadir placas**: pestaña «＋ Añadir placa» y, con clic derecho sobre un objeto, «Mover a la placa» (a otra placa o
   a una nueva). El objeto conserva su sitio en la cama; se lamina por placa como siempre; Deshacer lo revierte. Las
   placas añadidas vacías se pueden quitar con ×. El archivo original no cambia.
10. **Errores del laminado en el modelo**: cuando el motor falla, se lee su registro; si nombra objetos o alturas
    (trayectorias en conflicto, capas vacías, primera capa, voladizos), se seleccionan esos objetos y se marca en rojo
    la franja a esa altura, con «Ver dónde está el problema». Si el motor no da el nombre, se marcan los objetos de la
    placa.
11. **Duplicar = objeto independiente** (como «Clonar» en Orca): la copia tiene sus propios colores y slots.
    «Añadir instancia» sigue creando copias que comparten colores con el original.
12. **Correcciones encontradas al probar**: al reabrir un proyecto ya no se pierden los duplicados independientes, las
    placas añadidas, los objetos separados, las partes movidas ni la posición elegida de la torre (antes solo se
    guardaban posiciones, giros, escalas, instancias y colores). «Restablecer giro y escala» sobre un duplicado lo deja
    al lado de su original, no encima.

## Cambios de 028 (sobre 027)

1. **Menú del programa**: *Laminador* (se abre primero), *Impresoras* (antes Inicio), *Cámaras*, *G-code*, *Trabajos e
   historial* (una sola entrada con las pestañas Trabajos e Historial) y *Diagnóstico*. Los enlaces antiguos siguen
   funcionando.
2. **Sin sección Laminadores**: el programa lamina siempre con el motor OrcaSlicer incluido; las rutas a otros
   laminadores no se usaban para preparar, laminar ni enviar. Se retiraron la ventana y sus funciones.
3. **Piezas oscuras visibles**: en pantalla, los colores muy oscuros (negro, gris oscuro) se dibujan con más luz,
   sombreado y brillo para ver sus detalles. El color del filamento no cambia; los colores claros se ven igual.
4. **Clic derecho como en Orca** (sobre la pieza o en el árbol de objetos): eliminar, duplicar, añadir/quitar
   instancia, centrar, colocar sobre la cama, apoyar sobre una cara, escalar para ajustar, restablecer, girar 90° en
   X/Y/Z, **Separar en objetos / en partes**, cambiar filamento o color, valores, seleccionar todo, acomodar placa y,
   con una parte elegida, volver la parte a su sitio. Arrastrar con el botón derecho sigue desplazando la vista.
5. **Separar**: una pieza hecha de varios cuerpos sueltos (como el adaptador de la captura) se divide en sus cuerpos,
   como objetos independientes o como partes del mismo objeto. Cada cuerpo queda donde estaba, conserva su color,
   slot y pintura, se puede deshacer y el laminado lo recibe igual. El archivo original no cambia.
6. **Torre de purga**: sin la leyenda fija (aparece solo al pasar el ratón o al arrastrarla). Se dibuja en 3D con el
   tamaño que estima Orca antes de laminar: ancho del perfil, alto del objeto más alto y fondo según el volumen de
   purga (mínimo 20 mm), con una franja por cada color que se purgará en ella.
7. **Colores por pieza**: al elegir una zona o una pieza se ve **solo esa** y con su color; al cambiar el color o el
   spool se ve de inmediato, antes de aplicar. Al pulsar el conjunto (p. ej. *Ship_AFT.stl*) se ve todo el modelo.
8. **Área de modelado**: se quitó «Vista y opciones» (repetía las vistas de cámara; sus opciones de capas pasan a la
   barra lateral en la vista Laminado) y «Pantalla completa» está resaltado.
9. **Tras enviar**: cuando la impresora acepta el archivo sin error (recibido, inicio solicitado o iniciado), el
   programa abre *Impresoras* en esa impresora. Si el envío falla o queda incierto, no cambia de vista.
10. Corrección: un STL u OBJ suelto que se movía en la cama no se podía laminar («El objeto editado no pertenece al
    proyecto»); el editor y el motor usan ahora la misma clave de objeto.

## Cambios de 027 (sobre 026)

1. **Barra de modelado más legible**: iconos y textos más grandes. El panel de medidas (Valores X, Y, Z) se abre debajo de
   la barra y ya no se encima con ella, con cualquier ancho de ventana. «Restablecer vista» pasó a la fila de vistas de
   cámara (Iso, Superior…) para que la barra no lo tape.
2. **Torre de purga movible**: arrástrala con el ratón en el visor (el cursor cambia al pasar sobre ella; Mayús la ajusta
   cada 5 mm). Se puede deshacer y rehacer. «Acomodar» respeta el sitio elegido. Si queda encima de una pieza aparece un
   aviso con «Colocación automática de la torre». Al laminar, Orca la pone exactamente ahí (`wipe_tower_x/y`).
3. **Al modificar un perfil se pregunta cómo aplicarlo**: «Solo para esta impresión» (el perfil no cambia; los campos
   quedan marcados y un aviso en el panel permite quitarlos) o «Guardar en el perfil (permanente)» (copia personal, como
   antes). Sirve para Ajustes de impresión y perfiles de filamento.
4. **Inicio y Mis impresoras unificados**: las impresoras están en Inicio (por marca, con estado, alta, conexión,
   trabajos e historial de cada una) y su monitoreo (cámara, pieza, avance) se abre desde ahí, dentro de Inicio. Se quitó
   «Mis impresoras» del menú y los accesos de Inicio que repetían el menú (Cámaras, Trabajos, Historial). El enlace
   antiguo #impresoras abre Inicio.
5. **AD5X: «Solicitar también el inicio» no iniciaba** («No se confirmó el envío: Flashforge no confirmó el archivo en
   memoria»). El archivo sí llegaba, pero la app lo buscaba después en la lista de archivos de la impresora, la AD5X no
   lo mostraba con ese nombre y entonces no se pedía el inicio. Ahora la AD5X se inicia igual que con OrcaSlicer y
   Flash Studio: la orden «imprimir al recibir» va en la misma subida (antes se comprueba que la impresora esté libre).
   El envío queda en «Inicio solicitado» hasta que el Monitor la vea calentando o imprimiendo ese archivo; si no, se
   avisa sin repetir la orden. Lo que lista la impresora se guarda en el registro del envío para diagnóstico. El
   archivo enviado no cambia. La Creator 5 Pro con firmware original mantiene su inicio separado con comprobación.
6. **Mover cada parte del modelo por separado** (piezas, volúmenes negativos y modificadores). Con el objeto
   seleccionado, haz clic sobre una de sus partes (o elígela en el árbol «Objetos» de la derecha) y arrástrala, o
   muévela con las flechas (Mayús: 1 mm). La barra indica qué parte está elegida; el árbol marca las partes «movidas» y
   ofrece «Volver la parte a su sitio». Esc o «Deseleccionar» sueltan la parte y entonces se mueve el conjunto completo,
   que conserva la posición de sus partes. Las copias comparten las partes de su original. Con una parte elegida solo
   se puede mover (girar y escalar se aplican al objeto). Se puede deshacer, y el laminado usa la posición nueva.

## Cambios de 026 (sobre 025)

1. **AD5X (y Creator 5 Pro con firmware original): «No se pudo cargar el G-code» en el Monitor.** Las Flashforge no
   devuelven el archivo por la red y el Monitor busca una copia del trabajo activo en sus carpetas. Los envíos desde el
   laminador no dejaban ninguna (los de Flash Studio sí). Ahora, al enviar, queda una copia del 3MF entregado en la
   carpeta que revisa el Monitor, con el nombre con el que llega a la impresora (máximo 32 copias / 500 MB). Además,
   Orca por línea de comandos deja vacío el modelo de impresora del 3MF y el Monitor lo compara con el que informa la
   máquina: la copia del Monitor lo completa («Flashforge-AD5X», como Flash Studio). **El archivo que recibe la
   impresora no cambia** (E0029 sigue pendiente de prueba física). U1 y Moonraker no lo necesitan: el Monitor descarga
   el G-code de la impresora.
2. **La pieza toma el color elegido.** Muchos 3MF traen la pieza entera «pintada» con T1. Al cambiar su slot en
   Colores por pieza (lista del panel), la pintura seguía en T1: el visor la mostraba con el color anterior **y el
   laminado la imprimía con T1**. Ahora las zonas que imprimían con el slot de la pieza la siguen al slot nuevo; las
   zonas de otro color se conservan. Además, la pieza seleccionada ya no se tiñe de naranja: conserva su color con un
   resaltado suave.
3. **Inicio y Centro de operación son una sola sección («Inicio»)**: el centro de operación del Monitor (impresoras,
   cámaras, trabajos, historial, añadir impresora) con una barra del laminador encima: Abrir proyecto, Proyectos
   recientes (sin repetidos), Laminadores (rutas, buscar, abrir) y Catálogo de impresoras (Bambu Lab, Creator 5 Pro
   OpenCreator…). Se quitaron las métricas y tarjetas que duplicaban las del Monitor. Los enlaces antiguos siguen
   funcionando.
4. **Vistas ampliadas (modelado, cámaras, G-code/pieza, modo pantalla)**: la ventana pasa a pantalla completa, sin la
   X de Windows, y el botón **«↩ Volver a la vista original»** aparece resaltado. Alt+F4 con una vista ampliada
   primero vuelve a la vista original, sin cerrar el programa.
5. **Barra de modelado** sobre el visor (funciones de la referencia, con nuestra interfaz): Seleccionar, Mover, Rotar,
   Escalar, Apoyar cara · Centrar, Sobre cama, Acomodar · Duplicar, Eliminar · Deshacer, Rehacer · Valores (X, Y, Z
   exactos) y Deseleccionar, con ayuda de selección. Al volver de «Laminado» a «Modelo 3D» la barra reaparece (antes
   desaparecía). **Tipo de cama** junto al perfil de máquina (Automática, PEI texturizada, PEI lisa / High Temp, Cool
   Plate…): manda sobre la placa de Ajustes, la de la impresora y la del proyecto.

## Cambios de 025 (sobre 024)

1. **Inicio de impresión en Snapmaker U1 y demás Moonraker/Klipper**: el envío con «Solicitar también el inicio»
   se bloqueaba con «Espera una lectura reciente con la impresora disponible» aunque la impresora estaba lista. La
   comprobación solo aceptaba algunos estados de la lectura del Monitor y rechazaba, por ejemplo, el estado que
   Klipper deja tras cancelar o fallar una impresión («cancelled»/«error») o una lectura con más de 15 s. Ahora,
   justo antes de enviar y otra vez antes de iniciar, se consulta directamente a Moonraker (solo lectura): se
   permite iniciar si Klipper está listo y no hay otro trabajo imprimiendo o en pausa.
2. **Motivo concreto** cuando no se puede iniciar: «está imprimiendo», «Klipper no está listo (shutdown…)»,
   «la última lectura tiene N s», «la última lectura falló (…)», etc. Sigue sin haber reintentos automáticos.
3. **Miniatura de la pieza en la pantalla de la impresora** (en lugar del conejo por defecto). Orca por línea de
   comandos dibuja la vista de la placa dentro del 3MF laminado pero escribe el G-code sin miniaturas. Ahora esa vista
   (la pieza tal como quedó en la cama, con sus colores) se inserta en el G-code con los tamaños que pide el perfil
   de la impresora (U1: 48×48 y 300×300 PNG; Creator 5 Pro OpenCreator y KE según su perfil). Solo se añaden
   comentarios: ninguna línea de impresión cambia. A Flashforge con firmware original y Bambu se les sigue enviando
   el 3MF sin tocar (ya lleva su vista de placa).
4. **Temperatura de cama y placa de impresión.** Orca por línea de comandos no aplica la placa de la impresora: sin
   indicárselo lamina todo para «Cool Plate» y usa su temperatura (35 °C en PLA), aunque el perfil de filamento diga
   otra cosa. Ahora la placa es, por orden: la que elijas en Ajustes de impresión → Otros → «Placa de impresión»; la
   del perfil de la impresora (U1: Textured PEI Plate); la del proyecto original; y si ninguna la indica, Textured PEI
   Plate. La temperatura sale del perfil de filamento para esa placa (incluidas tus ediciones guardadas). El editor
   de filamento muestra ahora las temperaturas de todas las placas y el diálogo «Enviar» muestra la placa y la
   temperatura de cama que llevará el G-code.
5. **Ventilador de capa sin salto brusco.** Los perfiles de PLA de fábrica (U1, AD5X, Creator 5 Pro, KE) pasan de 0 al
   100 % en la segunda capa. Ahora, salvo que lo fijes tú en el perfil de filamento («Capa en la que el ventilador
   llega al máximo»), sube de forma gradual: capa 1 apagado, capa 2 ≈33 %, capa 3 ≈67 %, capa 4 100 %. El editor de
   filamento muestra también el ventilador auxiliar y el de voladizos.
6. **Avisos antes de enviar** (no cambian nada): retracción del material mayor de 3 mm y materiales que no admiten la
   placa elegida. Solo se muestran para los slots que usa el trabajo.

## Cambios de 024 (sobre 023)

1. **Colores por pieza: cambiar color y spool.** Además de elegir el slot, la ventana tiene «Cambiar color o spool»:
   eliges slot, color y filamento y se asigna a la pieza o zona seleccionada. Funciona también con un slot vacío en
   la impresora: queda marcado «elegido por ti», la sincronización no lo sobrescribe y al enviar se avisa de cargar
   ese filamento. «Volver a la lectura de Tn» lo deshace.
2. **Pieza pintada completa**: elegir un slot para toda la pieza ahora cambia todas sus zonas (en 023 no cambiaba
   nada visible, que era el fallo de la captura con Booster_Mid.stl).
3. **Pantalla completa** en el área de modelado (botón ⛶ junto a «Restablecer vista»), con la barra de herramientas,
   el panel de la pieza y los avisos. Es el mismo visor: al volver (botón o Esc) se conservan todos los cambios.
4. **Cama sin deformarse**: el visor usa perspectiva real (como OrcaSlicer). La cama conserva sus proporciones al
   girar y el zoom amplía sin deformarla. Selección, arrastre y manipuladores usan la misma proyección.
5. **Menú unificado**: Inicio, Preparar y las secciones del Monitor (Centro de operación, Mis impresoras, Cámaras,
   G-code, Trabajos, Diagnóstico, Historial) directamente en la barra lateral. Se quitan los módulos Impresoras,
   Cámaras y Laminadores, que repetían lo del Monitor; la configuración de laminadores pasa a Inicio y «Añadir
   impresora» sigue en Inicio. El Monitor no se ha modificado.
6. **Piezas negativas visibles**: los volúmenes negativos y los modificadores se dibujan en el modelo como volúmenes
   translúcidos (gris los negativos, amarillo los modificadores), como Orca. Antes estaban ocultos por defecto y
   parecía que el programa los ignoraba; Orca sí los aplicaba al laminar (comprobado: el llavero cambia de 11,73 g a
   12,49 g con su negativo). Se pueden ocultar en «Cortes y modificadores».
7. **Lista de objetos y partes** (como Orca) en el panel derecho de la vista: cada objeto con sus partes y su tipo
   (pieza, volumen negativo, modificador, bloqueo/forzado de soportes). Clic en un objeto lo selecciona; clic en una
   parte la resalta en el modelo.
8. **Vista más fácil de manejar**: al girar, la vista gira alrededor de la pieza seleccionada (o del punto de la cama
   que se está mirando), así la pieza ya no se escapa de la pantalla con zoom. Arrastrar sobre una pieza sin
   seleccionar gira la vista (un clic la selecciona); arrastrar la pieza seleccionada la mueve.

## Cambios de 023 (sobre 022)

1. **Laminar en un paso**: la revisión de slots muestra boquilla, filamento y color de cada slot usado y su botón
   **Confirmar y laminar** lamina directamente (en 022 el botón no hacía nada sin marcar una casilla y tampoco
   laminaba). Mover, girar o escalar piezas ya no vuelve a pedir la revisión.
2. **Avisos que no molestan**: no bloquean la pantalla (esquina inferior derecha); los informativos se cierran solos y
   los de un problema se cierran solos al corregirlo. Ya no aparecen "Proyecto cargado" ni "Laminado terminado".
3. **Porcentaje real** en las barras: preparación y laminado del motor por etapas y por capas de G-code.
4. **Tiempo de impresión y filamento** (total, metros, coste del perfil y gramos por slot) al terminar el laminado.
5. **Colores por pieza**: la ventana permite elegir cualquier pieza o zona (lista o clic en el modelo) y cambiar su
   slot. Sin lectura de la impresora ofrece los slots configurados en el panel derecho (antes no ofrecía ninguno).
6. **Comprobaciones de la placa** con corrección en un clic: colisiones entre piezas, riesgo de choque de soportes,
   espacio para la torre de purga (dibujada donde se colocará), piezas fuera de la cama o mayores que el volumen.
   Nuevas acciones **Organizar placa**, **Reducir para que quepa**, **Girar 90°** y **Apoyar cara…** en el panel.
7. Los colores `#RRGGBBAA` del archivo (p. ej. `#FFFFFFFF`) se leen como `#RRGGBB` y ya no dejan el slot sin color.
8. **Organizar placa deja sitio a los soportes de árbol** (Orca apoya ramas hasta ~38 mm fuera de la pieza). Si aun
   así Orca rechaza el laminado por trayectorias en conflicto (-101), el aviso ofrece **Separar más y laminar**.
9. El panel de la pieza no ocupa más del 55 % del visor y se pliega con **▾** para despejar los manipuladores.

## Cambios de 022

1. **Editor 3D** en la vista Modelo 3D, con el comportamiento de OrcaSlicer 2.5.3: selección por clic con
   profundidad (sin negativos), selección múltiple y por marco con pivote único, manipuladores de mover (ejes y plano),
   rotar (anillos) y escalar (uniforme y por eje local), apoyar cara sobre la cama, valores numéricos en mm/°/%,
   colocar, centrar, duplicar como instancia, eliminar, restablecer, deshacer/rehacer por gesto, vistas
   Ctrl+0…6, zoom hacia el cursor y atajos de Orca. Guía: `docs/EDITOR_3D_023.md`.
2. **Corrección del visor**: la proyección de 020 era especular (un objeto se veía reflejado). Ahora es diestra; hay
   una prueba automática que lo detecta.
3. **Lo que ves es lo que recibe Orca**: un único modelo de transformaciones compartido por el visor (JS) y la
   preparación (Python) con paridad comprobada; el G-code real coincide con el editor a 0,2 mm (media anchura de
   línea) en todas las impresoras probadas.
4. **Laminado ligado a la disposición**: editar invalida el laminado y bloquea Enviar hasta volver a laminar.
5. **Cama a escala física** del perfil elegido y aviso de piezas fuera del volumen con acciones correctivas.
6. Las ediciones y copias se guardan por archivo e impresora y se recuperan al reabrir. El 3MF original no se modifica.

## Límites y pendientes

- **AD5X E0029 sigue pendiente**: esta entrega no cambia el transporte ni lo da por resuelto.
- La detección de colisiones usa la huella convexa de cada objeto: piezas encajadas una dentro de otra pueden marcarse
  como colisión (es un aviso, no bloquea). El riesgo de soportes es una estimación; Orca valida las trayectorias.
- La regresión aprobada de colores (`approved_colors.json` y sus 132 pruebas) no venía en el instalador 020 ni estaba
  en el equipo; se sustituyó por una regresión diferencial frente a 020 (3MF preparados idénticos byte a byte).
- Probado en este equipo Windows 11 x64 con Chromium (Playwright) para la interfaz, el motor Orca 2.5.3 incluido para
  el laminado y una instalación aislada real; la ventana WebView2 del programa instalado y el hardware de impresoras
  no se probaron con órdenes reales (por seguridad no se envía nada a impresoras en pruebas).

## Instalación completa Windows x64

Coloca `Imaquina_Slicer_Integrado_023_Instalar.exe.001` y `.002` en la misma carpeta, ejecuta
`UNIR_INSTALADOR_IMAQUINA_SLICER.bat` y después el instalador generado. Se verifican ambas partes y el EXE unido.
Tus datos e impresoras se conservan y la versión anterior queda disponible para volver atrás.

El paquete incluye Python, dependencias con huella, OrcaSlicer 2.5.3, perfiles, Monitor, WebView2, VC++ y .NET.
